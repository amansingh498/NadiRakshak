# NadiRakshak Architecture

## 1. System Overview

NadiRakshak is a three-tier web platform for river water quality monitoring, CPCB Polluted River Stretches (PRS) alignment, and municipal incident accountability:

```
+-------------------------------------------------------------+
|                   React 18 + TypeScript SPA                 |
|  - Map & Ghat Advisory (EN/HI)                              |
|  - Public Complaint Tracker & CPCB 2018-2025 PRS Trends     |
|  - Role Views: Citizen, Contributor, Officer, Supervisor,   |
|    Admin (TanStack Query + OpenAPI-generated types)         |
+------------------------------+------------------------------+
                               | HTTPS / REST (JWT + httpOnly Refresh Cookie)
                               v
+-------------------------------------------------------------+
|                     FastAPI Backend                         |
|  - Middleware: Request ID / JSON Access Log, Size Limit,    |
|    Security Headers, CORS Allowlist                         |
|  - Auth & RBAC: Argon2id, PyJWT, permissions.py,            |
|    object-level agency checks in services/incidents.py      |
|  - Domain Services: Health Score, PRS Classifier, CPCB PDF  |
|    Loader, Data-Driven 8-Stage State Machine, SHA-256 Audit |
|  - Hardening: Upload Validation/EXIF Strip, Batch Ingestion |
|    (atomic/partial + Idempotency-Key), Rate Limiting        |
+------------------------------+------------------------------+
                               | SQLAlchemy 2.0 + Alembic
                               v
+-------------------------------------------------------------+
|                      PostgreSQL 15                          |
|  - rivers, stations, measurements, incidents, agencies,     |
|    users, refresh_tokens, batch_ingestions,                 |
|    polluted_river_stretches, impact_snapshots               |
|  - incident_events (append-only BEFORE UPDATE/DELETE        |
|    trigger + per-incident SHA-256 hash chain)               |
+-------------------------------------------------------------+
```

## 2. Authentication & Authorization Flow
- Access tokens are short-lived JWTs (15 minutes) held strictly in memory by `AuthContext.tsx`.
- Refresh tokens are 48-byte random tokens stored SHA-256 hashed in `refresh_tokens` and delivered via `httpOnly`, `SameSite=Strict`, `Secure` (configurable for local HTTP) cookies scoped to `/api/auth`.
- Every refresh rotates the token; presenting a previously revoked token revokes the entire `family_id`.
- Every FastAPI route declares an explicit policy (`public_policy`, `get_current_user`, or `require_permission(...)`), verified by `tests/test_policy_coverage.py`.

## 3. Incident Lifecycle & Audit Chain
- Incidents follow the 8-stage state machine defined in `backend/app/services/lifecycle.py` (`TRANSITION_TABLE`).
- `industrial_outfall`, `industrial_discharge`, `oil_chemical`, and `dead_fish` route to `SPCB`; `sewage` routes to `JAL_BOARD`; `plastic_waste` and `other` route to `ULB`.
- Every transition appends a row to `incident_events` with `sequence_num`, `prev_hash`, and `event_hash = SHA256(prev_hash + ":" + canonical_json)`. Database triggers block `UPDATE` and `DELETE`.

## 4. Deployment & Backup Notes
- **Free-tier hosting**: Free-tier web services (such as Render) sleep after inactivity, and free-tier databases may expire or enforce row/storage limits. For production deployments, use a managed PostgreSQL instance with automated snapshots.
- **Database backups**:
  ```bash
  pg_dump "$DATABASE_URL" --format=custom --file="backup_$(date +%Y%m%d).dump"
  ```
  Restore with `pg_restore --clean --if-exists --dbname="$DATABASE_URL" backup_YYYYMMDD.dump`.
- **Upload storage**: Incident photos are stored outside the web root (`UPLOAD_DIR`, mounted as `upload_data` volume in Docker Compose) and should be backed up alongside the database.
