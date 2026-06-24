"""Tests for /api/auth/* endpoints."""


def test_register_and_login(client):
    response = client.post("/api/auth/register", json={
        "username": "alice_test",
        "email": "alice_test@example.com",
        "password": "supersecret",
        "full_name": "Alice Test",
    })
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["username"] == "alice_test"
    assert "access_token" in body

    login_response = client.post(
        "/api/auth/login",
        data={"username": "alice_test", "password": "supersecret"},
    )
    assert login_response.status_code == 200
    assert "access_token" in login_response.json()


def test_login_wrong_password(client):
    client.post("/api/auth/register", json={
        "username": "bob_test",
        "email": "bob_test@example.com",
        "password": "correctpassword",
    })
    response = client.post(
        "/api/auth/login",
        data={"username": "bob_test", "password": "wrongpassword"},
    )
    assert response.status_code == 401


def test_duplicate_username_rejected(client):
    payload = {
        "username": "duplicate_user",
        "email": "dup1@example.com",
        "password": "password123",
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    payload["email"] = "dup2@example.com"
    second = client.post("/api/auth/register", json=payload)
    assert second.status_code == 400


def test_me_requires_auth(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_me_with_token(client, auth_headers):
    response = client.get("/api/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert "username" in response.json()
