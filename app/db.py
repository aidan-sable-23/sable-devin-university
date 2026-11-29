"""SQLite access for Taskboard.

One connection per request, stored on Flask's ``g``. The schema lives in
``schema.sql`` and is applied by ``init_db``.
"""
import sqlite3
from pathlib import Path

from flask import current_app, g

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db() -> None:
    db = get_db()
    db.executescript(SCHEMA_PATH.read_text())
    db.commit()


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def rows_to_dicts(rows) -> list[dict]:
    return [dict(r) for r in rows]


def where_clause(alias: str = "", **filters) -> tuple[str, list]:
    """Build ``WHERE col = ? AND ...`` from the filters that are not None."""
    prefix = f"{alias}." if alias else ""
    clauses, params = [], []
    for column, value in filters.items():
        if value is not None:
            clauses.append(f"{prefix}{column} = ?")
            params.append(value)
    return (f"WHERE {' AND '.join(clauses)}" if clauses else ""), params
