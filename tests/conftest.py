import pytest

from app import create_app
from app.db import init_db


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})
    with app.app_context():
        init_db()
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def project(client):
    return client.post("/api/projects", json={"name": "Payments API"}).get_json()


@pytest.fixture
def member(client):
    return client.post("/api/members", json={"name": "Priya", "email": "priya@example.com"}).get_json()


@pytest.fixture
def make_task(client, project):
    def _make(title="A task", **fields):
        payload = {"project_id": project["id"], "title": title, **fields}
        res = client.post("/api/tasks", json=payload)
        assert res.status_code == 201, res.get_json()
        return res.get_json()

    return _make
