import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth import COOKIE
from tests.conftest import PASSWORD, Json, MakeTask, Sql


def test_register_logs_in_and_hides_the_password(anon: TestClient) -> None:
    res = anon.post("/api/auth/register", json={"name": " Lena ", "email": "Lena@Example.com", "password": PASSWORD})
    assert res.status_code == 201
    member = res.json()
    assert member["name"] == "Lena"
    assert member["email"] == "lena@example.com"
    assert "password_hash" not in member
    assert anon.get("/api/auth/me").json() == member


def test_password_is_stored_hashed(sql: Sql, member: Json) -> None:
    [stored] = sql("SELECT password_hash FROM members")
    assert stored.startswith("$argon2id$")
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
def test_register_validates(anon: TestClient, body: Json | None) -> None:
    res = anon.post("/api/auth/register", json=body)
    assert res.status_code == 400
    assert res.json()["errors"]


def test_register_email_is_unique(anon: TestClient, member: Json) -> None:
    res = anon.post("/api/auth/register", json={"name": "P", "email": "PRIYA@example.com", "password": PASSWORD})
    assert res.status_code == 409


def test_login_sets_an_http_only_cookie(anon: TestClient, member: Json) -> None:
    res = anon.post("/api/auth/login", json={"email": " PRIYA@example.com ", "password": PASSWORD})
    assert res.status_code == 200
    assert res.json() == member
    cookie = res.headers["Set-Cookie"]
    assert cookie.startswith(f"{COOKIE}=")
    assert "HttpOnly" in cookie and "samesite=lax" in cookie.lower() and "Secure" not in cookie


def test_cookie_is_secure_when_configured(app: FastAPI, member: Json) -> None:
    app.state.cookie_secure = True
    res = TestClient(app).post("/api/auth/login", json={"email": member["email"], "password": PASSWORD})
    assert "Secure" in res.headers["Set-Cookie"]


@pytest.mark.parametrize("email, password", [("priya@example.com", "wrong password"), ("nobody@example.com", PASSWORD)])
def test_login_rejects_bad_credentials(anon: TestClient, member: Json, email: str, password: str) -> None:
    res = anon.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 401
    assert "Set-Cookie" not in res.headers


@pytest.mark.parametrize(
    "path", ["/api/tasks", "/api/tasks/1", "/api/tasks/export.csv", "/api/projects", "/api/members", "/api/stats"]
)
def test_api_requires_login(anon: TestClient, path: str) -> None:
    assert anon.get(path).status_code == 401


def test_me_requires_login(anon: TestClient) -> None:
    assert anon.get("/api/auth/me").status_code == 401


def test_a_made_up_cookie_is_rejected(anon: TestClient) -> None:
    anon.cookies.set(COOKIE, "made-up")
    assert anon.get("/api/tasks").status_code == 401


def test_logout_ends_the_session_on_the_server(app: FastAPI, client: TestClient) -> None:
    cookie = client.cookies.get(COOKIE)
    assert cookie is not None
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    replay = TestClient(app)
    replay.cookies.set(COOKIE, cookie)
    assert replay.get("/api/auth/me").status_code == 401


def test_logout_without_a_session_is_fine(anon: TestClient) -> None:
    assert anon.post("/api/auth/logout").status_code == 200


def test_expired_sessions_stop_working_and_are_purged(
    app: FastAPI, client: TestClient, member: Json, sql: Sql
) -> None:
    sql("UPDATE sessions SET expires_at = '2000-01-01 00:00:00+00'")
    assert client.get("/api/auth/me").status_code == 401
    TestClient(app).post("/api/auth/login", json={"email": member["email"], "password": PASSWORD})
    assert sql("SELECT COUNT(*) FROM sessions") == [1]


def test_public_pages_do_not_need_login(anon: TestClient) -> None:
    assert anon.get("/healthz").json() == {"ok": True}
    assert anon.get("/").status_code in (200, 503)


def test_tasks_record_their_owner(client: TestClient, member: Json, make_task: MakeTask) -> None:
    assert make_task()["owner_id"] == member["id"]


def test_everyone_sees_the_whole_board(other: TestClient, make_task: MakeTask) -> None:
    task = make_task("shared")
    assert [t["title"] for t in other.get("/api/tasks").json()["items"]] == ["shared"]
    assert other.get(f"/api/tasks/{task['id']}").status_code == 200


def test_only_owner_or_assignee_can_change_a_task(other: TestClient, make_task: MakeTask) -> None:
    task = make_task()
    url = f"/api/tasks/{task['id']}"
    assert other.patch(url, json={"title": "hijacked"}).status_code == 403
    assert other.post(f"{url}/start").status_code == 403
    assert other.delete(url).status_code == 403
    assert other.get(url).json()["title"] == "A task"


def test_assignee_can_change_a_task(client: TestClient, other: TestClient, make_task: MakeTask) -> None:
    marcus = other.get("/api/auth/me").json()
    task = make_task(assignee_id=marcus["id"])
    res = other.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    assert res.status_code == 200
    assert res.json()["status"] == "done"


def test_scripts_can_use_the_api_without_logging_in(script: TestClient) -> None:
    project = script.post("/api/projects", json={"name": "Scripts"})
    assert project.status_code == 201
    member = script.post("/api/members", json={"name": "Bot", "email": "Bot@example.com"})
    assert member.status_code == 201
    assert member.json()["email"] == "bot@example.com"
    created = script.post(
        "/api/tasks", json={"project_id": project.json()["id"], "title": "Nightly", "assignee_id": member.json()["id"]}
    )
    assert created.status_code == 201
    task = created.json()
    assert task["owner_id"] is None
    url = f"/api/tasks/{task['id']}"
    assert script.post(f"{url}/start").json()["status"] == "in_progress"
    assert script.patch(url, json={"status": "done"}).json()["completed_at"] is not None
    for path in ("/api/tasks", "/api/tasks/export.csv", "/api/projects", "/api/members", "/api/stats", url):
        assert script.get(path).status_code == 200
    assert script.delete(url).status_code == 204


def test_me_needs_a_session_even_when_login_is_optional(script: TestClient) -> None:
    assert script.get("/api/auth/me").status_code == 401


def test_without_a_login_any_task_can_be_changed(script: TestClient, make_task: MakeTask) -> None:
    task = make_task("Owned by Priya")
    assert script.patch(f"/api/tasks/{task['id']}", json={"title": "Changed by a script"}).status_code == 200


def test_a_task_without_an_owner_can_be_changed_by_any_member(
    script: TestClient, other: TestClient, project: Json
) -> None:
    task = script.post("/api/tasks", json={"project_id": project["id"], "title": "From a script"}).json()
    assert other.patch(f"/api/tasks/{task['id']}", json={"status": "done"}).status_code == 200


def test_a_member_added_without_a_password_cannot_log_in(script: TestClient) -> None:
    assert script.post("/api/members", json={"name": "Bot", "email": "bot@example.com"}).status_code == 201
    assert script.post("/api/members", json={"name": "Bot", "email": "bot@example.com"}).status_code == 409
    assert script.post("/api/auth/login", json={"email": "bot@example.com", "password": ""}).status_code == 401
    register = {"name": "Bot", "email": "bot@example.com", "password": PASSWORD}
    assert script.post("/api/auth/register", json=register).status_code == 409


def test_adding_a_member_needs_login_when_required(anon: TestClient) -> None:
    assert anon.post("/api/members", json={"name": "Bot", "email": "bot@example.com"}).status_code == 401
