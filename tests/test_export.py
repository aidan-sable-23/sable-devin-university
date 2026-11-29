import csv
import io


def _rows(res):
    return list(csv.reader(io.StringIO(res.get_data(as_text=True))))


def test_export_csv(client, make_task, member):
    make_task("Write docs", assignee_id=member["id"])
    res = client.get("/api/tasks/export.csv")
    assert res.mimetype == "text/csv"
    header, row = _rows(res)
    assert header[:6] == ["id", "project", "title", "status", "priority", "assignee"]
    assert row[1:6] == ["Payments API", "Write docs", "todo", "medium", "Priya"]


def test_export_filters_by_status(client, make_task):
    a = make_task("a")
    make_task("b")
    client.post(f"/api/tasks/{a['id']}/start")
    rows = _rows(client.get("/api/tasks/export.csv?status=in_progress"))
    assert [r[2] for r in rows[1:]] == ["a"]


def test_export_escapes_formulas(client, make_task):
    make_task("=HYPERLINK(\"http://example.com\")")
    rows = _rows(client.get("/api/tasks/export.csv"))
    assert rows[1][2].startswith("'=")
