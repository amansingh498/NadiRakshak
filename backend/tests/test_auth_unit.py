from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.database import RefreshToken, User, UserRole
from app.permissions import ROLE_PERMISSIONS, has_permission
from app.services.auth import (
    InvalidTokenError,
    TokenReuseError,
    create_access_token,
    decode_access_token,
    hash_password,
    hash_refresh_token,
    issue_refresh_token,
    rotate_refresh_token,
    validate_password_policy,
    verify_google_id_token,
    verify_password,
)


def test_password_policy_rejects_weak_passwords() -> None:
    with pytest.raises(ValueError, match="at least 10 characters"):
        validate_password_policy("Short1A")
    with pytest.raises(ValueError, match="uppercase"):
        validate_password_policy("lowercase1234")
    with pytest.raises(ValueError, match="lowercase"):
        validate_password_policy("UPPERCASE1234")
    with pytest.raises(ValueError, match="digit"):
        validate_password_policy("NoDigitsHere!")

    validate_password_policy("ValidPass123!")


def test_argon2id_hash_and_verify() -> None:
    hashed = hash_password("StrongPass123!")
    assert hashed.startswith("$argon2id$")
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass123!", hashed) is False


def test_access_token_issue_decode_and_tamper(seed_base: dict) -> None:
    user: User = seed_base["users"]["citizen"]
    token = create_access_token(user)
    payload = decode_access_token(token)
    assert payload["sub"] == str(user.id)
    assert payload["role"] == UserRole.CITIZEN.value

    # Tampered signature
    tampered = token[:-4] + "XXXX"
    with pytest.raises(InvalidTokenError):
        decode_access_token(tampered)

    # Expired token
    settings = get_settings()
    expired_payload = {
        "sub": str(user.id),
        "role": user.role,
        "type": "access",
        "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
    }
    expired_token = jwt.encode(
        expired_payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(expired_token)


def test_refresh_token_rotation_and_reuse_detection(db: Session, seed_base: dict) -> None:
    user: User = seed_base["users"]["citizen"]
    raw_1, rec_1 = issue_refresh_token(db, user)
    assert rec_1.token_hash != raw_1
    assert rec_1.token_hash == hash_refresh_token(raw_1)

    # Rotate once -> succeeds
    rotated_user, raw_2, rec_2 = rotate_refresh_token(db, raw_1)
    assert rotated_user.id == user.id
    assert raw_2 != raw_1
    assert rec_2.family_id == rec_1.family_id

    # Reuse old raw_1 -> revokes entire family including rec_2
    with pytest.raises(TokenReuseError):
        rotate_refresh_token(db, raw_1)

    db.expire_all()
    refreshed_rec_2 = db.query(RefreshToken).filter(RefreshToken.id == rec_2.id).first()
    assert refreshed_rec_2 is not None
    assert refreshed_rec_2.revoked_at is not None


def test_permission_map_boundaries() -> None:
    assert has_permission("anonymous", "public:read") is True
    assert has_permission("anonymous", "incident:create") is False
    assert has_permission("citizen", "incident:create") is True
    assert has_permission("citizen", "incident:transition") is False
    assert has_permission("data_contributor", "measurement:bulk_upload") is True
    assert has_permission("officer", "incident:transition") is True
    assert has_permission("officer", "incident:assign") is False
    assert has_permission("officer", "incident:close") is False
    assert has_permission("supervisor", "incident:assign") is True
    assert has_permission("supervisor", "incident:close") is True
    assert has_permission("admin", "admin:users") is True
    assert set(ROLE_PERMISSIONS.keys()) == {
        "anonymous",
        "citizen",
        "data_contributor",
        "officer",
        "supervisor",
        "admin",
    }


def test_verify_google_id_token_rs256_and_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from cryptography.hazmat.primitives.asymmetric import rsa

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()

    class _FakeJWKClient:
        def get_signing_key_from_jwt(self, _token: str) -> SimpleNamespace:
            return SimpleNamespace(key=public_key)

    monkeypatch.setattr("app.services.auth._get_google_jwks_client", lambda: _FakeJWKClient())

    now = datetime.now(timezone.utc)
    valid_token = jwt.encode(
        {
            "sub": "google-sub-12345",
            "email": "River.Citizen@gmail.com",
            "email_verified": True,
            "name": "River Citizen",
            "aud": "test-google-client-id.apps.googleusercontent.com",
            "iss": "https://accounts.google.com",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        private_key,
        algorithm="RS256",
    )

    claims = verify_google_id_token(valid_token, "test-google-client-id.apps.googleusercontent.com")
    assert claims["sub"] == "google-sub-12345"
    assert claims["email"] == "River.Citizen@gmail.com"

    # Wrong audience must be rejected
    with pytest.raises(InvalidTokenError):
        verify_google_id_token(valid_token, "wrong-client-id")

    # Unverified email must be rejected
    unverified_token = jwt.encode(
        {
            "sub": "google-sub-12345",
            "email": "unverified@gmail.com",
            "email_verified": False,
            "aud": "test-google-client-id.apps.googleusercontent.com",
            "iss": "https://accounts.google.com",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        private_key,
        algorithm="RS256",
    )
    with pytest.raises(InvalidTokenError, match="not verified"):
        verify_google_id_token(unverified_token, "test-google-client-id.apps.googleusercontent.com")

    assert verify_password("AnyPass123!", None) is False
