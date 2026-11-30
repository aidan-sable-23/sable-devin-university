import csv
import io


def rows(client, query=""):
    res = client.get(f"/api/tasks/export.csv{query}")
    assert res.status_code == 200
    assert res.mimetype == "text/csv"
    return list(csv.DictReader(io.StringIO(res.get_data(as_text=True))))


def test_export_escapes_formulas(client, make_task):
    make_task("=SUM(A1:A2)")
    assert rows(client)[0]["title"] == "'=SUM(A1:A2)"


def test_export_rejects_bad_filters(client):
    assert client.get("/api/tasks/export.csv?status=nope").status_code == 400
