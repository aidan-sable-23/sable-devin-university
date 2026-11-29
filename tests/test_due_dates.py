"""Due dates: validation, the overdue flag and filter, and the CSV column."""
import csv
import io
import sqlite3

import pytest

from app.db import get_db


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


def test_database_only_stores_plain_dates(app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO projects (name) VALUES ('p')")
        for bad in ("2030-06-01 10:00:00", "2030-06-01T10:00", "tomorrow"):
            with pytest.raises(sqlite3.IntegrityError):
                db.execute("INSERT INTO tasks (project_id, title, due_date) VALUES (1, 'x', ?)", (bad,))
        db.execute("INSERT INTO tasks (project_id, title, due_date) VALUES (1, 'x', '2030-06-01')")


def test_tasks_report_overdue(client, make_task):
    late = make_task("late", due_date="2000-01-01")
    assert late["overdue"] is True
    assert make_task("later", due_date="2999-01-01")["overdue"] is False
    assert make_task("no date")["overdue"] is False
    done = client.patch(f"/api/tasks/{late['id']}", json={"status": "done"}).get_json()
    assert done["overdue"] is False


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


def test_export_includes_due_date(client, make_task):
    make_task("dated", due_date="2030-06-01")
    make_task("undated")
    res = client.get("/api/tasks/export.csv")
    rows = list(csv.DictReader(io.StringIO(res.get_data(as_text=True))))
    assert [(r["title"], r["due_date"]) for r in rows] == [("dated", "2030-06-01"), ("undated", "")]
