import csv
import io


def _rows(client, query=""):
    res = client.get(f"/api/tasks/export.csv{query}")
    assert res.status_code == 200
    assert res.mimetype == "text/csv"
    return list(csv.DictReader(io.StringIO(res.get_data(as_text=True))))


def test_export_includes_due_date(client, make_task):
    make_task("dated", due_date="2030-06-01")
    make_task("undated")
    rows = _rows(client)
    assert [(r["title"], r["due_date"]) for r in rows] == [("dated", "2030-06-01"), ("undated", "")]


def test_export_columns(client, make_task, member):
    make_task("a", assignee_id=member["id"])
    row = _rows(client)[0]
    assert list(row) == [
        "id", "project", "title", "status", "priority", "assignee", "due_date", "created_at", "completed_at",
    ]
    assert row["project"] == "Payments API"
    assert row["assignee"] == "Priya"


def test_export_escapes_formulas(client, make_task):
    make_task("=SUM(A1:A2)")
    assert _rows(client)[0]["title"] == "'=SUM(A1:A2)"
