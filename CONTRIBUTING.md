# Contributing to NadiRakshak

Thank you for contributing to NadiRakshak.

## Development Workflow
1. Copy `.env.example` to `.env` and configure `DATABASE_URL` (PostgreSQL 15) and `JWT_SECRET_KEY`.
2. Create a feature branch from `master`.
3. Follow code quality and domain integrity standards:
   - Do not fabricate environmental datasets, thresholds, or metrics.
   - Cite official sources in `config/standards.yaml` and `docs/ASSUMPTIONS.md` for any new standard or threshold.
   - Every new FastAPI route must declare an explicit policy (`public_policy`, `get_current_user`, or `require_permission(...)`).
   - Do not use emojis in code, docs, or UI.

## Running Checks Locally

### Backend
```bash
cd backend
ruff check app/config.py app/db.py app/permissions.py app/middleware.py app/cli.py app/services/auth.py app/services/rate_limit.py app/services/incidents.py app/services/audit.py app/services/prs_classifier.py app/services/lifecycle.py app/services/upload.py app/services/ingestion.py app/routers/auth.py tests
mypy app/config.py app/db.py app/permissions.py app/middleware.py app/cli.py app/services/auth.py app/services/rate_limit.py app/services/incidents.py app/services/audit.py app/services/prs_classifier.py app/services/lifecycle.py app/services/upload.py app/services/ingestion.py app/routers/auth.py
python -m pytest --cov=app --cov-fail-under=85
```

### Frontend
```bash
cd frontend
npm run lint
npm run typecheck
npm run test:coverage
npm run build
```
