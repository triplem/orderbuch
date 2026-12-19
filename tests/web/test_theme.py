"""The dark theme and its switch of ext-0016.

theme.js and the script in the head of base.html run in Node against fakes of the document,
localStorage and matchMedia, as charts.js does (ADR-0007); the colours are read from the
stylesheet of base.html.
"""

import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_charts_script import run_node

import orderbuch.adapters.web

WEB = Path(orderbuch.adapters.web.__file__).parent
THEME_JS = WEB / "static" / "theme.js"
BASE_HTML = WEB / "templates" / "base.html"
KEY = "orderbuch-theme"

HARNESS = r"""
"use strict";
const vm = require("vm");
const [source, scenarioJson] = process.argv.slice(1);
const scenario = JSON.parse(scenarioJson);
const KEY = "orderbuch-theme";

function node(id) {
  const attributes = {};
  const listeners = {};
  return {
    id: id,
    textContent: "",
    title: "",
    setAttribute: function (name, value) { attributes[name] = String(value); },
    removeAttribute: function (name) { delete attributes[name]; },
    getAttribute: function (name) { return name in attributes ? attributes[name] : null; },
    addEventListener: function (type, listener) {
      (listeners[type] = listeners[type] || []).push(listener);
    },
    fire: function (type) {
      (listeners[type] || []).forEach(function (listener) { listener({ type: type }); });
    },
  };
}

const root = node("html");
const button = node("theme-toggle");
const label = node("theme-label");
const events = [];
const document = {
  documentElement: root,
  getElementById: function (id) {
    return { "theme-toggle": button, "theme-label": label }[id] || null;
  },
  addEventListener: function () {},
  dispatchEvent: function (event) {
    events.push(event.type);
    return true;
  },
};
class Event {
  constructor(type) {
    this.type = type;
  }
}

const saved = new Map(scenario.stored === null ? [] : [[KEY, scenario.stored]]);
const storage = {
  getItem: function (key) { return saved.has(key) ? saved.get(key) : null; },
  setItem: function (key, value) { saved.set(key, String(value)); },
  removeItem: function (key) { saved.delete(key); },
};
const media = node("media");
media.matches = false;
const window = {
  matchMedia: function (query) {
    if (query !== "(prefers-color-scheme: dark)") {
      throw new Error("the fake window knows no media query " + query);
    }
    return media;
  },
};

const context = { document: document, window: window, Event: Event, console: console };
// A browser that stores nothing, such as one with blocked cookies, throws on the access itself.
Object.defineProperty(context, "localStorage", {
  get: function () {
    if (!scenario.storage) {
      throw new Error("SecurityError: the browser stores nothing");
    }
    return storage;
  },
});
vm.runInNewContext(source, context);

function state() {
  const title = button.getAttribute("title");
  return {
    theme: root.getAttribute("data-theme"),
    stored: saved.has(KEY) ? saved.get(KEY) : null,
    symbol: button.textContent,
    title: title === null ? button.title : title,
    aria: button.getAttribute("aria-label"),
    label: label.textContent,
    events: events.slice(),
  };
}

const states = [state()];
scenario.steps.forEach(function (step) {
  if (step === "click") {
    button.fire("click");
  } else {
    media.matches = step === "system dark";
    media.fire("change");
  }
  states.push(state());
});
process.stdout.write(JSON.stringify(states));
"""

EVENT = "orderbuch:theme"
SHOWN = {
    "light": ("☀", "Darstellung: Hell"),
    "dark": ("☾", "Darstellung: Dunkel"),
    "system": ("◐", "Darstellung: System"),
}
SYSTEM = SHOWN["system"][1]


def run_theme(
    source: str, *steps: str, stored: str | None = None, storage: bool = True
) -> list[dict[str, Any]]:
    """Runs a script with a stored choice and returns the state before and after every step."""
    scenario = {"stored": stored, "storage": storage, "steps": list(steps)}
    states: list[dict[str, Any]] = run_node(HARNESS, source, scenario)
    return states


def theme_js(*steps: str, stored: str | None = None, storage: bool = True) -> list[dict[str, Any]]:
    return run_theme(THEME_JS.read_text(encoding="utf-8"), *steps, stored=stored, storage=storage)


def assert_shows(state: dict[str, Any], choice: str) -> None:
    symbol, text = SHOWN[choice]
    assert state["symbol"] == symbol
    assert state["title"] == text
    assert state["aria"] == text
    assert state["label"] == text


# --- theme.js (AC-2, AC-5) ---


@pytest.mark.parametrize(
    ("stored", "choice"),
    [(None, "system"), ("light", "light"), ("dark", "dark"), ("blue", "system")],
)
def test_button_shows_the_stored_choice_on_load(stored: str | None, choice: str) -> None:
    assert_shows(theme_js(stored=stored)[0], choice)


