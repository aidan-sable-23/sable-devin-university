from datetime import date, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.conftest import Json, MakeTask, Sql, register

YESTERDAY = (date.today() - timedelta(days=2)).isoformat()
NEXT_YEAR = (date.today() + timedelta(days=365)).isoformat()


def titles(client: TestClient, query: str = "") -> list[str]:
    res = client.get(f"/api/tasks{query}")
    assert res.status_code == 200, res.json()
    return [t["title"] for t in res.json()["items"]]


def test_create_task(client: TestClient, project: Json) -> None:
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "  Write the runbook  "})
    assert res.status_code == 201
    task = res.json()
    assert task["title"] == "Write the runbook"
    assert task["status"] == "todo"
    assert task["priority"] == "medium"
    assert task["due_date"] is None
    assert task["tags"] == []
    assert task["overdue"] is False


def test_create_task_rejects_unknown_priority(client: TestClient, project: Json) -> None:
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "priority": "urgent"})
    assert res.status_code == 400


def test_create_task_unknown_project(client: TestClient) -> None:
    res = client.post("/api/tasks", json={"project_id": 999, "title": "x"})
    assert res.status_code == 404


def test_create_task_unknown_assignee(client: TestClient, project: Json) -> None:
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "assignee_id": 999})
    assert res.status_code == 404


def test_create_task_with_assignee(make_task: MakeTask, member: Json) -> None:
    task = make_task(assignee_id=member["id"])
    assert task["assignee_id"] == member["id"]


def test_get_task(client: TestClient, make_task: MakeTask) -> None:
    task = make_task(tags=["b", "a"])
    assert client.get(f"/api/tasks/{task['id']}").json() == task


def test_get_task_not_found(client: TestClient) -> None:
    assert client.get("/api/tasks/42").status_code == 404


def test_start_task(client: TestClient, make_task: MakeTask) -> None:
    task = make_task()
    res = client.post(f"/api/tasks/{task['id']}/start")
    assert res.json()["status"] == "in_progress"


def test_start_task_not_found(client: TestClient) -> None:
    assert client.post("/api/tasks/42/start").status_code == 404


# Listing


def test_list_tasks_filters_by_status(client: TestClient, make_task: MakeTask) -> None:
    a = make_task("a")
    make_task("b")
    client.post(f"/api/tasks/{a['id']}/start")
    page = client.get("/api/tasks?status=in_progress").json()
    assert [t["title"] for t in page["items"]] == ["a"]
    assert page["total"] == 1


def test_list_tasks_filters_by_project_and_assignee(client: TestClient, make_task: MakeTask, member: Json) -> None:
    make_task("mine", assignee_id=member["id"])
    make_task("nobody's")
    other = client.post("/api/projects", json={"name": "Other"}).json()
    client.post("/api/tasks", json={"project_id": other["id"], "title": "elsewhere"})
    assert titles(client, f"?assignee_id={member['id']}") == ["mine"]
    assert titles(client, f"?project_id={other['id']}") == ["elsewhere"]


def test_list_tasks_rejects_unknown_status(client: TestClient) -> None:
    assert client.get("/api/tasks?status=blocked").status_code == 400


def test_list_tasks_sorts_by_priority(client: TestClient, make_task: MakeTask) -> None:
    make_task("low one", priority="low")
    make_task("high one", priority="high")
    make_task("medium one")
    assert titles(client, "?sort=priority") == ["high one", "medium one", "low one"]
    assert titles(client, "?sort=-priority") == ["low one", "medium one", "high one"]


def test_list_tasks_sorts_by_title(client: TestClient, make_task: MakeTask) -> None:
    make_task("banana")
    make_task("Apple")
    assert titles(client, "?sort=title") == ["Apple", "banana"]
    assert titles(client, "?sort=-title") == ["banana", "Apple"]


def test_list_tasks_rejects_bad_sort(client: TestClient) -> None:
    assert client.get("/api/tasks?sort=drop_table").status_code == 400


def test_list_tasks_respects_limit(client: TestClient, make_task: MakeTask) -> None:
    for i in range(5):
        make_task(f"task {i}")
    page = client.get("/api/tasks?limit=2").json()
    assert [t["title"] for t in page["items"]] == ["task 0", "task 1"]
    assert page["total"] == 5
    assert page["limit"] == 2


def test_list_tasks_limit_and_offset(client: TestClient, make_task: MakeTask) -> None:
    for i in range(5):
        make_task(f"task {i}")
    assert titles(client, "?limit=2&offset=3") == ["task 3", "task 4"]
    assert titles(client, "?limit=2&offset=4") == ["task 4"]


@pytest.mark.parametrize("query", ["?limit=0", "?limit=201", "?offset=-1", "?limit=two"])
def test_list_tasks_rejects_bad_paging(client: TestClient, query: str) -> None:
    assert client.get(f"/api/tasks{query}").status_code == 400


def test_list_tasks_offset(client: TestClient, make_task: MakeTask) -> None:
    for i in range(3):
        make_task(f"task {i}")
    page = client.get("/api/tasks?offset=2").json()
    assert [t["title"] for t in page["items"]] == ["task 2"]


