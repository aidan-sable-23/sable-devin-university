"""Browser tests. Every test runs twice, in light and in dark mode, against a freshly seeded server."""
import re
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from playwright.sync_api import Page, expect

from app import STATIC_DIR, create_app, db
from app.seed import SEED_PASSWORD, seed
from tests import database

SCREENSHOTS = Path(__file__).parent / "screenshots"


@pytest.fixture(params=["light", "dark"])
def color_scheme(request: pytest.FixtureRequest) -> str:
    scheme: str = request.param
    return scheme


@pytest.fixture
def browser_context_args(browser_context_args: dict[str, Any], color_scheme: str, server: str) -> dict[str, Any]:
    return {
        **browser_context_args,
        "base_url": server,
        "color_scheme": color_scheme,
        "viewport": {"width": 1280, "height": 800},
    }


@pytest.fixture(scope="session")
def migrated_database() -> None:
    database.prepare()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
        return port


@pytest.fixture
def server(migrated_database: None) -> Iterator[str]:
    """A Taskboard server with the sample data, on a free port."""
    assert (STATIC_DIR / "index.html").exists(), "build the web UI first: npm ci && npm run build in frontend/"
    app = create_app(database.TEST_URL, cookie_secure=False)
    database.truncate(app.state.engine)
    with db.session(app.state.engine):
        seed()
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline, "the server did not start"
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join()


def log_in(page: Page, email: str = "priya@example.com") -> None:
    page.goto("/")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(SEED_PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(page.locator("[data-screen=board]")).to_be_visible()
    expect(page.locator("#tasks .task").first).to_be_visible()


@pytest.fixture
def board(page: Page) -> Page:
    """The board, logged in as Priya, on the first project (Internal tools)."""
    log_in(page)
    return page


def luminance(page: Page, selector: str, prop: str = "backgroundColor") -> float:
    """Relative brightness (0 black to 1 white) of an element's computed colour."""
    locator = page.locator(selector).first
    expect(locator).to_be_visible()
    color: str = locator.evaluate("(el, prop) => getComputedStyle(el)[prop]", prop)
    channels = [float(c) for c in re.findall(r"[\d.]+", color)[:3]]
    assert len(channels) == 3, f"{selector} has no solid {prop}: {color}"
    red, green, blue = (c / 255 for c in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def assert_themed(page: Page, color_scheme: str, surfaces: list[str], name: str) -> None:
    """Every surface follows the colour scheme, with readable text on it; saves a screenshot."""
    for selector in surfaces:
        background = luminance(page, selector)
        text = luminance(page, selector, "color")
        if color_scheme == "dark":
            assert background < 0.25, f"{selector} is light in dark mode"
        else:
            assert background > 0.75, f"{selector} is dark in light mode"
        assert abs(background - text) > 0.3, f"{selector} text is hard to read"
    SCREENSHOTS.mkdir(exist_ok=True)
    page.screenshot(path=SCREENSHOTS / f"{name}-{color_scheme}.png", full_page=True)
