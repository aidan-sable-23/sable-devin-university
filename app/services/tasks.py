"""Task queries and writes."""
from datetime import datetime, timezone

from app.db import get_db, row_to_dict, rows_to_dicts
from app.services import tags as tag_service
from app.text import fold, tag_key

PRIORITY_ORDER = "CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"

SORT_COLUMNS = {
    "created_at": "created_at",
    "title": "title COLLATE NOCASE",
    "priority": PRIORITY_ORDER,
}

OVERDUE = "(status != 'done' AND due_date IS NOT NULL AND due_date < ?)"


def today():
    """The current calendar date (UTC), as YYYY-MM-DD."""
    return datetime.now(timezone.utc).date().isoformat()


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
        params.append(today())
    if tag is not None:
        clauses.append(
            "id IN (SELECT tt.task_id FROM task_tags tt JOIN tags g ON g.id = tt.tag_id WHERE g.key = ?)"
        )
        params.append(tag_key(tag))
    if q is not None:
        # instr() has no wildcards, so % and _ in the search text match literally.
        clauses.append("(instr(fold(title), ?) > 0 OR instr(fold(description), ?) > 0)")
        params.extend([fold(q)] * 2)
    return (f"WHERE {' AND '.join(clauses)}" if clauses else ""), params


def _decorate(tasks):
    tag_map = tag_service.tags_for_tasks([t["id"] for t in tasks])
    now = today()
    for t in tasks:
        t["tags"] = tag_map[t["id"]]
        t["overdue"] = t["status"] != "done" and t["due_date"] is not None and t["due_date"] < now
    return tasks


def list_tasks(limit=None, offset=0, sort="created_at", **filters):
    where, params = _where(**filters)
    descending = sort.startswith("-")
    column = SORT_COLUMNS[sort.lstrip("-")]
    order = f"ORDER BY {column} {'DESC' if descending else 'ASC'}, id ASC"

    rows = get_db().execute(f"SELECT * FROM tasks {where} {order}", params).fetchall()
    tasks = rows_to_dicts(rows)

    page = tasks[offset:] if limit is None else tasks[offset : offset + limit]
    return _decorate(page)


def count_tasks(**filters):
    where, params = _where(**filters)
    return get_db().execute(f"SELECT COUNT(*) FROM tasks {where}", params).fetchone()[0]


def get_task(task_id):
    row = get_db().execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    task = row_to_dict(row)
    return _decorate([task])[0] if task else None


def create_task(project_id, title, description="", priority="medium", assignee_id=None, due_date=None, tags=()):
    db = get_db()
    cur = db.execute(
        "INSERT INTO tasks (project_id, title, description, priority, assignee_id, due_date) VALUES (?, ?, ?, ?, ?, ?)",
        (project_id, title, description, priority, assignee_id, due_date),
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
    db = get_db()
    if fields:
        assignments = ", ".join(f"{name} = ?" for name in fields)
        db.execute(f"UPDATE tasks SET {assignments} WHERE id = ?", (*fields.values(), task_id))
    if tags is not None:
        tag_service.set_task_tags(task_id, tags)
    db.commit()
    return get_task(task_id)
