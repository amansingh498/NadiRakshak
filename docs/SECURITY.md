# NadiRakshak Security & Data Protection Policy

## 1. Threat Model & Mitigations

| Threat | Mitigation |
|---|---|
| Credential stuffing / brute force | Argon2id password hashing (`argon2-cffi`), password complexity policy (min 10 chars, upper, lower, digit), exponential-backoff login rate limiter (HTTP 429 + `Retry-After`). |
| Token theft via XSS | 15-min JWT access tokens stored in memory only (never `localStorage`); refresh tokens stored in `httpOnly`, `SameSite=Strict`, `Secure` cookies. |
| Refresh token replay | Refresh tokens stored SHA-256 hashed; rotated on every `/api/auth/refresh`; reuse of any revoked token revokes the entire token family. |
| Cross-agency / IDOR access | Object-level agency and reporter checks enforced in `backend/app/services/incidents.py` (returns HTTP 404 on cross-agency/other-citizen access). |
| Missing route authorization | `tests/test_policy_coverage.py` introspects all FastAPI routes and fails CI if any route lacks an explicit policy. |
| Malicious file uploads / polyglots | 5 MB image limit, 2 MB CSV limit, MIME + magic-byte validation, polyglot marker scan (`<script`, `<?php`, `<html`, `<svg`), Pillow decode/re-encode (strips EXIF), UUID filename sanitization, storage outside web root (`var/uploads`). |
| Audit log tampering | Per-incident SHA-256 hash chain (`incident_events`) + PostgreSQL/SQLite `BEFORE UPDATE OR DELETE` trigger blocking mutations. |
| Oversized payloads / clickjacking | `RequestSizeLimitMiddleware` (10 MB max), `SecurityHeadersMiddleware` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`). |

## 2. Data Protection for Citizen Photos & Locations
- **EXIF Stripping**: All uploaded citizen photos are decoded and re-encoded via Pillow in `backend/app/services/upload.py` before saving, removing GPS coordinates, camera make/model, and timestamps embedded in EXIF headers.
- **No Exact Home Addresses or Coordinates in Public Responses**: `GET /api/incidents/track/{tracking_number}` returns only public-safe status fields (`tracking_number`, `location_name`, `pollution_type`, `severity`, `status`, `assigned_org`, `sla`) and omits exact reporter coordinates (`latitude`, `longitude`), reporter identity, and uploaded photo references.
- **Retention Period**: Uploaded citizen incident photos are retained for active investigation and post-resolution verification (recommended 180 days after incident closure, after which raw photo files in `UPLOAD_DIR` should be purged while preserving the hashed audit trail and remediation summary).
- **No Default Credentials**: Admin accounts in non-demo environments must be created via `python -m app.cli bootstrap-admin`. Demo accounts are created only when `ENV=demo`.
