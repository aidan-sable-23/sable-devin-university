from flask import Flask

from app.seed import MEMBERS, PROJECTS, SEED_PASSWORD
from tests.conftest import Json


def test_init_db_resets_the_database(app: Flask, member: Json) -> None:
    result = app.test_cli_runner().invoke(args=["init-db"])
    assert "Initialized" in result.output
    res = app.test_client().post("/api/auth/login", json={"email": member["email"], "password": "x" * 8})
    assert res.status_code == 401


def test_seed_loads_sample_data(app: Flask) -> None:
    result = app.test_cli_runner().invoke(args=["seed"])
    assert "Seeded" in result.output
    client = app.test_client()
    assert client.post("/api/auth/login", json={"email": MEMBERS[0][1], "password": SEED_PASSWORD}).status_code == 200
    page = client.get("/api/tasks").get_json()
    assert page["total"] == sum(len(items) for items in PROJECTS.values())
    assert {t["status"] for t in page["items"]} == {"todo", "in_progress", "done"}
    assert client.get("/api/tasks?overdue=true").get_json()["total"] == 2
    assert len(client.get("/api/members").get_json()) == len(MEMBERS)
