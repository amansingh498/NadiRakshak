from datetime import datetime

from fastapi.testclient import TestClient
from freezegun import freeze_time
from sqlalchemy.orm import Session

from app.cli import bootstrap_admin, check_sla_breaches_job
from app.services.evidence import (
    calculate_severity,
    compute_evidence_score,
    haversine_distance,
)
from app.services.health_score import (
    calculate_river_health_score,
    determine_band,
    score_bod,
    score_do,
    score_fecal_coliform,
    score_ph,
    score_turbidity,
)
from app.services.intelligence import classify_incident_keywords, detect_hotspots
from app.services.lifecycle import check_sla_breach
from tests.conftest import auth_headers
from tests.factories import (
    AgencyFactory,
    IncidentFactory,
    RiverFactory,
    StationFactory,
    UserFactory,
)


def _bind_factories(db: Session) -> None:
    for cls in (RiverFactory, StationFactory, AgencyFactory, UserFactory, IncidentFactory):
        cls._meta.sqlalchemy_session = db


def test_health_score_and_sub_score_edge_cases() -> None:
    empty = calculate_river_health_score()
    assert empty["score"] is None
    assert empty["band"] == "Unknown"

    assert score_ph(None) is None
    assert score_ph(6.2) is not None and score_ph(6.2) < 70.0
    assert score_ph(8.2) is not None and score_ph(8.2) < 100.0
    assert score_ph(8.8) is not None and score_ph(8.8) < 70.0
    assert score_ph(4.0) is not None and score_ph(4.0) < 40.0
    assert score_ph(11.0) is not None and score_ph(11.0) < 40.0

    assert score_do(None) is None
    assert score_do(4.0) is not None and score_do(4.0) < 70.0
    assert score_do(2.0) is not None and score_do(2.0) < 40.0
    assert score_do(0.5) is not None and score_do(0.5) < 10.0

    assert score_bod(None) is None
    assert score_bod(4.5) is not None and score_bod(4.5) < 80.0
    assert score_bod(9.0) is not None and score_bod(9.0) < 40.0
    assert score_bod(25.0) is not None and score_bod(25.0) < 10.0

    assert score_turbidity(None) is None
    assert score_turbidity(3.0) == 100.0
    assert score_turbidity(8.0) is not None and score_turbidity(8.0) < 100.0
    assert score_turbidity(15.0) is not None and score_turbidity(15.0) < 75.0
    assert score_turbidity(35.0) is not None and score_turbidity(35.0) < 40.0
    assert score_turbidity(75.0) is not None and score_turbidity(75.0) < 15.0

    assert score_fecal_coliform(None) is None
    assert score_fecal_coliform(50.0) == 100.0
    assert score_fecal_coliform(300.0) is not None and score_fecal_coliform(300.0) < 100.0
    assert score_fecal_coliform(1500.0) is not None and score_fecal_coliform(1500.0) < 80.0
    assert score_fecal_coliform(6000.0) is not None and score_fecal_coliform(6000.0) < 40.0
    assert score_fecal_coliform(30000.0) is not None and score_fecal_coliform(30000.0) < 10.0

    assert determine_band(105.0)[0] == "Excellent"
    assert determine_band(-5.0)[0] == "Critical"


def test_evidence_and_intelligence_services() -> None:
    dist = haversine_distance(28.71, 77.22, 28.72, 77.22)
    assert 1000.0 < dist < 1200.0

    ev_high = compute_evidence_score(50.0, True, True, False, 3, True)
    assert ev_high["confidence"] == "HIGH"
    ev_low = compute_evidence_score(2500.0, False, False, True, 0, False)
    assert ev_low["confidence"] == "LOW"

    assert calculate_severity("industrial_outfall", 80.0) == "CRITICAL"
    assert calculate_severity("industrial_discharge", 80.0) == "CRITICAL"
    assert calculate_severity("sewage", 50.0) == "HIGH"
    assert calculate_severity("plastic_waste", 50.0) == "MEDIUM"
    assert calculate_severity("other", 20.0) == "LOW"

    assert (
        classify_incident_keywords("toxic_foam.jpg", "")["predicted_type"] == "industrial_discharge"
    )
    assert classify_incident_keywords("plastic_bottle.jpg", "")["predicted_type"] == "plastic_waste"
    assert classify_incident_keywords("oil_slick.jpg", "")["predicted_type"] == "oil_chemical"
    assert classify_incident_keywords("dead_fish.jpg", "")["predicted_type"] == "dead_fish"
    assert classify_incident_keywords("nala.jpg", "sewage")["predicted_type"] == "sewage"
    assert classify_incident_keywords("photo.jpg", "murky")["predicted_type"] == "sewage"

    clusters = detect_hotspots(
        [
            {"id": 1, "latitude": 28.650, "longitude": 77.250, "pollution_type": "sewage"},
            {"id": 2, "latitude": 28.651, "longitude": 77.251, "pollution_type": "sewage"},
            {"id": 3, "latitude": 25.300, "longitude": 83.010, "pollution_type": "sewage"},
        ],
        eps_km=1.5,
        min_samples=2,
    )
    assert len(clusters) == 1
    assert clusters[0]["incident_count"] == 2


