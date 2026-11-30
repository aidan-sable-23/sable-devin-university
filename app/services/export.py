"""CSV export of tasks, used by GET /api/tasks/export.csv."""
import csv
import io
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

from app import db
from app.db import Row
from app.services.tasks import where

COLUMNS = ["id", "project", "title", "status", "priority", "assignee", "due_date", "tags", "created_at", "completed_at"]

# A cell starting with one of these is run as a formula by spreadsheet apps.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def export_rows(**filters: Any) -> list[Row]:
    clause, params = where(**filters)
    return db.rows(
        f"""
        SELECT t.id, p.name AS project, t.title, t.status, t.priority,
               m.name AS assignee, t.due_date,
               (SELECT string_agg(g.name, ', ' ORDER BY g.name)
                  FROM task_tags tt JOIN tags g ON g.id = tt.tag_id
                 WHERE tt.task_id = t.id) AS tags,
               t.created_at, t.completed_at
        FROM tasks t
        JOIN projects p ON p.id = t.project_id
        LEFT JOIN members m ON m.id = t.assignee_id
        {clause}
        ORDER BY t.id
        """,
        params,
    )


def to_csv(rows: Iterable[Mapping[str, Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow([_cell(row[col]) for col in COLUMNS])
    return buffer.getvalue()


def _cell(value: object) -> str:
    if value is None:
        return ""
    text = value.isoformat(timespec="seconds") if isinstance(value, datetime) else str(value)
    if text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text
