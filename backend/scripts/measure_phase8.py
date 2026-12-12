"""
Reproducible Phase 8 measurement script for NadiRakshak.
Measures:
1. Audit tamper detection (N injected modifications -> N detected)
2. pHash precision & recall on a labeled transformation set (threshold=5)
3. DBSCAN hotspot recovery on injected synthetic clusters
4. API p50/p95 latency at 50 concurrent users against the running backend
"""
from concurrent.futures import ThreadPoolExecutor
import io
import json
import random
import statistics
import time

import httpx
from PIL import Image, ImageEnhance
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.models.database import Base, Incident, IncidentStatus, River
from app.services.audit import append_incident_event, verify_incident_chain
from app.services.evidence import compute_image_phash, is_phash_duplicate
from app.services.intelligence import detect_hotspots


def measure_audit_tamper_detection() -> dict:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    river = River(name="Audit River", state="Delhi", length_km=10.0)
    db.add(river)
    db.flush()

    n_total = 15
    detected = 0
    for i in range(n_total):
        inc = Incident(
            tracking_number=f"R-2026-T{i:03d}",
            river_id=river.id,
            latitude=28.65,
            longitude=77.25,
            pollution_type="sewage",
            status=IncidentStatus.REPORTED.value,
        )
        db.add(inc)
        db.flush()
        append_incident_event(db, int(inc.id), None, "REPORTED", "Citizen", "citizen", "Init")
        append_incident_event(db, int(inc.id), "REPORTED", "TRIAGED", "Officer", "officer", "Triage")
        db.commit()

        mode = i % 3
        if mode == 0:
            db.execute(
                text("UPDATE incident_events SET note = 'tampered' WHERE incident_id = :iid AND sequence_num = 1"),
                {"iid": int(inc.id)},
            )
        elif mode == 1:
            db.execute(
                text("DELETE FROM incident_events WHERE incident_id = :iid AND sequence_num = 1"),
                {"iid": int(inc.id)},
            )
        else:
            db.execute(
                text("UPDATE incident_events SET sequence_num = 3 WHERE incident_id = :iid AND sequence_num = 1"),
                {"iid": int(inc.id)},
            )
        db.commit()
        res = verify_incident_chain(db, int(inc.id))
        if not res["valid"]:
            detected += 1

    db.close()
    return {"injected_modifications": n_total, "detected": detected}


def _make_patterned_image(seed: int) -> Image.Image:
    rng = random.Random(seed)
    img = Image.new("RGB", (128, 128))
    pixels = img.load()
    for y in range(128):
        for x in range(128):
            r = (x * (seed + 3) + rng.randint(0, 15)) % 256
            g = (y * (seed + 7)) % 256
            b = ((x + y) * (seed + 5)) % 256
            pixels[x, y] = (r, g, b)
    return img


def _to_jpeg_bytes(img: Image.Image, quality: int = 90) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def measure_phash_precision_recall(threshold: int = 5) -> dict:
    bases = [_make_patterned_image(s) for s in range(1, 11)]
    base_hashes = [compute_image_phash(_to_jpeg_bytes(img)) for img in bases]

    tp = fp = fn = tn = 0
    # Positives: resize, center crop (90%), JPEG quality=30, brightness 1.2x
    for idx, img in enumerate(bases):
        transforms = [
            img.resize((96, 96)),
            img.crop((6, 6, 122, 122)).resize((128, 128)),
            Image.open(io.BytesIO(_to_jpeg_bytes(img, quality=30))),
            ImageEnhance.Brightness(img).enhance(1.2),
        ]
        for t_img in transforms:
            h = compute_image_phash(_to_jpeg_bytes(t_img))
            dup, _ = is_phash_duplicate(h, [base_hashes[idx]], threshold=threshold)
            if dup:
                tp += 1
            else:
                fn += 1

    # Negatives: pairwise distinct base images
    for i in range(len(base_hashes)):
        for j in range(i + 1, len(base_hashes)):
            dup, _ = is_phash_duplicate(base_hashes[i], [base_hashes[j]], threshold=threshold)
            if dup:
                fp += 1
            else:
                tn += 1

    precision = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    return {
        "threshold": threshold,
        "positives": tp + fn,
        "negatives": tn + fp,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
    }


def measure_dbscan_recovery() -> dict:
    # 3 distinct synthetic clusters (4 points each) + 3 isolated noise points
    points = []
    centers = [(28.70, 77.22), (28.60, 77.28), (25.30, 83.01)]
    idx = 1
    for lat, lng in centers:
        for d in range(4):
            points.append(
                {
                    "id": idx,
                    "latitude": lat + d * 0.001,
                    "longitude": lng + d * 0.001,
                    "pollution_type": "sewage",
                }
            )
            idx += 1
    noise = [(27.10, 78.00), (26.50, 80.30), (29.90, 78.16)]
    for lat, lng in noise:
        points.append({"id": idx, "latitude": lat, "longitude": lng, "pollution_type": "other"})
        idx += 1

    clusters = detect_hotspots(points, eps_km=1.5, min_samples=2)
    return {
        "eps_km": 1.5,
        "min_samples": 2,
        "injected_clusters": len(centers),
        "injected_noise_points": len(noise),
        "recovered_clusters": len(clusters),
    }


def measure_api_latency(base_url: str = "http://127.0.0.1:8000", concurrency: int = 50, total_requests: int = 100) -> dict:
    latencies_ms: list[float] = []
    errors = 0

    def _hit(_: int) -> tuple[float, int]:
        t0 = time.perf_counter()
        r = httpx.get(f"{base_url}/api/rivers/1/health?limit=50&offset=0", timeout=10.0)
        dt = (time.perf_counter() - t0) * 1000.0
        return dt, r.status_code

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        for dt, status in pool.map(_hit, range(total_requests)):
            latencies_ms.append(dt)
            if status >= 400:
                errors += 1

    latencies_ms.sort()
    p50 = round(statistics.median(latencies_ms), 2)
    p95 = round(latencies_ms[int(0.95 * len(latencies_ms)) - 1], 2)
    return {
        "endpoint": "GET /api/rivers/1/health?limit=50&offset=0",
        "concurrency": concurrency,
        "total_requests": total_requests,
        "errors": errors,
        "p50_ms": p50,
        "p95_ms": p95,
    }


if __name__ == "__main__":
    output = {
        "audit_tamper": measure_audit_tamper_detection(),
        "phash": measure_phash_precision_recall(threshold=5),
        "dbscan": measure_dbscan_recovery(),
        "api_latency": measure_api_latency(),
    }
    print(json.dumps(output, indent=2))
