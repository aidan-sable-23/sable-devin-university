"""Board-level numbers for the dashboard header."""
from typing import Any

from app import db
from app.db import Row
from app.services.tasks import today


def board_summary(project_id: int | None = None) -> Row:
    params: dict[str, Any] = {"today": today()}
    clause = ""
    if project_id is not None:
        clause = "WHERE project_id = :project_id"
        params["project_id"] = project_id
    summary = db.row(
        f"""
        SELECT COUNT(*) AS total,
               COUNT(*) FILTER (WHERE status = 'todo') AS todo,
               COUNT(*) FILTER (WHERE status = 'in_progress') AS in_progress,
               COUNT(*) FILTER (WHERE status = 'done') AS done,
               COUNT(*) FILTER (WHERE due_date < :today AND status != 'done') AS overdue
        FROM tasks {clause}
        """,
        params,
    )
    assert summary is not None
    summary["completion_rate"] = round(summary["done"] / summary["total"], 2) if summary["total"] else 0.0
    return summary


def workload_by_member() -> list[Row]:
    return db.rows(
        """
        SELECT m.id, m.name,
               COUNT(t.id) FILTER (WHERE t.status != 'done') AS open_tasks,
               COUNT(t.id) FILTER (WHERE t.status = 'done') AS done_tasks
        FROM members m
        LEFT JOIN tasks t ON t.assignee_id = m.id
        GROUP BY m.id
        ORDER BY open_tasks DESC, m.name, m.id
        """
    )