# PATCH and DELETE


def test_patch_marks_a_task_done_and_back(client: TestClient, make_task: MakeTask) -> None:
    url = f"/api/tasks/{make_task()['id']}"
    done = client.patch(url, json={"status": "done"}).json()
    assert done["status"] == "done"
    assert done["completed_at"] is not None
    again = client.patch(url, json={"status": "done", "title": "Still done"}).json()
    assert again["completed_at"] == done["completed_at"]
    reopened = client.patch(url, json={"status": "todo"}).json()
    assert reopened["status"] == "todo"
    assert reopened["completed_at"] is None


def test_patch_changes_only_the_given_fields(client: TestClient, make_task: MakeTask, member: Json) -> None:
    task = make_task("Old", priority="low", description="keep me", tags=["keep"])
    res = client.patch(f"/api/tasks/{task['id']}", json={"title": " New ", "assignee_id": member["id"]})
    assert res.status_code == 200
    body = res.json()
    assert (body["title"], body["assignee_id"]) == ("New", member["id"])
    assert (body["priority"], body["description"], body["tags"]) == ("low", "keep me", ["keep"])
    body = client.patch(f"/api/tasks/{task['id']}", json={"priority": "high", "description": "new"}).json()
    assert (body["priority"], body["description"], body["title"]) == ("high", "new", "New")


def test_patch_can_unassign_and_clear_the_due_date(client: TestClient, make_task: MakeTask, member: Json) -> None:
    task = make_task(assignee_id=member["id"], due_date=NEXT_YEAR)
    body = client.patch(f"/api/tasks/{task['id']}", json={"assignee_id": None, "due_date": None}).json()
    assert body["assignee_id"] is None
    assert body["due_date"] is None


@pytest.mark.parametrize(
    "body",
    [
        {},
        None,
        {"status": "blocked"},
        {"status": None},
        {"title": ""},
        {"title": None},
        {"priority": "urgent"},
        {"tags": None},
        {"due_date": "tomorrow"},
        {"project_id": 2},
    ],
)
def test_patch_rejects_bad_bodies(client: TestClient, make_task: MakeTask, body: Json | None) -> None:
    res = client.patch(f"/api/tasks/{make_task()['id']}", json=body)
    assert res.status_code == 400, res.json()
    assert res.json()["errors"]


def test_patch_unknown_task_or_assignee(client: TestClient, make_task: MakeTask) -> None:
    assert client.patch("/api/tasks/42", json={"status": "done"}).status_code == 404
    assert client.patch(f"/api/tasks/{make_task()['id']}", json={"assignee_id": 999}).status_code == 404


def test_delete_task(client: TestClient, make_task: MakeTask) -> None:
    task = make_task(tags=["x"])
    res = client.delete(f"/api/tasks/{task['id']}")
    assert res.status_code == 204
    assert client.get(f"/api/tasks/{task['id']}").status_code == 404
    assert client.get("/api/tasks/tags").json() == []
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 404


# Due dates


def test_due_date_round_trips(make_task: MakeTask) -> None:
    assert make_task(due_date="2030-02-28")["due_date"] == "2030-02-28"


@pytest.mark.parametrize("value", ["2030-02-30", "2030-2-3", "2030-02-28T10:00:00", "28/02/2030", 1893456000, ""])
def test_due_date_must_be_a_calendar_date(client: TestClient, project: Json, value: object) -> None:
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "due_date": value})
    assert res.status_code == 400


def test_overdue_filter_and_flag(client: TestClient, make_task: MakeTask) -> None:
    make_task("late", due_date=YESTERDAY)
    make_task("on time", due_date=NEXT_YEAR)
    make_task("no date")
    finished = make_task("late but done", due_date=YESTERDAY)
    client.patch(f"/api/tasks/{finished['id']}", json={"status": "done"})
    page = client.get("/api/tasks?overdue=true").json()
    assert [t["title"] for t in page["items"]] == ["late"]
    assert page["total"] == 1
    flags = {t["title"]: t["overdue"] for t in client.get("/api/tasks").json()["items"]}
    assert flags == {"late": True, "on time": False, "no date": False, "late but done": False}
    assert len(titles(client, "?overdue=false")) == 4


def test_sort_by_due_date_puts_undated_tasks_last(client: TestClient, make_task: MakeTask) -> None:
    make_task("none")
    make_task("later", due_date="2031-01-01")
    make_task("sooner", due_date="2030-01-01")
    assert titles(client, "?sort=due_date") == ["sooner", "later", "none"]
    assert titles(client, "?sort=-due_date") == ["none", "later", "sooner"]


# Tags


def test_tags_are_normalised(make_task: MakeTask) -> None:
    assert make_task(tags=[" Backend ", "backend", "API", "Ünïcode"])["tags"] == ["api", "backend", "ünïcode"]


@pytest.mark.parametrize("tags", [[""], ["a,b"], ["x" * 41], [1], "backend", [f"t{i}" for i in range(21)]])
def test_bad_tags_are_rejected(client: TestClient, project: Json, tags: object) -> None:
    res = client.post("/api/tasks", json={"project_id": project["id"], "title": "x", "tags": tags})
    assert res.status_code == 400


