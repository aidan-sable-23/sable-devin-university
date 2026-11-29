"""Dark mode: the web UI follows the system color scheme through CSS variables."""
import re

import pytest

COLOR_LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgb|rgba|hsl|hsla)\(")
DARK_QUERY = "@media (prefers-color-scheme: dark)"


@pytest.fixture
def css(client):
    res = client.get("/static/styles.css")
    assert res.status_code == 200
    return res.get_data(as_text=True)


def _block(text, start):
    """The text between the ``{`` at or after ``start`` and its matching ``}``."""
    open_at = text.index("{", start)
    depth = 0
    for i in range(open_at, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[open_at + 1 : i], i + 1
    raise AssertionError("unbalanced braces")


def _themes(css):
    light, light_end = _block(css, css.index(":root"))
    media, media_end = _block(css, css.index(DARK_QUERY))
    dark, _ = _block(media, media.index(":root"))
    rest = css[light_end : css.index(DARK_QUERY)] + css[media_end:]
    return light, dark, rest


def _variables(block):
    return set(re.findall(r"(--[\w-]+)\s*:", block))


def test_page_declares_both_color_schemes(client):
    html = client.get("/").get_data(as_text=True)
    assert '<meta name="color-scheme" content="light dark">' in html


def test_dark_theme_overrides_the_palette(css):
    light, dark, _ = _themes(css)
    assert "color-scheme: light" in light
    assert "color-scheme: dark" in dark
    # Every color the light theme defines has a dark value, except ones meant to stay fixed.
    assert _variables(light) - _variables(dark) == {"--on-accent"}
    assert _variables(dark) <= _variables(light)


def test_styles_use_variables_not_literal_colors(css):
    _, _, rest = _themes(css)
    assert COLOR_LITERAL.findall(rest) == []


@pytest.mark.parametrize(
    "selector, properties",
    [
        ('input:not([type="checkbox"]), select', ["background: var(--panel)", "color: var(--text)", "border: 1px solid var(--line)"]),
        ("option", ["background: var(--panel)", "color: var(--text)"]),
        ("input::placeholder", ["color: var(--muted)"]),
        ('input[type="checkbox"]', ["accent-color: var(--accent)"]),
        ("button", ["background: var(--panel)", "color: var(--text)"]),
        (".badge", ["background: var(--chip)"]),
        (".tag", ["background: var(--chip)", "color: var(--muted)"]),
    ],
)
def test_inputs_and_badges_are_themed(css, selector, properties):
    match = re.search(r"(?:^|\})\s*" + re.escape(selector) + r"\s*\{", css)
    assert match, selector
    rule, _ = _block(css, match.end() - 1)
    for prop in properties:
        assert prop in rule, f"{selector} is missing {prop}"
