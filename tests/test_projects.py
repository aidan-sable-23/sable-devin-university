from flask.testing import FlaskClient

from tests.conftest import Json, MakeTask


def test_create_and_list_projects(client: FlaskClient) -> None:
    client.post("/api/projects", json={"name": "Zeta"})
    client.post("/api/projects", json={"name": "alpha"})
    names = [p["name"] for p in client.get("/api/projects").get_json()]
    assert names == ["alpha", "Zeta"]


def test_duplicate_project_name(client: FlaskClient, project: Json) -> None:
    res = client.post("/api/projects", json={"name": "Payments API"})
    assert res.status_code == 409
    assert "already exists" in res.get_json()["error"]


def test_project_rejects_unknown_fields(client: FlaskClient) -> None:
    res = client.post("/api/projects", json={"name": "x", "owner": "me"})
    assert res.status_code == 400


def test_project_counts(client: FlaskClient, project: Json, make_task: MakeTask) -> None:
    a = make_task("a")
    make_task("b")
    client.patch(f"/api/tasks/{a['id']}", json={"status": "done"})
    listed = client.get("/api/projects").get_json()[0]
    assert listed["task_count"] == 2
    assert listed["done_count"] == 1


def test_empty_project_counts_are_zero(client: FlaskClient, project: Json) -> None:
    listed = client.get("/api/projects").get_json()[0]
    assert (listed["task_count"], listed["done_count"]) == (0, 0)


def test_get_project_includes_summary(client: FlaskClient, project: Json, make_task: MakeTask) -> None:
    make_task()
    body = client.get(f"/api/projects/{project['id']}").get_json()
    assert body["name"] == "Payments API"
    assert body["summary"]["total"] == 1


def test_get_project_not_found(client: FlaskClient) -> None:
    assert client.get("/api/projects/99").status_code == 404


def test_list_members_hides_password_hashes(client: FlaskClient, other: FlaskClient) -> None:
    members = client.get("/api/members").get_json()
    assert [m["name"] for m in members] == ["Marcus", "Priya"]
    assert all(set(m) == {"id", "name", "email", "created_at"} for m in members)
