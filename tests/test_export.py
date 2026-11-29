import csv
import io


def rows(client, query=""):
    res = client.get(f"/api/tasks/export.csv{query}")
    assert res.status_code == 200
    assert res.mimetype == "text/csv"
    return list(csv.DictReader(io.StringIO(res.get_data(as_text=True))))


def test_export_includes_due_date(client, make_task):
    make_task("dated", due_date="2026-06-01")
    make_task("undated")
    exported = rows(client)
    assert [(r["title"], r["due_date"]) for r in exported] == [("dated", "2026-06-01"), ("undated", "")]


def test_export_escapes_formulas(client, make_task):
    make_task("=SUM(A1:A2)")
    assert rows(client)[0]["title"] == "'=SUM(A1:A2)"


def test_export_uses_the_task_filters(client, make_task):
    make_task("tagged", tags=["backend"])
    make_task("other")
    assert [r["title"] for r in rows(client, "?tag=backend")] == ["tagged"]
    assert [r["title"] for r in rows(client, "?q=oth")] == ["other"]


def test_export_rejects_bad_filters(client):
    assert client.get("/api/tasks/export.csv?status=nope").status_code == 400
