import pytest


def search(client, q, **params):
    return client.get("/api/tasks", query_string={"q": q, **params}).get_json()


def titles(page):
    return [t["title"] for t in page["items"]]


def test_search_titles_case_insensitively(client, make_task):
    make_task("Rotate API keys")
    make_task("Write docs")
    page = search(client, "api KEYS")
    assert titles(page) == ["Rotate API keys"]
    assert page["total"] == 1


def test_search_descriptions(client, make_task):
    make_task("a", description="Customers see a 502 on checkout")
    make_task("b", description="nothing to see")
    assert titles(search(client, "CHECKOUT")) == ["a"]


@pytest.mark.parametrize(
    "title, query",
    [
        ("Überprüfung der Rechnungen", "überprüfung"),
        ("überprüfung der rechnungen", "ÜBERPRÜFUNG"),
        ("Straße sperren", "STRASSE"),
        ("ΣΟΦΙΑ", "σοφια"),
        ("Привет мир", "ПРИВЕТ"),
        ("Café menu", "cafe\u0301"),
        ("日本語のタスク", "日本語"),
    ],
)
def test_search_non_ascii(client, make_task, title, query):
    make_task(title)
    make_task("unrelated")
    assert titles(search(client, query)) == [title]


@pytest.mark.parametrize("query, expected", [("%", ["100% done"]), ("_", ["snake_case"]), ("1%0", [])])
def test_wildcards_are_literal(client, make_task, query, expected):
    make_task("100% done")
    make_task("snake_case")
    make_task("plain")
    assert titles(search(client, query)) == expected


def test_backslash_and_quotes_are_literal(client, make_task):
    make_task(r"path C:\temp")
    make_task("it's quoted")
    assert titles(search(client, "c:\\T")) == [r"path C:\temp"]
    assert titles(search(client, "'S")) == ["it's quoted"]


def test_blank_search_returns_everything(client, make_task):
    make_task("a")
    make_task("b")
    assert search(client, "   ")["total"] == 2


def test_search_combines_with_filters_and_paging(client, make_task):
    for i in range(3):
        make_task(f"bug {i}")
    make_task("feature")
    page = search(client, "BUG", limit=2, offset=1)
    assert titles(page) == ["bug 1", "bug 2"]
    assert page["total"] == 3


def test_search_is_bounded(client):
    assert client.get("/api/tasks", query_string={"q": "x" * 201}).status_code == 400
