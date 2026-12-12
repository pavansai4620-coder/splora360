def test_project_crud_and_ownership_isolation(client, monkeypatch):
    # Bypass live DNS resolution in offline unit test
    monkeypatch.setattr(
        "app.api.routes.projects.validate_public_url",
        lambda url, resolve_dns=True: ("https://example.com/", "example.com"),
    )

    u1 = client.post(
        "/api/v1/auth/register",
        json={"email": "owner1@example.com", "full_name": "Owner One", "password": "Password123!"},
    ).json()
    u2 = client.post(
        "/api/v1/auth/register",
        json={"email": "owner2@example.com", "full_name": "Owner Two", "password": "Password123!"},
    ).json()

    # Use user 2 (non-admin) as project creator so admin bypass doesn't interfere
    h_u2 = {"Authorization": f"Bearer {u2['access_token']}"}

    # Register a 3rd regular user
    u3 = client.post(
        "/api/v1/auth/register",
        json={"email": "other@example.com", "full_name": "Other User", "password": "Password123!"},
    ).json()
    h_u3 = {"Authorization": f"Bearer {u3['access_token']}"}

    create_resp = client.post(
        "/api/v1/projects",
        headers=h_u2,
        json={"name": "Example Site", "base_url": "https://example.com", "max_pages": 25},
    )
    assert create_resp.status_code == 201
    pid = create_resp.json()["id"]

    # Owner can view overview & update
    ov = client.get(f"/api/v1/projects/{pid}/overview", headers=h_u2)
    assert ov.status_code == 200
    assert ov.json()["metrics"]["domain_authority"]["provenance"] == "unavailable"
    assert ov.json()["metrics"]["domain_authority"]["value"] is None

    # Another non-admin user is forbidden
    assert client.get(f"/api/v1/projects/{pid}", headers=h_u3).status_code == 403
    assert client.delete(f"/api/v1/projects/{pid}", headers=h_u3).status_code == 403

    # Owner deletes
    assert client.delete(f"/api/v1/projects/{pid}", headers=h_u2).status_code == 204
