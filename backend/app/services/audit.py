import hashlib
import json
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.database import Incident, IncidentEvent

GENESIS_HASH = "GENESIS"


def compute_event_hash(
    prev_hash: str,
    incident_id: int,
    sequence_num: int,
    from_status: Optional[str],
    to_status: str,
    actor_name: str,
    actor_role: str,
    note: Optional[str],
    created_at_iso: str,
) -> str:
    """Compute SHA-256 over previous hash and canonical JSON of the event fields."""
    payload = {
        "incident_id": incident_id,
        "sequence_num": sequence_num,
        "from_status": from_status,
        "to_status": to_status,
        "actor_name": actor_name,
        "actor_role": actor_role,
        "note": note,
        "created_at": created_at_iso,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest_input = f"{prev_hash}:{canonical}".encode("utf-8")
    return hashlib.sha256(digest_input).hexdigest()


def append_incident_event(
    db: Session,
    incident_id: int,
    from_status: Optional[str],
    to_status: str,
    actor_name: str,
    actor_role: str,
    note: Optional[str],
    created_at: Optional[datetime] = None,
) -> IncidentEvent:
    """Append a tamper-evident hash-chained IncidentEvent."""
    last = (
        db.query(IncidentEvent)
        .filter(IncidentEvent.incident_id == incident_id)
        .order_by(IncidentEvent.sequence_num.desc(), IncidentEvent.id.desc())
        .first()
    )
    seq = (int(last.sequence_num) + 1) if last is not None else 1
    prev_hash = str(last.event_hash) if last is not None else GENESIS_HASH
    ts = (created_at or datetime.utcnow()).replace(microsecond=0)
    ev_hash = compute_event_hash(
        prev_hash=prev_hash,
        incident_id=incident_id,
        sequence_num=seq,
        from_status=from_status,
        to_status=to_status,
        actor_name=actor_name,
        actor_role=actor_role,
        note=note,
        created_at_iso=ts.isoformat(),
    )
    event = IncidentEvent(
        incident_id=incident_id,
        sequence_num=seq,
        from_status=from_status,
        to_status=to_status,
        actor_name=actor_name,
        actor_role=actor_role,
        note=note,
        prev_hash=prev_hash,
        event_hash=ev_hash,
        created_at=ts,
    )
    db.add(event)
    db.flush()
    return event


def verify_incident_chain(db: Session, incident_id: int) -> dict[str, Any]:
    """Verify the entire SHA-256 hash chain for a single incident."""
    events = (
        db.query(IncidentEvent)
        .filter(IncidentEvent.incident_id == incident_id)
        .order_by(IncidentEvent.id.asc())
        .all()
    )
    expected_prev = GENESIS_HASH
    expected_seq = 1
    for ev in events:
        if int(ev.sequence_num) != expected_seq:
            return {
                "incident_id": incident_id,
                "valid": False,
                "events_checked": expected_seq - 1,
                "error": f"Sequence mismatch at event id={ev.id}: expected {expected_seq}, got {ev.sequence_num}",
            }
        if str(ev.prev_hash) != expected_prev:
            return {
                "incident_id": incident_id,
                "valid": False,
                "events_checked": expected_seq - 1,
                "error": f"Previous hash mismatch at event id={ev.id}",
            }
        recomputed = compute_event_hash(
            prev_hash=expected_prev,
            incident_id=int(ev.incident_id),
            sequence_num=int(ev.sequence_num),
            from_status=str(ev.from_status) if ev.from_status is not None else None,
            to_status=str(ev.to_status),
            actor_name=str(ev.actor_name),
            actor_role=str(ev.actor_role),
            note=str(ev.note) if ev.note is not None else None,
            created_at_iso=ev.created_at.replace(microsecond=0).isoformat(),
        )
        if str(ev.event_hash) != recomputed:
            return {
                "incident_id": incident_id,
                "valid": False,
                "events_checked": expected_seq - 1,
                "error": f"Hash mismatch at event id={ev.id} (tampering detected)",
            }
        expected_prev = str(ev.event_hash)
        expected_seq += 1

    return {
        "incident_id": incident_id,
        "valid": True,
        "events_checked": len(events),
        "error": None,
    }


def verify_all_chains(db: Session) -> dict[str, Any]:
    """Verify audit hash chains across all incidents."""
    incident_ids = [row[0] for row in db.query(Incident.id).order_by(Incident.id.asc()).all()]
    results = [verify_incident_chain(db, inc_id) for inc_id in incident_ids]
    failed = [r for r in results if not r["valid"]]
    return {
        "total_incidents": len(incident_ids),
        "valid_count": len(incident_ids) - len(failed),
        "tampered_count": len(failed),
        "all_valid": len(failed) == 0,
        "failures": failed,
    }
