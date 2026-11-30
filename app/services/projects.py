"""Projects and members."""
from sqlalchemy.exc import IntegrityError

from app import db
from app.db import Row
from app.errors import Conflict

# Never select password_hash for API responses.
MEMBER_COLUMNS = "id, name, email, created_at"


def list_projects() -> list[Row]:
    return db.rows(
        """
        SELECT p.id, p.name, p.description, p.created_at,
               COUNT(t.id) AS task_count,
               COUNT(t.id) FILTER (WHERE t.status = 'done') AS done_count
        FROM projects p
        LEFT JOIN tasks t ON t.project_id = p.id
        GROUP BY p.id
        ORDER BY lower(p.name), p.id
        """
    )


def get_project(project_id: int) -> Row | None:
    return db.row("SELECT id, name, description, created_at FROM projects WHERE id = :id", {"id": project_id})


def create_project(name: str, description: str = "") -> Row:
    try:
        project_id: int = db.execute(
            "INSERT INTO projects (name, description) VALUES (:name, :description) RETURNING id",
            {"name": name, "description": description},
        ).scalar_one()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict(f"a project named {name!r} already exists") from exc
    db.commit()
    project = get_project(project_id)
    assert project is not None
    return project


def create_member(name: str, email: str, password_hash: str | None = None) -> Row:
    try:
        member_id: int = db.execute(
            "INSERT INTO members (name, email, password_hash) VALUES (:name, :email, :hash) RETURNING id",
            {"name": name, "email": email.lower(), "hash": password_hash},
        ).scalar_one()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict(f"{email} is already a member") from exc
    db.commit()
    member = get_member(member_id)
    assert member is not None
    return member


def list_members() -> list[Row]:
    return db.rows(f"SELECT {MEMBER_COLUMNS} FROM members ORDER BY lower(name), id")


def get_member(member_id: int) -> Row | None:
    return db.row(f"SELECT {MEMBER_COLUMNS} FROM members WHERE id = :id", {"id": member_id})
