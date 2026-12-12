import hashlib
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from jwt import PyJWKClient
from jwt.exceptions import InvalidTokenError as PyJWTInvalidTokenError
from jwt.exceptions import PyJWKClientError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.database import RefreshToken, User

_ph = PasswordHasher()


class AuthError(Exception):
    """Base authentication error."""


class InvalidTokenError(AuthError):
    """Token is missing, expired, or malformed."""


class TokenReuseError(AuthError):
    """Revoked refresh token was reused; family revoked."""


def validate_password_policy(password: str) -> None:
    """Enforce minimum password complexity."""
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must contain at least one lowercase letter.")
    if not re.search(r"\d", password):
        raise ValueError("Password must contain at least one digit.")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ph.hash(password)


def verify_password(password: str, hashed_password: Optional[str]) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    if not hashed_password:
        return False
    try:
        return _ph.verify(hashed_password, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


GOOGLE_CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]


@lru_cache(maxsize=1)
def _get_google_jwks_client() -> PyJWKClient:
    """Return a cached JWKS client for Google OpenID Connect certificates."""
    return PyJWKClient(GOOGLE_CERTS_URL, cache_keys=True)


def verify_google_id_token(id_token: str, client_id: str) -> dict[str, Any]:
    """Verify a Google Identity Services ID token against Google's JWKS keys."""
    if not client_id:
        raise InvalidTokenError("Google OAuth client ID is not configured.")
    try:
        signing_key = _get_google_jwks_client().get_signing_key_from_jwt(id_token)
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=client_id,
            issuer=GOOGLE_ISSUERS,
        )
    except (PyJWTInvalidTokenError, PyJWKClientError) as exc:
        raise InvalidTokenError("Invalid or expired Google ID token.") from exc

    if claims.get("email_verified") is not True:
        raise InvalidTokenError("Google account email is not verified.")
    if not claims.get("sub") or not claims.get("email"):
        raise InvalidTokenError("Google ID token missing required identity claims.")
    return claims


def create_access_token(user: User) -> str:
    """Issue a short-lived JWT access token (15 minutes by default)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "agency_id": user.agency_id,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except PyJWTInvalidTokenError as exc:
        raise InvalidTokenError("Invalid or expired access token.") from exc

    if payload.get("type") != "access" or "sub" not in payload:
        raise InvalidTokenError("Invalid access token payload.")
    return payload


def hash_refresh_token(raw_token: str) -> str:
    """Hash a raw refresh token using SHA-256 before database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_refresh_token(
    db: Session,
    user: User,
    family_id: str | None = None,
) -> tuple[str, RefreshToken]:
    """Create and persist a new hashed refresh token."""
    settings = get_settings()
    raw_token = secrets.token_urlsafe(48)
    now = datetime.utcnow()
    record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_token),
        family_id=family_id or uuid.uuid4().hex,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        created_at=now,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return raw_token, record


def revoke_token_family(db: Session, family_id: str) -> None:
    """Revoke all tokens belonging to a refresh token family."""
    now = datetime.utcnow()
    (
        db.query(RefreshToken)
        .filter(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .update({"revoked_at": now})
    )
    db.commit()


def rotate_refresh_token(db: Session, raw_token: str) -> tuple[User, str, RefreshToken]:
    """
    Validate and rotate a refresh token.
    If a previously revoked token is presented again, revoke the entire token family.
    """
    token_hash = hash_refresh_token(raw_token)
    record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    if record is None:
        raise InvalidTokenError("Invalid refresh token.")

    if record.revoked_at is not None:
        revoke_token_family(db, str(record.family_id))
        raise TokenReuseError("Refresh token reuse detected; session family revoked.")

    now = datetime.utcnow()
    if record.expires_at <= now:
        setattr(record, "revoked_at", now)
        db.commit()
        raise InvalidTokenError("Refresh token expired.")

    user = db.query(User).filter(User.id == record.user_id).first()
    if user is None or not user.is_active:
        revoke_token_family(db, str(record.family_id))
        raise InvalidTokenError("User account is inactive.")

    new_raw, new_record = issue_refresh_token(db, user, family_id=str(record.family_id))
    setattr(record, "revoked_at", now)
    setattr(record, "replaced_by_id", new_record.id)
    db.commit()
    return user, new_raw, new_record


def revoke_refresh_token(db: Session, raw_token: str) -> None:
    """Revoke a single refresh token on logout."""
    token_hash = hash_refresh_token(raw_token)
    record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    if record is not None and record.revoked_at is None:
        record.revoked_at = datetime.utcnow()
        db.commit()
