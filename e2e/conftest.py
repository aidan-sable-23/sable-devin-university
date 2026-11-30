"""Playwright end-to-end tests: a live Taskboard server, seeded fresh for every test.

Every test runs twice, once with the browser reporting a light system theme and once dark.
"""
import threading
from datetime import date

import pytest
from werkzeug.serving import make_server

from app import create_app
from app.db import init_db
from app.seed import seed


@pytest.fixture(scope="session")
def taskboard_app(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("e2e") / "taskboard.db"
    return create_app({"TESTING": True, "DATABASE": str(db_path)})


@pytest.fixture(scope="session")
def base_url(taskboard_app):
    server = make_server("127.0.0.1", 0, taskboard_app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(autouse=True)
def seeded(taskboard_app):
    with taskboard_app.app_context():
        init_db()
        seed()


@pytest.fixture(params=["light", "dark"])
def color_scheme(request):
    return request.param


@pytest.fixture
def board(page, base_url, color_scheme):
    """The board, opened on the "Payments API" project with the system theme emulated."""
    page.emulate_media(color_scheme=color_scheme)
    page.goto(base_url + "/")
    page.get_by_role("button", name="Payments API").click()
    page.locator(".task", has_text="Retry failed webhook deliveries").wait_for()
    return page


@pytest.fixture
def today():
    return date.today()
