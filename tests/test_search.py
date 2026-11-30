import csv
import io

import pytest

pytestmark = pytest.mark.search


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


@pytest.mark.parametrize(
    "stored, query",
    [
        ("Retry webhooks", "rEtRy"),
        ("Café menu", "CAFÉ"),
        ("ÉCLAIR recipe", "éclair"),
        ("Σοφία onboarding", "ΣΟΦΊΑ"),
        ("Straße names", "STRASSE"),
    ],
)
def test_search_ignores_case_including_non_ascii(client, make_task, stored, query):
    make_task(stored)
    make_task("unrelated", description="nothing here")
    titles = [t["title"] for t in client.get("/api/tasks", query_string={"q": query}).get_json()["items"]]
    assert titles == [stored]


def test_search_ignores_case_in_descriptions(client, make_task):
    make_task("a", description="Ship the CRÈME brûlée")
    make_task("b", description="nothing")
    titles = [t["title"] for t in client.get("/api/tasks", query_string={"q": "crème BRÛLÉE"}).get_json()["items"]]
    assert titles == ["a"]


def test_export_follows_the_search(client, make_task):
    make_task("tagged")
    make_task("other")
    exported = csv.DictReader(io.StringIO(client.get("/api/tasks/export.csv?q=oth").get_data(as_text=True)))
    assert [r["title"] for r in exported] == ["other"]
