"""Task queries and writes."""
from app.db import get_db, row_to_dict, rows_to_dicts

PRIORITY_ORDER = "CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"

SORT_COLUMNS = {
    "created_at": "created_at",
    "title": "title COLLATE NOCASE",
    "priority": PRIORITY_ORDER,
}

# A task is overdue when it is not done and its due date is before today (UTC).
OVERDUE = "(due_date IS NOT NULL AND due_date < date('now') AND status != 'done')"


def _escape_like(text):
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _where(project_id=None, status=None, assignee_id=None, overdue=None, tag=None, q=None):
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
    if overdue is not None:
        clauses.append(OVERDUE if overdue else f"NOT {OVERDUE}")
    if tag is not None:
        clauses.append("EXISTS (SELECT 1 FROM task_tags tt WHERE tt.task_id = tasks.id AND tt.tag = ?)")
        params.append(tag)
    if q is not None:
        pattern = f"%{_escape_like(q)}%"
        clauses.append("(title LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\')")
        params.extend([pattern, pattern])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where, params


SELECT_TASKS = f"SELECT *, {OVERDUE} AS overdue FROM tasks"


def _decorate(tasks):
    """Make ``overdue`` a boolean and attach each task's sorted ``tags``."""
    if not tasks:
        return tasks
    by_id = {t["id"]: t for t in tasks}
    for t in tasks:
        t["overdue"] = bool(t["overdue"])
        t["tags"] = []
    placeholders = ", ".join("?" for _ in by_id)
    rows = get_db().execute(
        f"SELECT task_id, tag FROM task_tags WHERE task_id IN ({placeholders}) ORDER BY tag",
        list(by_id),
    ).fetchall()
    for row in rows:
        by_id[row["task_id"]]["tags"].append(row["tag"])
    return tasks


def list_tasks(limit=None, offset=0, sort="created_at", **filters):
    where, params = _where(**filters)
    descending = sort.startswith("-")
    column = SORT_COLUMNS[sort.lstrip("-")]
    order = f"ORDER BY {column} {'DESC' if descending else 'ASC'}, id ASC"

    rows = get_db().execute(f"{SELECT_TASKS} {where} {order}", params).fetchall()
    tasks = rows_to_dicts(rows)

    if limit is None:
        tasks = tasks[offset:]
    else:
        tasks = tasks[offset : offset + limit]
    return _decorate(tasks)


def count_tasks(**filters):
    where, params = _where(**filters)
    return get_db().execute(f"SELECT COUNT(*) FROM tasks {where}", params).fetchone()[0]


def get_task(task_id):
    row = get_db().execute(f"{SELECT_TASKS} WHERE id = ?", (task_id,)).fetchone()
    task = row_to_dict(row)
    if task is not None:
        _decorate([task])
    return task


def list_tags(project_id=None):
    """Every tag in use, with how many tasks carry it."""
    where, params = ("WHERE t.project_id = ?", [project_id]) if project_id is not None else ("", [])
    rows = get_db().execute(
        f"""
        SELECT tt.tag, COUNT(*) AS task_count
        FROM task_tags tt
        JOIN tasks t ON t.id = tt.task_id
        {where}
        GROUP BY tt.tag
        ORDER BY tt.tag
        """,
        params,
    ).fetchall()
    return rows_to_dicts(rows)


def _set_tags(db, task_id, tags):
    db.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
    db.executemany("INSERT INTO task_tags (task_id, tag) VALUES (?, ?)", [(task_id, tag) for tag in tags])


def create_task(project_id, title, description="", priority="medium", assignee_id=None, due_date=None, tags=()):
    db = get_db()
    cur = db.execute(
        "INSERT INTO tasks (project_id, title, description, priority, assignee_id, due_date) VALUES (?, ?, ?, ?, ?, ?)",
        (project_id, title, description, priority, assignee_id, due_date),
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
    db = get_db()
    if "tags" in fields:
        _set_tags(db, task_id, fields.pop("tags") or [])
    if fields:
        assignments = ", ".join(f"{name} = ?" for name in fields)
        db.execute(f"UPDATE tasks SET {assignments} WHERE id = ?", (*fields.values(), task_id))
    db.commit()
    return get_task(task_id)
