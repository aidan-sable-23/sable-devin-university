"""Projects and members."""
import sqlite3

from app.db import Row, get_db, row_to_dict, rows_to_dicts
from app.errors import Conflict

# Never select password_hash for API responses.
MEMBER_COLUMNS = "id, name, email, created_at"


def list_projects() -> list[Row]:
    rows = get_db().execute(
        """
        SELECT p.*,
               COUNT(t.id) AS task_count,
               COALESCE(SUM(t.status = 'done'), 0) AS done_count
        FROM projects p
        LEFT JOIN tasks t ON t.project_id = p.id
        GROUP BY p.id
        ORDER BY p.name COLLATE NOCASE
        """
    ).fetchall()
    return rows_to_dicts(rows)


def get_project(project_id: int) -> Row | None:
    row = get_db().execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return row_to_dict(row)


def create_project(name: str, description: str = "") -> Row:
    db = get_db()
    try:
        cur = db.execute("INSERT INTO projects (name, description) VALUES (?, ?)", (name, description))
    except sqlite3.IntegrityError as exc:
        raise Conflict(f"a project named {name!r} already exists") from exc
    db.commit()
    project = get_project(cur.lastrowid or 0)
    assert project is not None
    return project


def list_members() -> list[Row]:
    rows = get_db().execute(f"SELECT {MEMBER_COLUMNS} FROM members ORDER BY name COLLATE NOCASE").fetchall()
    return rows_to_dicts(rows)


def get_member(member_id: int) -> Row | None:
    row = get_db().execute(f"SELECT {MEMBER_COLUMNS} FROM members WHERE id = ?", (member_id,)).fetchone()
    return row_to_dict(row)
