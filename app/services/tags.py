"""Free-form task tags. Names are stored normalized (see ``app.models.normalize_tag``)."""
import sqlite3

from app.db import get_db, row_to_dict, rows_to_dicts


class Conflict(Exception):
    """Raised when renaming a tag to a name that is already taken."""


def set_task_tags(task_id, names):
    """Replace a task's tags. The caller commits."""
    db = get_db()
    db.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
    for name in names:
        db.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
        db.execute(
            "INSERT OR IGNORE INTO task_tags (task_id, tag_id) SELECT ?, id FROM tags WHERE name = ?",
            (task_id, name),
        )
    _delete_unused()


def _delete_unused():
    get_db().execute("DELETE FROM tags WHERE id NOT IN (SELECT tag_id FROM task_tags)")


def list_tags(project_id=None):
    """Tags in use, with how many tasks carry each (within one project if given)."""
    join_filter, params = ("AND t.project_id = ?", (project_id,)) if project_id is not None else ("", ())
    rows = get_db().execute(
        f"""
        SELECT g.id, g.name, COUNT(t.id) AS task_count
        FROM tags g
        JOIN task_tags tt ON tt.tag_id = g.id
        JOIN tasks t ON t.id = tt.task_id {join_filter}
        GROUP BY g.id
        ORDER BY g.name
        """,
        params,
    ).fetchall()
    return rows_to_dicts(rows)


def get_tag(tag_id):
    return row_to_dict(get_db().execute("SELECT * FROM tags WHERE id = ?", (tag_id,)).fetchone())


def rename_tag(tag_id, name):
    db = get_db()
    try:
        db.execute("UPDATE tags SET name = ? WHERE id = ?", (name, tag_id))
    except sqlite3.IntegrityError as exc:
        raise Conflict(f"a tag named {name!r} already exists") from exc
    db.commit()
    return get_tag(tag_id)
