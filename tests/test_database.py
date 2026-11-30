"""The database layer: URLs, sessions, migrations and the seed script."""

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import create_app, db, seed
from app.seed import MEMBERS, PROJECTS, SEED_PASSWORD
from app.tables import metadata
from tests import database
from tests.conftest import Sql


@pytest.mark.parametrize(
    "url, expected",
    [
        ("postgresql://u:p@host:5432/name", "postgresql+psycopg://u:p@host:5432/name"),
        ("postgres://u:p@host/name", "postgresql+psycopg://u:p@host/name"),
        ("postgresql+psycopg://u:p@host/name", "postgresql+psycopg://u:p@host/name"),
    ],
)
def test_database_url_uses_the_psycopg_driver(url: str, expected: str) -> None:
    assert db.database_url(url) == expected


def test_database_url_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@elsewhere/name")
    assert db.database_url() == "postgresql+psycopg://u:p@elsewhere/name"
    monkeypatch.delenv("DATABASE_URL")
    assert db.database_url() == db.database_url(db.DEFAULT_URL)


def test_services_need_a_session() -> None:
    with pytest.raises(RuntimeError, match="no database session"):
        db.get_db()


def test_cookie_secure_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TASKBOARD_COOKIE_SECURE", "1")
    assert create_app(database.TEST_URL).state.cookie_secure is True


def test_migrations_match_the_tables(app: FastAPI) -> None:
    """Fails when tables.py changes without a new migration."""
    with app.state.engine.connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), metadata) == []


def test_migrations_can_be_undone_and_reapplied(app: FastAPI, sql: Sql) -> None:
    tables = "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public'"
    command.downgrade(database.alembic_config(), "base")
    assert sql(tables) == [1]  # only alembic_version is left
    command.upgrade(database.alembic_config(), "head")
    assert sql(tables) == [len(metadata.tables) + 1]


def test_seed_loads_sample_data_once(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("DATABASE_URL", database.TEST_URL)
    seed.main()
    assert "Seeded" in capsys.readouterr().out
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": MEMBERS[0][1], "password": SEED_PASSWORD}).status_code == 200
    page = client.get("/api/tasks").json()
    assert page["total"] == sum(len(items) for items in PROJECTS.values())
    assert {t["status"] for t in page["items"]} == {"todo", "in_progress", "done"}
    assert client.get("/api/tasks?overdue=true").json()["total"] == 2

    seed.main()
    assert "nothing was changed" in capsys.readouterr().out
    assert len(client.get("/api/members").json()) == len(MEMBERS)


def test_timestamps_are_iso_8601_and_dates_are_plain(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", database.TEST_URL)
    seed.main()
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": MEMBERS[0][1], "password": SEED_PASSWORD})
    task = next(t for t in client.get("/api/tasks").json()["items"] if t["due_date"] and t["completed_at"])
    assert len(task["due_date"]) == len("2030-01-31")
    assert "T" in task["created_at"] and task["created_at"].endswith("Z")


def test_validation_errors_are_400_with_the_field(app: FastAPI) -> None:
    res = TestClient(app).post("/api/auth/login", json={"email": "a@example.com"})
    assert res.status_code == 400
    assert res.json() == {"errors": [{"type": "missing", "loc": ["body", "password"], "msg": "Field required"}]}


def test_login_is_optional_unless_the_environment_requires_it(monkeypatch: pytest.MonkeyPatch) -> None:
    assert create_app(database.TEST_URL).state.require_login is False
    monkeypatch.setenv("TASKBOARD_REQUIRE_LOGIN", "1")
    assert create_app(database.TEST_URL).state.require_login is True
