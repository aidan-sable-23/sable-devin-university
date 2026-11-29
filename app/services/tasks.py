"""Task queries and writes."""
from app.db import get_db, row_to_dict, rows_to_dicts

PRIORITY_ORDER = "CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"

SORT_COLUMNS = {
    "created_at": "created_at",
    "title": "title COLLATE NOCASE",
    "priority": PRIORITY_ORDER,
}


def _add_search(clauses, params, q):
    if q:
        pattern = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        clauses.append("(title LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\')")
        params.extend([pattern, pattern])


def list_tasks(project_id=None, status=None, assignee_id=None, limit=None, offset=0, sort="created_at", q=None):
    clauses, params = [], []
    if project_id is not None:
        clauses.append("project_id = ?")
        params.append(project_id)
    if status is not None:
        clauses.append("status = ?")
        params.append(status)
    if assignee_id is not None:
        clauses.append("assignee_id = ?")
        params.append(assignee_id)
    _add_search(clauses, params, q)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    descending = sort.startswith("-")
    column = SORT_COLUMNS[sort.lstrip("-")]
    order = f"ORDER BY {column} {'DESC' if descending else 'ASC'}, id ASC"

    rows = get_db().execute(f"SELECT * FROM tasks {where} {order}", params).fetchall()
    tasks = rows_to_dicts(rows)

    if limit is None:
        return tasks[offset:]
    return tasks[offset : offset + limit]


def count_tasks(project_id=None, status=None, assignee_id=None, q=None):
    clauses, params = [], []
    if project_id is not None:
        clauses.append("project_id = ?")
        params.append(project_id)
    if status is not None:
        clauses.append("status = ?")
        params.append(status)
    if assignee_id is not None:
        clauses.append("assignee_id = ?")
        params.append(assignee_id)
    _add_search(clauses, params, q)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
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
    db = get_db()
    completed = "datetime('now')" if status == "done" else "NULL"
    db.execute(
        f"UPDATE tasks SET status = ?, completed_at = {completed} WHERE id = ?",
        (status, task_id),
    )
    db.commit()
    return get_task(task_id)


def update_task(task_id, fields):
    if not fields:
        return get_task(task_id)
    assignments = ", ".join(f"{name} = ?" for name in fields)
    db = get_db()
    db.execute(f"UPDATE tasks SET {assignments} WHERE id = ?", (*fields.values(), task_id))
    db.commit()
    return get_task(task_id)
