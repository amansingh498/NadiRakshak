import pytest
from fastapi.testclient import TestClient

from app.services.prs_classifier import classify_prs_priority


@pytest.mark.parametrize(
    ("bod", "expected_polluted", "expected_class"),
    [
        (None, None, None),
        (3.0, False, None),
        (3.1, True, "V"),
        (6.0, True, "V"),
        (6.1, True, "IV"),
        (10.0, True, "IV"),
        (10.1, True, "III"),
        (20.0, True, "III"),
        (20.1, True, "II"),
        (30.0, True, "II"),
        (30.1, True, "I"),
    ],
)
def test_prs_classifier_boundary_values(
    bod: float | None, expected_polluted: bool | None, expected_class: str | None
) -> None:
    res = classify_prs_priority(bod)
    assert res["is_polluted"] is expected_polluted
    assert res["priority_class"] == expected_class


@pytest.mark.parametrize(
    ("stretch_name", "max_bod", "published_class"),
    [
        ("Yamuna at Okhla Barrage", 42.0, "I"),
        ("Hindon at Ghaziabad", 28.5, "II"),
        ("Ganga at Kannauj", 14.2, "III"),
        ("Ganga at Varanasi (Rajghat)", 8.2, "IV"),
        ("Ganga at Dashashwamedh", 4.8, "V"),
        ("Ganga at Rishikesh", 2.2, None),
    ],
)
def test_prs_known_stretches_match_published_classes(
    stretch_name: str, max_bod: float, published_class: str | None
) -> None:
    res = classify_prs_priority(max_bod)
    assert res["priority_class"] == published_class, f"Mismatch for {stretch_name}"


def test_industrial_outfall_routed_to_spcb(client: TestClient, seed_base: dict) -> None:
    from tests.conftest import auth_headers

    res = client.post(
        "/api/incidents",
        data={
            "river_id": str(seed_base["river"].id),
            "latitude": "28.64",
            "longitude": "77.25",
            "pollution_type": "industrial_outfall",
            "description": "Effluent discharge from industrial drain",
        },
        headers=auth_headers(seed_base["users"]["citizen"]),
    )
    assert res.status_code == 201
    inc = res.json()["incident"]
    assert inc["responsible_agency"] == "SPCB"
    assert inc["agency_id"] == seed_base["spcb"].id


def test_prs_endpoints(client: TestClient) -> None:
    r = client.get("/api/prs/classify?bod_mgl=25.0")
    assert r.status_code == 200
    assert r.json()["priority_class"] == "II"

    r_trends = client.get("/api/prs/trends")
    assert r_trends.status_code == 200
    assert "trend_counts" in r_trends.json()

    r_stretches = client.get("/api/prs/stretches")
    assert r_stretches.status_code == 200
    assert "stretches" in r_stretches.json()