def test_click_goes_from_system_to_light_dark_system_and_light_again_as_in_ac_2() -> None:
    states = theme_js("click", "click", "click", "click")

    assert [s["theme"] for s in states[1:]] == ["light", "dark", None, "light"]
    for state, choice in zip(states[1:], ["light", "dark", "system", "light"], strict=True):
        assert_shows(state, choice)


def test_click_stores_light_and_dark_and_removes_the_key_for_system() -> None:
    states = theme_js("click", "click", "click", stored="light")

    assert [s["stored"] for s in states] == ["light", "dark", None, "light"]
    assert [s["theme"] for s in states[1:]] == ["dark", None, "light"]


def test_every_click_announces_the_change_without_a_reload() -> None:
    states = theme_js("click", "click", "click")

    assert states[0]["events"] == []
    assert [s["events"] for s in states[1:]] == [[EVENT], [EVENT] * 2, [EVENT] * 3]


def test_browser_that_stores_nothing_still_switches() -> None:
    states = theme_js("click", "click", storage=False)

    assert_shows(states[0], "system")
    assert [s["theme"] for s in states[1:]] == ["light", "dark"]
    assert_shows(states[2], "dark")
    assert [s["stored"] for s in states] == [None, None, None]


def test_change_of_the_system_is_announced_when_the_choice_is_system_as_in_ac_5() -> None:
    states = theme_js("system dark", "system light")

    assert [s["events"] for s in states[1:]] == [[EVENT], [EVENT] * 2]
    assert [s["theme"] for s in states] == [None, None, None]


@pytest.mark.parametrize("stored", ["light", "dark"])
def test_change_of_the_system_is_not_announced_for_a_choice_of_its_own(stored: str) -> None:
    states = theme_js("system dark", "system light", stored=stored)

    assert [s["events"] for s in states] == [[], [], []]


def test_change_of_the_system_after_switching_away_from_system_is_not_announced() -> None:
    states = theme_js("click", "system dark")

    assert states[-1]["events"] == [EVENT]


# --- The script in the head (AC-3) ---


def _page(client: TestClient, path: str = "/") -> str:
    response = client.get(path)
    assert response.status_code == 200
    return str(response.text)


def _head(page: str) -> str:
    head = re.search(r"<head>(.*?)</head>", page, re.DOTALL)
    assert head is not None
    return head.group(1)


def _head_script(client: TestClient) -> str:
    script = re.search(r"<script>(.*?)</script>", _head(_page(client)), re.DOTALL)
    assert script is not None
    return script.group(1)


def test_script_in_the_head_stands_before_the_stylesheet(client: TestClient) -> None:
    head = _head(_page(client))

    assert "<script>" in head
    assert head.index("<script>") < head.index("<style>")


@pytest.mark.parametrize(
    ("stored", "theme"),
    [("dark", "dark"), ("light", "light"), (None, None), ("system", None), ("blue", None)],
)
def test_script_in_the_head_sets_the_stored_choice_as_in_ac_3(
    client: TestClient, stored: str | None, theme: str | None
) -> None:
    states = run_theme(_head_script(client), stored=stored)

    assert states[0]["theme"] == theme


def test_script_in_the_head_survives_a_browser_that_stores_nothing(client: TestClient) -> None:
    states = run_theme(_head_script(client), storage=False)

    assert states[0]["theme"] is None


# --- The button on the page (AC-2) ---


def _nav(page: str) -> str:
    nav = re.search(r"<nav>(.*?)</nav>", page, re.DOTALL)
    assert nav is not None
    return nav.group(1)


@pytest.mark.parametrize("path", ["/", "/purchases/new", "/analysis"])
def test_button_and_its_label_stand_right_in_the_navigation(client: TestClient, path: str) -> None:
    page = _page(client, path)
    nav = _nav(page)

    button = re.search(r'<button id="theme-toggle" class="theme"[^>]*>(.*?)</button>', nav)
    assert button is not None
    assert 'type="button"' in button.group(0)
    assert f'title="{SYSTEM}"' in button.group(0)
    assert f'aria-label="{SYSTEM}"' in button.group(0)
    assert button.group(1) == "◐"
    assert f'<span id="theme-label" class="note" aria-hidden="true">{SYSTEM}</span>' in nav
    assert nav.index("theme-toggle") > nav.index("Auswertung")
    assert '<script src="/static/theme.js"></script>' in page.split("</main>")[1]


def test_theme_script_is_served_by_the_application(client: TestClient) -> None:
    response = client.get("/static/theme.js")

    assert response.status_code == 200
    assert response.content == THEME_JS.read_bytes()


def test_readme_names_theme_js_as_code_of_its_own() -> None:
    readme = (WEB / "static" / "README.md").read_text(encoding="utf-8")

    assert "`theme.js`" in readme


# --- The colours of base.html (AC-1, AC-6) ---

ROOT = ":root"
DARK_BY_SYSTEM = ':root:not([data-theme="light"])'
DARK_BY_CHOICE = ':root[data-theme="dark"]'
VARIABLE_BLOCKS = (ROOT, DARK_BY_SYSTEM, DARK_BY_CHOICE)


