import pytest


def titles(page):
    return [t["title"] for t in page["items"]]


def test_tags_default_to_empty(make_task):
    assert make_task()["tags"] == []


def test_tags_are_trimmed_and_deduplicated(make_task):
    task = make_task(tags=["  backend ", "Backend", "BACKEND", "docs"])
    assert task["tags"] == ["backend", "docs"]


def test_tags_ignore_accents_and_case(client, make_task):
    a = make_task("a", tags=["Café"])
    b = make_task("b", tags=["CAFE"])
    c = make_task("c", tags=["cafe\u0301"])
    assert a["tags"] == b["tags"] == c["tags"] == ["Café"]
    for tag in ("cafe", "CAFÉ", "café"):
        page = client.get("/api/tasks", query_string={"tag": tag}).get_json()
        assert titles(page) == ["a", "b", "c"]
    assert client.get("/api/tags").get_json() == [{"name": "Café", "task_count": 3}]


def test_tag_case_folding_beyond_ascii(client, make_task):
    make_task("a", tags=["Straße"])
    make_task("b", tags=["ΣΟΦΙΑ"])
    assert titles(client.get("/api/tasks", query_string={"tag": "STRASSE"}).get_json()) == ["a"]
    assert titles(client.get("/api/tasks", query_string={"tag": "σοφια"}).get_json()) == ["b"]


def test_meaningful_marks_in_other_scripts_are_kept(make_task):
    task = make_task(tags=["か", "が"])
    assert task["tags"] == ["か", "が"]


def test_at_most_ten_tags(client, project, make_task):
    assert len(make_task(tags=[f"t{i}" for i in range(10)])["tags"]) == 10
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "tags": [f"t{i}" for i in range(11)]})
    assert res.status_code == 400


def test_duplicates_do_not_count_toward_the_limit(make_task):
    tags = [f"t{i}" for i in range(10)] + ["T0", " t1 "]
    assert len(make_task(tags=tags)["tags"]) == 10


@pytest.mark.parametrize("tags", [[""], ["   "], ["x" * 51], [1], "backend", [None]])
def test_invalid_tags(client, project, tags):
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "tags": tags})
    assert res.status_code == 400


def test_patch_replaces_tags(client, make_task):
    task = make_task(tags=["a", "b"])
    res = client.patch(f"/api/tasks/{task['id']}", json={"tags": ["c"]})
    assert res.get_json()["tags"] == ["c"]
    res = client.patch(f"/api/tasks/{task['id']}", json={"title": "renamed"})
    assert res.get_json()["tags"] == ["c"]
    res = client.patch(f"/api/tasks/{task['id']}", json={"tags": []})
    assert res.get_json()["tags"] == []


def test_patch_rejects_too_many_tags(client, make_task):
    task = make_task()
    res = client.patch(f"/api/tasks/{task['id']}", json={"tags": [str(i) for i in range(11)]})
    assert res.status_code == 400


def test_tag_filter(client, make_task):
    make_task("a", tags=["backend"])
    make_task("b", tags=["frontend"])
    make_task("c", tags=["Backend", "frontend"])
    page = client.get("/api/tasks?tag=BACKEND").get_json()
    assert titles(page) == ["a", "c"]
    assert page["total"] == 2
    assert client.get("/api/tasks?tag=nope").get_json()["total"] == 0


def test_tag_filter_combines_with_status(client, make_task):
    a = make_task("a", tags=["x"])
    make_task("b", tags=["x"])
    client.post(f"/api/tasks/{a['id']}/start")
    page = client.get("/api/tasks?tag=x&status=todo").get_json()
    assert titles(page) == ["b"]


def test_tag_list(client, make_task):
    make_task("a", tags=["zeta", "Alpha"])
    make_task("b", tags=["alpha"])
    assert client.get("/api/tags").get_json() == [
        {"name": "Alpha", "task_count": 2},
        {"name": "zeta", "task_count": 1},
    ]


def test_tag_list_by_project(client, make_task):
    make_task("a", tags=["mine"])
    other = client.post("/api/projects", json={"name": "Other"}).get_json()
    client.post("/api/tasks", json={"project_id": other["id"], "title": "o", "tags": ["theirs"]})
    assert [t["name"] for t in client.get(f"/api/tags?project_id={other['id']}").get_json()] == ["theirs"]
    assert [t["name"] for t in client.get("/api/tags").get_json()] == ["mine", "theirs"]


def test_unused_tags_drop_out_of_the_list(client, make_task):
    task = make_task(tags=["Old"])
    client.patch(f"/api/tasks/{task['id']}", json={"tags": []})
    assert client.get("/api/tags").get_json() == []
    client.patch(f"/api/tasks/{task['id']}", json={"tags": ["OLD"]})
    assert client.get("/api/tags").get_json() == [{"name": "OLD", "task_count": 1}]
