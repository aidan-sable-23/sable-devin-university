from fastapi.testclient import TestClient

from tests.conftest import Json, MakeTask


def test_create_and_list_projects(client: TestClient) -> None:
    client.post("/api/projects", json={"name": "Zeta"})
    client.post("/api/projects", json={"name": "alpha"})
    names = [p["name"] for p in client.get("/api/projects").json()]
    assert names == ["alpha", "Zeta"]


def test_duplicate_project_name(client: TestClient, project: Json) -> None:
    res = client.post("/api/projects", json={"name": "Payments API"})
    assert res.status_code == 409
    assert "already exists" in res.json()["error"]


def test_project_rejects_unknown_fields(client: TestClient) -> None:
    res = client.post("/api/projects", json={"name": "x", "owner": "me"})
    assert res.status_code == 400


def test_project_counts(client: TestClient, project: Json, make_task: MakeTask) -> None:
    a = make_task("a")
    make_task("b")
    client.patch(f"/api/tasks/{a['id']}", json={"status": "done"})
    listed = client.get("/api/projects").json()[0]
    assert listed["task_count"] == 2
    assert listed["done_count"] == 1


def test_empty_project_counts_are_zero(client: TestClient, project: Json) -> None:
    listed = client.get("/api/projects").json()[0]
    assert (listed["task_count"], listed["done_count"]) == (0, 0)


def test_get_project_includes_summary(client: TestClient, project: Json, make_task: MakeTask) -> None:
    make_task()
    body = client.get(f"/api/projects/{project['id']}").json()
    assert body["name"] == "Payments API"
    assert body["summary"]["total"] == 1


def test_get_project_not_found(client: TestClient) -> None:
    assert client.get("/api/projects/99").status_code == 404


def test_list_members_hides_password_hashes(client: TestClient, other: TestClient) -> None:
    members = client.get("/api/members").json()
    assert [m["name"] for m in members] == ["Marcus", "Priya"]
    assert all(set(m) == {"id", "name", "email", "created_at"} for m in members)
