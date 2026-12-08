import csv
import io
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.models.database import BatchIngestion, Measurement, River, User
from app.services.health_score import calculate_river_health_score


class ValidatedMeasurementRow(BaseModel):
    river_id: int = Field(..., ge=1)
    station_id: Optional[int] = Field(None, ge=1)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    ph: Optional[float] = Field(None, ge=0.0, le=14.0)
    do_mgl: Optional[float] = Field(None, ge=0.0, le=30.0)
    bod_mgl: Optional[float] = Field(None, ge=0.0, le=10000.0)
    cod_mgl: Optional[float] = Field(None, ge=0.0, le=50000.0)
    turbidity_ntu: Optional[float] = Field(None, ge=0.0, le=10000.0)
    fecal_coliform: Optional[float] = Field(None, ge=0.0, le=100000000.0)
    source: Optional[str] = Field(None, max_length=100)
    is_demo: bool = False


class BatchValidationError(Exception):
    """Raised in atomic mode when one or more rows fail validation."""

    def __init__(self, errors: list[dict[str, Any]]) -> None:
        super().__init__("Batch validation failed in atomic mode.")
        self.errors = errors


def parse_csv_measurement_rows(
    csv_text: str, default_river_id: Optional[int] = None
) -> list[dict[str, Any]]:
    """Parse CSV text into raw row dicts ready for row-level validation."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        return []
    rows: list[dict[str, Any]] = []
    for raw in reader:
        cleaned: dict[str, Any] = {}
        for k, v in raw.items():
            if k is None:
                continue
            key = k.strip().lower()
            val = v.strip() if isinstance(v, str) else v
            cleaned[key] = None if val == "" else val
        if "river_id" not in cleaned and default_river_id is not None:
            cleaned["river_id"] = default_river_id
        rows.append(cleaned)
    return rows


def ingest_measurement_rows(
    db: Session,
    raw_rows: list[dict[str, Any]],
    current_user: User,
    mode: Literal["atomic", "partial"] = "atomic",
    idempotency_key: Optional[str] = None,
) -> dict[str, Any]:
    """
    Validate and ingest measurement rows with atomic/partial mode and idempotency key support.
    """
    if idempotency_key:
        existing = (
            db.query(BatchIngestion)
            .filter(BatchIngestion.idempotency_key == idempotency_key)
            .first()
        )
        if existing is not None:
            cached = dict(existing.result_json)
            cached["idempotent_replay"] = True
            return cached

    valid_river_ids = {row[0] for row in db.query(River.id).all()}
    errors: list[dict[str, Any]] = []
    valid_models: list[ValidatedMeasurementRow] = []

    for idx, row in enumerate(raw_rows):
        try:
            model = ValidatedMeasurementRow(**row)
            if model.river_id not in valid_river_ids:
                raise ValueError(f"river_id {model.river_id} does not exist.")
            valid_models.append(model)
        except (ValidationError, ValueError, TypeError) as exc:
            errors.append({"row_index": idx, "error": str(exc)})

    if mode == "atomic" and errors:
        raise BatchValidationError(errors)

    now = datetime.utcnow()
    for item in valid_models:
        calc = calculate_river_health_score(
            ph=item.ph,
            do_mgl=item.do_mgl,
            bod_mgl=item.bod_mgl,
            turbidity_ntu=item.turbidity_ntu,
            fecal_coliform=item.fecal_coliform,
            cod_mgl=item.cod_mgl,
        )
        meas = Measurement(
            river_id=item.river_id,
            station_id=item.station_id,
            latitude=item.latitude,
            longitude=item.longitude,
            ph=item.ph,
            do_mgl=item.do_mgl,
            bod_mgl=item.bod_mgl,
            cod_mgl=item.cod_mgl,
            turbidity_ntu=item.turbidity_ntu,
            fecal_coliform=item.fecal_coliform,
            health_score=calc["score"],
            health_band=calc["band"],
            completeness_pct=calc["completeness_pct"],
            sub_scores_json=calc["sub_scores"],
            source=item.source or current_user.organization or "NGO Field Kit",
            uploaded_by_id=current_user.id,
            uploaded_at=now,
            is_demo=item.is_demo,
        )
        db.add(meas)

    result: dict[str, Any] = {
        "success": True,
        "mode": mode,
        "total_rows": len(raw_rows),
        "count": len(valid_models),
        "rejected_count": len(errors),
        "errors": errors,
        "uploaded_by_id": current_user.id,
        "uploaded_at": now.isoformat(),
        "idempotent_replay": False,
        "message": f"Ingested {len(valid_models)} of {len(raw_rows)} water quality records.",
    }

    if idempotency_key:
        db.add(
            BatchIngestion(
                idempotency_key=idempotency_key,
                uploaded_by_id=current_user.id,
                mode=mode,
                total_rows=len(raw_rows),
                accepted_rows=len(valid_models),
                rejected_rows=len(errors),
                result_json=result,
                created_at=now,
            )
        )

    db.commit()
    return result
