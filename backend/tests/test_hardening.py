import io

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.main import app
from app.models.database import Measurement
from app.services.evidence import is_phash_duplicate
from app.services.rate_limit import public_rate_limiter, write_rate_limiter
from tests.conftest import auth_headers


def _make_jpeg_bytes(with_exif: bool = False, quality: int = 95) -> bytes:
    img = Image.new("RGB", (64, 64), color=(12, 120, 200))
    buf = io.BytesIO()
    if with_exif:
        exif = Image.Exif()
        exif[0x010F] = "TestCameraMake"
        img.save(buf, format="JPEG", quality=quality, exif=exif.tobytes())
    else:
        img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def test_health_ready_request_id_and_problem_details(client: TestClient) -> None:
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json() == {"status": "ok"}
    assert "X-Request-ID" in r_health.headers

    r_ready = client.get("/ready")
    assert r_ready.status_code == 200
    assert r_ready.json() == {"status": "ready"}

    r_404 = client.get("/api/rivers/99999/health")
    assert r_404.status_code == 404
    assert r_404.headers["content-type"].startswith("application/problem+json")
    body = r_404.json()
    assert body["status"] == 404
    assert body["title"] == "HTTP Error"
    assert "request_id" in body


def test_pagination_bounds(client: TestClient, seed_base: dict) -> None:
    r_drains = client.get("/api/drains?limit=2&offset=1")
    assert r_drains.status_code == 200
    assert len(r_drains.json()) == 2

    r_rivers = client.get("/api/rivers?limit=1&offset=0")
    assert r_rivers.status_code == 200
    assert len(r_rivers.json()) == 1


def test_upload_hardening_exif_strip_and_abuse_cases(client: TestClient, seed_base: dict) -> None:
    citizen_hdrs = auth_headers(seed_base["users"]["citizen"])
    river_id = str(seed_base["river"].id)

    # 1. Valid JPEG with EXIF -> succeeds, EXIF stripped, not mounted at /uploads
    jpg_bytes = _make_jpeg_bytes(with_exif=True)
    res_ok = client.post(
        "/api/incidents",
        data={
            "river_id": river_id,
            "latitude": "28.65",
            "longitude": "77.25",
            "pollution_type": "sewage",
            "description": "Sewage drain overflow",
        },
        files={"photo": ("../../etc/passwd.jpg", jpg_bytes, "image/jpeg")},
        headers=citizen_hdrs,
    )
    assert res_ok.status_code == 201
    data = res_ok.json()
    assert data["rule_triage"]["is_ml_model"] is False
    assert data["incident"]["image_url"].startswith("storage://")

    # 2. Fake JPEG (script tag) -> 400
    res_script = client.post(
        "/api/incidents",
        data={"river_id": river_id, "latitude": "28.65", "longitude": "77.25"},
        files={"photo": ("evil.jpg", b"<script>alert(1)</script>", "image/jpeg")},
        headers=citizen_hdrs,
    )
    assert res_script.status_code == 400

    # 3. Polyglot JPEG (valid JPEG header + <?php payload) -> 400
    polyglot = jpg_bytes[:20] + b"<?php system('id'); ?>" + jpg_bytes[20:]
    res_poly = client.post(
        "/api/incidents",
        data={"river_id": river_id, "latitude": "28.65", "longitude": "77.25"},
        files={"photo": ("poly.jpg", polyglot, "image/jpeg")},
        headers=citizen_hdrs,
    )
    assert res_poly.status_code == 400

    # 4. Oversize upload (> 5 MB) -> 400
    oversize = b"\xff\xd8\xff" + (b"\x00" * (5 * 1024 * 1024 + 10))
    res_big = client.post(
        "/api/incidents",
        data={"river_id": river_id, "latitude": "28.65", "longitude": "77.25"},
        files={"photo": ("big.jpg", oversize, "image/jpeg")},
        headers=citizen_hdrs,
    )
    assert res_big.status_code == 400


