import csv
import io

import pytest

from app.services import tasks as task_service

TODAY = "2026-06-15"


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(task_service, "today", lambda: TODAY)


def titles(page):
    return [t["title"] for t in page["items"]]


def test_due_date_is_optional(make_task):
    task = make_task()
    assert task["due_date"] is None
    assert task["overdue"] is False


def test_create_task_with_due_date(make_task):
    task = make_task(due_date="2026-07-01")
    assert task["due_date"] == "2026-07-01"


@pytest.mark.parametrize(
    "value",
    [
        "2026-7-1",
        "2026-07-01T09:00",
        "2026-07-01 09:00:00",
        "20260701",
        "2026-02-30",
        "2026-13-01",
        "",
        "٢٠٢٦-٠٧-٠١",
        1782864000,
        "07/01/2026",
    ],
)
def test_due_date_must_be_a_plain_calendar_date(client, project, value):
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "due_date": value})
    assert res.status_code == 400
    assert res.get_json()["errors"][0]["loc"] == ["due_date"]


def test_leap_day_is_accepted(make_task):
    assert make_task(due_date="2028-02-29")["due_date"] == "2028-02-29"


def test_patch_sets_and_clears_due_date(client, make_task):
    task = make_task()
    res = client.patch(f"/api/tasks/{task['id']}", json={"due_date": "2026-08-01"})
    assert res.get_json()["due_date"] == "2026-08-01"
    res = client.patch(f"/api/tasks/{task['id']}", json={"due_date": None})
    assert res.get_json()["due_date"] is None


def test_patch_rejects_bad_due_date(client, make_task):
    task = make_task()
    res = client.patch(f"/api/tasks/{task['id']}", json={"due_date": "tomorrow"})
    assert res.status_code == 400


def test_overdue_flag(make_task):
    assert make_task(due_date="2026-06-14")["overdue"] is True
    assert make_task(due_date=TODAY)["overdue"] is False
    assert make_task(due_date="2026-06-16")["overdue"] is False


def test_overdue_filter(client, make_task):
    make_task("yesterday", due_date="2026-06-14")
    make_task("today", due_date=TODAY)
    make_task("tomorrow", due_date="2026-06-16")
    make_task("no date")
    done = make_task("done late", due_date="2026-06-01")
    client.patch(f"/api/tasks/{done['id']}", json={"status": "done"})
    started = make_task("started late", due_date="2026-06-10")
    client.post(f"/api/tasks/{started['id']}/start")

    page = client.get("/api/tasks?overdue=true").get_json()
    assert titles(page) == ["yesterday", "started late"]
    assert page["total"] == 2

    page = client.get("/api/tasks?overdue=false").get_json()
    assert titles(page) == ["today", "tomorrow", "no date", "done late"]
    assert page["total"] == 4


def test_overdue_filter_combines_with_other_filters(client, make_task):
    make_task("a", due_date="2026-06-01", priority="high")
    b = make_task("b", due_date="2026-06-01")
    client.post(f"/api/tasks/{b['id']}/start")
    page = client.get("/api/tasks?overdue=true&status=in_progress").get_json()
    assert titles(page) == ["b"]
    assert page["total"] == 1


def test_overdue_filter_rejects_garbage(client):
    assert client.get("/api/tasks?overdue=maybe").status_code == 400


def test_csv_export_includes_due_date(client, make_task):
    make_task("dated", due_date="2026-07-01")
    make_task("undated")
    res = client.get("/api/tasks/export.csv")
    rows = list(csv.DictReader(io.StringIO(res.get_data(as_text=True))))
    assert [(r["title"], r["due_date"]) for r in rows] == [("dated", "2026-07-01"), ("undated", "")]
