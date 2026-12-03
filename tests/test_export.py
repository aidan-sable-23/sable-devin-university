import csv
import io

import pytest

from app.services import export, tasks


def read_csv(res):
    return list(csv.DictReader(io.StringIO(res.get_data(as_text=True))))


def test_to_csv_header_only_when_empty():
    assert export.to_csv([]) == ",".join(export.COLUMNS) + "\r\n"


def test_to_csv_writes_none_as_empty():
    row = dict.fromkeys(export.COLUMNS)
    row.update(id=1, project="Payments API", title="A task")
    lines = export.to_csv([row]).splitlines()
    assert lines[1] == "1,Payments API,A task,,,,,"


@pytest.mark.parametrize("value", ["=SUM(A1:A2)", "+1", "-1", "@cmd"])
def test_to_csv_escapes_formula_prefixes(value):
    row = dict.fromkeys(export.COLUMNS, "x")
    row["title"] = value
    parsed = next(csv.DictReader(io.StringIO(export.to_csv([row]))))
    assert parsed["title"] == "'" + value


@pytest.mark.parametrize("value", ["plain", "a=b", "x-1", "", "'quoted"])
def test_to_csv_leaves_other_values_alone(value):
    row = dict.fromkeys(export.COLUMNS, "x")
    row["title"] = value
    parsed = next(csv.DictReader(io.StringIO(export.to_csv([row]))))
    assert parsed["title"] == value


def test_to_csv_quotes_commas_and_newlines():
    row = dict.fromkeys(export.COLUMNS, "x")
    row["title"] = 'one, "two"\nthree'
    parsed = next(csv.DictReader(io.StringIO(export.to_csv([row]))))
    assert parsed["title"] == 'one, "two"\nthree'


def test_export_rows_filters(app, make_task, client):
    a = make_task("a")
    make_task("b")
    client.post(f"/api/tasks/{a['id']}/start")
    with app.app_context():
        assert [r["title"] for r in export.export_rows()] == ["a", "b"]
        assert [r["title"] for r in export.export_rows(status="in_progress")] == ["a"]
        assert export.export_rows(project_id=999) == []


def test_export_headers(client):
    res = client.get("/api/tasks/export.csv")
    assert res.status_code == 200
    assert res.mimetype == "text/csv"
    assert res.headers["Content-Disposition"] == "attachment; filename=tasks.csv"
    assert res.get_data(as_text=True).splitlines() == [",".join(export.COLUMNS)]


def test_export_rows_joined(client, make_task, member):
    task = make_task("Write the runbook", priority="high", assignee_id=member["id"])
    make_task("Unassigned")
    rows = read_csv(client.get("/api/tasks/export.csv"))
    assert [r["title"] for r in rows] == ["Write the runbook", "Unassigned"]
    first = rows[0]
    assert first["id"] == str(task["id"])
    assert first["project"] == "Payments API"
    assert first["status"] == "todo"
    assert first["priority"] == "high"
    assert first["assignee"] == "Priya"
    assert first["created_at"] == task["created_at"]
    assert first["completed_at"] == ""
    assert rows[1]["assignee"] == ""


def test_export_completed_at(app, client, make_task):
    task = make_task()
    with app.app_context():
        tasks.set_status(task["id"], "done")
    rows = read_csv(client.get("/api/tasks/export.csv"))
    assert rows[0]["status"] == "done"
    assert rows[0]["completed_at"] != ""


def test_export_escapes_formulas(client, make_task):
    make_task("=HYPERLINK(\"http://evil\")")
    make_task("@SUM(1)")
    make_task("-2+3")
    make_task("+cmd")
    rows = read_csv(client.get("/api/tasks/export.csv"))
    assert [r["title"] for r in rows] == ["'=HYPERLINK(\"http://evil\")", "'@SUM(1)", "'-2+3", "'+cmd"]


def test_export_escapes_project_and_assignee(client):
    project = client.post("/api/projects", json={"name": "=Ops"}).get_json()
    member = client.post("/api/members", json={"name": "@Sam", "email": "sam@example.com"}).get_json()
    client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "assignee_id": member["id"]})
    row = read_csv(client.get("/api/tasks/export.csv"))[0]
    assert row["project"] == "'=Ops"
    assert row["assignee"] == "'@Sam"


def test_export_filters_by_project(client, make_task):
    other = client.post("/api/projects", json={"name": "Mobile onboarding"}).get_json()
    make_task("mine")
    client.post("/api/tasks", json={"project_id": other["id"], "title": "theirs"})
    rows = read_csv(client.get(f"/api/tasks/export.csv?project_id={other['id']}"))
    assert [(r["title"], r["project"]) for r in rows] == [("theirs", "Mobile onboarding")]


def test_export_filters_by_status(client, make_task):
    a = make_task("a")
    make_task("b")
    client.post(f"/api/tasks/{a['id']}/start")
    rows = read_csv(client.get("/api/tasks/export.csv?status=in_progress"))
    assert [r["title"] for r in rows] == ["a"]


def test_export_combines_filters(client, make_task, project):
    other = client.post("/api/projects", json={"name": "Internal tools"}).get_json()
    a = make_task("a")
    make_task("b")
    c = client.post("/api/tasks", json={"project_id": other["id"], "title": "c"}).get_json()
    client.post(f"/api/tasks/{a['id']}/start")
    client.post(f"/api/tasks/{c['id']}/start")
    rows = read_csv(client.get(f"/api/tasks/export.csv?project_id={project['id']}&status=in_progress"))
    assert [r["title"] for r in rows] == ["a"]


def test_export_unknown_project_is_empty(client, make_task):
    make_task()
    assert read_csv(client.get("/api/tasks/export.csv?project_id=999")) == []
