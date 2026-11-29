def test_create_task_with_tags_normalizes_them(make_task):
    task = make_task(tags=["  Backend ", "backend", "API", "release  notes"])
    assert task["tags"] == ["api", "backend", "release notes"]


def test_tags_default_to_empty(make_task):
    assert make_task()["tags"] == []


def test_invalid_tags_are_rejected(client, project):
    for tags in (["a,b"], [""], ["x" * 31], [f"t{i}" for i in range(11)]):
        res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "tags": tags})
        assert res.status_code == 400, tags


def test_filter_by_tag(client, make_task):
    make_task("a", tags=["backend"])
    make_task("b", tags=["frontend"])
    make_task("c", tags=["backend", "frontend"])
    page = client.get("/api/tasks?tag=Backend").get_json()
    assert [t["title"] for t in page["items"]] == ["a", "c"]
    assert page["total"] == 2


def test_patch_replaces_tags(client, make_task):
    task = make_task(tags=["one", "two"])
    updated = client.patch(f"/api/tasks/{task['id']}", json={"tags": ["three"]}).get_json()
    assert updated["tags"] == ["three"]
    assert [t["name"] for t in client.get("/api/tags").get_json()] == ["three"]


def test_list_tags_with_counts(client, project, make_task):
    other = client.post("/api/projects", json={"name": "Other"}).get_json()
    make_task("a", tags=["backend", "urgent"])
    make_task("b", tags=["backend"])
    client.post("/api/tasks", json={"project_id": other["id"], "title": "c", "tags": ["design"]})

    everywhere = client.get("/api/tags").get_json()
    assert [(t["name"], t["task_count"]) for t in everywhere] == [("backend", 2), ("design", 1), ("urgent", 1)]
    in_project = client.get(f"/api/tags?project_id={project['id']}").get_json()
    assert [t["name"] for t in in_project] == ["backend", "urgent"]


def test_rename_tag(client, make_task):
    task = make_task(tags=["bakend"])
    tag = client.get("/api/tags").get_json()[0]
    res = client.patch(f"/api/tags/{tag['id']}", json={"name": " Backend "})
    assert res.status_code == 200
    assert res.get_json() == {"id": tag["id"], "name": "backend"}
    assert client.get(f"/api/tasks/{task['id']}").get_json()["tags"] == ["backend"]


def test_rename_tag_conflict(client, make_task):
    make_task(tags=["backend", "frontend"])
    tags = {t["name"]: t["id"] for t in client.get("/api/tags").get_json()}
    res = client.patch(f"/api/tags/{tags['frontend']}", json={"name": "backend"})
    assert res.status_code == 409


def test_rename_tag_validation_and_missing(client, make_task):
    make_task(tags=["backend"])
    tag_id = client.get("/api/tags").get_json()[0]["id"]
    assert client.patch(f"/api/tags/{tag_id}", json={"name": "a,b"}).status_code == 400
    assert client.patch("/api/tags/999", json={"name": "x"}).status_code == 404
