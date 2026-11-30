"""Member accounts and login sessions.

Passwords are stored as salted hashes. A session is a random token held in a
cookie; only its SHA-256 is stored, so a leaked database cannot be replayed.
"""
import hashlib
import secrets
import sqlite3
from datetime import UTC, datetime, timedelta

from werkzeug.security import check_password_hash, generate_password_hash

from app.db import Row, get_db, row_to_dict
from app.errors import Conflict
from app.services.projects import MEMBER_COLUMNS, get_member

SESSION_LIFETIME = timedelta(days=14)
_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
# Checked when the email is unknown, so a miss costs the same as a wrong password.
_DUMMY_HASH = generate_password_hash(secrets.token_hex(16))


def _now() -> datetime:
    return datetime.now(UTC)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def register(name: str, email: str, password: str) -> Row:
    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO members (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email.lower(), generate_password_hash(password)),
        )
    except sqlite3.IntegrityError as exc:
        raise Conflict(f"{email} is already a member") from exc
    db.commit()
    member = get_member(cur.lastrowid or 0)
    assert member is not None
    return member


def authenticate(email: str, password: str) -> Row | None:
    row = get_db().execute(
        "SELECT id, password_hash FROM members WHERE email = ?", (email.strip().lower(),)
    ).fetchone()
    if not check_password_hash(row["password_hash"] if row else _DUMMY_HASH, password) or row is None:
        return None
    return get_member(row["id"])


def create_session(member_id: int) -> str:
    db = get_db()
    now = _now()
    db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now.strftime(_TIME_FORMAT),))
    token = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO sessions (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
        (_hash_token(token), member_id, (now + SESSION_LIFETIME).strftime(_TIME_FORMAT)),
    )
    db.commit()
    return token


def member_for_token(token: str) -> Row | None:
    row = get_db().execute(
        f"""
        SELECT {", ".join(f"m.{c.strip()}" for c in MEMBER_COLUMNS.split(","))}
        FROM sessions s JOIN members m ON m.id = s.member_id
        WHERE s.token_hash = ? AND s.expires_at > ?
        """,
        (_hash_token(token), _now().strftime(_TIME_FORMAT)),
    ).fetchone()
    return row_to_dict(row)


def delete_session(token: str) -> None:
    db = get_db()
    db.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token),))
    db.commit()
