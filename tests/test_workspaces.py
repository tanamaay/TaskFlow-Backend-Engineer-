from tests.conftest import auth_headers, register


def test_workspace_create_and_list(client):
    t = register(client, "owner@example.com")
    h = auth_headers(t["access_token"])
    r = client.post("/api/v1/workspaces", json={"name": "Eng", "description": "Team"}, headers=h)
    assert r.status_code == 201
    wid = r.json()["id"]
    r2 = client.get("/api/v1/workspaces", headers=h)
    assert r2.status_code == 200
    assert any(w["id"] == wid for w in r2.json())


def test_workspace_owner_update_vs_non_owner_forbidden(client):
    owner = register(client, "o1@example.com")
    other = register(client, "o2@example.com")
    h1 = auth_headers(owner["access_token"])
    h2 = auth_headers(other["access_token"])
    wid = client.post("/api/v1/workspaces", json={"name": "Sec"}, headers=h1).json()["id"]
    r = client.patch(
        f"/api/v1/workspaces/{wid}",
        json={"name": "Renamed"},
        headers=h2,
    )
    assert r.status_code == 403
