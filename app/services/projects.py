"""Projects and members."""
import sqlite3

from app.db import get_db, row_to_dict, rows_to_dicts


class Conflict(Exception):
    """Raised when a unique field is already taken."""


def list_projects():
    rows = get_db().execute(
        """
        SELECT p.*,
               COUNT(t.id) AS task_count,
               SUM(CASE WHEN t.status = 'done' THEN 1 ELSE 0 END) AS done_count
        FROM projects p
        LEFT JOIN tasks t ON t.project_id = p.id
        GROUP BY p.id
        ORDER BY p.name COLLATE NOCASE
        """
    ).fetchall()
    projects = rows_to_dicts(rows)
    for p in projects:
        p["done_count"] = p["done_count"] or 0
    return projects


def get_project(project_id):
    row = get_db().execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return row_to_dict(row)


def create_project(name, description=""):
    db = get_db()
    try:
        cur = db.execute("INSERT INTO projects (name, description) VALUES (?, ?)", (name, description))
    except sqlite3.IntegrityError as exc:
        raise Conflict(f"a project named {name!r} already exists") from exc
    db.commit()
    return get_project(cur.lastrowid)


def list_members():
    return rows_to_dicts(get_db().execute("SELECT * FROM members ORDER BY name COLLATE NOCASE").fetchall())


def get_member(member_id):
    row = get_db().execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    return row_to_dict(row)


def create_member(name, email):
    db = get_db()
    try:
        cur = db.execute("INSERT INTO members (name, email) VALUES (?, ?)", (name, email.lower()))
    except sqlite3.IntegrityError as exc:
        raise Conflict(f"{email} is already a member") from exc
    db.commit()
    return get_member(cur.lastrowid)
