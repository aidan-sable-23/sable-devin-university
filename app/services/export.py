"""CSV export of tasks, used by GET /api/tasks/export.csv."""
import csv
import io
import sqlite3
from collections.abc import Iterable, Mapping
from typing import Any

from app.db import get_db
from app.services.tasks import where

COLUMNS = ["id", "project", "title", "status", "priority", "assignee", "due_date", "tags", "created_at", "completed_at"]

# A cell starting with one of these is run as a formula by spreadsheet apps.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def export_rows(**filters: Any) -> list[sqlite3.Row]:
    clause, params = where(**filters)
    return get_db().execute(
        f"""
        SELECT t.id, p.name AS project, t.title, t.status, t.priority,
               m.name AS assignee, t.due_date,
               (SELECT group_concat(name, ', ') FROM (
                    SELECT g.name FROM task_tags tt JOIN tags g ON g.id = tt.tag_id
                    WHERE tt.task_id = t.id ORDER BY g.name)) AS tags,
               t.created_at, t.completed_at
        FROM tasks t
        JOIN projects p ON p.id = t.project_id
        LEFT JOIN members m ON m.id = t.assignee_id
        {clause}
        ORDER BY t.id
        """,
        params,
    ).fetchall()


def to_csv(rows: Iterable[Mapping[str, Any] | sqlite3.Row]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow([_cell(row[col]) for col in COLUMNS])
    return buffer.getvalue()


def _cell(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    if text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text
