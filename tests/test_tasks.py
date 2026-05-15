from tests.conftest import auth_headers, register


def _create_workspace_and_task(client):
    owner = register(client, "towner@example.com")
    h = auth_headers(owner["access_token"])
    wid = client.post("/api/v1/workspaces", json={"name": "W"}, headers=h).json()["id"]
    tid = client.post(
        f"/api/v1/workspaces/{wid}/tasks",
        json={"title": "Do thing", "priority": "medium"},
        headers=h,
    ).json()["id"]
    return wid, tid, h


def test_task_status_workflow(client):
    wid, tid, h = _create_workspace_and_task(client)
    assert (
        client.post(
            f"/api/v1/workspaces/{wid}/tasks/{tid}/status",
            json={"status": "in_progress"},
            headers=h,
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/workspaces/{wid}/tasks/{tid}/status",
            json={"status": "review"},
            headers=h,
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/workspaces/{wid}/tasks/{tid}/status",
            json={"status": "done"},
            headers=h,
        ).status_code
        == 200
    )
    bad = client.post(
        f"/api/v1/workspaces/{wid}/tasks/{tid}/status",
        json={"status": "in_progress"},
        headers=h,
    )
    assert bad.status_code == 400


def test_task_invalid_skip_status(client):
    wid, tid, h = _create_workspace_and_task(client)
    r = client.post(
        f"/api/v1/workspaces/{wid}/tasks/{tid}/status",
        json={"status": "done"},
        headers=h,
    )
    assert r.status_code == 400
