import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.dark_mode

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


PALETTE = {
    "light": {
        "panel": "rgb(255, 255, 255)", "text": "rgb(29, 29, 31)", "muted": "rgb(107, 107, 112)",
        "line": "rgb(228, 228, 224)", "chip": "rgb(241, 241, 238)", "accent": "rgb(47, 91, 234)",
        "high": "rgb(194, 65, 12)", "medium": "rgb(161, 98, 7)", "low": "rgb(77, 124, 15)",
        "overdue-bg": "rgb(253, 232, 232)", "overdue": "rgb(185, 28, 28)",
        "soon-bg": "rgb(254, 243, 199)", "soon": "rgb(146, 64, 14)",
    },
    "dark": {
        "panel": "rgb(28, 28, 31)", "text": "rgb(236, 236, 239)", "muted": "rgb(157, 157, 166)",
        "line": "rgb(46, 46, 51)", "chip": "rgb(42, 42, 47)", "accent": "rgb(109, 140, 255)",
        "high": "rgb(251, 146, 60)", "medium": "rgb(250, 204, 21)", "low": "rgb(163, 230, 53)",
        "overdue-bg": "rgb(76, 29, 29)", "overdue": "rgb(252, 165, 165)",
        "soon-bg": "rgb(69, 54, 15)", "soon": "rgb(252, 211, 77)",
    },
}

INPUTS = ["#task-title", "#task-priority", "#task-description", "#task-due", "#task-tags", "#search", "#filter-status"]


def css(locator, *props):
    return locator.evaluate("(e, props) => props.map(p => getComputedStyle(e)[p])", list(props))


@pytest.mark.parametrize("selector", INPUTS)
def test_inputs_use_the_theme(board, color_scheme, selector):
    p = PALETTE[color_scheme]
    field = board.locator(selector)
    assert css(field, "backgroundColor", "color", "borderTopColor", "colorScheme") == [
        p["panel"], p["text"], p["line"], color_scheme
    ]


@pytest.mark.parametrize("selector", ["#task-title", "#task-description", "#task-tags", "#search"])
def test_placeholders_use_the_theme(board, color_scheme, selector):
    color = board.locator(selector).evaluate("e => getComputedStyle(e, '::placeholder').color")
    assert color == PALETTE[color_scheme]["muted"]


def test_rename_input_and_checkbox_use_the_theme(board, color_scheme):
    p = PALETTE[color_scheme]
    assert css(board.locator("#filter-overdue"), "accentColor", "colorScheme") == [p["accent"], color_scheme]
    board.locator("#tag-cloud .cloud-tag").first.click()
    board.click("#rename-tag")
    assert css(board.locator("#rename-tag-input"), "backgroundColor", "color") == [p["panel"], p["text"]]


def test_inputs_follow_the_manual_toggle(board, color_scheme):
    board.click("#theme-toggle")
    p = PALETTE[OTHER[color_scheme]]
    for selector in INPUTS:
        expect(board.locator(selector)).to_have_css("background-color", p["panel"])
        expect(board.locator(selector)).to_have_css("color", p["text"])


@pytest.mark.parametrize(
    "selector, background, color",
    [
        (".badge.priority-high", "chip", "high"),
        (".badge.priority-medium", "chip", "medium"),
        (".badge.priority-low", "chip", "low"),
        (".due-badge.overdue", "overdue-bg", "overdue"),
        (".due-badge.due-soon", "soon-bg", "soon"),
        (".tag-chip", "chip", "text"),
    ],
)
def test_badges_use_the_theme(board, color_scheme, selector, background, color):
    p = PALETTE[color_scheme]
    assert css(board.locator(selector).first, "backgroundColor", "color") == [p[background], p[color]]
