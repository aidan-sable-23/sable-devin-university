import csv
import io

import pytest
from flask.testing import FlaskClient

from app.services import export
from tests.conftest import Json, MakeTask


def rows(client: FlaskClient, query: str = "") -> list[dict[str, str]]:
    res = client.get(f"/api/tasks/export.csv{query}")
    assert res.status_code == 200
    return list(csv.DictReader(io.StringIO(res.get_data(as_text=True))))


def test_export_headers(client: FlaskClient) -> None:
    res = client.get("/api/tasks/export.csv")
    assert res.mimetype == "text/csv"
    assert res.headers["Content-Disposition"] == "attachment; filename=tasks.csv"
    assert res.get_data(as_text=True).strip() == ",".join(export.COLUMNS)


def test_export_columns(client: FlaskClient, make_task: MakeTask, member: Json) -> None:
    task = make_task("Ship it", priority="high", assignee_id=member["id"], due_date="2030-01-31", tags=["b", "a"])
    client.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    make_task("Unassigned")
    first, second = rows(client)
    assert first["id"] == str(task["id"])
    assert first["project"] == "Payments API"
    assert (first["title"], first["status"], first["priority"]) == ("Ship it", "done", "high")
    assert (first["assignee"], first["due_date"], first["tags"]) == ("Priya", "2030-01-31", "a, b")
    assert first["created_at"] and first["completed_at"]
    assert (second["assignee"], second["due_date"], second["tags"], second["completed_at"]) == ("", "", "", "")


def test_export_filters(client: FlaskClient, make_task: MakeTask) -> None:
    started = make_task("started", tags=["ops"])
    make_task("waiting", due_date="2000-01-01")
    client.post(f"/api/tasks/{started['id']}/start")
    other = client.post("/api/projects", json={"name": "Other"}).get_json()
    client.post("/api/tasks", json={"project_id": other["id"], "title": "elsewhere"})
    assert [r["title"] for r in rows(client, "?status=in_progress")] == ["started"]
    assert [r["title"] for r in rows(client, f"?project_id={other['id']}")] == ["elsewhere"]
    assert [r["title"] for r in rows(client, "?overdue=true")] == ["waiting"]
    assert [r["title"] for r in rows(client, "?tag=ops")] == ["started"]
    assert [r["title"] for r in rows(client, "?q=WAIT")] == ["waiting"]


def test_export_rejects_bad_filters(client: FlaskClient) -> None:
    assert client.get("/api/tasks/export.csv?status=blocked").status_code == 400
    assert client.get("/api/tasks/export.csv?project_id=abc").status_code == 400


@pytest.mark.parametrize("title", ["=SUM(A1:A9)", "+1+1", "-2+3", "@cmd", "\tTabbed", "\rReturn"])
def test_formula_cells_are_escaped(title: str) -> None:
    assert export._cell(title) == "'" + title


@pytest.mark.parametrize("value, cell", [(None, ""), (7, "7"), ("plain = text", "plain = text"), ("", "")])
def test_other_cells_are_left_alone(value: object, cell: str) -> None:
    assert export._cell(value) == cell


def test_export_escapes_formulas_end_to_end(client: FlaskClient, make_task: MakeTask) -> None:
    make_task('=HYPERLINK("http://evil.example","x")')
    make_task("Comma, quote \" and\nnewline")
    first, second = rows(client)
    assert first["title"] == "'=HYPERLINK(\"http://evil.example\",\"x\")"
    assert second["title"] == "Comma, quote \" and\nnewline"


def test_to_csv_accepts_plain_mappings() -> None:
    row = dict.fromkeys(export.COLUMNS, None) | {"id": 1, "title": "=1"}
    assert export.to_csv([row]).splitlines() == [",".join(export.COLUMNS), "1,,'=1,,,,,,,"]
