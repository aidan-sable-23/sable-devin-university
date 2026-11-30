import pytest
import csv
import io
from datetime import timedelta

from playwright.sync_api import expect

pytestmark = pytest.mark.due_dates


def task(page, title):
    return page.locator(".task", has_text=title)


def test_due_soon_and_overdue_badges(board):
    expect(task(board, "Retry failed webhook deliveries").locator(".due-badge")).to_have_text("Due soon")
    expect(task(board, "Add idempotency keys to POST /charges").locator(".due-badge")).to_have_text("Overdue")
    expect(task(board, "Document the refunds endpoint").locator(".due-badge")).to_have_count(0)
    # Done tasks are never flagged, even when the date has passed.
    expect(task(board, "Rotate the sandbox API keys").locator(".due-badge")).to_have_count(0)


def test_add_task_with_due_date(board, today):
    due = today + timedelta(days=2)
    board.fill("#task-title", "Ship the changelog")
    board.fill("#task-due", due.isoformat())
    board.click("#new-task button[type=submit]")
    row = task(board, "Ship the changelog")
    expect(row.locator("time.due")).to_have_attribute("datetime", due.isoformat())
    expect(row.locator("time.due")).to_contain_text("Due")
    expect(row.locator(".due-badge")).to_have_text("Due soon")


def test_add_overdue_task(board, today):
    board.fill("#task-title", "Renew the TLS certificate")
    board.fill("#task-due", (today - timedelta(days=1)).isoformat())
    board.click("#new-task button[type=submit]")
    expect(task(board, "Renew the TLS certificate").locator(".due-badge")).to_have_text("Overdue")


def test_overdue_filter(board):
    board.check("#filter-overdue")
    expect(board.locator(".task")).to_have_count(1)
    expect(board.locator(".task .title")).to_have_text("Add idempotency keys to POST /charges")
    board.uncheck("#filter-overdue")
    expect(board.locator(".task")).to_have_count(4)


def test_overdue_filter_with_no_matches(board):
    board.get_by_role("button", name="Internal tools").click()
    board.check("#filter-overdue")
    expect(board.locator(".task")).to_have_count(0)
    expect(board.locator("#empty")).to_have_text("No tasks match these filters.")


def test_csv_export_includes_due_date(board, today):
    with board.expect_download() as download_info:
        board.click("#export-csv")
    path = download_info.value.path()
    rows = list(csv.DictReader(io.StringIO(open(path, encoding="utf-8").read())))
    assert "due_date" in rows[0]
    by_title = {r["title"]: r for r in rows}
    assert set(by_title) == {
        "Retry failed webhook deliveries",
        "Document the refunds endpoint",
        "Rotate the sandbox API keys",
        "Add idempotency keys to POST /charges",
    }
    assert by_title["Retry failed webhook deliveries"]["due_date"] == (today + timedelta(days=1)).isoformat()


def test_csv_export_follows_the_overdue_filter(board):
    board.check("#filter-overdue")
    expect(board.locator(".task")).to_have_count(1)
    with board.expect_download() as download_info:
        board.click("#export-csv")
    rows = list(csv.DictReader(open(download_info.value.path(), encoding="utf-8")))
    assert [r["title"] for r in rows] == ["Add idempotency keys to POST /charges"]
