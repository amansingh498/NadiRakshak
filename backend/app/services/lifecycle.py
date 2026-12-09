from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.database import Agency, IncidentStatus, UserRole
from app.services.health_score import STANDARDS


@dataclass(frozen=True)
class TransitionRule:
    from_status: str
    to_status: str
    allowed_roles: frozenset[str]
    required_fields: frozenset[str]


_AUTH_ROLES = frozenset({UserRole.OFFICER.value, UserRole.SUPERVISOR.value, UserRole.ADMIN.value})
_SUPERVISOR_ADMIN = frozenset({UserRole.SUPERVISOR.value, UserRole.ADMIN.value})

TRANSITION_TABLE: tuple[TransitionRule, ...] = (
    TransitionRule(
        IncidentStatus.REPORTED.value, IncidentStatus.TRIAGED.value, _AUTH_ROLES, frozenset()
    ),
    TransitionRule(
        IncidentStatus.REPORTED.value,
        IncidentStatus.RESOLVED.value,
        _SUPERVISOR_ADMIN,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.TRIAGED.value,
        IncidentStatus.VERIFIED.value,
        _AUTH_ROLES,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.TRIAGED.value,
        IncidentStatus.RESOLVED.value,
        _SUPERVISOR_ADMIN,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.VERIFIED.value,
        IncidentStatus.ASSIGNED.value,
        _SUPERVISOR_ADMIN,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.VERIFIED.value,
        IncidentStatus.UNDER_INVESTIGATION.value,
        _AUTH_ROLES,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.ASSIGNED.value,
        IncidentStatus.UNDER_INVESTIGATION.value,
        _AUTH_ROLES,
        frozenset(),
    ),
    TransitionRule(
        IncidentStatus.ASSIGNED.value,
        IncidentStatus.ACTION_TAKEN.value,
        _AUTH_ROLES,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.UNDER_INVESTIGATION.value,
        IncidentStatus.ACTION_TAKEN.value,
        _AUTH_ROLES,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.UNDER_INVESTIGATION.value,
        IncidentStatus.RESOLVED.value,
        _SUPERVISOR_ADMIN,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.ACTION_TAKEN.value,
        IncidentStatus.RESOLVED.value,
        _SUPERVISOR_ADMIN,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.ACTION_TAKEN.value,
        IncidentStatus.POST_RESOLUTION_CHECK.value,
        _AUTH_ROLES,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.POST_RESOLUTION_CHECK.value,
        IncidentStatus.RESOLVED.value,
        _SUPERVISOR_ADMIN,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.POST_RESOLUTION_CHECK.value,
        IncidentStatus.UNDER_INVESTIGATION.value,
        _AUTH_ROLES,
        frozenset({"note"}),
    ),
    TransitionRule(
        IncidentStatus.RESOLVED.value,
        IncidentStatus.REPORTED.value,
        _SUPERVISOR_ADMIN,
        frozenset({"note"}),
    ),
)

TRANSITION_MAP: dict[tuple[str, str], TransitionRule] = {
    (rule.from_status, rule.to_status): rule for rule in TRANSITION_TABLE
}

# Legacy compatibility map derived from TRANSITION_TABLE
VALID_TRANSITIONS: dict[str, list[str]] = {}
for _rule in TRANSITION_TABLE:
    VALID_TRANSITIONS.setdefault(_rule.from_status, []).append(_rule.to_status)

SLA_HOURS_MAP: dict[str, int] = {
    IncidentStatus.REPORTED.value: 24,
    IncidentStatus.TRIAGED.value: 48,
    IncidentStatus.VERIFIED.value: 72,
    IncidentStatus.ASSIGNED.value: 96,
    IncidentStatus.UNDER_INVESTIGATION.value: 168,
    IncidentStatus.ACTION_TAKEN.value: 72,
    IncidentStatus.POST_RESOLUTION_CHECK.value: 168,
}


def get_transition_rule(current_status: str, target_status: str) -> Optional[TransitionRule]:
    """Return the TransitionRule for (current_status, target_status) or None."""
    return TRANSITION_MAP.get((current_status, target_status))


def is_transition_valid(current_status: str, target_status: str) -> bool:
    """Verifies whether moving from current_status to target_status is permitted."""
    return (current_status, target_status) in TRANSITION_MAP


def get_sla_hours(
    current_status: str,
    pollution_type: Optional[str] = None,
    severity: Optional[str] = None,
) -> int:
    """Resolve SLA hours from category+priority config, falling back to status map."""
    if pollution_type and severity:
        cat_cfg = STANDARDS.get("sla_by_category_priority", {}).get("categories", {})
        if pollution_type in cat_cfg and severity in cat_cfg[pollution_type]:
            return int(cat_cfg[pollution_type][severity])
    return SLA_HOURS_MAP.get(current_status, 72)


def check_sla_breach(
    current_status: str,
    updated_at: datetime,
    pollution_type: Optional[str] = None,
    severity: Optional[str] = None,
) -> dict[str, Any]:
    """Calculates if the incident has exceeded its SLA."""
    if current_status == IncidentStatus.RESOLVED.value:
        return {
            "is_breached": False,
            "elapsed_hours": 0.0,
            "sla_limit_hours": 0,
            "overdue_hours": 0.0,
        }
    sla_limit = get_sla_hours(current_status, pollution_type=pollution_type, severity=severity)
    elapsed_hours = (datetime.utcnow() - updated_at).total_seconds() / 3600.0
    is_breached = elapsed_hours > sla_limit
    return {
        "is_breached": is_breached,
        "elapsed_hours": round(elapsed_hours, 1),
        "sla_limit_hours": sla_limit,
        "overdue_hours": round(max(0.0, elapsed_hours - sla_limit), 1),
    }


def resolve_agency_for_category(db: Session, pollution_type: str) -> tuple[str, Optional[Agency]]:
    """Map an incident category to its responsible agency code and DB Agency record."""
    routing_cfg = STANDARDS.get("agency_routing", {})
    agency_code = str(routing_cfg.get(pollution_type, "ULB"))
    agency = db.query(Agency).filter(Agency.code == agency_code).first()
    return agency_code, agency