def _stylesheet() -> str:
    style = re.search(r"<style>(.*?)</style>", BASE_HTML.read_text(encoding="utf-8"), re.DOTALL)
    assert style is not None
    return style.group(1)


def _rules() -> dict[str, dict[str, str]]:
    rules: dict[str, dict[str, str]] = {}
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", _stylesheet()):
        name = " ".join(selector.split())
        assert name not in rules, f"the stylesheet has {name} twice"
        declarations = [d.split(":", 1) for d in body.split(";") if d.strip()]
        rules[name] = {key.strip(): value.strip() for key, value in declarations}
    return rules


def _resolved(value: str, variables: dict[str, str]) -> str:
    return re.sub(r"var\((--[\w-]+)\)", lambda m: variables[m.group(1)], value)


# Every colour of the stylesheet before ext-0016, as (selector, property, value).
TODAY = [
    ("body", "color", "#222"),
    ("nav", "border-bottom", "1px solid #ddd"),
    ("tr.sum td", "border-top", "2px solid #999"),
    ("tr.closed td", "color", "#777"),
    (".switch::before", "border", "1px solid #555"),
    ('.switch[aria-checked="true"]::before', "background", "#1a4fa0"),
    (".empty", "border", "1px dashed #aaa"),
    (".empty", "color", "#666"),
    ("button.danger", "color", "#b3261e"),
    (".btn", "border", "1px solid #1a4fa0"),
    (".btn", "background", "#1a4fa0"),
    (".btn", "color", "#fff"),
    ("th, td", "border-bottom", "1px solid #e3e3e3"),
    (".err", "border-color", "#b3261e"),
    (".err", "background", "#fdf0ef"),
    (".msg, .neg", "color", "#b3261e"),
    (".pos", "color", "#1b7a2b"),
    (".facts div span", "color", "#777"),
    (".tag", "border", "1px solid #999"),
    (".tag", "color", "#555"),
    (".note", "color", "#666"),
    (".result", "border", "1px solid #ccc"),
    (".result", "background", "#fafafa"),
    (".result li.err, .result.err strong", "color", "#b3261e"),
]

COLOUR = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\(|\b(?:white|black|red|green|blue|gray|grey|"
    r"LinkText|VisitedText|Canvas|CanvasText)\b"
)


def test_light_theme_keeps_the_colours_of_today_as_in_ac_1() -> None:
    rules = _rules()
    light = rules[ROOT]

    for selector, prop, value in TODAY:
        assert _resolved(rules[selector][prop], light) == value, (selector, prop)
    assert light["--bg"] == "#fff"
    assert light["--link"] == "LinkText"
    assert light["--visited"] == "VisitedText"
    assert light["color-scheme"] == "light"


def test_every_colour_of_the_stylesheet_is_a_variable() -> None:
    for selector, declarations in _rules().items():
        for prop, value in declarations.items():
            if selector in VARIABLE_BLOCKS:
                assert prop.startswith("--") or prop == "color-scheme", (selector, prop)
            else:
                assert not COLOUR.search(value), (selector, prop, value)


def test_dark_values_follow_the_system_unless_light_is_chosen() -> None:
    assert re.search(
        r'@media \(prefers-color-scheme: dark\) \{\s*:root:not\(\[data-theme="light"\]\) \{',
        _stylesheet(),
    )


def test_both_dark_blocks_are_the_same_and_cover_every_variable() -> None:
    rules = _rules()

    assert rules[DARK_BY_SYSTEM] == rules[DARK_BY_CHOICE]
    assert rules[DARK_BY_CHOICE].keys() == rules[ROOT].keys()
    assert rules[DARK_BY_CHOICE]["color-scheme"] == "dark"


def _luminance(colour: str) -> float:
    digits = colour.lstrip("#")
    if len(digits) == 3:
        digits = "".join(d * 2 for d in digits)
    channels = [int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(first: str, second: str) -> float:
    lighter, darker = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def test_contrast_formula_matches_wcag() -> None:
    assert _contrast("#000", "#fff") == pytest.approx(21)
    assert _contrast("#777", "#fff") == pytest.approx(4.48, abs=0.01)


# Text, links, gain, loss and the muted texts, on the page and in the boxes.
TEXT = ["--fg", "--link", "--visited", "--pos", "--neg", "--muted", "--dim", "--ink"]
GROUNDS = ["--bg", "--box", "--err-bg"]


@pytest.mark.parametrize("text", TEXT)
@pytest.mark.parametrize("ground", GROUNDS)
def test_dark_text_has_a_contrast_of_at_least_4_5_as_in_ac_6(text: str, ground: str) -> None:
    dark = _rules()[DARK_BY_CHOICE]

    assert _contrast(dark[text], dark[ground]) >= 4.5


def test_dark_text_on_the_accent_has_a_contrast_of_at_least_4_5() -> None:
    dark = _rules()[DARK_BY_CHOICE]

    assert _contrast(dark["--on-accent"], dark["--accent"]) >= 4.5
