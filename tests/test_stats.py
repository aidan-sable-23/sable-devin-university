def test_empty_board(client):
    board = client.get("/api/stats").get_json()["board"]
    assert board == {"total": 0, "todo": 0, "in_progress": 0, "done": 0, "completion_rate": 0.0}


def test_board_counts(client, make_task):
    a = make_task("a")
    make_task("b")
    client.post(f"/api/tasks/{a['id']}/start")
    board = client.get("/api/stats").get_json()["board"]
    assert board["total"] == 2
    assert board["in_progress"] == 1
    assert board["todo"] == 1


def test_workload_by_member(client, make_task, member):
    make_task("mine", assignee_id=member["id"])
    workload = client.get("/api/stats").get_json()["workload"]
    assert workload == [{"id": member["id"], "name": "Priya", "open_tasks": 1, "done_tasks": 0}]
