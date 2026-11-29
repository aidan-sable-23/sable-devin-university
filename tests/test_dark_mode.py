"""Static checks on the stylesheet: every colour comes from a theme variable,
the dark theme defines all of them, and both themes keep readable contrast."""
import re
from pathlib import Path

import pytest

CSS = re.sub(r"/\*.*?\*/", "", (Path(__file__).parents[1] / "app/static/styles.css").read_text(), flags=re.S)
HTML = (Path(__file__).parents[1] / "app/static/index.html").read_text()
DARK_QUERY = "@media (prefers-color-scheme: dark)"
COLOR_LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(|\b(?:white|black)\b")


def block_after(marker, text):
    """Body of the first rule whose selector line starts with ``marker``."""
    found = re.search(rf"(?m)^\s*{re.escape(marker)}", text)
    assert found, f"no rule for {marker}"
    start = text.index("{", found.start()) + 1
    depth, i = 1, start
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[start : i - 1]


def variables(block):
    return dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", block))


LIGHT = variables(block_after(":root", CSS))
DARK = variables(block_after(":root", block_after(DARK_QUERY, CSS)))
THEMES = {"light": LIGHT, "dark": DARK}


def luminance(hex_color):
    hex_color = hex_color.strip().lstrip("#")
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_page_opts_into_both_color_schemes():
    assert re.search(r'<meta name="color-scheme" content="light dark">', HTML)
    assert "color-scheme: light dark" in block_after(":root", CSS)


def test_dark_theme_overrides_every_variable():
    assert DARK.keys() == LIGHT.keys()
    assert all(DARK[name] != LIGHT[name] for name in LIGHT)


def test_every_variable_used_is_defined():
    used = set(re.findall(r"var\((--[\w-]+)\)", CSS))
    assert used <= LIGHT.keys()


def test_no_hard_coded_colors_outside_theme_variables():
    for prop, value in re.findall(r"([\w-]+)\s*:\s*([^;{}]+);", CSS):
        if not prop.startswith("--"):
            assert not COLOR_LITERAL.search(value), f"{prop}: {value} bypasses the theme"


@pytest.mark.parametrize(
    "selector, props",
    [
        ("input, select {", ("background", "color", "border")),
        ("button {", ("background", "color", "border")),
        (".projects button {", ("color",)),
        (".badge {", ("background",)),
        (".tag {", ("background", "color")),
        (":focus-visible {", ("outline",)),
        ("input::placeholder {", ("color",)),
    ],
)
def test_controls_take_their_colors_from_the_theme(selector, props):
    block = block_after(selector, CSS)
    for prop in props:
        match = re.search(rf"(?<![\w-]){prop}\s*:\s*([^;]+);", block)
        assert match and "var(--" in match.group(1), f"{selector} {prop} is not themed"


TEXT_PAIRS = [
    ("--text", "--bg"),
    ("--text", "--panel"),
    ("--muted", "--bg"),
    ("--muted", "--panel"),
    ("--accent-text", "--accent"),
    ("--high", "--badge-bg"),
    ("--medium", "--badge-bg"),
    ("--low", "--badge-bg"),
    ("--tag-text", "--tag-bg"),
    ("--overdue", "--panel"),
]
UI_PAIRS = [("--focus", "--panel"), ("--focus", "--bg"), ("--field-border", "--panel")]


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("fg, bg", TEXT_PAIRS)
def test_text_contrast_meets_wcag_aa(theme, fg, bg):
    colors = THEMES[theme]
    assert contrast(colors[fg], colors[bg]) >= 4.5


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("fg, bg", UI_PAIRS)
def test_focus_ring_and_field_borders_are_visible(theme, fg, bg):
    colors = THEMES[theme]
    assert contrast(colors[fg], colors[bg]) >= 3
