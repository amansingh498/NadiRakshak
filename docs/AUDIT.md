# NadiRakshak Repository Audit (Phase 0)

Date: 2026-12-12
Baseline Branch: `master`

## 1. Current Architecture

NadiRakshak is a prototype river-health monitoring and citizen incident-reporting web application:

- **Backend** (`backend/`): Python / FastAPI (`backend/app/main.py`) with SQLAlchemy ORM (`backend/app/db.py`, `backend/app/models/database.py`). Defaults to SQLite (`nadirakshak.db`) when `DATABASE_URL` is unset; `docker-compose.yml` configures PostgreSQL 15. Schema creation is handled via `Base.metadata.create_all(bind=engine)` at startup (`init_db()`), followed by automatic demo seeding (`seed_database_internal(db)`).
- **Services** (`backend/app/services/`):
  - `health_score.py`: Loads `config/standards.yaml` and computes a 0-100 weighted composite score from `ph`, `do_mgl`, `bod_mgl`, `turbidity_ntu`, and `fecal_coliform`.
  - `lifecycle.py`: Defines `VALID_TRANSITIONS` (8 stages) and `SLA_HOURS_MAP`, plus `is_transition_valid()` and `check_sla_breach()`.
  - `evidence.py`: Haversine distance, `imagehash.phash` calculation, heuristic `compute_evidence_score()`, and `calculate_severity()`.
  - `intelligence.py`: `detect_hotspots()` using `sklearn.cluster.DBSCAN` (haversine metric) and `classify_pollution_image_rule_mock()`.
  - `seeder.py` and `backend/seed.py`: Populate 2 rivers (Yamuna Delhi, Ganga Varanasi), 8 stations, 32 measurements, and 5 demo incidents.
- **Frontend** (`frontend/`): React 18 + TypeScript + Vite (`frontend/vite.config.ts`) + Leaflet (`react-leaflet`). Uses custom inline styles and `frontend/src/index.css` / `frontend/src/tokens.ts`. Proxies `/api` and `/uploads` to `http://127.0.0.1:8000` in dev, Nginx in Docker (`frontend/nginx.conf`), and `nadirakshak.onrender.com` in `frontend/vercel.json`.
- **Configuration & Docs**: `config/standards.yaml`, `docs/ASSUMPTIONS.md`, `docker-compose.yml`, `render.yaml`.

## 2. Backend Endpoints List

All routes are defined in `backend/app/main.py` (plus static files mounted at `/uploads`):

| Method | Path | Handler | Purpose | Auth |
|---|---|---|---|---|
| `GET` | `/` | `backend_root_status` | Root status; auto-seeds DB if empty | None |
| `GET` | `/api/standards` | `get_standards_config` | Returns parsed `config/standards.yaml` | None |
| `GET` | `/api/seed` | `manual_seed_trigger` | Triggers demo database seeding | None |
| `GET` | `/api/rivers` | `list_rivers` | Lists all rivers; auto-seeds if empty | None |
| `GET` | `/api/rivers/{river_id}/health` | `get_river_health_summary` | Returns river details, stations, and all measurements | None |
| `GET` | `/api/ghat-advisory` | `get_ghat_advisory` | Computes bathing safety status per station | None |
| `POST` | `/api/measurements/batch` | `create_measurements_batch` | Bulk-ingests measurements and computes scores | None |
| `POST` | `/api/measurements` | `create_measurement` | Ingests a single measurement | None |
| `POST` | `/api/incidents` | `report_incident` | Creates incident with optional photo upload | None |
| `GET` | `/api/incidents` | `list_incidents` | Lists incidents with optional `river_id`, `status`, `severity` filters | None |
| `GET` | `/api/incidents/{incident_id}` | `get_incident_detail` | Returns incident, `IncidentEvent` timeline, `ImpactSnapshot`, SLA | None |
| `POST` | `/api/incidents/{incident_id}/transition` | `transition_incident` | Transitions incident status and creates `IncidentEvent` | None |
| `GET` | `/api/hotspots` | `get_hotspots` | Runs DBSCAN clustering on incidents | None |
| `GET` | `/api/impact/summary` | `get_impact_summary` | Returns impact summary metrics | None |
| `GET` | `/api/satellite/gap-filling` | `get_satellite_gap_filling` | Returns simulated Sentinel-2 NDTI segments | None |
| `GET` | `/api/incidents/track/{tracking_number}` | `track_incident_by_number` | Public lookup by tracking number | None |
| `GET` | `/api/drains` | `list_drains_and_stps` | Returns hardcoded drain and STP list | None |
| `GET` | `/api/timeline` | `get_timeline` | Returns hardcoded monthly score series | None |

