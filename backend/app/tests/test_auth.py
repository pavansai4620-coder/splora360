from app.core.security import hash_password, verify_password


def test_argon2_hashing():
    hashed = hash_password("SuperSecret123!")
    assert hashed.startswith("$argon2")
    assert verify_password("SuperSecret123!", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_register_login_and_rbac(client):
    # First user becomes admin
    r1 = client.post(
        "/api/v1/auth/register",
        json={"email": "admin@example.com", "full_name": "Admin User", "password": "Password123!"},
    )
    assert r1.status_code == 201, r1.text
    admin_data = r1.json()
    assert admin_data["user"]["role"] == "admin"
    admin_headers = {"Authorization": f"Bearer {admin_data['access_token']}"}

    # Second user is standard user
    r2 = client.post(
        "/api/v1/auth/register",
        json={"email": "user@example.com", "full_name": "Standard User", "password": "Password123!"},
    )
    assert r2.status_code == 201, r2.text
    user_data = r2.json()
    assert user_data["user"]["role"] == "user"
    user_headers = {"Authorization": f"Bearer {user_data['access_token']}"}

    # Login check
    r_login = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "Password123!"},
    )
    assert r_login.status_code == 200
    assert "access_token" in r_login.json()

    # Invalid login
    r_bad = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "WrongPassword!"},
    )
    assert r_bad.status_code == 401

    # RBAC: standard user denied admin endpoints
    assert client.get("/api/v1/admin/users", headers=user_headers).status_code == 403
    assert client.get("/api/v1/admin/users", headers=admin_headers).status_code == 200
