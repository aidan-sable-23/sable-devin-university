def test_create_and_list_projects(client):
    client.post("/api/projects", json={"name": "Zeta"})
    client.post("/api/projects", json={"name": "alpha"})
    names = [p["name"] for p in client.get("/api/projects").get_json()]
    assert names == ["alpha", "Zeta"]


def test_duplicate_project_name(client, project):
    res = client.post("/api/projects", json={"name": "Payments API"})
    assert res.status_code == 409


def test_project_rejects_unknown_fields(client):
    res = client.post("/api/projects", json={"name": "x", "owner": "me"})
    assert res.status_code == 400


def test_project_counts(client, project, make_task):
    a = make_task("a")
    make_task("b")
    client.post(f"/api/tasks/{a['id']}/start")
    listed = client.get("/api/projects").get_json()[0]
    assert listed["task_count"] == 2
    assert listed["done_count"] == 0


def test_member_email_is_unique(client, member):
    res = client.post("/api/members", json={"name": "P", "email": "PRIYA@example.com"})
    assert res.status_code == 409


def test_member_email_is_validated(client):
    res = client.post("/api/members", json={"name": "P", "email": "not-an-email"})
    assert res.status_code == 400
