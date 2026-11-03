"""Board-level numbers for the dashboard header."""
from app.db import get_db


def board_summary(project_id=None):
    where, params = ("WHERE project_id = ?", (project_id,)) if project_id is not None else ("", ())
    row = get_db().execute(
        f"""
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN status = 'todo' THEN 1 ELSE 0 END) AS todo,
               SUM(CASE WHEN status = 'in_progress' THEN 1 ELSE 0 END) AS in_progress,
               SUM(CASE WHEN status = 'done' THEN 1 ELSE 0 END) AS done
        FROM tasks {where}
        """,
        params,
    ).fetchone()
    total = row["total"] or 0
    done = row["done"] or 0
    return {
        "total": total,
        "todo": row["todo"] or 0,
        "in_progress": row["in_progress"] or 0,
        "done": done,
        "completion_rate": round(done / total, 2) if total else 0.0,
    }


def workload_by_member():
    rows = get_db().execute(
        """
        SELECT m.id, m.name,
               SUM(CASE WHEN t.status != 'done' THEN 1 ELSE 0 END) AS open_tasks,
               SUM(CASE WHEN t.status = 'done' THEN 1 ELSE 0 END) AS done_tasks
        FROM members m
        LEFT JOIN tasks t ON t.assignee_id = m.id
        GROUP BY m.id
        ORDER BY open_tasks DESC, m.name
        """
    ).fetchall()
    return [
        {"id": r["id"], "name": r["name"], "open_tasks": r["open_tasks"] or 0, "done_tasks": r["done_tasks"] or 0}
        for r in rows
    ]