def test_phash_hamming_duplicate_detection(client: TestClient, seed_base: dict) -> None:
    citizen_hdrs = auth_headers(seed_base["users"]["citizen"])
    river_id = str(seed_base["river"].id)

    jpg1 = _make_jpeg_bytes(quality=95)
    jpg2 = _make_jpeg_bytes(quality=35)

    r1 = client.post(
        "/api/incidents",
        data={"river_id": river_id, "latitude": "28.65", "longitude": "77.25"},
        files={"photo": ("p1.jpg", jpg1, "image/jpeg")},
        headers=citizen_hdrs,
    )
    assert r1.status_code == 201
    assert r1.json()["evidence_analysis"]["factors"]["is_duplicate"] is False

    r2 = client.post(
        "/api/incidents",
        data={"river_id": river_id, "latitude": "28.65", "longitude": "77.25"},
        files={"photo": ("p2.jpg", jpg2, "image/jpeg")},
        headers=citizen_hdrs,
    )
    assert r2.status_code == 201
    assert r2.json()["evidence_analysis"]["factors"]["is_duplicate"] is True

    dup, dist = is_phash_duplicate("ffffffffffffffff", ["0000000000000000"], threshold=5)
    assert dup is False
    assert dist == 64


def test_batch_ingestion_atomic_partial_idempotency_and_csv(
    client: TestClient, db: Session, seed_base: dict
) -> None:
    ngo_hdrs = auth_headers(seed_base["users"]["data_contributor"])
    rid = seed_base["river"].id

    # 1. Atomic mode with 1 invalid row (ph=19.0) -> 422, 0 inserted
    r_atomic = client.post(
        "/api/measurements/batch",
        json={
            "mode": "atomic",
            "measurements": [
                {"river_id": rid, "latitude": 28.7, "longitude": 77.2, "ph": 7.2},
                {"river_id": rid, "latitude": 28.7, "longitude": 77.2, "ph": 19.0},
            ],
        },
        headers=ngo_hdrs,
    )
    assert r_atomic.status_code == 422
    assert db.query(Measurement).count() == 0

    # 2. Partial mode with Idempotency-Key -> 1 inserted, 1 rejected
    hdrs_idem = {**ngo_hdrs, "Idempotency-Key": "batch-key-001"}
    r_partial = client.post(
        "/api/measurements/batch",
        json={
            "mode": "partial",
            "measurements": [
                {"river_id": rid, "latitude": 28.7, "longitude": 77.2, "ph": 7.2},
                {"river_id": rid, "latitude": 28.7, "longitude": 77.2, "ph": 19.0},
            ],
        },
        headers=hdrs_idem,
    )
    assert r_partial.status_code == 201
    assert r_partial.json()["count"] == 1
    assert r_partial.json()["rejected_count"] == 1
    assert r_partial.json()["idempotent_replay"] is False
    assert db.query(Measurement).count() == 1

    # Replay same Idempotency-Key -> no duplicate insert
    r_replay = client.post(
        "/api/measurements/batch",
        json={
            "mode": "partial",
            "measurements": [
                {"river_id": rid, "latitude": 28.7, "longitude": 77.2, "ph": 7.2},
            ],
        },
        headers=hdrs_idem,
    )
    assert r_replay.status_code == 201
    assert r_replay.json()["idempotent_replay"] is True
    assert db.query(Measurement).count() == 1

    # 3. CSV batch upload + binary CSV rejection
    csv_body = b"latitude,longitude,ph,do_mgl,bod_mgl\n28.71,77.22,7.3,6.2,2.5\n"
    r_csv = client.post(
        "/api/measurements/batch-csv",
        data={"river_id": str(rid), "mode": "atomic"},
        files={"file": ("samples.csv", csv_body, "text/csv")},
        headers=ngo_hdrs,
    )
    assert r_csv.status_code == 201
    assert r_csv.json()["count"] == 1

    r_bad_csv = client.post(
        "/api/measurements/batch-csv",
        data={"river_id": str(rid), "mode": "atomic"},
        files={"file": ("bad.csv", b"%PDF-1.4\x00binary", "text/csv")},
        headers=ngo_hdrs,
    )
    assert r_bad_csv.status_code == 400


def test_rate_limiting_behavior(client: TestClient) -> None:
    public_rate_limiter.reset_all()
    write_rate_limiter.reset_all()
    for _ in range(120):
        allowed, _ = public_rate_limiter.check("pub:test-client")
        assert allowed is True
    allowed_121, retry_after = public_rate_limiter.check("pub:test-client")
    assert allowed_121 is False
    assert retry_after >= 1
    public_rate_limiter.reset_all()


@pytest.mark.anyio
async def test_async_httpx_client_integration(seed_base: dict) -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        res = await ac.get("/health")
        assert res.status_code == 200
        assert res.json() == {"status": "ok"}

        rivers_res = await ac.get("/api/rivers?limit=5&offset=0")
        assert rivers_res.status_code == 200
        assert len(rivers_res.json()) == 1
