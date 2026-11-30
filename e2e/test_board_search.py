import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.search


def test_search_matches_titles_with_highlight(board):
    board.fill("#search", "refunds")
    expect(board.locator(".task")).to_have_count(1)
    expect(board.locator(".task .title mark")).to_have_text("refunds")
    expect(board.locator(".task .title")).to_have_text("Document the refunds endpoint")


def test_search_matches_descriptions_with_highlight(board):
    board.fill("#search", "TIMEOUTS")
    expect(board.locator(".task")).to_have_count(1)
    row = board.locator(".task", has_text="Add idempotency keys to POST /charges")
    expect(row.locator(".description mark")).to_have_text("timeouts")
    expect(row.locator(".title mark")).to_have_count(0)


def test_search_highlights_every_match(board):
    board.fill("#search", "re")
    expect(board.locator(".task")).to_have_count(4)
    retry = board.locator(".task", has_text="Retry failed webhook deliveries")
    expect(retry.locator(".title mark")).to_have_text(["Re"])
    expect(board.locator(".task", has_text="Document the refunds endpoint").locator(".title mark")).to_have_text(["re"])


def test_search_with_no_results_and_clearing(board):
    board.fill("#search", "kubernetes")
    expect(board.locator(".task")).to_have_count(0)
    expect(board.locator("#empty")).to_have_text("No tasks match these filters.")
    board.fill("#search", "")
    expect(board.locator(".task")).to_have_count(4)
    expect(board.locator("mark")).to_have_count(0)


def test_search_combines_with_tag_filter(board):
    board.locator("#tag-cloud .cloud-tag[data-tag='reliability']").click()
    board.fill("#search", "charges")
    expect(board.locator(".task .title")).to_have_text(["Add idempotency keys to POST /charges"])


def test_search_text_is_not_treated_as_html(board):
    board.fill("#task-title", "<b>bold</b> claim")
    board.click("#new-task button[type=submit]")
    board.fill("#search", "bold")
    row = board.locator(".task", has_text="<b>bold</b> claim")
    expect(row.locator(".title mark")).to_have_text("bold")
    expect(row.locator(".title b")).to_have_count(0)


def test_overlong_search_is_capped_and_never_shows_stale_results(board):
    board.fill("#search", "refunds")
    expect(board.locator(".task")).to_have_count(1)
    board.fill("#search", "z" * 150)
    expect(board.locator("#search")).to_have_value("z" * 100)
    expect(board.locator(".task")).to_have_count(0)
    expect(board.locator("mark")).to_have_count(0)


def test_failed_search_request_clears_results_and_shows_error(board):
    board.fill("#search", "timeouts")
    expect(board.locator(".task")).to_have_count(1)
    board.route("**/api/tasks?*", lambda route: route.fulfill(status=400, json={"error": "search is too long"}))
    board.fill("#search", "retries")
    expect(board.locator("#error")).to_have_text("search is too long")
    expect(board.locator(".task")).to_have_count(0)
    board.unroute("**/api/tasks?*")
    board.fill("#search", "refunds")
    expect(board.locator(".task")).to_have_count(1)
    expect(board.locator("#error")).to_be_hidden()


def test_search_ignores_case_for_accented_text(board):
    board.fill("#task-title", "Translate the Café checkout")
    board.click("#new-task button[type=submit]")
    board.fill("#search", "CAFÉ")
    expect(board.locator(".task")).to_have_count(1)
    expect(board.locator(".task mark")).to_have_text(["Café"])


@pytest.mark.parametrize(
    "title, query, marked",
    [
        ("Auf der Straße", "STRASSE", ["Straße"]),
        ("STRASSE signs", "straße", ["STRASSE"]),
        ("Σοφία onboarding", "ΣΟΦΊΑ", ["Σοφία"]),
        ("Zorp, then ZORP again", "zorp", ["Zorp", "ZORP"]),
    ],
)
def test_highlight_matches_what_the_server_matched(board, title, query, marked):
    board.fill("#task-title", title)
    board.click("#new-task button[type=submit]")
    board.fill("#search", query)
    expect(board.locator(".task .title")).to_have_text([title])
    expect(board.locator(".task .title mark")).to_have_text(marked)
