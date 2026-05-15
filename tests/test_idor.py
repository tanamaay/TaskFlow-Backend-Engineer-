from tests.conftest import auth_headers, register


def test_idor_workspace_detail_forbidden(client):
    a = register(client, "idor-a@example.com")
    b = register(client, "idor-b@example.com")
    ha = auth_headers(a["access_token"])
    hb = auth_headers(b["access_token"])
    wid = client.post("/api/v1/workspaces", json={"name": "Private"}, headers=ha).json()["id"]
    r = client.get(f"/api/v1/workspaces/{wid}", headers=hb)
    assert r.status_code == 403


def test_idor_task_detail_forbidden(client):
    a = register(client, "idor-a2@example.com")
    b = register(client, "idor-b2@example.com")
    ha = auth_headers(a["access_token"])
    hb = auth_headers(b["access_token"])
    wid = client.post("/api/v1/workspaces", json={"name": "W2"}, headers=ha).json()["id"]
    tid = client.post(
        f"/api/v1/workspaces/{wid}/tasks",
        json={"title": "Secret task", "priority": "low"},
        headers=ha,
    ).json()["id"]
    r = client.get(f"/api/v1/workspaces/{wid}/tasks/{tid}", headers=hb)
    assert r.status_code == 403
