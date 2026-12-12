import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.services.auth import InvalidTokenError
from tests.conftest import auth_headers


def test_register_login_refresh_me_and_logout_flow(client: TestClient) -> None:
    # Register citizen
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "newcitizen@test.local",
            "full_name": "New Citizen",
            "password": "StrongPass123!",
            "account_type": "citizen",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["is_approved"] is True

    # Duplicate email -> 409
    dup = client.post(
        "/api/auth/register",
        json={
            "email": "newcitizen@test.local",
            "full_name": "New Citizen",
            "password": "StrongPass123!",
        },
    )
    assert dup.status_code == 409

    # Weak password -> 400
    weak = client.post(
        "/api/auth/register",
        json={
            "email": "weak@test.local",
            "full_name": "Weak",
            "password": "lowercaseonly1",
        },
    )
    assert weak.status_code == 400

    # Login
    login = client.post(
        "/api/auth/login",
        json={"email": "newcitizen@test.local", "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    token1 = login.json()["access_token"]
    assert "refresh_token" in login.cookies

    # /me with access token
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token1}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "newcitizen@test.local"

    # Refresh rotates cookie and returns new access token
    old_cookie = login.cookies["refresh_token"]
    ref = client.post("/api/auth/refresh")
    assert ref.status_code == 200
    assert ref.json()["access_token"]
    new_cookie = ref.cookies["refresh_token"]
    assert new_cookie != old_cookie

    # Reuse old cookie -> 401 and revokes family
    client.cookies.set("refresh_token", old_cookie)
    reused = client.post("/api/auth/refresh")
    assert reused.status_code == 401

    # Logout clears cookie
    out = client.post("/api/auth/logout")
    assert out.status_code == 200
    assert out.json()["success"] is True

    # Refresh without cookie -> 401
    client.cookies.clear()
    no_cookie = client.post("/api/auth/refresh")
    assert no_cookie.status_code == 401


def test_admin_user_and_agency_management(client: TestClient, seed_base: dict) -> None:
    admin_hdrs = auth_headers(seed_base["users"]["admin"])

    # Create agency
    ag = client.post(
        "/api/admin/agencies",
        json={"name": "Jal Board", "code": "JB_NEW", "agency_type": "JAL_BOARD"},
        headers=admin_hdrs,
    )
    assert ag.status_code == 201
    agency_id = ag.json()["agency"]["id"]

    # List agencies
    ags = client.get("/api/admin/agencies", headers=admin_hdrs)
    assert ags.status_code == 200
    assert any(a["code"] == "JB_NEW" for a in ags.json())

    # Create officer under new agency
    usr = client.post(
        "/api/admin/users",
        json={
            "email": "jb_officer@test.local",
            "full_name": "JB Officer",
            "password": "StrongPass123!",
            "role": "officer",
            "agency_id": agency_id,
        },
        headers=admin_hdrs,
    )
    assert usr.status_code == 201
    user_id = usr.json()["user"]["id"]

    # Disable user -> login fails with 403
    upd = client.patch(
        f"/api/admin/users/{user_id}",
        json={"is_active": False},
        headers=admin_hdrs,
    )
    assert upd.status_code == 200
    assert upd.json()["user"]["is_active"] is False

    login_disabled = client.post(
        "/api/auth/login",
        json={"email": "jb_officer@test.local", "password": "StrongPass123!"},
    )
    assert login_disabled.status_code == 403


def test_google_auth_providers_signup_linking_and_contributor_approval(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Unconfigured by default -> 503 on /api/auth/google
    get_settings.cache_clear()
    prov_off = client.get("/api/auth/providers")
    assert prov_off.status_code == 200
    assert prov_off.json()["google_enabled"] is False

    unconfigured = client.post("/api/auth/google", json={"id_token": "x" * 20})
    assert unconfigured.status_code == 503

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "demo-google-client.apps.googleusercontent.com")
    get_settings.cache_clear()
    try:
        prov_on = client.get("/api/auth/providers")
        assert prov_on.status_code == 200
        assert prov_on.json() == {
            "google_enabled": True,
            "google_client_id": "demo-google-client.apps.googleusercontent.com",
        }

        def _fake_verify(id_token: str, client_id: str) -> dict:
            assert client_id == "demo-google-client.apps.googleusercontent.com"
            if id_token == "valid-citizen-token":
                return {
                    "sub": "g-sub-citizen-1",
                    "email": "GoogleCitizen@gmail.com",
                    "email_verified": True,
                    "name": "Google Citizen",
                }
            if id_token == "valid-contrib-token":
                return {
                    "sub": "g-sub-contrib-1",
                    "email": "LabUser@gmail.com",
                    "email_verified": True,
                    "name": "Lab Contributor",
                }
            raise InvalidTokenError("Invalid or expired Google ID token.")

        monkeypatch.setattr("app.routers.auth.verify_google_id_token", _fake_verify)

        # New citizen Google sign-up -> auto-approved with access token + refresh cookie
        res = client.post(
            "/api/auth/google",
            json={"id_token": "valid-citizen-token", "account_type": "citizen"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["pending_approval"] is False
        assert body["user"]["email"] == "googlecitizen@gmail.com"
        assert body["user"]["role"] == "citizen"
        assert body["user"]["auth_provider"] == "google"
        assert "refresh_token" in res.cookies

        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
        assert me.status_code == 200
        assert me.json()["user"]["email"] == "googlecitizen@gmail.com"

        # Password login against Google-only account returns clean 401 (no crash)
        pw_attempt = client.post(
            "/api/auth/login",
            json={"email": "googlecitizen@gmail.com", "password": "SomePassword123!"},
        )
        assert pw_attempt.status_code == 401

        # New data_contributor Google sign-up -> pending admin approval without issuing session
        contrib = client.post(
            "/api/auth/google",
            json={
                "id_token": "valid-contrib-token",
                "account_type": "data_contributor",
                "organization": "Clean Water Lab",
            },
        )
        assert contrib.status_code == 200
        assert contrib.json()["pending_approval"] is True
        assert contrib.json()["user"]["is_approved"] is False

        # Subsequent login attempt before approval -> 403
        blocked = client.post("/api/auth/google", json={"id_token": "valid-contrib-token"})
        assert blocked.status_code == 403

        # Invalid Google ID token -> 401
        invalid = client.post("/api/auth/google", json={"id_token": "bad-google-token-value"})
        assert invalid.status_code == 401
    finally:
        get_settings.cache_clear()
