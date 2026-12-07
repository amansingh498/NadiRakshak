from fastapi.testclient import TestClient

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
