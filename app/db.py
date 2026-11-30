"""SQLite access for Taskboard.

One connection per request, stored on Flask's ``g``. The schema lives in
``schema.sql`` and is applied by ``init_db``.
"""
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from flask import current_app, g

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

Row = dict[str, Any]


def _casefold(value: str | None) -> str | None:
    return value.casefold() if value is not None else None


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        # SQLite's lower() and LIKE only fold ASCII; search needs full Unicode folding.
        conn.create_function("casefold", 1, _casefold, deterministic=True)
        g.db = conn
    db: sqlite3.Connection = g.db
    return db


def close_db(_exc: BaseException | None = None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db() -> None:
    db = get_db()
    db.executescript(SCHEMA_PATH.read_text())
    db.commit()


def row_to_dict(row: sqlite3.Row | None) -> Row | None:
    return dict(row) if row is not None else None


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list[Row]:
    return [dict(r) for r in rows]
