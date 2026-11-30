import re

from playwright.sync_api import Locator, Page, Route, expect

from e2e.conftest import assert_themed, log_in


def tasks(page: Page) -> Locator:
    return page.locator("#tasks .task")


def task(page: Page, title: str) -> Locator:
    return tasks(page).filter(has_text=title)


def column(page: Page, status: str) -> Locator:
    return page.locator(f"#tasks .column[data-status={status}]")


def open_project(page: Page, name: str) -> None:
    page.locator("#projects button").filter(has_text=name).click()
    expect(page.locator("#projects button.active")).to_contain_text(name)


def test_board_screen(board: Page, color_scheme: str) -> None:
    open_project(board, "Payments API")
    expect(tasks(board)).to_have_count(4)
    expect(board.locator("#tasks .column h3")).to_have_text(["To do 2", "In progress 1", "Done 1"])
    expect(column(board, "in_progress").locator(".task")).to_have_text([re.compile("Retry failed webhook deliveries")])
    expect(column(board, "done").locator(".task")).to_have_text([re.compile("Rotate the sandbox API keys")])
    expect(board.locator("#summary")).to_have_text("1 of 4 done (25%) · 1 in progress · 1 overdue")
    expect(task(board, "Retry failed webhook deliveries").locator(".due")).to_contain_text("Overdue")
    board.locator("#search").fill("refunds")
    expect(board.locator("#tasks mark")).to_have_text("refunds")
    board.locator("#search").fill("")
    expect(tasks(board)).to_have_count(4)
    surfaces = [
        "body", ".topbar", ".board", "#logout", "#theme",
        "#project-name", "#task-title", "#task-priority", "#task-assignee", "#task-due", "#task-tags",
        "#search", "#filter-tag", ".column", ".task",
        ".badge.tag", ".badge.due", ".badge.priority-high", ".badge.priority-medium", ".badge.priority-low",
        ".actions button", "#projects button.active",
    ]  # fmt: skip
    assert_themed(board, color_scheme, surfaces, "board")


def test_theme_toggle_overrides_the_system_setting(board: Page, color_scheme: str) -> None:
    opposite = "light" if color_scheme == "dark" else "dark"
    surfaces = ["body", ".topbar", ".board", ".column", ".task", "#task-title", "#task-due", "#theme", ".badge.tag"]
    toggle = board.locator(".topbar #theme")
    expect(toggle).to_have_value("system")

    toggle.select_option(opposite)
    assert_themed(board, opposite, surfaces, f"board-toggled-from-{color_scheme}")

    # The choice is remembered across reloads and on the login screen.
    board.reload()
    expect(board.locator(".topbar #theme")).to_have_value(opposite)
    assert_themed(board, opposite, surfaces, f"board-toggled-from-{color_scheme}")
    board.get_by_role("button", name="Log out").click()
    expect(board.locator("[data-screen=login] #theme")).to_have_value(opposite)
    assert_themed(board, opposite, ["body", ".auth", "#email"], f"login-toggled-from-{color_scheme}")

    # Back to following the system.
    board.locator("#theme").select_option("system")
    assert_themed(board, color_scheme, ["body", ".auth", "#email"], f"login-{color_scheme}")
    board.reload()
    expect(board.locator("#theme")).to_have_value("system")
    assert_themed(board, color_scheme, ["body", ".auth", "#email"], f"login-{color_scheme}")


def test_empty_board(page: Page, color_scheme: str) -> None:
    log_in(page)
    page.locator("#project-name").fill("Empty project")
    page.locator("#new-project").get_by_role("button", name="Add").click()
    expect(page.locator("#projects button.active")).to_have_text("Empty project (0/0)")
    expect(page.locator("#empty")).to_have_text("No tasks here yet.")
    expect(page.locator("#tasks .column h3")).to_have_text(["To do 0", "In progress 0", "Done 0"])
    expect(page.locator("#summary")).to_have_text("0 of 0 done (0%) · 0 in progress")
    assert_themed(page, color_scheme, ["body", ".board", ".column", "#task-title", "#project-name"], "board-empty")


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
    expect(column(board, "todo").locator(".task").filter(has_text="Ship the v2 board")).to_be_visible()
    expect(board.locator("#task-title")).to_have_value("")
    expect(board.locator("#projects button.active")).to_have_text("Payments API (1/5)")

    row.get_by_role("button", name="Start").click()
    expect(row).to_have_class(re.compile("status-in_progress"))
    expect(row.get_by_role("button", name="Start")).to_have_count(0)
    row.get_by_role("button", name="Done").click()
    expect(row).to_have_class(re.compile("status-done"))
    expect(board.locator("#projects button.active")).to_have_text("Payments API (2/5)")
    expect(board.locator("#summary")).to_contain_text("2 of 5 done (40%)")
    row.get_by_role("button", name="Reopen").click()
    expect(row).to_have_class(re.compile("status-todo"))
    row.get_by_role("button", name="Delete").click()
    expect(task(board, "Ship the v2 board")).to_have_count(0)
    expect(board.locator("#projects button.active")).to_have_text("Payments API (1/4)")


