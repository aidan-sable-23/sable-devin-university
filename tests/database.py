"""The Postgres database the tests run against.

Tests wipe this database, so its name must end in ``_test``. It is created on
first use and migrated with Alembic once per test run.
"""
import os

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, make_url, text

from app.db import database_url
from app.tables import metadata

TEST_URL = database_url(
    os.environ.get("TASKBOARD_TEST_DATABASE_URL", "postgresql://taskboard:taskboard@localhost:5432/taskboard_test")
)


def alembic_config() -> Config:
    config = Config("alembic.ini")
    config.attributes["url"] = TEST_URL
    return config


def prepare() -> None:
    """Create the test database if needed and bring it to a freshly migrated, empty state."""
    url = make_url(TEST_URL)
    name = url.database or ""
    assert name.endswith("_test"), f"refusing to wipe {name!r}: the test database name must end in _test"
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        if conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}).first() is None:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()
    engine = create_engine(TEST_URL)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    command.upgrade(alembic_config(), "head")


def truncate(engine: Engine) -> None:
    tables = ", ".join(table.name for table in metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
