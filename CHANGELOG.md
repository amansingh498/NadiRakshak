# Changelog

## [Unreleased] - Full-Stack Upgrade (Phases 0-7)

### Added
- **Foundation & Tooling**: `pydantic-settings` configuration (`dev`, `test`, `demo`, `prod`), PostgreSQL + Alembic migrations, `ruff`, `mypy`, `pytest-cov`, ESLint, Prettier, Vitest + RTL + MSW, and GitHub Actions CI (`backend.yml`, `frontend.yml`, `e2e.yml`, `release.yml`, `codeql.yml`).
- **Authentication & RBAC**: Argon2id password hashing, 15-min in-memory JWT access tokens, httpOnly `SameSite=Strict` refresh cookie rotation with family reuse revocation, `permissions.py` role map (`anonymous`, `citizen`, `data_contributor`, `officer`, `supervisor`, `admin`), login rate limiting, `bootstrap-admin` CLI, policy-coverage test, and RBAC matrix tests.
- **Domain Alignment**: CPCB Polluted River Stretches (PRS) Priority Class I-V classifier, CPCB September 2025 PDF parser (`292` stretches) and 2018-2025 trend API/UI, `industrial_outfall` -> `SPCB` routing, category+priority SLA config, data-driven 8-stage state machine, SHA-256 hash-chained `incident_events` with DB append-only trigger, and EN/HI `react-i18next` support.
- **Backend & Frontend Hardening**: Pagination on all list endpoints, composite DB indexes, EXIF-stripping upload validation outside web root, atomic/partial batch CSV/JSON ingestion with `Idempotency-Key`, sliding-window rate limiting, structured JSON logging with `X-Request-ID`, RFC 9457 `application/problem+json` errors, `/health` & `/ready` probes, OpenAPI TypeScript client, TanStack Query, ErrorBoundary, restrained CSS-variable design system, role views, and 1,000-marker clustering.
- **DevOps & Docs**: Non-root multi-stage Dockerfiles with healthchecks, `docker-compose.yml` with `e2e` profile, `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, `CONTRIBUTING.md`, `LICENSE`.
