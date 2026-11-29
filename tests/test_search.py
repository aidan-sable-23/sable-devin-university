def test_search_titles_and_descriptions(client, make_task):
    make_task("Fix login redirect")
    make_task("Write docs", description="Explain the LOGIN flow")
    make_task("Unrelated")
    page = client.get("/api/tasks?q=login").get_json()
    assert [t["title"] for t in page["items"]] == ["Fix login redirect", "Write docs"]
    assert page["total"] == 2


def test_search_treats_wildcards_literally(client, make_task):
    make_task("Raise limit to 100%")
    make_task("snake_case names")
    make_task("plain")
    assert [t["title"] for t in client.get("/api/tasks?q=%25").get_json()["items"]] == ["Raise limit to 100%"]
    assert [t["title"] for t in client.get("/api/tasks?q=_").get_json()["items"]] == ["snake_case names"]


def test_blank_search_returns_everything(client, make_task):
    make_task("a")
    make_task("b")
    assert client.get("/api/tasks?q=%20%20").get_json()["total"] == 2


def test_search_combines_with_other_filters(client, make_task):
    make_task("deploy api", tags=["backend"])
    make_task("deploy web", tags=["frontend"])
    page = client.get("/api/tasks?q=deploy&tag=frontend").get_json()
    assert [t["title"] for t in page["items"]] == ["deploy web"]
