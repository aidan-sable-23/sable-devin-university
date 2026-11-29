import csv
import io

PAST = "2000-01-01"
FUTURE = "2999-12-31"


def test_create_task_with_due_date(make_task):
    task = make_task(due_date="2030-06-15")
    assert task["due_date"] == "2030-06-15"


def test_due_date_is_optional(make_task):
    assert make_task()["due_date"] is None


def test_create_task_rejects_bad_due_date(client, project):
    for bad in ["15/06/2030", "2030-02-30", "tomorrow", 1893456000]:
        res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "due_date": bad})
        assert res.status_code == 400, bad
        assert "errors" in res.get_json()


def test_patch_sets_and_clears_due_date(client, make_task):
    task = make_task()
    res = client.patch(f"/api/tasks/{task['id']}", json={"due_date": FUTURE})
    assert res.get_json()["due_date"] == FUTURE
    res = client.patch(f"/api/tasks/{task['id']}", json={"due_date": None})
    assert res.get_json()["due_date"] is None


def test_patch_rejects_bad_due_date(client, make_task):
    task = make_task()
    assert client.patch(f"/api/tasks/{task['id']}", json={"due_date": "soon"}).status_code == 400


def test_list_tasks_filters_overdue(client, make_task):
    make_task("late", due_date=PAST)
    make_task("later", due_date=FUTURE)
    make_task("no date")
    done = make_task("late but done", due_date=PAST)
    client.patch(f"/api/tasks/{done['id']}", json={"status": "done"})

    page = client.get("/api/tasks?overdue=true").get_json()
    assert [t["title"] for t in page["items"]] == ["late"]
    assert page["total"] == 1

    page = client.get("/api/tasks?overdue=false").get_json()
    assert sorted(t["title"] for t in page["items"]) == ["late but done", "later", "no date"]
    assert page["total"] == 3


def test_list_tasks_rejects_bad_overdue(client):
    assert client.get("/api/tasks?overdue=maybe").status_code == 400


def test_export_includes_due_date(client, make_task):
    make_task("dated", due_date="2030-06-15")
    make_task("undated")
    res = client.get("/api/tasks/export.csv")
    rows = list(csv.DictReader(io.StringIO(res.get_data(as_text=True))))
    assert [r["due_date"] for r in rows] == ["2030-06-15", ""]
