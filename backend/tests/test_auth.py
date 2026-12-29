from __future__ import annotations

from tests.conftest import auth_headers, register_user


def test_register_login_me_and_password_hash(client, db_session):
    token, user = register_user(client, "maya@example.com", "SecurePass99!", "Maya Lin")
    assert user["email"] == "maya@example.com"
    assert "password_hash" not in user

    # Verify DB does not store plaintext password
    from app.models.user import User

    db_user = db_session.get(User, user["id"])
    assert db_user is not None
    assert db_user.password_hash != "SecurePass99!"
    assert db_user.password_hash.startswith("$argon2")

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"email": "maya@example.com", "full_name": "Dup", "password": "AnotherPassword1!"},
    )
    assert dup.status_code == 409

    # Login succeeds & wrong password fails
    bad = client.post("/api/auth/login", json={"email": "maya@example.com", "password": "wrong"})
    assert bad.status_code == 401

    ok = client.post("/api/auth/login", json={"email": "maya@example.com", "password": "SecurePass99!"})
    assert ok.status_code == 200
    assert ok.json()["access_token"]

    me = client.get("/api/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["full_name"] == "Maya Lin"


def test_forgot_and_reset_password_flow(client):
    register_user(client, "reset@example.com", "OldPass123!")
    forgot = client.post("/api/auth/forgot-password", json={"email": "reset@example.com"})
    assert forgot.status_code == 200
    preview_token = forgot.json()["reset_token_preview"]
    assert preview_token

    reset = client.post(
        "/api/auth/reset-password",
        json={"token": preview_token, "new_password": "NewStrongPass456!"},
    )
    assert reset.status_code == 200

    # Token cannot be reused
    reuse = client.post(
        "/api/auth/reset-password",
        json={"token": preview_token, "new_password": "ThirdPassword789!"},
    )
    assert reuse.status_code == 400

    # Old password fails, new works
    assert client.post("/api/auth/login", json={"email": "reset@example.com", "password": "OldPass123!"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "reset@example.com", "password": "NewStrongPass456!"}).status_code == 200


def test_preferences_export_and_delete_account(client):
    token, _ = register_user(client, "privacy@example.com", "PrivacyPass123!")
    patch = client.patch(
        "/api/auth/preferences",
        headers=auth_headers(token),
        json={"theme": "light", "default_target_percentage": 85, "alarm_sound": "horizon_bell"},
    )
    assert patch.status_code == 200
    assert patch.json()["theme"] == "light"
    assert patch.json()["default_target_percentage"] == 85

    export = client.get("/api/auth/export-data", headers=auth_headers(token))
    assert export.status_code == 200
    assert export.json()["user"]["email"] == "privacy@example.com"

    deleted = client.delete("/api/auth/account", headers=auth_headers(token))
    assert deleted.status_code == 200
    assert client.get("/api/auth/me", headers=auth_headers(token)).status_code == 401
