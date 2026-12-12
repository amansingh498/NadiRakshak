# NadiRakshak (River Health Platform)

[![Backend CI](https://github.com/amansingh498/NadiRakshak/actions/workflows/backend.yml/badge.svg)](https://github.com/amansingh498/NadiRakshak/actions/workflows/backend.yml)
[![Frontend CI](https://github.com/amansingh498/NadiRakshak/actions/workflows/frontend.yml/badge.svg)](https://github.com/amansingh498/NadiRakshak/actions/workflows/frontend.yml)
[![CodeQL](https://github.com/amansingh498/NadiRakshak/actions/workflows/codeql.yml/badge.svg)](https://github.com/amansingh498/NadiRakshak/actions/workflows/codeql.yml)

NadiRakshak is an open-source environmental monitoring and municipal incident-accountability platform for India's rivers. It combines **CPCB Class B water-quality scoring**, **CPCB Polluted River Stretches (PRS) Priority Class I-V classification and 2018-2025 trends**, **role-based citizen and agency incident workflows**, **tamper-evident SHA-256 audit logs**, and **English/Hindi public bathing advisories**.

---

## Architecture

```
+-------------------------------------------------------------+
|                  CITIZEN & PUBLIC WEB APP                   |
|  - Live River Health Map & CPCB 2018-2025 PRS Trend View    |
|  - Ghat Bathing Safety Advisory (EN/HI, informational)      |
|  - Public Complaint Tracker (limited public fields only)    |
|  - Role Views: Citizen, Contributor, Officer, Supervisor,   |
|    Admin                                                    |
+------------------------------+------------------------------+
                               |
                               v
+------------------------------+------------------------------+
|                     FASTAPI BACKEND                         |
|  - Argon2id + 15m JWT + httpOnly Refresh Token Rotation     |
|  - RBAC (permissions.py) & Agency-Scoped Service Checks     |
|  - CPCB PRS Classifier & Sep 2025 PDF Parser                |
|  - Data-Driven 8-Stage State Machine + SLA Breach Checker   |
|  - SHA-256 Hash-Chained Audit Log + DB Append-Only Trigger  |
|  - Hardened Uploads (EXIF-stripped, outside web root)       |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                       POSTGRESQL 15                         |
+-------------------------------------------------------------+
```

### Incident Lifecycle State Machine

```
REPORTED -> TRIAGED -> VERIFIED -> ASSIGNED -> UNDER_INVESTIGATION -> ACTION_TAKEN -> RESOLVED -> POST_RESOLUTION_CHECK
```

---

## Quick Start (Docker Compose)

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, Backend (runs `alembic upgrade head` automatically), and Frontend:
   ```bash
   docker compose up --build -d
   ```
   - Frontend: `http://localhost:3000`
   - Backend API & Swagger: `http://localhost:8000/docs`
   - Health / Readiness: `http://localhost:8000/health` and `http://localhost:8000/ready`
3. Bootstrap an admin user (for `dev`/`prod` environments):
   ```bash
   docker compose exec backend python -m app.cli bootstrap-admin --email admin@example.org --name "System Admin" --password "StrongPassword123!"
   ```
4. Run the E2E & accessibility suite against Docker Compose:
   ```bash
   docker compose --profile e2e up --abort-on-container-exit e2e
   ```

---

## Local Development

### Backend
```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
python -m pytest --cov=app --cov-fail-under=85
# Optional local demo mode (auto-seeds demo users & CPCB 2025 PDF stretches on SQLite):
# ENV=demo ALLOW_SQLITE=true AUTO_SEED_DEMO=true COOKIE_SECURE=false DATABASE_URL=sqlite:///./nadirakshak_demo.db JWT_SECRET_KEY=local-demo-run-secret-key-at-least-32-chars uvicorn app.main:app --reload --port 8000
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run lint
npm run typecheck
npm run test:coverage
npm run build
npm run dev
```

### Key Features
- **CPCB Water-Quality & PRS Engine**: Class B bathing index scoring (`DO`, `BOD`, `Fecal Coliform`, `pH`) and Priority Class I-V Polluted River Stretches classification with Sep 2025 CPCB PDF parser + pre-parsed [cpcb_2025_stretches.json](data/cpcb_2025_stretches.json) snapshot.
- **Role-Based Incident Accountability**: 8-stage state machine (`REPORTED` to `POST_RESOLUTION_CHECK`), SLA escalation, agency-scoped queues, and DBSCAN hotspot clustering.
- **Security & Auditability**: Argon2id passwords, free Google Identity Services Sign-In/Sign-Up (`GOOGLE_CLIENT_ID` via OIDC ID token verification), 15m JWT + httpOnly refresh rotation, EXIF-stripped uploads outside web root, and SHA-256 hash-chained audit logs.
- **Public & Bilingual Experience**: Live river map, CPCB 2018-2025 trend view, public complaint tracker, cloud backend wake-up status banner, and English/Hindi (`EN`/`HI`) ghat safety advisories.

---

## Google Sign-In & Cloud Deployment

### Google Identity Services (Free OIDC, Optional)
1. Create an OAuth 2.0 **Web application** Client ID in Google Cloud Console (only `openid`, `email`, and `profile` scopes are needed — no billing required).
2. Add your frontend origins (`http://localhost:3000` and your deployed origin) under **Authorized JavaScript origins**.
3. Set `GOOGLE_CLIENT_ID` in `backend/.env` (or Render Environment Variables). `VITE_GOOGLE_CLIENT_ID` in `frontend/.env.local` is optional because the UI also discovers the configured client ID from `GET /api/auth/providers`.

### Render + Vercel Deployment
- **Render Web Service** ([render.yaml](render.yaml)): Root Directory `backend`, Build Command `pip install -r requirements.txt`, Start Command `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
  - Pre-parsed [cpcb_2025_stretches.json](data/cpcb_2025_stretches.json) and lazy ML/PDF imports keep startup RAM well within Render Free's 512 MB cap (`ENV=demo`, `ALLOW_SQLITE=true`, `AUTO_SEED_DEMO=true`, `COOKIE_SECURE=true`, `DATABASE_URL=sqlite:///./nadirakshak_demo.db` or PostgreSQL).
- **Vercel Frontend** ([frontend/vercel.json](frontend/vercel.json)): Proxies `/api/*` and `/uploads/*` to the Render backend and surfaces a live server wake-up banner while free-tier instances cold-start.

---

## Measured Results Summary

See [docs/RESULTS.md](docs/RESULTS.md) for reproduction commands and full details.

| Metric | Measured Result |
|---|---|
| Backend Test Suite | 106 passed, 0 failed (`86.26%` overall coverage; routers/audit/lifecycle `>= 91%`) |
| Frontend Test Suite | 15 passed, 0 failed (`74.69%` statements/lines coverage) + Playwright E2E/axe WCAG check (`1 passed`) |
| CPCB Sep 2025 PDF Stretches Parsed | 292 stretches extracted (`70` matched to 2024 station max BOD; `222` marked `UNPARSED`) |
| PRS Classifier (Controlled Boundary & Known Stretches) | 17 / 17 (`100.0%`) agreement |
| Audit Tamper Detection | 15 / 15 (`100%`) injected edits, deletes, and reorders detected |
| pHash Deduplication (`threshold = 5`) | Precision `1.00`, Recall `0.40` (40 positives, 45 negatives) |
| DBSCAN Hotspot Recovery (`eps_km=1.5`, `min_samples=2`) | 3 / 3 synthetic clusters recovered (3 noise points excluded) |
| API Latency (50 concurrent users, single-worker SQLite) | 0 errors / 100 reqs; p50 `10,635.97 ms`, p95 `11,489.82 ms` |
| Security Audits | `pip-audit`: 0 known vulnerabilities; `npm audit --omit=dev --audit-level=high`: 0 vulnerabilities |

---

## Documentation & Policies
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): System design, auth flow, deployment & PostgreSQL backup procedures.
- [docs/SECURITY.md](docs/SECURITY.md): Threat model, upload hardening, EXIF stripping, photo retention, and public PII redaction.
- [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md): Official CPCB standards, PRS criteria, and evidence scoring assumptions.
- [docs/RESULTS.md](docs/RESULTS.md): Measured verification outputs and reproduction commands.
- [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md).

## License
Licensed under the MIT License. See [LICENSE](LICENSE).
