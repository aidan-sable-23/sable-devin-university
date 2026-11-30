import csv
import io
from datetime import date

import pytest

from app.services import tasks as task_service

pytestmark = pytest.mark.due_dates

TODAY = date(2026, 3, 10)


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(task_service, "today", lambda: TODAY)


def test_create_task_with_due_date(make_task):
    task = make_task(due_date="2026-03-20")
    assert task["due_date"] == "2026-03-20"
    assert task["overdue"] is False
    assert task["due_soon"] is False


def test_due_date_defaults_to_none(make_task):
    task = make_task()
    assert task["due_date"] is None
    assert task["overdue"] is False and task["due_soon"] is False


@pytest.mark.parametrize(
    "value",
    ["next week", "2026-03-10T12:00:00", "2026-03-10 09:30", "2026-03-10T00:00:00Z", 1773100800, "1773100800", "2026-3-1", "2026-02-30"],
)
def test_due_date_must_be_a_plain_date(client, project, make_task, value):
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "due_date": value})
    assert res.status_code == 400, value
    task = make_task()
    assert client.patch(f"/api/tasks/{task['id']}", json={"due_date": value}).status_code == 400


def test_database_only_stores_plain_dates(app):
    import sqlite3

    from app.db import get_db

    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO projects (name) VALUES ('p')")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO tasks (project_id, title, due_date) VALUES (1, 't', '2026-03-10 12:00:00')")


@pytest.mark.parametrize(
    "due, overdue, due_soon",
    [
        ("2026-03-09", True, False),
        ("2026-03-10", False, True),
        ("2026-03-13", False, True),
        ("2026-03-14", False, False),
    ],
)
def test_due_flags(make_task, due, overdue, due_soon):
    task = make_task(due_date=due)
    assert (task["overdue"], task["due_soon"]) == (overdue, due_soon)


def test_done_tasks_are_never_overdue(client, make_task):
    task = make_task(due_date="2026-03-01")
    done = client.patch(f"/api/tasks/{task['id']}", json={"status": "done"}).get_json()
    assert done["overdue"] is False


def test_overdue_filter(client, make_task):
    make_task("late", due_date="2026-03-01")
    make_task("soon", due_date="2026-03-11")
    make_task("undated")
    finished = make_task("late but done", due_date="2026-03-02")
    client.patch(f"/api/tasks/{finished['id']}", json={"status": "done"})
    page = client.get("/api/tasks?overdue=true").get_json()
    assert [t["title"] for t in page["items"]] == ["late"]
    assert page["total"] == 1


def test_patch_due_date_and_clear_it(client, make_task):
    task = make_task()
    assert client.patch(f"/api/tasks/{task['id']}", json={"due_date": "2026-04-01"}).get_json()["due_date"] == "2026-04-01"
    assert client.patch(f"/api/tasks/{task['id']}", json={"due_date": None}).get_json()["due_date"] is None


def test_sort_by_due_date_puts_undated_last(client, make_task):
    make_task("undated")
    make_task("later", due_date="2026-05-01")
    make_task("sooner", due_date="2026-04-01")
    ascending = [t["title"] for t in client.get("/api/tasks?sort=due_date").get_json()["items"]]
    descending = [t["title"] for t in client.get("/api/tasks?sort=-due_date").get_json()["items"]]
    assert ascending == ["sooner", "later", "undated"]
    assert descending == ["later", "sooner", "undated"]


def test_export_includes_due_date(client, make_task):
    make_task("dated", due_date="2026-06-01")
    make_task("undated")
    exported = list(csv.DictReader(io.StringIO(client.get("/api/tasks/export.csv").get_data(as_text=True))))
    assert [(r["title"], r["due_date"]) for r in exported] == [("dated", "2026-06-01"), ("undated", "")]
