from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from app.db import init_db

Json = dict[str, Any]
MakeTask = Callable[..., Json]
PASSWORD = "correct horse battery"


@pytest.fixture
def app(tmp_path: Any) -> Iterator[Flask]:
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})
    with app.app_context():
        init_db()
    yield app


def register(client: FlaskClient, name: str, email: str) -> Json:
    res = client.post("/api/auth/register", json={"name": name, "email": email, "password": PASSWORD})
    assert res.status_code == 201, res.get_json()
    body: Json = res.get_json()
    return body


@pytest.fixture
def anon(app: Flask) -> FlaskClient:
    """A client with no session."""
    return app.test_client()


@pytest.fixture
def member(app: Flask) -> Json:
    """The member the default ``client`` is logged in as."""
    return register(app.test_client(), "Priya", "priya@example.com")


@pytest.fixture
def client(app: Flask, member: Json) -> FlaskClient:
    client = app.test_client()
    res = client.post("/api/auth/login", json={"email": member["email"], "password": PASSWORD})
    assert res.status_code == 200
    return client


@pytest.fixture
def other(app: Flask) -> FlaskClient:
    """A second logged-in member (Marcus)."""
    client = app.test_client()
    register(client, "Marcus", "marcus@example.com")
    return client


@pytest.fixture
def project(client: FlaskClient) -> Json:
    body: Json = client.post("/api/projects", json={"name": "Payments API"}).get_json()
    return body


@pytest.fixture
def make_task(client: FlaskClient, project: Json) -> MakeTask:
    def _make(title: str = "A task", **fields: Any) -> Json:
        payload = {"project_id": project["id"], "title": title, **fields}
        res = client.post("/api/tasks", json=payload)
        assert res.status_code == 201, res.get_json()
        body: Json = res.get_json()
        return body

    return _make
