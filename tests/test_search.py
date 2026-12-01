def titles(page):
    return [t["title"] for t in page["items"]]


def test_search_matches_title_substring(client, make_task):
    make_task("Fix login bug")
    make_task("Write docs")
    page = client.get("/api/tasks?q=login").get_json()
    assert titles(page) == ["Fix login bug"]
    assert page["total"] == 1


def test_search_is_case_insensitive(client, make_task):
    make_task("Deploy API")
    make_task("Ünicode Straße")
    assert titles(client.get("/api/tasks?q=deploy api").get_json()) == ["Deploy API"]
    assert titles(client.get("/api/tasks?q=STRASSE").get_json()) == ["Ünicode Straße"]
    assert titles(client.get("/api/tasks?q=ünicode").get_json()) == ["Ünicode Straße"]


def test_search_ignores_description(client, make_task):
    make_task("Alpha", description="contains needle")
    assert client.get("/api/tasks?q=needle").get_json()["total"] == 0


def test_search_treats_wildcards_literally(client, make_task):
    make_task("100% done")
    make_task("1000 rows")
    make_task("snake_case")
    make_task("snakeXcase")
    assert titles(client.get("/api/tasks?q=0%25").get_json()) == ["100% done"]
    assert titles(client.get("/api/tasks?q=_").get_json()) == ["snake_case"]


def test_search_combines_with_status(client, make_task):
    a = make_task("report a")
    make_task("report b")
    client.post(f"/api/tasks/{a['id']}/start")
    page = client.get("/api/tasks?q=report&status=todo").get_json()
    assert titles(page) == ["report b"]
    assert page["total"] == 1


def test_blank_search_returns_everything(client, make_task):
    make_task("one")
    make_task("two")
    assert client.get("/api/tasks?q=%20%20").get_json()["total"] == 2


def test_search_rejects_overlong_query(client):
    assert client.get("/api/tasks?q=" + "x" * 201).status_code == 400
