"""Tags: normalization, editing, the case-insensitive tag filter and GET /api/tags."""


def test_create_task_normalizes_tags(make_task):
    task = make_task(tags=["  Backend ", "urgent", "backend", "on  call"])
    assert task["tags"] == ["backend", "on call", "urgent"]
    assert make_task()["tags"] == []


def test_create_task_rejects_bad_tags(client, project):
    for bad in ([""], ["x" * 31], [f"t{i}" for i in range(11)], "backend"):
        res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "tags": bad})
        assert res.status_code == 400, bad


def test_patch_replaces_and_clears_tags(client, make_task):
    task = make_task(tags=["a", "b"])
    res = client.patch(f"/api/tasks/{task['id']}", json={"tags": ["c"]})
    assert res.get_json()["tags"] == ["c"]
    res = client.patch(f"/api/tasks/{task['id']}", json={"title": "renamed"})
    assert res.get_json()["tags"] == ["c"]
    res = client.patch(f"/api/tasks/{task['id']}", json={"tags": []})
    assert res.get_json()["tags"] == []


def test_list_tasks_filters_by_tag(client, make_task):
    make_task("a", tags=["backend", "urgent"])
    make_task("b", tags=["frontend"])
    make_task("c", tags=["backend"])
    page = client.get("/api/tasks?tag=Backend").get_json()
    assert [t["title"] for t in page["items"]] == ["a", "c"]
    assert page["items"][0]["tags"] == ["backend", "urgent"]
    assert page["total"] == 2


def test_tag_filter_is_case_insensitive(client, make_task):
    make_task("a", tags=["Backend"])
    make_task("b", tags=["BACKEND"])
    make_task("c", tags=["Café"])
    make_task("d", tags=["Cafe\u0301"])  # "e" + combining accent
    for query in ("backend", "BACKEND", "BaCkEnD", " Backend "):
        assert client.get("/api/tasks", query_string={"tag": query}).get_json()["total"] == 2, query
    for query in ("café", "CAFÉ", "Cafe\u0301"):
        assert client.get("/api/tasks", query_string={"tag": query}).get_json()["total"] == 2, query
    assert [t["tag"] for t in client.get("/api/tags").get_json()] == ["backend", "café"]


def test_list_tags(client, make_task):
    make_task("a", tags=["backend", "urgent"])
    make_task("b", tags=["backend"])
    other = client.post("/api/projects", json={"name": "Other"}).get_json()
    client.post("/api/tasks", json={"project_id": other["id"], "title": "c", "tags": ["design"]})

    assert client.get("/api/tags").get_json() == [
        {"tag": "backend", "task_count": 2},
        {"tag": "design", "task_count": 1},
        {"tag": "urgent", "task_count": 1},
    ]
    assert [t["tag"] for t in client.get(f"/api/tags?project_id={other['id']}").get_json()] == ["design"]
