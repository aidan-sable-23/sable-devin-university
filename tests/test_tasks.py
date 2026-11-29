def test_create_task(client, project):
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "  Write the runbook  "})
    assert res.status_code == 201
    task = res.get_json()
    assert task["title"] == "Write the runbook"
    assert task["status"] == "todo"
    assert task["priority"] == "medium"


def test_create_task_rejects_unknown_priority(client, project):
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "priority": "urgent"})
    assert res.status_code == 400


def test_create_task_unknown_project(client):
    res = client.post("/api/tasks", json={"project_id": 999, "title": "x"})
    assert res.status_code == 404


def test_create_task_with_assignee(client, make_task, member):
    task = make_task(assignee_id=member["id"])
    assert task["assignee_id"] == member["id"]


def test_get_task_not_found(client):
    assert client.get("/api/tasks/42").status_code == 404


def test_start_task(client, make_task):
    task = make_task()
    res = client.post(f"/api/tasks/{task['id']}/start")
    assert res.get_json()["status"] == "in_progress"


def test_list_tasks_filters_by_status(client, make_task):
    a = make_task("a")
    make_task("b")
    client.post(f"/api/tasks/{a['id']}/start")
    page = client.get("/api/tasks?status=in_progress").get_json()
    assert [t["title"] for t in page["items"]] == ["a"]
    assert page["total"] == 1


def test_list_tasks_sorts_by_priority(client, make_task):
    make_task("low one", priority="low")
    make_task("high one", priority="high")
    page = client.get("/api/tasks?sort=priority").get_json()
    assert page["items"][0]["title"] == "high one"


def test_list_tasks_rejects_bad_sort(client):
    assert client.get("/api/tasks?sort=drop_table").status_code == 400


def test_list_tasks_respects_limit(client, make_task):
    for i in range(5):
        make_task(f"task {i}")
    page = client.get("/api/tasks?limit=2").get_json()
    assert len(page["items"]) == 2
    assert page["total"] == 5


def test_list_tasks_offset(client, make_task):
    for i in range(3):
        make_task(f"task {i}")
    page = client.get("/api/tasks?offset=2").get_json()
    assert [t["title"] for t in page["items"]] == ["task 2"]


def test_search_matches_title_and_description(client, make_task):
    make_task("Fix login bug")
    make_task("Write docs", description="Explain the LOGIN flow")
    make_task("Unrelated")
    page = client.get("/api/tasks?q=login").get_json()
    assert sorted(t["title"] for t in page["items"]) == ["Fix login bug", "Write docs"]
    assert page["total"] == 2


def test_search_combines_with_filters(client, make_task):
    a = make_task("deploy api")
    make_task("deploy ui")
    client.post(f"/api/tasks/{a['id']}/start")
    page = client.get("/api/tasks?q=deploy&status=in_progress").get_json()
    assert [t["title"] for t in page["items"]] == ["deploy api"]
    assert page["total"] == 1


def test_search_treats_wildcards_literally(client, make_task):
    make_task("100% done")
    make_task("1000 rows")
    make_task("snake_case")
    make_task("snakeXcase")
    assert [t["title"] for t in client.get("/api/tasks?q=100%25").get_json()["items"]] == ["100% done"]
    assert [t["title"] for t in client.get("/api/tasks?q=_case").get_json()["items"]] == ["snake_case"]


def test_search_blank_query_returns_all(client, make_task):
    make_task("a")
    make_task("b")
    assert client.get("/api/tasks?q=%20").get_json()["total"] == 2


def test_search_rejects_overlong_query(client):
    assert client.get("/api/tasks?q=" + "x" * 201).status_code == 400
