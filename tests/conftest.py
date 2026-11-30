from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import create_app
from tests import database

Json = dict[str, Any]
MakeTask = Callable[..., Json]
Sql = Callable[[str], list[Any]]
PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def migrated_database() -> None:
    database.prepare()


@pytest.fixture
def app(migrated_database: None) -> Iterator[FastAPI]:
    """The app on an empty test database."""
    app = create_app(database.TEST_URL, cookie_secure=False, require_login=False)
    database.truncate(app.state.engine)
    yield app
    app.state.engine.dispose()


@pytest.fixture
def sql(app: FastAPI) -> Sql:
    """Run a statement straight against the test database; returns the first column of each row."""

    def _run(statement: str) -> list[Any]:
        with app.state.engine.begin() as conn:
            result = conn.execute(text(statement))
            return [row[0] for row in result] if result.returns_rows else []

    return _run


def register(client: TestClient, name: str, email: str) -> Json:
    res = client.post("/api/auth/register", json={"name": name, "email": email, "password": PASSWORD})
    assert res.status_code == 201, res.json()
    body: Json = res.json()
    return body


@pytest.fixture
def anon(app: FastAPI) -> TestClient:
    """A client with no session, on an app that requires login."""
    app.state.require_login = True
    return TestClient(app)


@pytest.fixture
def script(app: FastAPI) -> TestClient:
    """A client with no session, while login is optional (the default): how scripts call the API."""
    assert app.state.require_login is False
    return TestClient(app)


@pytest.fixture
def member(app: FastAPI) -> Json:
    """The member the default ``client`` is logged in as."""
    return register(TestClient(app), "Priya", "priya@example.com")


@pytest.fixture
def client(app: FastAPI, member: Json) -> TestClient:
    client = TestClient(app)
    res = client.post("/api/auth/login", json={"email": member["email"], "password": PASSWORD})
    assert res.status_code == 200
    return client


@pytest.fixture
def other(app: FastAPI) -> TestClient:
    """A second logged-in member (Marcus)."""
    client = TestClient(app)
    register(client, "Marcus", "marcus@example.com")
    return client


@pytest.fixture
def project(client: TestClient) -> Json:
    body: Json = client.post("/api/projects", json={"name": "Payments API"}).json()
    return body


@pytest.fixture
def make_task(client: TestClient, project: Json) -> MakeTask:
    def _make(title: str = "A task", **fields: Any) -> Json:
        payload = {"project_id": project["id"], "title": title, **fields}
        res = client.post("/api/tasks", json=payload)
        assert res.status_code == 201, res.json()
        body: Json = res.json()
        return body

    return _make