def test_drag_a_task_between_columns(board: Page, color_scheme: str) -> None:
    open_project(board, "Payments API")
    card = task(board, "Retry failed webhook deliveries")
    expect(column(board, "in_progress").locator(".task")).to_have_text([re.compile("Retry failed webhook")])

    card.drag_to(column(board, "done"))
    expect(column(board, "done").locator(".task")).to_have_count(2)
    expect(card).to_have_class(re.compile("status-done"))
    expect(board.locator("#projects button.active")).to_have_text("Payments API (2/4)")
    expect(board.locator("#summary")).to_contain_text("2 of 4 done (50%) · 0 in progress")

    card.drag_to(column(board, "todo"))
    expect(column(board, "todo").locator(".task")).to_have_count(3)
    expect(board.locator("#summary")).to_contain_text("1 of 4 done (25%)")
    board.reload()
    open_project(board, "Payments API")
    expect(column(board, "todo").locator(".task").filter(has_text="Retry failed webhook deliveries")).to_be_visible()
    assert_themed(board, color_scheme, [".column", ".task"], "board-after-drag")


def test_the_drop_column_is_marked_while_dragging(board: Page) -> None:
    open_project(board, "Payments API")
    task(board, "Retry failed webhook deliveries").hover()
    board.mouse.down()
    column(board, "done").hover()
    column(board, "done").hover()
    expect(column(board, "done")).to_have_class(re.compile("drop-target"))
    board.mouse.up()
    expect(board.locator(".drop-target")).to_have_count(0)
    expect(column(board, "done").locator(".task")).to_have_count(2)


def test_a_failed_drop_puts_the_card_back(board: Page) -> None:
    open_project(board, "Payments API")
    def refuse_changes(route: Route) -> None:
        if route.request.method == "PATCH":
            route.fulfill(status=403, json={"error": "not yours"})
        else:
            route.continue_()

    board.route("**/api/tasks/*", refuse_changes)
    task(board, "Retry failed webhook deliveries").drag_to(column(board, "done"))
    expect(board.locator("#error")).to_have_text("not yours")
    expect(column(board, "in_progress").locator(".task")).to_have_count(1)


def test_filters(board: Page) -> None:
    open_project(board, "Payments API")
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


def test_search_matches_tags_and_assignee_names(board: Page, color_scheme: str) -> None:
    open_project(board, "Payments API")
    board.locator("#search").fill("RELIAB")
    expect(tasks(board)).to_have_text([re.compile("Retry failed webhook deliveries")])
    expect(board.locator("#tasks .badge.tag mark")).to_have_text("reliab")
    board.locator("#search").fill("lena")
    expect(tasks(board)).to_have_text([re.compile("Document the refunds endpoint")])
    expect(board.locator("#tasks .assignee mark")).to_have_text("Lena")
    assert_themed(board, color_scheme, ["#search", ".task"], "board-search")


def test_export_downloads_the_filtered_csv(board: Page) -> None:
    open_project(board, "Payments API")
    board.locator("#filter-tag").select_option("security")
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
    # Nor can it be dragged.
    expect(theirs).to_have_attribute("draggable", "false")
    theirs.drag_to(column(page, "done"))
    expect(column(page, "in_progress").locator(".task")).to_have_count(1)
    expect(column(page, "done").locator(".task")).to_have_count(1)


def test_a_lost_session_returns_to_login(board: Page) -> None:
    # Login is optional on the API, so the board is sent back to login when it next loads.
    board.context.clear_cookies()
    board.reload()
    expect(board.locator("[data-screen=login]")).to_be_visible()
