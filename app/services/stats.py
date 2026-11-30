"""Board-level numbers for the dashboard header."""
from typing import Any

from app.db import Row, get_db
from app.services.tasks import today


def board_summary(project_id: int | None = None) -> Row:
    clause, params = ("WHERE project_id = ?", [project_id]) if project_id is not None else ("", [])
    args: list[Any] = [today(), *params]
    row = get_db().execute(
        f"""
        SELECT COUNT(*) AS total,
               COALESCE(SUM(status = 'todo'), 0) AS todo,
               COALESCE(SUM(status = 'in_progress'), 0) AS in_progress,
               COALESCE(SUM(status = 'done'), 0) AS done,
               COALESCE(SUM(due_date < ? AND status != 'done'), 0) AS overdue
        FROM tasks {clause}
        """,
        args,
    ).fetchone()
    summary = dict(row)
    summary["completion_rate"] = round(row["done"] / row["total"], 2) if row["total"] else 0.0
    return summary


def workload_by_member() -> list[Row]:
    rows = get_db().execute(
        """
        SELECT m.id, m.name,
               COALESCE(SUM(t.status != 'done'), 0) AS open_tasks,
               COALESCE(SUM(t.status = 'done'), 0) AS done_tasks
        FROM members m
        LEFT JOIN tasks t ON t.assignee_id = m.id
        GROUP BY m.id
        ORDER BY open_tasks DESC, m.name
        """
    ).fetchall()
    return [dict(r) for r in rows]
