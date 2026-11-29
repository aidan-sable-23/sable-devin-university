from playwright.sync_api import expect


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