## 3. Data Model (`backend/app/models/database.py`)

- **Enums**:
  - `IncidentStatus`: `REPORTED`, `TRIAGED`, `VERIFIED`, `ASSIGNED`, `UNDER_INVESTIGATION`, `ACTION_TAKEN`, `RESOLVED`, `POST_RESOLUTION_CHECK`
  - `IncidentType`: `sewage`, `industrial_discharge`, `plastic_waste`, `oil_chemical`, `dead_fish`, `other`
  - `ConfidenceLevel`: `LOW`, `MEDIUM`, `HIGH`
  - `SeverityLevel`: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`
  - `UserRole`: `citizen`, `authority`, `admin`
- **Tables**:
  - `rivers`: `id`, `name`, `state`, `length_km`, `geometry_geojson` (JSON), `created_at`
  - `stations`: `id`, `river_id` (FK), `name`, `code`, `latitude`, `longitude`, `district`, `source`
  - `measurements`: `id`, `river_id` (FK), `station_id` (FK nullable), `latitude`, `longitude`, `measured_at`, `ph`, `do_mgl`, `bod_mgl`, `cod_mgl`, `turbidity_ntu`, `fecal_coliform`, `health_score`, `health_band`, `completeness_pct`, `sub_scores_json` (JSON), `source`, `is_demo`, `created_at`
  - `incidents`: `id`, `tracking_number`, `river_id` (FK), `latitude`, `longitude`, `location_name`, `reported_at`, `pollution_type`, `description`, `image_url`, `image_hash`, `evidence_score`, `confidence`, `severity`, `ai_predicted_type`, `ai_confidence`, `status`, `assigned_to`, `assigned_org`, `is_demo`, `created_at`, `updated_at`
  - `incident_events`: `id`, `incident_id` (FK), `from_status`, `to_status`, `actor_name`, `actor_role`, `note`, `created_at`
  - `hotspots`: Defined in ORM but never written to or queried (DBSCAN is computed on the fly in `/api/hotspots`).
  - `impact_snapshots`: `id`, `incident_id` (FK unique), `baseline_metrics` (JSON), `followup_metrics` (JSON), `outcome`, `discharge_prevented_kld`, `created_at`
  - `users`: Defined in ORM (`email`, `full_name`, `hashed_password`, `role`, `organization`, `created_at`) but never used.

## 4. Baseline Test & Build Results

- **Backend** (`cd backend; python -m pytest -v --tb=short`):
  - `4 passed in 0.55s` (`pytest 9.1.1`) in `backend/tests/test_health_score.py`:
    - `test_pristine_water_score`
    - `test_critical_polluted_water_score`
    - `test_partial_measurements_completeness`
    - `test_sub_scoring_individual_parameters`
  - Coverage: not measured (`coverage` / `pytest-cov` is not installed in the current environment).
- **Frontend** (`cd frontend; npx tsc --noEmit`):
  - Exited with code 0 (no TypeScript errors).
  - No frontend unit, component, or E2E test runner is configured (`frontend/package.json` has only `dev`, `build`, `preview` scripts).

## 5. What Is Missing

- **Configuration & Database Tooling**: `pydantic-settings` is listed in `backend/requirements.txt` but unused; no `.env.example`; no Alembic migrations (`create_all` only); SQLite is the default; no CI workflows (`.github/workflows/` absent); no `ruff`, `mypy`, `eslint`, `prettier`, or `pre-commit` configuration.
- **Authentication & RBAC**: No auth endpoints, no JWT/cookie handling (`python-jose` and `passlib` in `requirements.txt` are unused), no agency model, no permission enforcement.
- **CPCB/NMCG Framework Alignment**: No CPCB Polluted River Stretches (PRS) Priority Class I-V classifier, no real CPCB 2025/2018 stretch dataset, no agency-based SLA/routing, no EN/HI internationalization (`react-i18next`).
- **API Hardening**: No pagination on list endpoints, no DB indexes on `measurements(station_id, measured_at)` or `incidents`, no rate limiting, no structured JSON logging, no `/health` or `/ready` endpoints, no upload size/type/EXIF sanitization, no batch ingestion row-level error reporting or idempotency.
- **Testing**: No API integration tests, no RBAC/policy tests, no state-machine/audit-chain tests, no frontend tests, no Playwright E2E or accessibility checks.

## 6. Security Risks

1. **No Authentication or Authorization**: Any unauthenticated caller can transition incident states (`POST /api/incidents/{id}/transition`) by spoofing `actor_name`/`actor_role` in JSON, upload batch measurements (`POST /api/measurements/batch`), or trigger seeding (`GET /api/seed`).
2. **Permissive CORS**: `CORSMiddleware` in `backend/app/main.py` sets `allow_origins=["*"]` together with `allow_credentials=True`.
3. **Unsafe File Upload**: `POST /api/incidents` reads the entire upload into memory without a size limit, trusts the client filename extension, performs no MIME or magic-byte verification, does not strip EXIF metadata (which can leak reporter GPS/device info), and serves files from `/uploads` via `StaticFiles`.
4. **Public PII / Location Exposure**: `GET /api/incidents` and `GET /api/incidents/track/{tracking_number}` return exact reporter coordinates (`latitude`, `longitude`) and unredacted descriptions without role filtering.
5. **No Rate Limiting**: Public and write endpoints have no request throttling.
6. **Hardcoded Credentials**: `docker-compose.yml` contains `nadiuser:nadipassword`.
7. **Auto-seeding in Runtime Routes**: `GET /` and `GET /api/rivers` automatically seed demo data if `rivers` is empty, regardless of environment.

## 7. Claims Not Backed by Code & Implementation Discrepancies

- **"Cryptographic event audit trail"** (`README.md`, `PROGRESS.md`): `IncidentEvent` stores plain columns with no cryptographic hash chain, signature, or database-level immutability trigger.
- **"Rule & Vision AI triage"** (`README.md`, `PROGRESS.md`): `classify_pollution_image_rule_mock()` in `backend/app/services/intelligence.py` performs keyword substring matching on `image_name + " " + description`. No vision or ML model is used for images.
- **"Copernicus Sentinel-2 optical gap-filling"** (`README.md`, `main.py`): `GET /api/satellite/gap-filling` returns hardcoded NDTI values (`-0.18`, `0.28`, `0.08`), hardcoded tile `T43RER`, and hardcoded acquisition date `2026-09-22T05:42:10Z`.
- **Hardcoded Evidence Inputs**: `POST /api/incidents` hardcodes `distance_to_river_m = 80.0` and `water_quality_anomaly = False` instead of calculating actual distance to river geometry or querying nearby measurements.
- **pHash Threshold Ignored**: `config/standards.yaml` specifies `duplicate_phash_threshold: 5`, but `main.py` checks exact string equality (`Incident.image_hash == image_hash`) instead of Hamming distance.
- **Hardcoded Impact Summary & Timeline**: `GET /api/impact/summary` hardcodes `monitored_km: 142.5`, `median_action_time_hours: 18.4`, `hotspots_detected: 4`, and `estimated_downstream_pop_benefitted: 420000`. `GET /api/timeline` returns a fixed 6-month series regardless of `river_id` or database contents.
- **Hardcoded Impact Snapshot Follow-up**: `POST /api/incidents/{id}/transition` creates an `ImpactSnapshot` with hardcoded `followup_metrics = {"bod_mgl": 3.4, "do_mgl": 5.8, "reports_count": 0}` and `outcome = "IMPROVED"`.
- **Bug in `/api/incidents/track/{tracking_number}`**: Lines 786-788 of `backend/app/main.py` access `snapshot.baseline_bod`, `snapshot.current_bod`, and `snapshot.bod_reduction_pct`, which do not exist on `ImpactSnapshot` (the model uses `baseline_metrics` and `followup_metrics` JSON columns). This will raise an `AttributeError` whenever a tracked incident has an `ImpactSnapshot`.
- **SLA Schema Mismatch**: `backend/app/services/lifecycle.py` returns `{is_breached, elapsed_hours, sla_limit_hours, overdue_hours}`, whereas `frontend/src/types/index.ts` (`IncidentTrackResponse.incident.sla`) expects `{breached, hours_in_status, sla_limit_hours, remaining_hours}`.
- **Hardcoded Server Banner in Frontend**: `frontend/src/App.tsx` displays a persistent Render wakeup banner with emojis and a link to `https://nadirakshak.onrender.com`.
- **README Formatting**: `README.md` renders the 8-stage state machine using LaTeX (`$$...$$`) instead of a code block.
