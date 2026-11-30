from flask.testing import FlaskClient

from tests.conftest import Json, MakeTask


def test_empty_board(client: FlaskClient) -> None:
    board = client.get("/api/stats").get_json()["board"]
    assert board == {"total": 0, "todo": 0, "in_progress": 0, "done": 0, "overdue": 0, "completion_rate": 0.0}


def test_board_counts(client: FlaskClient, make_task: MakeTask) -> None:
    a = make_task("a")
    make_task("b", due_date="2000-01-01")
    c = make_task("c")
    client.post(f"/api/tasks/{a['id']}/start")
    client.patch(f"/api/tasks/{c['id']}", json={"status": "done"})
    board = client.get("/api/stats").get_json()["board"]
    assert board == {"total": 3, "todo": 1, "in_progress": 1, "done": 1, "overdue": 1, "completion_rate": 0.33}


def test_board_counts_for_one_project(client: FlaskClient, make_task: MakeTask) -> None:
    make_task()
    other = client.post("/api/projects", json={"name": "Other"}).get_json()
    assert client.get(f"/api/stats?project_id={other['id']}").get_json()["board"]["total"] == 0
    assert client.get("/api/stats?project_id=abc").status_code == 400


def test_workload_by_member(client: FlaskClient, make_task: MakeTask, member: Json) -> None:
    make_task("mine", assignee_id=member["id"])
    done = make_task("finished", assignee_id=member["id"])
    client.patch(f"/api/tasks/{done['id']}", json={"status": "done"})
    workload = client.get("/api/stats").get_json()["workload"]
    assert workload == [{"id": member["id"], "name": "Priya", "open_tasks": 1, "done_tasks": 1}]
