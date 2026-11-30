"""Task queries and writes."""
from datetime import UTC, date, datetime
from typing import Any

from app.db import Row, get_db, rows_to_dicts

PRIORITY_ORDER = "CASE t.priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"

SORT_COLUMNS = {
    "created_at": "t.created_at",
    "title": "t.title COLLATE NOCASE",
    "priority": PRIORITY_ORDER,
    # Tasks without a due date sort after the ones that have one.
    "due_date": "t.due_date IS NULL, t.due_date",
}

PATCHABLE = ("status", "title", "description", "priority", "assignee_id", "due_date")


def today() -> str:
    return datetime.now(UTC).date().isoformat()


def where(
    project_id: int | None = None,
    status: str | None = None,
    assignee_id: int | None = None,
    overdue: bool = False,
    tag: str | None = None,
    q: str = "",
) -> tuple[str, list[Any]]:
    """The WHERE clause for a set of filters, over ``tasks t``."""
    clauses: list[str] = []
    params: list[Any] = []
    if project_id is not None:
        clauses.append("t.project_id = ?")
        params.append(project_id)
    if status is not None:
        clauses.append("t.status = ?")
        params.append(status)
    if assignee_id is not None:
        clauses.append("t.assignee_id = ?")
        params.append(assignee_id)
    if overdue:
        clauses.append("t.due_date < ? AND t.status != 'done'")
        params.append(today())
    if tag is not None:
        clauses.append("EXISTS (SELECT 1 FROM task_tags tt JOIN tags g ON g.id = tt.tag_id"
            " WHERE tt.task_id = t.id AND g.name = ?)")
        params.append(tag.casefold())
    if q:
        clauses.append("(instr(casefold(t.title), ?) > 0 OR instr(casefold(t.description), ?) > 0)")
        params.extend([q.casefold()] * 2)
    return (f"WHERE {' AND '.join(clauses)}" if clauses else ""), params


def _decorate(tasks: list[Row]) -> list[Row]:
    """Add the ``tags`` list and the ``overdue`` flag to task rows."""
    tags: dict[int, list[str]] = {t["id"]: [] for t in tasks}
    if tasks:
        marks = ",".join("?" * len(tasks))
        rows = get_db().execute(
            f"SELECT tt.task_id, g.name AS tag FROM task_tags tt JOIN tags g ON g.id = tt.tag_id"
            f" WHERE tt.task_id IN ({marks}) ORDER BY g.name",
            list(tags),
        )
        for row in rows:
            tags[row["task_id"]].append(row["tag"])
    now = today()
    for task in tasks:
        task["tags"] = tags[task["id"]]
        task["overdue"] = task["due_date"] is not None and task["due_date"] < now and task["status"] != "done"
    return tasks


def list_tasks(limit: int | None = None, offset: int = 0, sort: str = "created_at", **filters: Any) -> list[Row]:
    clause, params = where(**filters)
    descending = sort.startswith("-")
    column = SORT_COLUMNS[sort.lstrip("-")]
    if descending:
        column = column.replace(", ", " DESC, ") + " DESC"
    rows = get_db().execute(
        f"SELECT t.* FROM tasks t {clause} ORDER BY {column}, t.id ASC LIMIT ? OFFSET ?",
        [*params, -1 if limit is None else limit, offset],
    ).fetchall()
    return _decorate(rows_to_dicts(rows))


def count_tasks(**filters: Any) -> int:
    clause, params = where(**filters)
    count: int = get_db().execute(f"SELECT COUNT(*) FROM tasks t {clause}", params).fetchone()[0]
    return count


def get_task(task_id: int) -> Row | None:
    rows = get_db().execute("SELECT t.* FROM tasks t WHERE t.id = ?", (task_id,)).fetchall()
    return _decorate(rows_to_dicts(rows))[0] if rows else None


def _set_tags(task_id: int, tags: list[str]) -> None:
    db = get_db()
    db.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
    db.executemany("INSERT OR IGNORE INTO tags (name) VALUES (?)", [(tag,) for tag in tags])
    db.executemany(
        "INSERT INTO task_tags (task_id, tag_id) SELECT ?, id FROM tags WHERE name = ?",
        [(task_id, tag) for tag in tags],
    )
    _drop_unused_tags()


def _drop_unused_tags() -> None:
    get_db().execute("DELETE FROM tags WHERE id NOT IN (SELECT tag_id FROM task_tags)")


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value is not None else None


def create_task(
    project_id: int,
    owner_id: int,
    title: str,
    description: str = "",
    priority: str = "medium",
    assignee_id: int | None = None,
    due_date: date | None = None,
    tags: list[str] | None = None,
) -> Row:
    db = get_db()
    cur = db.execute(
        "INSERT INTO tasks (project_id, owner_id, title, description, priority, assignee_id, due_date)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (project_id, owner_id, title, description, priority, assignee_id, _iso(due_date)),
    )
    task_id = cur.lastrowid
    assert task_id is not None
    _set_tags(task_id, tags or [])
    db.commit()
    return _require(task_id)


def update_task(task_id: int, changes: dict[str, Any]) -> Row:
    """Apply ``changes`` (a subset of PATCHABLE plus ``tags``) to a task."""
    db = get_db()
    assignments: list[str] = []
    params: list[Any] = []
    for field in PATCHABLE:
        if field in changes:
            value = changes[field]
            assignments.append(f"{field} = ?")
            params.append(_iso(value) if field == "due_date" else value)
    if "status" in changes:
        # completed_at is set on reaching done, kept while done, cleared on leaving it.
        assignments.append("completed_at = CASE WHEN ? = 'done' THEN COALESCE(completed_at, datetime('now')) END")
        params.append(changes["status"])
    if assignments:
        db.execute(f"UPDATE tasks SET {', '.join(assignments)} WHERE id = ?", [*params, task_id])
    if "tags" in changes:
        _set_tags(task_id, changes["tags"])
    db.commit()
    return _require(task_id)


def set_status(task_id: int, status: str) -> Row:
    return update_task(task_id, {"status": status})


def delete_task(task_id: int) -> None:
    db = get_db()
    db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    _drop_unused_tags()
    db.commit()


def list_tags() -> list[str]:
    return [r["name"] for r in get_db().execute("SELECT name FROM tags ORDER BY name")]


def _require(task_id: int) -> Row:
    task = get_task(task_id)
    assert task is not None
    return task
