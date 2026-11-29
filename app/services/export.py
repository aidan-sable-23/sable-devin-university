"""CSV export of tasks, used by GET /api/tasks/export.csv."""
import csv
import io

from app.db import get_db
from app.services import tasks

COLUMNS = ["id", "project", "title", "status", "priority", "due_date", "assignee", "created_at", "completed_at"]


def export_rows(**filters):
    """Rows for the export; takes the same filters as ``tasks.list_tasks``."""
    where, params = tasks.where_clause(**filters)
    return get_db().execute(
        f"""
        SELECT tasks.id, p.name AS project, tasks.title, tasks.status, tasks.priority, tasks.due_date,
               m.name AS assignee, tasks.created_at, tasks.completed_at
        FROM tasks
        JOIN projects p ON p.id = tasks.project_id
        LEFT JOIN members m ON m.id = tasks.assignee_id
        {where}
        ORDER BY tasks.id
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
