# NadiRakshak Measured Results (Phase 8 Final Report)

All metrics below are directly measured from repository commands and scripts. No synthetic estimates or unverified benchmarks are included.

## 1. Layered Test Suite & Coverage

- **Backend** (`cd backend && python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=85`):
  - **104 passed, 0 failed** (unit, `factory-boy` + `freezegun` integration, Alembic upgrade/downgrade/drift, OpenAPI snapshot + Schemathesis contract, RBAC matrix, policy-coverage, Hypothesis state-machine property tests, audit-chain tamper & trigger tests, upload abuse, ingestion, rate-limit, async `httpx`).
  - **Overall backend coverage**: **86.75%** (`>= 85%` gate).
  - **Critical module coverage (`>= 90%` gate)**: `permissions.py` **92%**, `routers/auth.py` **93%**, `services/auth.py` **90%**, `services/lifecycle.py` **95%**, `services/audit.py` **98%**.
  - `pip-audit -r requirements.txt`: **0 known vulnerabilities**.
- **Frontend** (`cd frontend && npm run test:coverage`):
  - **14 passed, 0 failed** across 4 test files (`App.test.tsx`, `AuthContext.test.tsx`, `Components.test.tsx`, `markerCluster.test.ts`).
  - **Coverage**: **74.24%** statements and lines (`>= 70%` gate).
  - `npm audit --omit=dev --audit-level=high`: **0 vulnerabilities**.
- **Marker Clustering** (`frontend/src/utils/markerCluster.test.ts`):
  - **1,000 markers** clustered (`cellSizeDeg=0.05`) in **16–24 ms** (`< 50 ms`).
- **E2E & Accessibility**:
  - Playwright + `@axe-core/playwright` (`frontend/e2e/journeys.spec.ts`) is configured in `.github/workflows/e2e.yml` against `docker compose up`, and was not executed locally in this session (Docker Desktop daemon not running).

## 2. CPCB Polluted River Stretches (September 2025) Parser & Classifier

- **Source Report**: `data/CPCB-issued-a-Report-on-Polluted-River-Stretches-for-Restoration-of-Water-Quality-2025-SEP292025.pdf` (186 pages)
- **Reproduction**:
  ```bash
  cd backend
  python -c "from app.services.cpcb_loader import parse_cpcb_2025_pdf; res = parse_cpcb_2025_pdf(); print({k: v for k, v in res.items() if k != 'records'})"
  ```
- **Results**:
  - Total polluted river stretches extracted from Chapter 3: **292**
  - Stretches matched to Annexure station max BOD (2024): **70** (`23.97%` parsed; `222` marked `UNPARSED` instead of guessing)
  - Comparable polluted-in-2024 stretches (`BOD > 3.0 mg/L`): **49** -> **27 / 49 (55.1%)** agreement with published 2022–2023 priority classes (reflecting measurement-year difference between 2024 Annexure BOD and 2022–2023 Chapter 3 classes).
  - Controlled boundary & known-stretch agreement (`tests/test_prs_classifier.py`, N = 17): **17 / 17 (100.0%)**.

## 3. Audit Tamper Detection, pHash, DBSCAN & API Latency

- **Reproduction**:
  ```bash
  cd backend
  python -m scripts.measure_phase8
  ```
- **Audit Tamper Detection**: **15 / 15 (100%)** injected modifications detected (5 field edits, 5 row deletions, 5 sequence reorderings).
- **pHash Duplicate Detection** (`threshold = 5` out of 64 bits; 40 transformed positives across resize, 90% center crop, JPEG quality=30, brightness=1.2x; 45 negative pairs):
  - **Precision**: **1.00** (`TP=16`, `FP=0`)
  - **Recall**: **0.40** (`TP=16`, `FN=24`) — threshold `5` eliminates false positives on distinct scenes at the cost of missing larger geometric crops.
- **DBSCAN Hotspot Recovery** (`eps_km=1.5`, `min_samples=2`, 3 synthetic clusters of 4 points each + 3 isolated noise points):
  - **Recovered clusters**: **3 / 3** (all 3 noise points excluded).
- **API Latency (50 concurrent users, 100 requests, `GET /api/rivers/1/health?limit=50&offset=0`)**:
  - Dataset size: demo seed (`2` rivers, `8` stations, `32` measurements) on single-worker `uvicorn` + SQLite (`127.0.0.1:8000`).
  - **Errors**: **0 / 100**
  - **p50**: **10,635.97 ms** | **p95**: **11,489.82 ms** (high tail due to single-worker SQLite lock serialization under 50 concurrent threads).

## 4. Remaining Limitations

- **PostgreSQL `EXPLAIN ANALYZE` & Before/After Indexing Latency**: Not measured locally because Docker Desktop / PostgreSQL was not running; index DDL is applied via Alembic (`2b4a84b96283`) and verified in CI (`backend.yml` Postgres 15 service).
- **Sentinel-2 NDTI Correlation**: No real matched Sentinel-2 reflectance vs in-situ turbidity dataset is present in the repository; `/api/satellite/gap-filling` remains an **experimental visual proxy** with simulated segment values and must not be treated as live satellite telemetry.
- **Lighthouse & Live Playwright E2E**: Configured in CI (`e2e.yml`), not executed locally in this session.