def test_filter_by_tag_ignores_case(client: TestClient, make_task: MakeTask) -> None:
    make_task("api work", tags=["backend", "api"])
    make_task("ui work", tags=["frontend"])
    make_task("untagged")
    assert titles(client, "?tag=BACKEND") == ["api work"]
    assert titles(client, "?tag=back") == []
    assert client.get("/api/tasks?tag=frontend").json()["total"] == 1


def test_patch_replaces_tags(client: TestClient, make_task: MakeTask) -> None:
    task = make_task(tags=["old"])
    body = client.patch(f"/api/tasks/{task['id']}", json={"tags": ["New", "new", "two"]}).json()
    assert body["tags"] == ["new", "two"]
    assert client.patch(f"/api/tasks/{task['id']}", json={"tags": []}).json()["tags"] == []


def test_tags_are_shared_rows_in_their_own_table(client: TestClient, make_task: MakeTask, sql: Sql) -> None:
    first = make_task(tags=["shared", "only-first"])
    make_task(tags=["Shared"])
    assert sql("SELECT name FROM tags ORDER BY name") == ["only-first", "shared"]
    assert sql("SELECT COUNT(*) FROM task_tags") == [3]
    client.patch(f"/api/tasks/{first['id']}", json={"tags": []})
    assert sql("SELECT name FROM tags") == ["shared"]


def test_list_tags(client: TestClient, make_task: MakeTask) -> None:
    make_task(tags=["b", "a"])
    make_task(tags=["a", "c"])
    assert client.get("/api/tasks/tags").json() == ["a", "b", "c"]


# Search


def test_search_matches_title_and_description(client: TestClient, make_task: MakeTask) -> None:
    make_task("Fix the Webhook retries")
    make_task("Docs", description="Explain webhooks to partners")
    make_task("Unrelated")
    page = client.get("/api/tasks?q=WEBHOOK").json()
    assert [t["title"] for t in page["items"]] == ["Fix the Webhook retries", "Docs"]
    assert page["total"] == 2


def test_search_matches_tags(client: TestClient, make_task: MakeTask) -> None:
    make_task("Rotate keys", tags=["Security", "ops"])
    make_task("Unrelated", tags=["docs"])
    assert titles(client, "?q=SECUR") == ["Rotate keys"]
    assert titles(client, "?q=ops") == ["Rotate keys"]
    # One tag has to contain the whole query; tags are not joined together.
    assert titles(client, "?q=securityops") == []


def test_search_matches_the_assignee_name(app: FastAPI, client: TestClient, make_task: MakeTask) -> None:
    lena = register(TestClient(app), "Lena Großmann", "lena@example.com")
    make_task("Review the copy", assignee_id=lena["id"])
    make_task("Unassigned")
    assert titles(client, "?q=lena") == ["Review the copy"]
    assert titles(client, "?q=GROSSMANN") == ["Review the copy"]
    # The owner's name is not searched, only the assignee's.
    assert titles(client, "?q=priya") == []
    # Reassigning changes what matches, with nothing to keep in sync.
    task_id = client.get("/api/tasks?q=lena").json()["items"][0]["id"]
    client.patch(f"/api/tasks/{task_id}", json={"assignee_id": None})
    assert titles(client, "?q=lena") == []


def test_search_reports_a_task_once(app: FastAPI, client: TestClient, make_task: MakeTask) -> None:
    lena = register(TestClient(app), "Lena", "lena@example.com")
    make_task("Lena's onboarding", description="for lena", tags=["lena", "lena-team"], assignee_id=lena["id"])
    page = client.get("/api/tasks?q=lena").json()
    assert page["total"] == 1 and len(page["items"]) == 1


def test_search_applies_to_the_export(client: TestClient, make_task: MakeTask) -> None:
    make_task("Rotate keys", tags=["security"])
    make_task("Unrelated")
    lines = client.get("/api/tasks/export.csv?q=security").text.strip().splitlines()
    assert len(lines) == 2 and "Rotate keys" in lines[1]


def test_search_folds_non_ascii_case(client: TestClient, make_task: MakeTask) -> None:
    make_task("Überprüfung der Straße")
    assert titles(client, "?q=ÜBERPRÜFUNG") == ["Überprüfung der Straße"]
    assert titles(client, "?q=STRASSE") == ["Überprüfung der Straße"]


def test_search_treats_wildcards_literally(client: TestClient, make_task: MakeTask) -> None:
    make_task("100% done")
    make_task("1000 done")
    assert titles(client, "?q=100%25") == ["100% done"]
    assert titles(client, "?q=_") == []


def test_blank_search_matches_everything(client: TestClient, make_task: MakeTask) -> None:
    make_task()
    assert titles(client, "?q=%20%20") == ["A task"]


def test_filters_combine(client: TestClient, make_task: MakeTask) -> None:
    make_task("deploy api", tags=["ops"], due_date=YESTERDAY)
    make_task("deploy ui", tags=["ops"])
    make_task("deploy docs", due_date=YESTERDAY)
    assert titles(client, "?q=deploy&tag=ops&overdue=1&status=todo") == ["deploy api"]
