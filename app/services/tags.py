"""Free-form task tags, matched case- and accent-insensitively."""
from app.db import get_db, rows_to_dicts
from app.text import tag_key


def set_task_tags(task_id, names):
    """Replace a task's tags. The caller commits."""
    db = get_db()
    db.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
    for name in names:
        key = tag_key(name)
        db.execute("INSERT OR IGNORE INTO tags (name, key) VALUES (?, ?)", (name, key))
        db.execute(
            "INSERT OR IGNORE INTO task_tags (task_id, tag_id) SELECT ?, id FROM tags WHERE key = ?",
            (task_id, key),
        )
    db.execute("DELETE FROM tags WHERE id NOT IN (SELECT tag_id FROM task_tags)")


def tags_for_tasks(task_ids):
    """Map each task id to its sorted tag names."""
    result = {task_id: [] for task_id in task_ids}
    if not task_ids:
        return result
    placeholders = ", ".join("?" for _ in task_ids)
    rows = get_db().execute(
        f"""
        SELECT tt.task_id, g.name
        FROM task_tags tt JOIN tags g ON g.id = tt.tag_id
        WHERE tt.task_id IN ({placeholders})
        ORDER BY g.key
        """,
        list(task_ids),
    ).fetchall()
    for row in rows:
        result[row["task_id"]].append(row["name"])
    return result


def list_tags(project_id=None):
    where, params = ("WHERE t.project_id = ?", (project_id,)) if project_id is not None else ("", ())
    rows = get_db().execute(
        f"""
        SELECT g.name, COUNT(*) AS task_count
        FROM tags g
        JOIN task_tags tt ON tt.tag_id = g.id
        JOIN tasks t ON t.id = tt.task_id
        {where}
        GROUP BY g.id
        ORDER BY g.key
        """,
        params,
    ).fetchall()
    return rows_to_dicts(rows)
