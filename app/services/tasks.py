"""Task queries and writes."""
from app.db import get_db, row_to_dict, rows_to_dicts

PRIORITY_ORDER = "CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"

SORT_COLUMNS = {
    "created_at": "created_at",
    "title": "title COLLATE NOCASE",
    "priority": PRIORITY_ORDER,
}


def list_tasks(project_id=None, status=None, assignee_id=None, tag=None, limit=None, offset=0, sort="created_at"):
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
    if tag is not None:
        clauses.append("id IN (SELECT task_id FROM task_tags WHERE tag = ?)")
        params.append(tag)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    descending = sort.startswith("-")
    column = SORT_COLUMNS[sort.lstrip("-")]
    order = f"ORDER BY {column} {'DESC' if descending else 'ASC'}, id ASC"

    rows = get_db().execute(f"SELECT * FROM tasks {where} {order}", params).fetchall()
    tasks = _with_tags(rows_to_dicts(rows))

    if limit is None:
        return tasks[offset:]
    return tasks[offset : offset + limit]


def count_tasks(project_id=None, status=None, assignee_id=None, tag=None):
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
    if tag is not None:
        clauses.append("id IN (SELECT task_id FROM task_tags WHERE tag = ?)")
        params.append(tag)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return get_db().execute(f"SELECT COUNT(*) FROM tasks {where}", params).fetchone()[0]


def get_task(task_id):
    row = get_db().execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    task = row_to_dict(row)
    return _with_tags([task])[0] if task else None


def _with_tags(tasks):
    if not tasks:
        return tasks
    ids = [t["id"] for t in tasks]
    marks = ", ".join("?" for _ in ids)
    rows = get_db().execute(
        f"SELECT task_id, tag FROM task_tags WHERE task_id IN ({marks}) ORDER BY tag", ids
    ).fetchall()
    by_task = {}
    for row in rows:
        by_task.setdefault(row["task_id"], []).append(row["tag"])
    for t in tasks:
        t["tags"] = by_task.get(t["id"], [])
    return tasks


def _set_tags(db, task_id, tags):
    db.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
    db.executemany(
        "INSERT OR IGNORE INTO task_tags (task_id, tag) VALUES (?, ?)",
        [(task_id, tag) for tag in tags],
    )


def create_task(project_id, title, description="", priority="medium", assignee_id=None, tags=()):
    db = get_db()
    cur = db.execute(
        "INSERT INTO tasks (project_id, title, description, priority, assignee_id) VALUES (?, ?, ?, ?, ?)",
        (project_id, title, description, priority, assignee_id),
    )
    _set_tags(db, cur.lastrowid, tags)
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
    fields = dict(fields)
    tags = fields.pop("tags", None)
    if not fields and tags is None:
        return get_task(task_id)
    db = get_db()
    if fields:
        assignments = ", ".join(f"{name} = ?" for name in fields)
        db.execute(f"UPDATE tasks SET {assignments} WHERE id = ?", (*fields.values(), task_id))
    if tags is not None:
        _set_tags(db, task_id, tags)
    db.commit()
    return get_task(task_id)
