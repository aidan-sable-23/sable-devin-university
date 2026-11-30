"""Task queries and writes."""
from datetime import date, timedelta

from app.db import get_db, row_to_dict, rows_to_dicts
from app.services import tags as tag_service

PRIORITY_ORDER = "CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"

SORT_COLUMNS = {
    "created_at": "created_at",
    "title": "title COLLATE NOCASE",
    "priority": PRIORITY_ORDER,
    "due_date": "due_date",
}

DUE_SOON_DAYS = 3

TASK_COLUMNS = """
    tasks.*,
    (SELECT group_concat(g.name, ',') FROM task_tags tt JOIN tags g ON g.id = tt.tag_id
     WHERE tt.task_id = tasks.id) AS tag_list
"""


def today():
    return date.today()


def _like_pattern(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def where_clause(project_id=None, status=None, assignee_id=None, overdue=False, tag=None, q=None):
    """SQL filter over the ``tasks`` table, shared by the task list, its count and the CSV export."""
    clauses, params = [], []
    if project_id is not None:
        clauses.append("tasks.project_id = ?")
        params.append(project_id)
    if status is not None:
        clauses.append("tasks.status = ?")
        params.append(status)
    if assignee_id is not None:
        clauses.append("tasks.assignee_id = ?")
        params.append(assignee_id)
    if overdue:
        clauses.append("tasks.due_date IS NOT NULL AND tasks.due_date < ? AND tasks.status != 'done'")
        params.append(today().isoformat())
    if tag is not None:
        clauses.append(
            "EXISTS (SELECT 1 FROM task_tags tt JOIN tags g ON g.id = tt.tag_id"
            " WHERE tt.task_id = tasks.id AND g.name = ?)"
        )
        params.append(tag)
    if q:
        clauses.append(
            "(casefold(tasks.title) LIKE ? ESCAPE '\\' OR casefold(tasks.description) LIKE ? ESCAPE '\\')"
        )
        params.extend([_like_pattern(q.casefold())] * 2)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where, params


def _decorate(task):
    """Add the derived fields: tags as a sorted list, and the due-date flags."""
    if task is None:
        return None
    tag_list = task.pop("tag_list", None)
    task["tags"] = sorted(tag_list.split(",")) if tag_list else []
    due = date.fromisoformat(task["due_date"]) if task["due_date"] else None
    open_task = task["status"] != "done"
    now = today()
    task["overdue"] = bool(due and open_task and due < now)
    task["due_soon"] = bool(due and open_task and now <= due <= now + timedelta(days=DUE_SOON_DAYS))
    return task


def list_tasks(limit=None, offset=0, sort="created_at", **filters):
    where, params = where_clause(**filters)
    key = sort.lstrip("-")
    direction = "DESC" if sort.startswith("-") else "ASC"
    nulls = " NULLS LAST" if key == "due_date" else ""
    order = f"ORDER BY {SORT_COLUMNS[key]} {direction}{nulls}, id ASC"

    rows = get_db().execute(f"SELECT {TASK_COLUMNS} FROM tasks {where} {order}", params).fetchall()
    tasks = [_decorate(t) for t in rows_to_dicts(rows)]

    if limit is None:
        return tasks[offset:]
    return tasks[offset : offset + limit]


def count_tasks(**filters):
    where, params = where_clause(**filters)
    return get_db().execute(f"SELECT COUNT(*) FROM tasks {where}", params).fetchone()[0]


def get_task(task_id):
    row = get_db().execute(f"SELECT {TASK_COLUMNS} FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return _decorate(row_to_dict(row))


def create_task(project_id, title, description="", priority="medium", assignee_id=None, due_date=None, tags=()):
    db = get_db()
    cur = db.execute(
        "INSERT INTO tasks (project_id, title, description, priority, assignee_id, due_date)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (project_id, title, description, priority, assignee_id, _iso(due_date)),
    )
    tag_service.set_task_tags(cur.lastrowid, tags)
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
    if "due_date" in fields:
        fields["due_date"] = _iso(fields["due_date"])
    db = get_db()
    if fields:
        assignments = ", ".join(f"{name} = ?" for name in fields)
        db.execute(f"UPDATE tasks SET {assignments} WHERE id = ?", (*fields.values(), task_id))
    if tags is not None:
        tag_service.set_task_tags(task_id, tags)
    db.commit()
    return get_task(task_id)


def _iso(value):
    return value.isoformat() if isinstance(value, date) else value
