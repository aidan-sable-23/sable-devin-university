"""CSV export of tasks, used by GET /api/tasks/export.csv."""
import csv
import io

from app.db import get_db

COLUMNS = ["id", "project", "title", "status", "priority", "assignee", "created_at", "completed_at", "due_date"]


def export_rows(project_id=None, status=None):
    clauses, params = [], []
    if project_id is not None:
        clauses.append("t.project_id = ?")
        params.append(project_id)
    if status is not None:
        clauses.append("t.status = ?")
        params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return get_db().execute(
        f"""
        SELECT t.id, p.name AS project, t.title, t.status, t.priority,
               m.name AS assignee, t.created_at, t.completed_at, t.due_date
        FROM tasks t
        JOIN projects p ON p.id = t.project_id
        LEFT JOIN members m ON m.id = t.assignee_id
        {where}
        ORDER BY t.id
        """,
        params,
    ).fetchall()


def to_csv(rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow([_cell(row[col]) for col in COLUMNS])
    return buffer.getvalue()


def _cell(value):
    if value is None:
        return ""
    text = str(value)
    # Keep spreadsheet apps from treating a cell as a formula.
    if text[:1] in ("=", "+", "-", "@"):
        return "'" + text
    return text
