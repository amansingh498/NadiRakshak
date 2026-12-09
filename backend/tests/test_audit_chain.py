import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.database import Incident, IncidentStatus
from app.services.audit import append_incident_event, verify_incident_chain
from tests.conftest import auth_headers


def _create_incident_with_chain(db: Session, seed_base: dict) -> Incident:
    inc = Incident(
        tracking_number=f"R-2026-{uuid.uuid4().hex[:6]}",
        river_id=seed_base["river"].id,
        latitude=28.65,
        longitude=77.25,
        location_name="Audit Test Ghat",
        pollution_type="industrial_outfall",
        status=IncidentStatus.REPORTED.value,
        reporter_id=seed_base["users"]["citizen"].id,
        agency_id=seed_base["spcb"].id,
        responsible_agency="SPCB",
    )
    db.add(inc)
    db.flush()
    append_incident_event(
        db=db,
        incident_id=int(inc.id),
        from_status=None,
        to_status=IncidentStatus.REPORTED.value,
        actor_name="Citizen One",
        actor_role="citizen",
        note="Initial report",
    )
    append_incident_event(
        db=db,
        incident_id=int(inc.id),
        from_status=IncidentStatus.REPORTED.value,
        to_status=IncidentStatus.TRIAGED.value,
        actor_name="SPCB Officer",
        actor_role="officer",
        note="Triaged by SPCB",
    )
    db.commit()
    return inc


def test_valid_audit_chain_verifies(client: TestClient, db: Session, seed_base: dict) -> None:
    inc = _create_incident_with_chain(db, seed_base)
    res = verify_incident_chain(db, int(inc.id))
    assert res["valid"] is True
    assert res["events_checked"] == 2

    api_res = client.get(
        f"/api/incidents/{inc.id}/audit/verify",
        headers=auth_headers(seed_base["users"]["officer_spcb"]),
    )
    assert api_res.status_code == 200
    assert api_res.json()["valid"] is True

    all_res = client.get(
        "/api/admin/audit/verify-all",
        headers=auth_headers(seed_base["users"]["admin"]),
    )
    assert all_res.status_code == 200
    assert all_res.json()["all_valid"] is True


def test_tampering_detected_on_field_delete_and_reorder(db: Session, seed_base: dict) -> None:
    inc = _create_incident_with_chain(db, seed_base)

    # 1. Modify a field directly (before trigger is installed, simulating raw DB tampering)
    db.execute(text("UPDATE incident_events SET note = 'Tampered note' WHERE sequence_num = 1"))
    db.commit()
    res_mod = verify_incident_chain(db, int(inc.id))
    assert res_mod["valid"] is False
    assert "tampering detected" in res_mod["error"].lower()

    # 2. Delete first row -> sequence / prev_hash mismatch
    inc2 = _create_incident_with_chain(db, seed_base)
    db.execute(
        text("DELETE FROM incident_events WHERE incident_id = :iid AND sequence_num = 1"),
        {"iid": int(inc2.id)},
    )
    db.commit()
    res_del = verify_incident_chain(db, int(inc2.id))
    assert res_del["valid"] is False

    # 3. Reorder rows (swap sequence_num 1 and 2)
    inc3 = _create_incident_with_chain(db, seed_base)
    db.execute(
        text(
            "UPDATE incident_events SET sequence_num = 99 WHERE incident_id = :iid AND sequence_num = 1"
        ),
        {"iid": int(inc3.id)},
    )
    db.execute(
        text(
            "UPDATE incident_events SET sequence_num = 1 WHERE incident_id = :iid AND sequence_num = 2"
        ),
        {"iid": int(inc3.id)},
    )
    db.execute(
        text(
            "UPDATE incident_events SET sequence_num = 2 WHERE incident_id = :iid AND sequence_num = 99"
        ),
        {"iid": int(inc3.id)},
    )
    db.commit()
    res_reord = verify_incident_chain(db, int(inc3.id))
    assert res_reord["valid"] is False


def test_append_only_trigger_blocks_update_and_delete(db: Session, seed_base: dict) -> None:
    inc = _create_incident_with_chain(db, seed_base)

    # Install SQLite append-only triggers (matching the Postgres trigger in Alembic)
    db.execute(
        text("""
            CREATE TRIGGER trg_incident_events_no_update
            BEFORE UPDATE ON incident_events
            BEGIN
                SELECT RAISE(ABORT, 'incident_events is append-only; UPDATE is prohibited');
            END;
        """)
    )
    db.execute(
        text("""
            CREATE TRIGGER trg_incident_events_no_delete
            BEFORE DELETE ON incident_events
            BEGIN
                SELECT RAISE(ABORT, 'incident_events is append-only; DELETE is prohibited');
            END;
        """)
    )
    db.commit()

    with pytest.raises(IntegrityError, match="append-only"):
        db.execute(
            text("UPDATE incident_events SET note = 'evil' WHERE incident_id = :iid"),
            {"iid": int(inc.id)},
        )

    with pytest.raises(IntegrityError, match="append-only"):
        db.execute(
            text("DELETE FROM incident_events WHERE incident_id = :iid"),
            {"iid": int(inc.id)},
        )
