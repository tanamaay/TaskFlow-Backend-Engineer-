from tests.conftest import auth_headers, register


def test_register_login_me(client):
    tokens = register(client, "alice@example.com")
    r = client.get("/api/v1/me", headers=auth_headers(tokens["access_token"]))
    assert r.status_code == 200
    assert r.json()["email"] == "alice@example.com"


def test_register_duplicate_email(client):
    register(client, "dup@example.com")
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "dup@example.com", "password": "password123"},
    )
    assert r.status_code == 409


def test_login_wrong_password(client):
    register(client, "bob@example.com")
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "wrong-password"},
    )
    assert r.status_code == 400


def test_refresh_token(client):
    tokens = register(client, "carol@example.com")
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    assert "access_token" in r.json()
