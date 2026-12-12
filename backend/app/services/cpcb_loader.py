from __future__ import annotations

import gc
import json
import re
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.database import PollutedRiverStretch
from app.services.prs_classifier import classify_prs_priority

DEFAULT_CPCB_PDF = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "CPCB-issued-a-Report-on-Polluted-River-Stretches-for-Restoration-of-Water-Quality-2025-SEP292025.pdf"
)
DEFAULT_CPCB_JSON = Path(__file__).resolve().parents[3] / "data" / "cpcb_2025_stretches.json"


def _clean_cell(val: Optional[str]) -> str:
    if not val:
        return ""
    return re.sub(r"\s+", " ", val).strip()


def _parse_float(val: str) -> Optional[float]:
    cleaned = _clean_cell(val).replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)", cleaned)
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _extract_state_heading(page_text: str, current_state: str) -> str:
    m = re.search(
        r"Table\s*[–-]\s*3\.\d+\s*:\s*Number of Polluted River Stretches in\s+([^\n]+)",
        page_text,
        flags=re.IGNORECASE,
    )
    if m:
        return _clean_cell(m.group(1)).title()
    m2 = re.search(
        r"3\.\d+\s+WATER QUALITY (?:STATUS )?OF RIVERS IN\s+([A-Z\s&]+)",
        page_text,
    )
    if m2:
        return _clean_cell(m2.group(1)).title()
    return current_state


def _build_trend_lookup(pdf: Any) -> dict[tuple[str, str], str]:
    """Extract 2018-2025 trend status per (state, river_name) from comparative assessment tables."""
    trend_map: dict[tuple[str, str], str] = {}
    for page in pdf.pages[44:56]:
        for table in page.extract_tables() or []:
            if not table or len(table[0]) < 8:
                continue
            header_joined = " ".join(_clean_cell(c).lower() for c in table[0])
            if "newly" not in header_joined and "not identified" not in header_joined:
                continue
            for row in table[1:]:
                if len(row) < 8:
                    continue
                state = _clean_cell(row[0]).upper()
                if not state or state == "STATE":
                    continue
                col_map = [
                    (3, "delisted"),
                    (4, "improved"),
                    (5, "unchanged"),
                    (6, "worse"),
                    (7, "newly_identified"),
                ]
                for idx, status_label in col_map:
                    raw = _clean_cell(row[idx])
                    if not raw or raw == "-":
                        continue
                    for token in re.split(r"[,&]|\band\b", raw, flags=re.IGNORECASE):
                        river = _clean_cell(token).upper()
                        if river and river != "-":
                            trend_map[(state, river)] = status_label
        page.flush_cache()
    return trend_map


def _extract_station_max_bod(pdf: Any) -> dict[tuple[str, str], float]:
    """Extract maximum observed BOD (2024) per (state, river) from Annexure tables."""
    bod_map: dict[tuple[str, str], float] = {}
    for page in pdf.pages[100:]:
        for table in page.extract_tables() or []:
            if not table or len(table[0]) < 5:
                continue
            header_compact = "".join(_clean_cell(c).lower().replace(" ", "") for c in table[0])
            if "bod" not in header_compact or "river" not in header_compact:
                continue
            for row in table[1:]:
                cells = [_clean_cell(c) for c in row if c is not None]
                if len(cells) < 5:
                    continue
                river = cells[-3].upper()
                state = cells[-2].upper()
                bod_val = _parse_float(cells[-1])
                if river and state and bod_val is not None:
                    key = (state, river)
                    if key not in bod_map or bod_val > bod_map[key]:
                        bod_map[key] = bod_val
        page.flush_cache()
    gc.collect()
    return bod_map


def parse_cpcb_2025_pdf(pdf_path: Path = DEFAULT_CPCB_PDF) -> dict[str, Any]:
    """
    Parse CPCB Polluted River Stretches 2025 PDF into structured stretch records.
    Marks unparsed/unmatched BOD values explicitly instead of guessing.
    """
    if not pdf_path.exists():
        raise FileNotFoundError(f"CPCB PDF not found at {pdf_path}")

    import pdfplumber

    records: list[dict[str, Any]] = []
    current_state = "Unknown"

    with pdfplumber.open(str(pdf_path)) as pdf:
        trend_map = _build_trend_lookup(pdf)
        bod_map = _extract_station_max_bod(pdf)

        for page in pdf.pages[10:40]:
            text = page.extract_text() or ""
            current_state = _extract_state_heading(text, current_state)
            for table in page.extract_tables() or []:
                if not table or len(table[0]) < 4:
                    continue
                for row in table:
                    if len(row) < 4:
                        continue
                    sno = _clean_cell(row[0])
                    if not re.match(r"^\d+\.?$", sno):
                        continue
                    river = _clean_cell(row[1])
                    stretch = _clean_cell(row[2])
                    pub_priority = _clean_cell(row[3]).upper()
                    if pub_priority not in {"I", "II", "III", "IV", "V"}:
                        continue

                    key = (current_state.upper(), river.upper())
                    max_bod = bod_map.get(key)
                    cls_res = classify_prs_priority(max_bod)
                    computed_priority = cls_res["priority_class"]
                    parse_status = "PARSED" if max_bod is not None else "UNPARSED"
                    trend = trend_map.get(key, "unknown")

                    records.append(
                        {
                            "state": current_state,
                            "river_name": river,
                            "stretch_name": stretch,
                            "max_bod_mgl": max_bod,
                            "published_priority_class": pub_priority,
                            "computed_priority_class": computed_priority,
                            "trend_2018_2025": trend,
                            "parse_status": parse_status,
                        }
                    )
            page.flush_cache()

    total = len(records)
    parsed = sum(1 for r in records if r["parse_status"] == "PARSED")
    comparable = [r for r in records if r["computed_priority_class"] is not None]
    agreed = sum(
        1 for r in comparable if r["computed_priority_class"] == r["published_priority_class"]
    )
    agreement_pct = round((agreed / len(comparable)) * 100.0, 2) if comparable else 0.0
    parse_rate_pct = round((parsed / total) * 100.0, 2) if total else 0.0

    return {
        "total_stretches": total,
        "parsed_with_bod": parsed,
        "unparsed_bod": total - parsed,
        "parse_success_rate_pct": parse_rate_pct,
        "comparable_count": len(comparable),
        "classifier_agreement_count": agreed,
        "classifier_agreement_pct": agreement_pct,
        "records": records,
    }


def load_cpcb_stretches_into_db(db: Session, pdf_path: Path = DEFAULT_CPCB_PDF) -> dict[str, Any]:
    """Load parsed CPCB 2025 stretches into polluted_river_stretches (idempotent replace)."""
    if pdf_path == DEFAULT_CPCB_PDF and DEFAULT_CPCB_JSON.exists():
        parsed = json.loads(DEFAULT_CPCB_JSON.read_text(encoding="utf-8"))
    else:
        parsed = parse_cpcb_2025_pdf(pdf_path)
    db.query(PollutedRiverStretch).delete()
    for r in parsed["records"]:
        db.add(PollutedRiverStretch(**r))
    db.commit()
    return {k: v for k, v in parsed.items() if k != "records"}
