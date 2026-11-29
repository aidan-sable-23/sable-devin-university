"""Task queries and writes."""

from app.db import get_db, row_to_dict, rows_to_dicts, where_clause

PRIORITY_ORDER = "CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"

SORT_COLUMNS = {
    "created_at": "created_at",
    "title": "title COLLATE NOCASE",
    "priority": PRIORITY_ORDER,
}


def list_tasks(project_id=None, status=None, assignee_id=None, limit=None, offset=0, sort="created_at"):
    where, params = where_clause(project_id=project_id, status=status, assignee_id=assignee_id)
    descending = sort.startswith("-")
    column = SORT_COLUMNS[sort.lstrip("-")]
    order = f"ORDER BY {column} {'DESC' if descending else 'ASC'}, id ASC"
    rows = get_db().execute(
        f"SELECT * FROM tasks {where} {order} LIMIT ? OFFSET ?",
        (*params, -1 if limit is None else limit, offset),
    )
    return rows_to_dicts(rows.fetchall())


def count_tasks(project_id=None, status=None, assignee_id=None):
    where, params = where_clause(project_id=project_id, status=status, assignee_id=assignee_id)
    return get_db().execute(f"SELECT COUNT(*) FROM tasks {where}", params).fetchone()[0]


def get_task(task_id):
    row = get_db().execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return row_to_dict(row)


def create_task(project_id, title, description="", priority="medium", assignee_id=None):
    db = get_db()
    cur = db.execute(
        "INSERT INTO tasks (project_id, title, description, priority, assignee_id) VALUES (?, ?, ?, ?, ?)",
        (project_id, title, description, priority, assignee_id),
    )
    db.commit()
    return get_task(cur.lastrowid)


def set_status(task_id, status):
    return update_task(task_id, {"status": status})


def update_task(task_id, fields):
    if not fields:
        return get_task(task_id)
    assignments = [f"{name} = ?" for name in fields]
    params = list(fields.values())
    if "status" in fields:
        # Keep the first completion time when a done task is set to done again.
        assignments.append("completed_at = CASE WHEN ? = 'done' THEN COALESCE(completed_at, datetime('now')) END")
        params.append(fields["status"])
    db = get_db()
    db.execute(f"UPDATE tasks SET {', '.join(assignments)} WHERE id = ?", (*params, task_id))
    db.commit()
    return get_task(task_id)
