import pytest
from playwright.sync_api import expect

BACKGROUND = {"light": "rgb(247, 247, 245)", "dark": "rgb(18, 18, 20)"}
OTHER = {"light": "dark", "dark": "light"}


def background(page):
    return page.evaluate("getComputedStyle(document.body).backgroundColor")


def test_follows_the_system_setting(board, color_scheme):
    assert background(board) == BACKGROUND[color_scheme]
    assert board.evaluate("getComputedStyle(document.documentElement).colorScheme") == color_scheme
    expect(board.locator("#theme-system")).to_be_hidden()


def test_follows_system_changes_live(board, color_scheme):
    board.emulate_media(color_scheme=OTHER[color_scheme])
    expect(board.locator("body")).to_have_css("background-color", BACKGROUND[OTHER[color_scheme]])
    expect(board.locator("#theme-toggle")).to_have_attribute("aria-pressed", str(OTHER[color_scheme] == "dark").lower())


def test_toggle_switches_and_is_remembered(board, color_scheme):
    other = OTHER[color_scheme]
    board.click("#theme-toggle")
    expect(board.locator("html")).to_have_attribute("data-theme", other)
    expect(board.locator("body")).to_have_css("background-color", BACKGROUND[other])
    assert board.evaluate("localStorage.getItem('taskboard-theme')") == other

    board.reload()
    expect(board.locator("html")).to_have_attribute("data-theme", other)
    expect(board.locator("body")).to_have_css("background-color", BACKGROUND[other])
    # A manual choice wins over later system changes.
    board.emulate_media(color_scheme=color_scheme)
    expect(board.locator("body")).to_have_css("background-color", BACKGROUND[other])


def test_use_system_theme_forgets_the_choice(board, color_scheme):
    board.click("#theme-toggle")
    board.click("#theme-system")
    expect(board.locator("#theme-system")).to_be_hidden()
    expect(board.locator("html")).not_to_have_attribute("data-theme", OTHER[color_scheme])
    expect(board.locator("body")).to_have_css("background-color", BACKGROUND[color_scheme])
    assert board.evaluate("localStorage.getItem('taskboard-theme')") is None


@pytest.mark.parametrize("selector", [".due-badge.overdue", ".due-badge.due-soon", "#tag-cloud .cloud-tag", ".tag-chip"])
def test_board_features_use_theme_colors(board, color_scheme, selector):
    board.fill("#search", "e")
    expect(board.locator("mark").first).to_be_visible()
    styles = board.locator(selector).first.evaluate(
        "e => ({ color: getComputedStyle(e).color, background: getComputedStyle(e).backgroundColor })"
    )
    mark = board.locator("mark").first.evaluate("e => getComputedStyle(e).backgroundColor")
    light = {
        ".due-badge.overdue": "rgb(185, 28, 28)",
        ".due-badge.due-soon": "rgb(146, 64, 14)",
        "#tag-cloud .cloud-tag": "rgb(47, 91, 234)",
        ".tag-chip": "rgb(29, 29, 31)",
    }
    if color_scheme == "light":
        assert styles["color"] == light[selector]
        assert mark == "rgb(253, 230, 138)"
    else:
        assert styles["color"] != light[selector]
        assert mark == "rgb(161, 98, 7)"
