"""Task queries and writes."""
from datetime import UTC, date, datetime
from typing import Any

from app import db
from app.db import Row

TASK_COLUMNS = (
    "t.id, t.project_id, t.owner_id, t.title, t.description, t.status, t.priority,"
    " t.assignee_id, t.due_date, t.created_at, t.completed_at"
)

SORT_COLUMNS = {
    "created_at": "t.created_at",
    "title": "lower(t.title)",
    "priority": "CASE t.priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END",
    # Tasks without a due date sort after the ones that have one.
    "due_date": "t.due_date IS NULL, t.due_date",
}

PATCHABLE = ("status", "title", "description", "priority", "assignee_id", "due_date")


def today() -> date:
    return datetime.now(UTC).date()


def search_text(title: str, description: str) -> str:
    """The title and description as search matches them. Postgres' lower() does not fold ß to ss; str.casefold does."""
    return f"{title}\n{description}".casefold()


def where(
    project_id: int | None = None,
    status: str | None = None,
    assignee_id: int | None = None,
    overdue: bool = False,
    tag: str | None = None,
    q: str = "",
) -> tuple[str, dict[str, Any]]:
    """The WHERE clause for a set of filters, over ``tasks t``."""
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if project_id is not None:
        clauses.append("t.project_id = :project_id")
        params["project_id"] = project_id
    if status is not None:
        clauses.append("t.status = :status")
        params["status"] = status
    if assignee_id is not None:
        clauses.append("t.assignee_id = :assignee_id")
        params["assignee_id"] = assignee_id
    if overdue:
        clauses.append("t.due_date < :today AND t.status != 'done'")
        params["today"] = today()
    if tag is not None:
        clauses.append(
            "EXISTS (SELECT 1 FROM task_tags tt JOIN tags g ON g.id = tt.tag_id"
            " WHERE tt.task_id = t.id AND g.name = :tag)"
        )
        params["tag"] = tag.casefold()
    if q:
        # Title and description (folded into search_text), tag names (stored folded) or the assignee's name.
        clauses.append(
            "(position(CAST(:q AS text) IN t.search_text) > 0"
            " OR EXISTS (SELECT 1 FROM task_tags tt JOIN tags g ON g.id = tt.tag_id"
            " WHERE tt.task_id = t.id AND position(CAST(:q AS text) IN g.name) > 0)"
            " OR t.assignee_id = ANY(:q_members))"
        )
        params["q"] = q.casefold()
        params["q_members"] = _members_named(params["q"])
    return (f"WHERE {' AND '.join(clauses)}" if clauses else ""), params


def _members_named(folded: str) -> list[int]:
    """Ids of the members whose name contains ``folded``. Folded here: lower() does not fold ß to ss."""
    return [m["id"] for m in db.rows("SELECT id, name FROM members") if folded in m["name"].casefold()]


def _decorate(tasks: list[Row]) -> list[Row]:
    """Add the ``tags`` list and the ``overdue`` flag to task rows."""
    tags: dict[int, list[str]] = {t["id"]: [] for t in tasks}
    if tasks:
        found = db.rows(
            "SELECT tt.task_id, g.name AS tag FROM task_tags tt JOIN tags g ON g.id = tt.tag_id"
            " WHERE tt.task_id = ANY(:ids) ORDER BY g.name",
            {"ids": list(tags)},
        )
        for row in found:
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
    # LIMIT NULL means no limit.
    found = db.rows(
        f"SELECT {TASK_COLUMNS} FROM tasks t {clause} ORDER BY {column}, t.id ASC"
        " LIMIT CAST(:limit AS integer) OFFSET :offset",
        {**params, "limit": limit, "offset": offset},
    )
    return _decorate(found)


def count_tasks(**filters: Any) -> int:
    clause, params = where(**filters)
    count: int = db.execute(f"SELECT COUNT(*) FROM tasks t {clause}", params).scalar_one()
    return count


def get_task(task_id: int) -> Row | None:
    found = db.rows(f"SELECT {TASK_COLUMNS} FROM tasks t WHERE t.id = :id", {"id": task_id})
    return _decorate(found)[0] if found else None


def _set_tags(task_id: int, tags: list[str]) -> None:
    db.execute("DELETE FROM task_tags WHERE task_id = :task_id", {"task_id": task_id})
    if tags:
        db.execute("INSERT INTO tags (name) VALUES (:name) ON CONFLICT (name) DO NOTHING", [{"name": t} for t in tags])
        db.execute(
            "INSERT INTO task_tags (task_id, tag_id) SELECT :task_id, id FROM tags WHERE name = ANY(:names)",
            {"task_id": task_id, "names": tags},
        )
    _drop_unused_tags()


def _drop_unused_tags() -> None:
    db.execute("DELETE FROM tags g WHERE NOT EXISTS (SELECT 1 FROM task_tags tt WHERE tt.tag_id = g.id)")


def create_task(
    project_id: int,
    owner_id: int | None,
    title: str,
    description: str = "",
    priority: str = "medium",
    assignee_id: int | None = None,
    due_date: date | None = None,
    tags: list[str] | None = None,
) -> Row:
    task_id: int = db.execute(
        "INSERT INTO tasks (project_id, owner_id, title, description, priority, assignee_id, due_date, search_text)"
        " VALUES (:project_id, :owner_id, :title, :description, :priority, :assignee_id, :due_date, :search_text)"
        " RETURNING id",
        {
            "project_id": project_id,
            "owner_id": owner_id,
            "title": title,
            "description": description,
            "priority": priority,
            "assignee_id": assignee_id,
            "due_date": due_date,
            "search_text": search_text(title, description),
        },
    ).scalar_one()
    _set_tags(task_id, tags or [])
    db.commit()
    return _require(task_id)


def update_task(task_id: int, changes: dict[str, Any]) -> Row:
    """Apply ``changes`` (a subset of PATCHABLE plus ``tags``) to a task."""
    assignments = [f"{field} = :{field}" for field in PATCHABLE if field in changes]
    params = {field: changes[field] for field in PATCHABLE if field in changes}
    if "status" in changes:
        # completed_at is set on reaching done, kept while done, cleared on leaving it.
        done = changes["status"] == "done"
        assignments.append("completed_at = COALESCE(completed_at, now())" if done else "completed_at = NULL")
    if "title" in changes or "description" in changes:
        current = _require(task_id)
        assignments.append("search_text = :search_text")
        merged = {**current, **changes}
        params["search_text"] = search_text(merged["title"], merged["description"])
    if assignments:
        db.execute(f"UPDATE tasks SET {', '.join(assignments)} WHERE id = :id", {**params, "id": task_id})
    if "tags" in changes:
        _set_tags(task_id, changes["tags"])
    db.commit()
    return _require(task_id)


def set_status(task_id: int, status: str) -> Row:
    return update_task(task_id, {"status": status})


def delete_task(task_id: int) -> None:
    db.execute("DELETE FROM tasks WHERE id = :id", {"id": task_id})
    _drop_unused_tags()
    db.commit()


def list_tags() -> list[str]:
    return [r["name"] for r in db.rows("SELECT name FROM tags ORDER BY name")]


def _require(task_id: int) -> Row:
    task = get_task(task_id)
    assert task is not None
    return task
