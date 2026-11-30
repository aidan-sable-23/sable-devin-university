"""Member accounts and login sessions.

Passwords are stored as Argon2 hashes. A session is a random token held in a
cookie; only its SHA-256 is stored, so a leaked database cannot be replayed.
"""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app import db
from app.db import Row
from app.services.projects import MEMBER_COLUMNS, create_member, get_member

SESSION_LIFETIME = timedelta(days=14)
_hasher = PasswordHasher()
# Checked when the email is unknown, so a miss costs the same as a wrong password.
_DUMMY_HASH = _hasher.hash(secrets.token_hex(16))


def _now() -> datetime:
    return datetime.now(UTC)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _password_matches(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def register(name: str, email: str, password: str) -> Row:
    return create_member(name, email, _hasher.hash(password))


def authenticate(email: str, password: str) -> Row | None:
    found = db.row("SELECT id, password_hash FROM members WHERE email = :email", {"email": email.strip().lower()})
    # A member without a password (added through POST /api/members) cannot log in.
    stored = found["password_hash"] if found and found["password_hash"] else _DUMMY_HASH
    if not _password_matches(stored, password) or stored is _DUMMY_HASH or found is None:
        return None
    return get_member(found["id"])


def create_session(member_id: int) -> str:
    now = _now()
    db.execute("DELETE FROM sessions WHERE expires_at <= :now", {"now": now})
    token = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO sessions (token_hash, member_id, expires_at) VALUES (:token_hash, :member_id, :expires_at)",
        {"token_hash": _hash_token(token), "member_id": member_id, "expires_at": now + SESSION_LIFETIME},
    )
    db.commit()
    return token


def member_for_token(token: str) -> Row | None:
    return db.row(
        f"""
        SELECT {", ".join(f"m.{c.strip()}" for c in MEMBER_COLUMNS.split(","))}
        FROM sessions s JOIN members m ON m.id = s.member_id
        WHERE s.token_hash = :token_hash AND s.expires_at > :now
        """,
        {"token_hash": _hash_token(token), "now": _now()},
    )


def delete_session(token: str) -> None:
    db.execute("DELETE FROM sessions WHERE token_hash = :token_hash", {"token_hash": _hash_token(token)})
    db.commit()
