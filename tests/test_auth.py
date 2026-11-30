import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.auth import COOKIE
from app.db import get_db
from tests.conftest import PASSWORD, Json, MakeTask


def test_register_logs_in_and_hides_the_password(anon: FlaskClient) -> None:
    res = anon.post("/api/auth/register", json={"name": " Lena ", "email": "Lena@Example.com", "password": PASSWORD})
    assert res.status_code == 201
    member = res.get_json()
    assert member["name"] == "Lena"
    assert member["email"] == "lena@example.com"
    assert "password_hash" not in member
    assert anon.get("/api/auth/me").get_json() == member


def test_password_is_stored_hashed(app: Flask, member: Json) -> None:
    with app.app_context():
        stored = get_db().execute("SELECT password_hash FROM members").fetchone()[0]
    assert PASSWORD not in stored


@pytest.mark.parametrize(
    "body",
    [
        {"name": "P", "email": "not-an-email", "password": PASSWORD},
        {"name": "P", "email": "p@example.com", "password": "short"},
        {"name": "", "email": "p@example.com", "password": PASSWORD},
        {"name": "P", "email": "p@example.com", "password": PASSWORD, "admin": True},
        None,
    ],
)
def test_register_validates(anon: FlaskClient, body: Json | None) -> None:
    res = anon.post("/api/auth/register", json=body)
    assert res.status_code == 400
    assert res.get_json()["errors"]


def test_register_email_is_unique(anon: FlaskClient, member: Json) -> None:
    res = anon.post("/api/auth/register", json={"name": "P", "email": "PRIYA@example.com", "password": PASSWORD})
    assert res.status_code == 409


def test_login_sets_an_http_only_cookie(anon: FlaskClient, member: Json) -> None:
    res = anon.post("/api/auth/login", json={"email": " PRIYA@example.com ", "password": PASSWORD})
    assert res.status_code == 200
    assert res.get_json() == member
    cookie = res.headers["Set-Cookie"]
    assert cookie.startswith(f"{COOKIE}=")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Secure" not in cookie


def test_cookie_is_secure_when_configured(app: Flask, member: Json) -> None:
    app.config["COOKIE_SECURE"] = True
    res = app.test_client().post("/api/auth/login", json={"email": member["email"], "password": PASSWORD})
    assert "Secure" in res.headers["Set-Cookie"]


@pytest.mark.parametrize("email, password", [("priya@example.com", "wrong password"), ("nobody@example.com", PASSWORD)])
def test_login_rejects_bad_credentials(anon: FlaskClient, member: Json, email: str, password: str) -> None:
    res = anon.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 401
    assert "Set-Cookie" not in res.headers


@pytest.mark.parametrize(
    "path", ["/api/tasks", "/api/tasks/1", "/api/tasks/export.csv", "/api/projects", "/api/members", "/api/stats"]
)
def test_api_requires_login(anon: FlaskClient, path: str) -> None:
    assert anon.get(path).status_code == 401


def test_me_requires_login(anon: FlaskClient) -> None:
    assert anon.get("/api/auth/me").status_code == 401


def test_a_made_up_cookie_is_rejected(anon: FlaskClient) -> None:
    anon.set_cookie(COOKIE, "made-up")
    assert anon.get("/api/tasks").status_code == 401


def test_logout_ends_the_session_on_the_server(app: Flask, client: FlaskClient) -> None:
    cookie = client.get_cookie(COOKIE)
    assert cookie is not None
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    replay = app.test_client()
    replay.set_cookie(COOKIE, cookie.value)
    assert replay.get("/api/auth/me").status_code == 401


def test_logout_without_a_session_is_fine(anon: FlaskClient) -> None:
    assert anon.post("/api/auth/logout").status_code == 200


def test_expired_sessions_stop_working_and_are_purged(app: Flask, client: FlaskClient, member: Json) -> None:
    with app.app_context():
        db = get_db()
        db.execute("UPDATE sessions SET expires_at = '2000-01-01 00:00:00'")
        db.commit()
    assert client.get("/api/auth/me").status_code == 401
    app.test_client().post("/api/auth/login", json={"email": member["email"], "password": PASSWORD})
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1


def test_public_pages_do_not_need_login(anon: FlaskClient) -> None:
    assert anon.get("/healthz").get_json() == {"ok": True}
    assert anon.get("/").status_code in (200, 503)


def test_tasks_record_their_owner(client: FlaskClient, member: Json, make_task: MakeTask) -> None:
    assert make_task()["owner_id"] == member["id"]


def test_everyone_sees_the_whole_board(other: FlaskClient, make_task: MakeTask) -> None:
    task = make_task("shared")
    assert [t["title"] for t in other.get("/api/tasks").get_json()["items"]] == ["shared"]
    assert other.get(f"/api/tasks/{task['id']}").status_code == 200


def test_only_owner_or_assignee_can_change_a_task(other: FlaskClient, make_task: MakeTask) -> None:
    task = make_task()
    url = f"/api/tasks/{task['id']}"
    assert other.patch(url, json={"title": "hijacked"}).status_code == 403
    assert other.post(f"{url}/start").status_code == 403
    assert other.delete(url).status_code == 403
    assert other.get(url).get_json()["title"] == "A task"


def test_assignee_can_change_a_task(client: FlaskClient, other: FlaskClient, make_task: MakeTask) -> None:
    marcus = other.get("/api/auth/me").get_json()
    task = make_task(assignee_id=marcus["id"])
    res = other.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    assert res.status_code == 200
    assert res.get_json()["status"] == "done"
