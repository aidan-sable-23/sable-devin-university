import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.tags


def cloud_tag(page, name):
    return page.locator(f"#tag-cloud .cloud-tag[data-tag='{name}']")


def titles(page):
    return page.locator(".task .title")


def test_tags_shown_on_tasks(board):
    row = board.locator(".task", has_text="Add idempotency keys to POST /charges")
    expect(row.locator(".tag-chip")).to_have_text(["api", "reliability"])


def test_tag_cloud_lists_project_tags_with_counts(board):
    expect(board.locator("#tag-cloud .cloud-tag")).to_have_count(5)
    expect(cloud_tag(board, "reliability").locator(".count")).to_have_text("2")
    expect(cloud_tag(board, "docs").locator(".count")).to_have_text("1")
    # The most used tag is drawn larger.
    big = cloud_tag(board, "reliability").evaluate("e => parseFloat(getComputedStyle(e).fontSize)")
    small = cloud_tag(board, "docs").evaluate("e => parseFloat(getComputedStyle(e).fontSize)")
    assert big > small
    board.get_by_role("button", name="Mobile onboarding").click()
    expect(cloud_tag(board, "android")).to_be_visible()
    expect(cloud_tag(board, "reliability")).to_have_count(0)


def test_add_task_with_tags_updates_cloud(board):
    board.fill("#task-title", "Audit the refund ledger")
    board.fill("#task-tags", "Finance, reliability")
    board.click("#new-task button[type=submit]")
    row = board.locator(".task", has_text="Audit the refund ledger")
    expect(row.locator(".tag-chip")).to_have_text(["finance", "reliability"])
    expect(cloud_tag(board, "finance")).to_be_visible()
    expect(cloud_tag(board, "reliability").locator(".count")).to_have_text("3")


def test_filter_by_tag_from_cloud_and_clear(board):
    cloud_tag(board, "reliability").click()
    expect(titles(board)).to_have_text(["Retry failed webhook deliveries", "Add idempotency keys to POST /charges"])
    expect(board.locator("#active-tag-name")).to_have_text("reliability")
    expect(cloud_tag(board, "reliability")).to_have_attribute("aria-pressed", "true")
    board.click("#clear-tag")
    expect(board.locator(".task")).to_have_count(4)
    expect(board.locator("#active-tag")).to_be_hidden()


def test_filter_by_tag_from_task_chip(board):
    board.locator(".task", has_text="Document the refunds endpoint").locator(".tag-chip", has_text="docs").click()
    expect(titles(board)).to_have_text(["Document the refunds endpoint"])
    # Clicking the active tag again turns the filter off.
    cloud_tag(board, "docs").click()
    expect(board.locator(".task")).to_have_count(4)


def test_rename_tag(board):
    cloud_tag(board, "webhooks").click()
    board.click("#rename-tag")
    expect(board.locator("#rename-tag-input")).to_have_value("webhooks")
    board.fill("#rename-tag-input", "Web Hooks")
    board.click("#rename-tag-form button[type=submit]")
    expect(cloud_tag(board, "web hooks")).to_be_visible()
    expect(cloud_tag(board, "webhooks")).to_have_count(0)
    expect(board.locator("#active-tag-name")).to_have_text("web hooks")
    row = board.locator(".task", has_text="Retry failed webhook deliveries")
    expect(row.locator(".tag-chip")).to_have_text(["reliability", "web hooks"])


def test_rename_tag_to_existing_name_shows_error(board):
    cloud_tag(board, "api").click()
    board.click("#rename-tag")
    board.fill("#rename-tag-input", "docs")
    board.click("#rename-tag-form button[type=submit]")
    expect(board.locator("#error")).to_contain_text("already exists")
    board.click("#rename-tag-cancel")
    expect(cloud_tag(board, "api")).to_be_visible()
    expect(board.locator("#error")).to_be_hidden()


def test_mixed_case_tags_share_one_filter(board):
    board.fill("#task-title", "Load-test the API")
    board.fill("#task-tags", "API, Reliability")
    board.click("#new-task button[type=submit]")
    expect(board.locator("#tag-cloud .cloud-tag[data-tag='API']")).to_have_count(0)
    expect(cloud_tag(board, "api").locator(".count")).to_have_text("2")
    cloud_tag(board, "api").click()
    expect(titles(board)).to_have_text(["Add idempotency keys to POST /charges", "Load-test the API"])
