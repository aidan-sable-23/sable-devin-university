import sqlite3

import pytest

from app.db import get_db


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


def test_create_task_with_due_date(make_task):
    assert make_task(due_date="2030-06-01")["due_date"] == "2030-06-01"
    assert make_task()["due_date"] is None


def test_create_task_rejects_bad_due_date(client, project):
    datetimes = ("2030-06-01T10:00:00", "2030-06-01 10:00", "2030-06-01T00:00:00Z")
    other_iso_forms = ("20300601", "2030-W22-6", " 2030-06-01")
    for bad in ("2030-02-30", "next week", 1700000000, *datetimes, *other_iso_forms):
        res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "due_date": bad})
        assert res.status_code == 400, bad


def test_patch_sets_and_clears_due_date(client, make_task):
    task = make_task()
    res = client.patch(f"/api/tasks/{task['id']}", json={"due_date": "2031-01-15"})
    assert res.get_json()["due_date"] == "2031-01-15"
    res = client.patch(f"/api/tasks/{task['id']}", json={"due_date": None})
    assert res.get_json()["due_date"] is None


def test_list_tasks_filters_overdue(client, make_task):
    make_task("late", due_date="2000-01-01")
    make_task("later", due_date="2999-01-01")
    make_task("no date")
    done = make_task("late but done", due_date="2000-01-01")
    client.patch(f"/api/tasks/{done['id']}", json={"status": "done"})

    page = client.get("/api/tasks?overdue=true").get_json()
    assert [t["title"] for t in page["items"]] == ["late"]
    assert page["total"] == 1

    page = client.get("/api/tasks?overdue=false").get_json()
    assert [t["title"] for t in page["items"]] == ["later", "no date", "late but done"]
    assert page["total"] == 3


def test_list_tasks_rejects_bad_overdue(client):
    assert client.get("/api/tasks?overdue=maybe").status_code == 400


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


def test_search_titles_and_descriptions(client, make_task):
    make_task("Retry webhooks")
    make_task("Docs", description="Explain WEBHOOK signatures")
    make_task("Unrelated")
    page = client.get("/api/tasks?q=webhook").get_json()
    assert [t["title"] for t in page["items"]] == ["Retry webhooks", "Docs"]
    assert page["total"] == 2


def test_search_ignores_case(client, make_task):
    make_task("Café menu")
    make_task("Signage", description="Update the STRASSE signs")
    make_task("ÉLAN launch")
    make_task("Cafe\u0301 hours")  # "e" + combining accent
    cases = {
        "CAFÉ": ["Café menu", "Cafe\u0301 hours"],
        "café": ["Café menu", "Cafe\u0301 hours"],
        "straße": ["Signage"],
        "élan": ["ÉLAN launch"],
        "MENU": ["Café menu"],
    }
    for query, titles in cases.items():
        page = client.get("/api/tasks", query_string={"q": query}).get_json()
        assert [t["title"] for t in page["items"]] == titles, query
        assert page["total"] == len(titles), query


def test_search_treats_wildcards_literally(client, make_task):
    make_task("100% done")
    make_task("1000 rows")
    make_task("snake_case")
    make_task("snakecase")
    assert [t["title"] for t in client.get("/api/tasks?q=100%25").get_json()["items"]] == ["100% done"]
    assert [t["title"] for t in client.get("/api/tasks?q=_case").get_json()["items"]] == ["snake_case"]


def test_blank_search_returns_everything(client, make_task):
    make_task("a")
    make_task("b")
    assert client.get("/api/tasks?q=%20%20").get_json()["total"] == 2


def test_filters_combine(client, make_task):
    make_task("Fix login", tags=["backend"], due_date="2000-01-01")
    make_task("Fix logout", tags=["backend"], due_date="2999-01-01")
    make_task("Fix layout", tags=["frontend"], due_date="2000-01-01")
    page = client.get("/api/tasks?q=fix&tag=backend&overdue=true").get_json()
    assert [t["title"] for t in page["items"]] == ["Fix login"]
    assert page["total"] == 1


def test_tasks_report_overdue(client, make_task):
    late = make_task("late", due_date="2000-01-01")
    assert late["overdue"] is True
    assert make_task("later", due_date="2999-01-01")["overdue"] is False
    assert make_task("no date")["overdue"] is False
    done = client.patch(f"/api/tasks/{late['id']}", json={"status": "done"}).get_json()
    assert done["overdue"] is False


def test_database_only_stores_plain_dates(app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO projects (name) VALUES ('p')")
        for bad in ("2030-06-01 10:00:00", "2030-06-01T10:00", "tomorrow"):
            with pytest.raises(sqlite3.IntegrityError):
                db.execute("INSERT INTO tasks (project_id, title, due_date) VALUES (1, 'x', ?)", (bad,))
        db.execute("INSERT INTO tasks (project_id, title, due_date) VALUES (1, 'x', '2030-06-01')")
