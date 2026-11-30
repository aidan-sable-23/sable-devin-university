import re

from playwright.sync_api import Locator, Page, expect

from e2e.conftest import assert_themed, log_in


def tasks(page: Page) -> Locator:
    return page.locator("#tasks .task")


def task(page: Page, title: str) -> Locator:
    return tasks(page).filter(has_text=title)


def open_project(page: Page, name: str) -> None:
    page.locator("#projects button").filter(has_text=name).click()
    expect(page.locator("#projects button.active")).to_contain_text(name)


def test_board_screen(board: Page, color_scheme: str) -> None:
    open_project(board, "Payments API")
    expect(tasks(board)).to_have_count(4)
    expect(board.locator("#summary")).to_have_text("1 of 4 done (25%) · 1 in progress · 1 overdue")
    expect(task(board, "Retry failed webhook deliveries").locator(".due")).to_contain_text("Overdue")
    board.locator("#search").fill("refunds")
    expect(board.locator("#tasks mark")).to_have_text("refunds")
    board.locator("#search").fill("")
    expect(tasks(board)).to_have_count(4)
    surfaces = [
        "body", ".topbar", ".board", "#logout",
        "#project-name", "#task-title", "#task-priority", "#task-assignee", "#task-due", "#task-tags",
        "#search", "#filter-status", "#filter-tag",
        ".badge.tag", ".badge.due", ".badge.priority-high", ".badge.priority-medium", ".badge.priority-low",
        ".actions button", "#projects button.active",
    ]  # fmt: skip
    assert_themed(board, color_scheme, surfaces, "board")


def test_empty_board(page: Page, color_scheme: str) -> None:
    log_in(page)
    page.locator("#project-name").fill("Empty project")
    page.locator("#new-project").get_by_role("button", name="Add").click()
    expect(page.locator("#projects button.active")).to_have_text("Empty project (0/0)")
    expect(page.locator("#empty")).to_have_text("No tasks here yet.")
    expect(page.locator("#summary")).to_have_text("0 of 0 done (0%) · 0 in progress")
    assert_themed(page, color_scheme, ["body", ".board", "#task-title", "#project-name"], "board-empty")


def test_duplicate_project_shows_an_error(board: Page, color_scheme: str) -> None:
    board.locator("#project-name").fill("Payments API")
    board.locator("#new-project").get_by_role("button", name="Add").click()
    expect(board.locator("#error")).to_contain_text("already exists")
    assert_themed(board, color_scheme, ["#error"], "board-error")


def test_add_a_task_and_take_it_to_done(board: Page) -> None:
    open_project(board, "Payments API")
    board.locator("#task-title").fill("Ship the v2 board")
    board.locator("#task-priority").select_option("high")
    board.locator("#task-assignee").select_option(label="Marcus Webb")
    board.locator("#task-due").fill("2031-05-17")
    board.locator("#task-tags").fill("Release, ui")
    board.locator("#new-task").get_by_role("button", name="Add").click()

    row = task(board, "Ship the v2 board")
    expect(row.locator(".badge.tag")).to_have_text(["release", "ui"])
    expect(row.locator(".due")).to_have_text("Due 2031-05-17")
    expect(row.locator(".assignee")).to_have_text("Marcus Webb")
    expect(row.locator(".badge.priority-high")).to_be_visible()
    expect(row.locator(".status")).to_have_text("To do")
    expect(board.locator("#task-title")).to_have_value("")
    expect(board.locator("#projects button.active")).to_have_text("Payments API (1/5)")

    row.get_by_role("button", name="Start").click()
    expect(row.locator(".status")).to_have_text("In progress")
    expect(row.get_by_role("button", name="Start")).to_have_count(0)
    row.get_by_role("button", name="Done").click()
    expect(row).to_have_class(re.compile("status-done"))
    expect(board.locator("#projects button.active")).to_have_text("Payments API (2/5)")
    expect(board.locator("#summary")).to_contain_text("2 of 5 done (40%)")
    row.get_by_role("button", name="Reopen").click()
    expect(row.locator(".status")).to_have_text("To do")
    row.get_by_role("button", name="Delete").click()
    expect(task(board, "Ship the v2 board")).to_have_count(0)
    expect(board.locator("#projects button.active")).to_have_text("Payments API (1/4)")


def test_filters(board: Page) -> None:
    open_project(board, "Payments API")
    board.locator("#filter-status").select_option("done")
    expect(tasks(board)).to_have_text([re.compile("Rotate the sandbox API keys")])
    board.locator("#filter-status").select_option("")
    board.locator("#filter-tag").select_option("backend")
    expect(tasks(board)).to_have_count(2)
    board.locator("#filter-overdue").check()
    expect(tasks(board)).to_have_text([re.compile("Retry failed webhook deliveries")])
    href = board.locator("#export").get_attribute("href")
    assert href is not None
    assert "tag=backend" in href and "overdue=true" in href
    board.locator("#filter-tag").select_option("docs")
    expect(board.locator("#empty")).to_be_visible()


def test_search_highlights_matches_ignoring_case(board: Page) -> None:
    open_project(board, "Mobile onboarding")
    board.locator("#task-title").fill("Übersetzung der Straße prüfen")
    board.locator("#new-task").get_by_role("button", name="Add").click()
    board.locator("#search").fill("STRASSE")
    expect(tasks(board)).to_have_count(1)
    expect(board.locator("#tasks mark")).to_have_text("Straße")
    board.locator("#search").fill("übersetzung")
    expect(board.locator("#tasks mark")).to_have_text("Übersetzung")
    board.locator("#search").fill("KEYBOARD")
    expect(board.locator("#tasks mark")).to_have_text("keyboard")


def test_export_downloads_the_filtered_csv(board: Page) -> None:
    open_project(board, "Payments API")
    board.locator("#filter-status").select_option("done")
    expect(tasks(board)).to_have_count(1)
    with board.expect_download() as download:
        board.locator("#export").click()
    assert download.value.suggested_filename == "tasks.csv"
    lines = download.value.path().read_text().splitlines()
    assert lines[0].startswith("id,project,title")
    assert len(lines) == 2 and "Rotate the sandbox API keys" in lines[1]


def test_only_owner_or_assignee_gets_the_buttons(page: Page) -> None:
    log_in(page, "lena@example.com")
    open_project(page, "Payments API")
    expect(task(page, "Document the refunds endpoint").get_by_role("button", name="Done")).to_be_visible()
    theirs = task(page, "Retry failed webhook deliveries")
    expect(theirs).to_be_visible()
    expect(theirs.get_by_role("button")).to_have_count(0)


def test_a_lost_session_returns_to_login(board: Page) -> None:
    # Login is optional on the API, so the board is sent back to login when it next loads.
    board.context.clear_cookies()
    board.reload()
    expect(board.locator("[data-screen=login]")).to_be_visible()