def test_frozen_time_sla_and_cli_jobs(db: Session) -> None:
    _bind_factories(db)
    with freeze_time("2026-12-01 10:00:00"):
        river = RiverFactory()
        inc = IncidentFactory(
            river=river,
            pollution_type="industrial_outfall",
            severity="CRITICAL",
            reported_at=datetime(2026, 12, 1, 10, 0, 0),
            updated_at=datetime(2026, 12, 1, 10, 0, 0),
        )
        db.commit()

        sla_ok = check_sla_breach(
            str(inc.status),
            inc.updated_at,
            pollution_type="industrial_outfall",
            severity="CRITICAL",
        )
        assert sla_ok["is_breached"] is False
        assert sla_ok["sla_limit_hours"] == 12

    with freeze_time("2026-12-02 00:00:00"):
        assert check_sla_breaches_job() == 0
        db.expire_all()
        assert inc.sla_breached is True

    assert bootstrap_admin("cli_admin@test.local", "CLI Admin", "StrongPass123!") == 0
    assert bootstrap_admin("cli_admin@test.local", "CLI Admin", "StrongPass123!") == 1
    assert bootstrap_admin("bad@test.local", "Bad", "weak") == 1


def test_public_and_measurement_api_integration(
    client: TestClient, db: Session, seed_base: dict
) -> None:
    _bind_factories(db)
    StationFactory(river=seed_base["river"])
    db.commit()

    ngo_hdrs = auth_headers(seed_base["users"]["data_contributor"])
    r_meas = client.post(
        "/api/measurements",
        json={
            "river_id": seed_base["river"].id,
            "station_id": seed_base["station"].id,
            "latitude": 28.71,
            "longitude": 77.22,
            "ph": 7.3,
            "do_mgl": 6.4,
            "bod_mgl": 4.2,
            "turbidity_ntu": 9.0,
            "fecal_coliform": 400.0,
            "source": "Integration Test",
        },
        headers=ngo_hdrs,
    )
    assert r_meas.status_code == 201

    rid = seed_base["river"].id
    assert client.get("/").status_code == 200
    assert client.get("/api/standards").status_code == 200
    health = client.get(f"/api/rivers/{rid}/health")
    assert health.status_code == 200
    assert health.json()["prs_classification"]["priority_class"] == "V"

    assert client.get(f"/api/ghat-advisory?river_id={rid}").status_code == 200
    assert client.get(f"/api/hotspots?river_id={rid}").status_code == 200
    assert client.get(f"/api/impact/summary?river_id={rid}").status_code == 200
    assert client.get(f"/api/satellite/gap-filling?river_id={rid}").status_code == 200
    assert client.get(f"/api/timeline?river_id={rid}").status_code == 200

    # Role-scoped incident listing & tracking
    inc = IncidentFactory(
        river=seed_base["river"],
        agency_id=seed_base["spcb"].id,
        reporter_id=seed_base["users"]["citizen"].id,
    )
    db.commit()
    assert (
        client.get(
            "/api/incidents", headers=auth_headers(seed_base["users"]["citizen"])
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/api/incidents", headers=auth_headers(seed_base["users"]["officer_spcb"])
        ).status_code
        == 200
    )
    assert (
        client.get("/api/incidents", headers=auth_headers(seed_base["users"]["admin"])).status_code
        == 200
    )
    assert client.get("/api/incidents", headers=ngo_hdrs).status_code == 403
    track_res = client.get(f"/api/incidents/track/{inc.tracking_number}")
    assert track_res.status_code == 200
    assert "latitude" not in track_res.json()["incident"]

    from app.services.cpcb_loader import _clean_cell, _extract_state_heading, _parse_float

    assert _clean_cell("  GANGA  \n ") == "GANGA"
    assert _parse_float("12.4 mg/L") == 12.4
    assert _parse_float("N/A") is None
    assert (
        _extract_state_heading(
            "Table – 3.3: Number of Polluted River Stretches in Assam", "Unknown"
        )
        == "Assam"
    )


def test_demo_seeder_idempotent(db: Session) -> None:
    from app.services.seeder import seed_database_internal

    assert seed_database_internal(db) is True
    assert seed_database_internal(db) is False
