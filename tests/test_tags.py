def test_create_task_with_tags(make_task):
    task = make_task(tags=["  Backend ", "bug", "backend"])
    assert task["tags"] == ["backend", "bug"]


def test_task_without_tags_has_empty_list(client, make_task):
    task = make_task()
    assert task["tags"] == []
    assert client.get(f"/api/tasks/{task['id']}").get_json()["tags"] == []


def test_create_task_rejects_blank_tag(client, project):
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "tags": ["  "]})
    assert res.status_code == 400
    assert "errors" in res.get_json()


def test_create_task_rejects_long_tag(client, project):
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "tags": ["a" * 41]})
    assert res.status_code == 400


def test_patch_replaces_tags(client, make_task):
    task = make_task(tags=["a", "b"])
    res = client.patch(f"/api/tasks/{task['id']}", json={"tags": ["c"]})
    assert res.status_code == 200
    assert res.get_json()["tags"] == ["c"]


def test_patch_without_tags_keeps_them(client, make_task):
    task = make_task(tags=["a"])
    res = client.patch(f"/api/tasks/{task['id']}", json={"title": "renamed"})
    assert res.get_json()["tags"] == ["a"]


def test_patch_clears_tags(client, make_task):
    task = make_task(tags=["a"])
    res = client.patch(f"/api/tasks/{task['id']}", json={"tags": []})
    assert res.get_json()["tags"] == []


def test_list_tasks_filters_by_tag(client, make_task):
    make_task("one", tags=["frontend"])
    make_task("two", tags=["backend", "frontend"])
    make_task("three", tags=["backend"])
    page = client.get("/api/tasks?tag=Frontend").get_json()
    assert [t["title"] for t in page["items"]] == ["one", "two"]
    assert page["total"] == 2
    assert all("frontend" in t["tags"] for t in page["items"])


def test_list_tasks_tag_filter_combines_with_status(client, make_task):
    a = make_task("a", tags=["ops"])
    make_task("b", tags=["ops"])
    client.post(f"/api/tasks/{a['id']}/start")
    page = client.get("/api/tasks?tag=ops&status=in_progress").get_json()
    assert [t["title"] for t in page["items"]] == ["a"]
    assert page["total"] == 1


def test_list_tasks_unknown_tag_is_empty(client, make_task):
    make_task(tags=["ops"])
    page = client.get("/api/tasks?tag=nope").get_json()
    assert page["items"] == [] and page["total"] == 0
