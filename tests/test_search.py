"""Search over task titles and descriptions (?q=)."""


def test_search_titles_and_descriptions(client, make_task):
    make_task("Retry webhooks")
    make_task("Docs", description="Explain WEBHOOK signatures")
    make_task("Unrelated")
    page = client.get("/api/tasks?q=webhook").get_json()
    assert [t["title"] for t in page["items"]] == ["Retry webhooks", "Docs"]
    assert page["total"] == 2


def test_search_ignores_case(client, make_task):
    make_task("Café menu")
    make_task("Signage", description="Update the STRASSE signs")
    make_task("ÉLAN launch")
    make_task("Cafe\u0301 hours")  # "e" + combining accent
    cases = {
        "CAFÉ": ["Café menu", "Cafe\u0301 hours"],
        "café": ["Café menu", "Cafe\u0301 hours"],
        "straße": ["Signage"],
        "élan": ["ÉLAN launch"],
        "MENU": ["Café menu"],
    }
    for query, titles in cases.items():
        page = client.get("/api/tasks", query_string={"q": query}).get_json()
        assert [t["title"] for t in page["items"]] == titles, query
        assert page["total"] == len(titles), query


def test_search_treats_wildcards_literally(client, make_task):
    make_task("100% done")
    make_task("1000 rows")
    make_task("snake_case")
    make_task("snakecase")
    assert [t["title"] for t in client.get("/api/tasks?q=100%25").get_json()["items"]] == ["100% done"]
    assert [t["title"] for t in client.get("/api/tasks?q=_case").get_json()["items"]] == ["snake_case"]


def test_blank_search_returns_everything(client, make_task):
    make_task("a")
    make_task("b")
    assert client.get("/api/tasks?q=%20%20").get_json()["total"] == 2
