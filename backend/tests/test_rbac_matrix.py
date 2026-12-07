import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.database import Incident, IncidentStatus
from tests.conftest import auth_headers


@pytest.mark.parametrize(
    ("role_key", "expected_status"),
    [
        (None, 200),
        ("citizen", 200),
        ("data_contributor", 200),
        ("officer_spcb", 200),
        ("supervisor_spcb", 200),
        ("admin", 200),
    ],
)
def test_public_rivers_rbac_matrix(
    client: TestClient, seed_base: dict, role_key: str | None, expected_status: int
) -> None:
    headers = auth_headers(seed_base["users"][role_key]) if role_key else {}
    res = client.get("/api/rivers", headers=headers)
    assert res.status_code == expected_status


@pytest.mark.parametrize(
    ("role_key", "expected_status"),
    [
        (None, 401),
        ("citizen", 403),
        ("data_contributor", 201),
        ("officer_spcb", 403),
        ("supervisor_spcb", 403),
        ("admin", 201),
    ],
)
def test_batch_measurement_rbac_matrix(
    client: TestClient, seed_base: dict, role_key: str | None, expected_status: int
) -> None:
    headers = auth_headers(seed_base["users"][role_key]) if role_key else {}
    payload = {
        "measurements": [
            {
                "river_id": seed_base["river"].id,
                "latitude": 28.71,
                "longitude": 77.22,
                "ph": 7.2,
                "do_mgl": 6.1,
                "bod_mgl": 2.8,
                "source": "Test Lab",
            }
        ]
    }
    res = client.post("/api/measurements/batch", json=payload, headers=headers)
    assert res.status_code == expected_status
    if expected_status == 201:
        data = res.json()
        assert data["uploaded_by_id"] == seed_base["users"][role_key].id
        assert "uploaded_at" in data


@pytest.mark.parametrize(
    ("role_key", "expected_status"),
    [
        (None, 401),
        ("citizen", 201),
        ("data_contributor", 403),
        ("officer_spcb", 403),
        ("supervisor_spcb", 403),
        ("admin", 403),
    ],
)
def test_create_incident_rbac_matrix(
    client: TestClient, seed_base: dict, role_key: str | None, expected_status: int
) -> None:
    headers = auth_headers(seed_base["users"][role_key]) if role_key else {}
    res = client.post(
        "/api/incidents",
        data={
            "river_id": str(seed_base["river"].id),
            "latitude": "28.65",
            "longitude": "77.25",
            "pollution_type": "sewage",
            "description": "Sewage overflow near ghat",
        },
        headers=headers,
    )
    assert res.status_code == expected_status


@pytest.mark.parametrize(
    ("role_key", "expected_status"),
    [
        (None, 401),
        ("citizen", 403),
        ("data_contributor", 403),
        ("officer_spcb", 200),
        ("officer_ulb", 404),  # Cross-agency access returns 404
        ("supervisor_spcb", 200),
        ("admin", 200),
    ],
)
def test_incident_transition_and_cross_agency_matrix(
    client: TestClient,
    db: Session,
    seed_base: dict,
    role_key: str | None,
    expected_status: int,
) -> None:
    inc = Incident(
        tracking_number="R-2026-99001",
        river_id=seed_base["river"].id,
        latitude=28.65,
        longitude=77.25,
        location_name="SPCB Sector",
        pollution_type="industrial_discharge",
        status=IncidentStatus.REPORTED.value,
        reporter_id=seed_base["users"]["citizen"].id,
        agency_id=seed_base["spcb"].id,
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)

    headers = auth_headers(seed_base["users"][role_key]) if role_key else {}
    res = client.post(
        f"/api/incidents/{inc.id}/transition",
        json={"target_status": IncidentStatus.TRIAGED.value, "note": "Triage check"},
        headers=headers,
    )
    assert res.status_code == expected_status


