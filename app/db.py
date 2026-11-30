"""Postgres access for Taskboard.

Each request gets one connection, opened on first use and returned to the
pool when the request ends. The services reach it through ``get_db``. The
schema is in ``tables.py`` and is created by the Alembic migrations.
"""
import os
from collections.abc import AsyncIterator, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import Connection, CursorResult, Engine, create_engine, text

DEFAULT_URL = "postgresql://taskboard:taskboard@localhost:5432/taskboard"

Row = dict[str, Any]


def database_url(url: str | None = None) -> str:
    """The SQLAlchemy URL for ``url`` (default: ``DATABASE_URL``), using the psycopg 3 driver."""
    url = url or os.environ.get("DATABASE_URL") or DEFAULT_URL
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url.removeprefix(prefix)
    return url


def make_engine(url: str | None = None) -> Engine:
    return create_engine(database_url(url), pool_pre_ping=True)


class Session:
    """One unit of work: a connection that is opened on first use."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._conn: Connection | None = None

    @property
    def conn(self) -> Connection:
        if self._conn is None:
            self._conn = self._engine.connect()
        return self._conn

    def close(self) -> None:
        """Return the connection to the pool; anything not committed is rolled back."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None


_current: ContextVar[Session | None] = ContextVar("taskboard_db_session", default=None)


@contextmanager
def session(engine: Engine) -> Iterator[None]:
    """Run a block of service calls outside a request (the seed script, tests)."""
    current = Session(engine)
    token = _current.set(current)
    try:
        yield
    finally:
        current.close()
        _current.reset(token)


async def request_session(request: Request) -> AsyncIterator[None]:
    """FastAPI dependency: the database session of one request.

    It is async so the context variable is set in the request's own context,
    which the threadpool copies for the (sync) route functions.
    """
    current = Session(request.app.state.engine)
    _current.set(current)
    try:
        yield
    finally:
        await run_in_threadpool(current.close)


def get_db() -> Connection:
    current = _current.get()
    if current is None:
        raise RuntimeError("no database session: use db.session(engine) outside a request")
    return current.conn


def execute(sql: str, params: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None) -> CursorResult[Any]:
    return get_db().execute(text(sql), params)


def rows(sql: str, params: Mapping[str, Any] | None = None) -> list[Row]:
    return [dict(r) for r in execute(sql, params).mappings()]


def row(sql: str, params: Mapping[str, Any] | None = None) -> Row | None:
    found = execute(sql, params).mappings().first()
    return dict(found) if found is not None else None


def commit() -> None:
    get_db().commit()


def rollback() -> None:
    get_db().rollback()
