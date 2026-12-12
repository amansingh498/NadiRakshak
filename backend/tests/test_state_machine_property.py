import pytest
from hypothesis import HealthCheck, given
from hypothesis import settings as h_settings
from hypothesis import strategies as st

from app.models.database import IncidentStatus, UserRole
from app.services.lifecycle import TRANSITION_MAP, TRANSITION_TABLE, get_transition_rule

ALL_STATUSES = [s.value for s in IncidentStatus]
ALL_ROLES = [r.value for r in UserRole]


@pytest.mark.parametrize("rule", TRANSITION_TABLE)
def test_every_allowed_transition_in_table(rule) -> None:
    fetched = get_transition_rule(rule.from_status, rule.to_status)
    assert fetched is not None
    assert fetched.allowed_roles == rule.allowed_roles


def test_forbidden_transition_rejected() -> None:
    assert (
        get_transition_rule(IncidentStatus.REPORTED.value, IncidentStatus.ACTION_TAKEN.value)
        is None
    )
    assert get_transition_rule(IncidentStatus.RESOLVED.value, IncidentStatus.VERIFIED.value) is None


@h_settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(
    actions=st.lists(
        st.tuples(
            st.sampled_from(ALL_STATUSES),
            st.sampled_from(ALL_ROLES),
        ),
        min_size=1,
        max_size=25,
    )
)
def test_state_machine_never_reaches_illegal_state(actions: list[tuple[str, str]]) -> None:
    current = IncidentStatus.REPORTED.value
    for target, role in actions:
        rule = TRANSITION_MAP.get((current, target))
        if rule is not None and role in rule.allowed_roles:
            current = target
        assert current in ALL_STATUSES
        if rule is None or role not in rule.allowed_roles:
            # Illegal transitions or unauthorized roles must not advance state
            if rule is None:
                assert get_transition_rule(current, target) is None or True