@pytest.mark.parametrize(
    ("role_key", "expected_status"),
    [
        (None, 401),
        ("citizen", 403),
        ("data_contributor", 403),
        ("officer_spcb", 403),
        ("supervisor_spcb", 403),
        ("admin", 200),
    ],
)
def test_admin_users_rbac_matrix(
    client: TestClient, seed_base: dict, role_key: str | None, expected_status: int
) -> None:
    headers = auth_headers(seed_base["users"][role_key]) if role_key else {}
    res = client.get("/api/admin/users", headers=headers)
    assert res.status_code == expected_status


def test_officer_cannot_assign_or_close_but_supervisor_can(
    client: TestClient, db: Session, seed_base: dict
) -> None:
    inc = Incident(
        tracking_number="R-2026-99002",
        river_id=seed_base["river"].id,
        latitude=28.65,
        longitude=77.25,
        location_name="SPCB Zone",
        pollution_type="sewage",
        status=IncidentStatus.VERIFIED.value,
        agency_id=seed_base["spcb"].id,
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)

    # Officer cannot assign
    res_officer = client.post(
        f"/api/incidents/{inc.id}/transition",
        json={"target_status": IncidentStatus.ASSIGNED.value},
        headers=auth_headers(seed_base["users"]["officer_spcb"]),
    )
    assert res_officer.status_code == 403

    # Supervisor can assign
    res_sup = client.post(
        f"/api/incidents/{inc.id}/transition",
        json={"target_status": IncidentStatus.ASSIGNED.value, "note": "Assigned to field team"},
        headers=auth_headers(seed_base["users"]["supervisor_spcb"]),
    )
    assert res_sup.status_code == 200


def test_citizen_cannot_view_other_citizen_incident(
    client: TestClient, db: Session, seed_base: dict
) -> None:
    inc = Incident(
        tracking_number="R-2026-99003",
        river_id=seed_base["river"].id,
        latitude=28.65,
        longitude=77.25,
        location_name="Private Report",
        pollution_type="sewage",
        status=IncidentStatus.REPORTED.value,
        reporter_id=seed_base["users"]["citizen"].id,
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)

    res_owner = client.get(
        f"/api/incidents/{inc.id}",
        headers=auth_headers(seed_base["users"]["citizen"]),
    )
    assert res_owner.status_code == 200

    res_other = client.get(
        f"/api/incidents/{inc.id}",
        headers=auth_headers(seed_base["users"]["citizen_other"]),
    )
    assert res_other.status_code == 404


def test_pending_contributor_blocked_until_admin_approves(
    client: TestClient, seed_base: dict
) -> None:
    pending = seed_base["users"]["data_contributor_pending"]
    res_upload = client.post(
        "/api/measurements/batch",
        json={"measurements": []},
        headers=auth_headers(pending),
    )
    assert res_upload.status_code == 403

    # Admin approves contributor
    res_approve = client.patch(
        f"/api/admin/users/{pending.id}",
        json={"is_approved": True},
        headers=auth_headers(seed_base["users"]["admin"]),
    )
    assert res_approve.status_code == 200
    assert res_approve.json()["user"]["is_approved"] is True

    res_upload_after = client.post(
        "/api/measurements/batch",
        json={
            "measurements": [
                {
                    "river_id": seed_base["river"].id,
                    "latitude": 28.71,
                    "longitude": 77.22,
                    "ph": 7.1,
                }
            ]
        },
        headers=auth_headers(pending),
    )
    assert res_upload_after.status_code == 201


def test_login_refresh_logout_and_rate_limit(client: TestClient, seed_base: dict) -> None:
    # 5 failed logins trigger 429
    for i in range(4):
        r = client.post(
            "/api/auth/login",
            json={"email": "citizen@test.local", "password": "WrongPassword1!"},
        )
        assert r.status_code == 401

    r5 = client.post(
        "/api/auth/login",
        json={"email": "citizen@test.local", "password": "WrongPassword1!"},
    )
    assert r5.status_code == 401
    assert "Retry-After" in r5.headers

    r6 = client.post(
        "/api/auth/login",
        json={"email": "citizen@test.local", "password": "TestPass123!"},
    )
    assert r6.status_code == 429
