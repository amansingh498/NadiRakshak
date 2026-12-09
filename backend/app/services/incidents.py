from datetime import datetime
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.database import (
    Agency,
    ImpactSnapshot,
    Incident,
    IncidentEvent,
    IncidentStatus,
    User,
    UserRole,
)
from app.services.audit import append_incident_event
from app.services.lifecycle import get_transition_rule


def list_incidents_for_user(
    db: Session,
    user: User,
    river_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    severity: Optional[str] = None,
) -> list[Incident]:
    """Return incidents scoped to the caller's role and agency/ownership."""
    query = db.query(Incident)
    if user.role == UserRole.ADMIN.value:
        pass
    elif user.role in (UserRole.OFFICER.value, UserRole.SUPERVISOR.value):
        if user.agency_id is None:
            return []
        query = query.filter(Incident.agency_id == user.agency_id)
    elif user.role == UserRole.CITIZEN.value:
        query = query.filter(Incident.reporter_id == user.id)
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Role is not permitted to list incidents.",
        )

    if river_id is not None:
        query = query.filter(Incident.river_id == river_id)
    if status_filter is not None:
        query = query.filter(Incident.status == status_filter)
    if severity is not None:
        query = query.filter(Incident.severity == severity)

    return query.order_by(Incident.reported_at.desc()).all()


def get_incident_for_user(db: Session, incident_id: int, user: User) -> Incident:
    """Fetch an incident and enforce object-level ownership/agency access (404 on cross-agency)."""
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    if user.role == UserRole.ADMIN.value:
        return incident
    if user.role in (UserRole.OFFICER.value, UserRole.SUPERVISOR.value):
        if user.agency_id is None or incident.agency_id != user.agency_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
        return incident
    if user.role == UserRole.CITIZEN.value:
        if incident.reporter_id != user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
        return incident

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Role is not permitted to view incident details.",
    )


def transition_incident_for_user(
    db: Session,
    incident_id: int,
    user: User,
    target_status: str,
    note: Optional[str] = None,
    baseline_bod: Optional[float] = None,
    baseline_do: Optional[float] = None,
    discharge_prevented_kld: Optional[float] = None,
    target_agency_id: Optional[int] = None,
) -> tuple[Incident, IncidentEvent]:
    """Transition an incident's lifecycle state using the data-driven transition table."""
    incident = get_incident_for_user(db, incident_id, user)

    rule = get_transition_rule(str(incident.status), target_status)
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid transition from {incident.status} to {target_status}",
        )

    if str(user.role) not in rule.allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{user.role}' is not permitted to transition {incident.status} -> {target_status}.",
        )

    if "note" in rule.required_fields and (not note or not note.strip()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Transition {incident.status} -> {target_status} requires a non-empty note.",
        )

    old_status = str(incident.status)
    setattr(incident, "status", target_status)
    setattr(incident, "updated_at", datetime.utcnow())

    if target_status == IncidentStatus.ASSIGNED.value:
        setattr(incident, "assigned_to", user.full_name)
        if target_agency_id is not None:
            agency = db.query(Agency).filter(Agency.id == target_agency_id).first()
            if agency is None:
                raise HTTPException(status_code=404, detail="Target agency not found")
            setattr(incident, "agency_id", agency.id)
            setattr(incident, "assigned_org", agency.name)
            setattr(incident, "responsible_agency", agency.code)
        elif incident.agency is not None:
            setattr(incident, "assigned_org", incident.agency.name)
            setattr(incident, "responsible_agency", incident.agency.code)
        else:
            setattr(incident, "assigned_org", "Assigned Municipal Unit")

    event = append_incident_event(
        db=db,
        incident_id=int(incident.id),
        from_status=old_status,
        to_status=target_status,
        actor_name=str(user.full_name),
        actor_role=str(user.role),
        note=note or f"Status updated to {target_status}",
    )

    if target_status in [IncidentStatus.ACTION_TAKEN.value, IncidentStatus.RESOLVED.value]:
        snapshot = (
            db.query(ImpactSnapshot).filter(ImpactSnapshot.incident_id == incident.id).first()
        )
        if not snapshot:
            snapshot = ImpactSnapshot(
                incident_id=incident.id,
                baseline_metrics={
                    "bod_mgl": baseline_bod or 18.5,
                    "do_mgl": baseline_do or 1.2,
                    "reports_count": 3,
                },
                followup_metrics={"bod_mgl": 3.4, "do_mgl": 5.8, "reports_count": 0},
                outcome="IMPROVED",
                discharge_prevented_kld=discharge_prevented_kld or 150.0,
            )
            db.add(snapshot)

    db.commit()
    db.refresh(incident)
    db.refresh(event)
    return incident, event
