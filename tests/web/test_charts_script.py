"""charts.js runs in Node against fakes of echarts, the document and the events of htmx (ext-0010).

The build has no browser (ADR-0007), so these fakes model only what charts.js touches: elements
with an id, classes and children, the instances echarts keeps per element, the listeners of
the document and the colour variables of the theme on the root element (ext-0016).
"""

import calendar
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

CHARTS_JS = (
    Path(__file__).parents[2] / "src" / "orderbuch" / "adapters" / "web" / "static" / "charts.js"
)

HARNESS = r"""
"use strict";
const fs = require("fs");
const vm = require("vm");
const [scriptPath, scenarioJson] = process.argv.slice(1);
const scenario = JSON.parse(scenarioJson);

function element(spec, parent) {
  const node = {
    id: spec.id,
    classes: spec.classes || [],
    attributes: Object.assign({}, spec.attributes),
    parent: parent || null,
    textContent: spec.text || "",
  };
  node.children = (spec.children || []).map(function (child) { return element(child, node); });
  node.classList = { contains: function (name) { return node.classes.includes(name); } };
  node.getAttribute = function (name) {
    return name in node.attributes ? node.attributes[name] : null;
  };
  node.setAttribute = function (name, value) { node.attributes[name] = String(value); };
  node.matches = function (selector) { return selects(node, selector); };
  node.closest = function (selector) {
    let current = node;
    while (current && !selects(current, selector)) {
      current = current.parent;
    }
    return current;
  };
  node.querySelectorAll = function (selector) {
    return descendants(node).filter(function (n) { return selects(n, selector); });
  };
  node.querySelector = function (selector) { return node.querySelectorAll(selector)[0] || null; };
  return node;
}

function selects(node, selector) {
  if (selector.startsWith(".")) {
    return node.classes.includes(selector.slice(1));
  }
  if (selector.startsWith("#")) {
    return node.id === selector.slice(1);
  }
  if (selector.startsWith("[") && selector.endsWith("]")) {
    return selector.slice(1, -1) in node.attributes;
  }
  throw new Error("the fake document knows no selector " + selector);
}

function descendants(node) {
  return node.children.flatMap(function (child) { return [child].concat(descendants(child)); });
}

const instances = new Map();
const disposed = [];
const drawn = [];
const options = {};
const replaced = {};
const echarts = {
  init: function (node) {
    if (instances.has(node)) {
      throw new Error("a second init on " + node.id);
    }
    const chart = {
      node: node,
      setOption: function (option, notMerge) {
        drawn.push(node.id);
        options[node.id] = option;
        replaced[node.id] = notMerge === true;
      },
      resize: function () {},
      dispose: function () { echarts.dispose(node); },
    };
    instances.set(node, chart);
    return chart;
  },
  getInstanceByDom: function (node) { return instances.get(node); },
  dispose: function (target) {
    const node = target && target.node ? target.node : target;
    disposed.push(node.id);
    instances.delete(node);
  },
};

const root = { id: "root" };
let colours = scenario.colours;
function getComputedStyle(node) {
  if (node !== root) {
    throw new Error("the colours of the theme stand on the root element, not on " + node.id);
  }
  return {
    getPropertyValue: function (name) {
      if (!(name in colours)) {
        throw new Error("the fake theme has no variable " + name);
      }
      // A browser returns a custom property with the blank that follows its colon.
      return " " + colours[name];
    },
  };
}

let page = element(scenario.before);
const listeners = {};
function on(type, listener) {
  (listeners[type] = listeners[type] || []).push(listener);
}
function fire(type, detail, target) {
  (listeners[type] || []).forEach(function (listener) {
    listener({ type: type, detail: detail, target: target });
  });
}
const document = {
  documentElement: root,
  addEventListener: on,
  getElementById: function (id) {
    return [page].concat(descendants(page)).find(function (n) { return n.id === id; }) || null;
  },
  querySelectorAll: function (selector) { return page.querySelectorAll(selector); },
  querySelector: function (selector) { return page.querySelector(selector); },
};
const window = { addEventListener: function () {} };

vm.runInNewContext(fs.readFileSync(scriptPath, "utf8"), {
  document: document,
  window: window,
  echarts: echarts,
  getComputedStyle: getComputedStyle,
  console: console,
});

fire("DOMContentLoaded", {});
drawn.length = 0;

function find(id) {
  return document.getElementById(id);
}
// A click bubbles up to the document, whose listener sees the element clicked on as target.
(scenario.clicks || []).forEach(function (id) {
  fire("click", null, find(id));
});
if (scenario.theme) {
  colours = scenario.theme;
  fire("orderbuch:theme", null);
} else if ("target" in scenario) {
  fire("htmx:beforeSwap", { target: find(scenario.target), shouldSwap: scenario.shouldSwap });
  if (scenario.shouldSwap) {
    page = element(scenario.after);
    fire("htmx:afterSwap", { target: find(scenario.target) });
  }
}
const live = [page].concat(descendants(page))
  .filter(function (n) { return instances.has(n); })
  .map(function (n) { return n.id; });
// JSON drops the formatters, so the harness calls them with the parameters of the scenario.
const tooltips = (scenario.tooltips || []).map(function (t) {
  return options[t.chart].tooltip.formatter(t.params);
});
const attributes = {};
[page].concat(descendants(page)).forEach(function (n) {
  if (Object.keys(n.attributes).length > 0) {
    attributes[n.id] = n.attributes;
  }
});
const outcome = {
  disposed: disposed,
  drawn: drawn,
  live: live,
  options: options,
  replaced: replaced,
  tooltips: tooltips,
  attributes: attributes,
};
process.stdout.write(JSON.stringify(outcome));
"""

CHART_DATA = json.dumps(
    {"prices": [{"day": "2026-12-01", "price": 130.0, "origin": "MANUAL"}], "marks": []}
)

# The light and dark values of base.html for the variables charts.js reads.
LIGHT = {
    "--fg": "#222",
    "--muted": "#666",
    "--line": "#e3e3e3",
    "--accent": "#1a4fa0",
    "--pos": "#1b7a2b",
    "--neg": "#b3261e",
}
DARK = {
    "--fg": "#e4e6eb",
    "--muted": "#9aa0a6",
    "--line": "#3a3f45",
    "--accent": "#7aa7ff",
    "--pos": "#5cc46b",
    "--neg": "#ff7b6e",
}


def run_node(harness: str, script: str, scenario: dict[str, Any]) -> Any:
    """Runs a harness in Node with the script under test and a scenario, and returns its JSON."""
    node = shutil.which("node")
    # A build without Node must fail rather than skip, so that it never passes unchecked.
    assert node is not None, "the scripts of the browser are tested in Node, which is not installed"
    result = subprocess.run(  # noqa: S603 - the arguments are the harness and its own scenario
        [node, "-e", harness, script, json.dumps(scenario)],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def position_page(*body: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": "page",
        "children": [
            {"id": "chart-data", "text": CHART_DATA},
            {"id": "position-body", "children": list(body)},
        ],
    }


PRICE_CHART = {"id": "price-chart", "classes": ["chart"]}
PRICE_TABLE = {"id": "price-table", "classes": ["prices"]}


def run_charts(
    before: dict[str, Any], target: str, *, should_swap: bool, after: dict[str, Any] | None = None
) -> dict[str, list[str]]:
    scenario = {
        "before": before,
        "after": after,
        "target": target,
        "shouldSwap": should_swap,
        "colours": LIGHT,
    }
    outcome: dict[str, list[str]] = run_node(HARNESS, str(CHARTS_JS), scenario)
    return outcome


def switch_theme(page: dict[str, Any]) -> dict[str, Any]:
    """Draws the page in the light theme, then switches to the dark one."""
    scenario = {"before": page, "colours": LIGHT, "theme": DARK}
    outcome: dict[str, Any] = run_node(HARNESS, str(CHARTS_JS), scenario)
    return outcome


def test_swap_of_the_position_body_disposes_its_chart_and_draws_the_new_one() -> None:
    page = position_page(PRICE_TABLE, PRICE_CHART)

    outcome = run_charts(page, "position-body", should_swap=True, after=page)

    assert outcome["disposed"] == ["price-chart"]
    assert outcome["drawn"] == ["price-chart"]
    assert outcome["live"] == ["price-chart"]


def test_swap_whose_target_is_the_chart_itself_disposes_it() -> None:
    page = position_page(PRICE_CHART)

    outcome = run_charts(page, "price-chart", should_swap=True, after=page)

    assert outcome["disposed"] == ["price-chart"]


def test_swap_without_a_chart_in_its_target_disposes_nothing() -> None:
    page = position_page(PRICE_TABLE, PRICE_CHART)

    outcome = run_charts(page, "price-table", should_swap=True, after=page)

    assert outcome["disposed"] == []


def test_response_that_htmx_does_not_swap_in_keeps_the_chart() -> None:
    # htmx 2.0.4 fires htmx:beforeSwap for a 204 or an error like 404 too, with shouldSwap false.
    page = position_page(PRICE_TABLE, PRICE_CHART)

    outcome = run_charts(page, "position-body", should_swap=False)

    assert outcome["disposed"] == []
    assert outcome["live"] == ["price-chart"]


# The position page of ext-0016 with a buy and a sell mark on its price chart.
POSITION_DATA = {
    "prices": [{"day": "2026-12-01", "price": 130.0, "origin": "MANUAL"}],
    "marks": [
        {"day": "2026-11-02", "kind": "BUY", "price": 120.0, "quantity": 10},
        {"day": "2026-11-20", "kind": "SELL", "price": 125.0, "quantity": 4},
    ],
}
# The analysis of ext-0016 with a gain and a loss.
ANALYSIS_DATA = {
    "history": [{"day": "2026-11-30", "market_value": 1000.0, "cost": 900.0}],
    "by_security": [{"label": "Welt-ETF", "value": 1000.0, "pct": 100.0}],
    "by_type": [{"label": "ETF", "value": 1000.0, "pct": 100.0}],
    "gains": [{"label": "Welt-ETF", "value": 100.0}, {"label": "Beispiel-Aktie", "value": -50.0}],
}
ANALYSIS_CHARTS = ["history-chart", "security-chart", "type-chart", "gain-chart"]


def page_with(data: dict[str, Any], *charts: str) -> dict[str, Any]:
    return {
        "id": "page",
        "children": [{"id": "chart-data", "text": json.dumps(data)}]
        + [{"id": chart, "classes": ["chart"]} for chart in charts],
    }


def test_theme_switch_redraws_every_chart_of_the_analysis_on_a_fresh_instance() -> None:
    outcome = switch_theme(page_with(ANALYSIS_DATA, *ANALYSIS_CHARTS))

    # The fake echarts refuses a second init on an element that was not disposed.
    assert sorted(outcome["disposed"]) == sorted(ANALYSIS_CHARTS)
    assert sorted(outcome["drawn"]) == sorted(ANALYSIS_CHARTS)
    assert sorted(outcome["live"]) == sorted(ANALYSIS_CHARTS)


def test_price_chart_takes_course_marks_and_axes_from_the_theme_as_in_ac_4() -> None:
    option = switch_theme(page_with(POSITION_DATA, "price-chart"))["options"]["price-chart"]

    colours = [series["itemStyle"]["color"] for series in option["series"]]
    assert colours == [DARK["--accent"], DARK["--pos"], DARK["--neg"]]
    assert option["legend"]["textStyle"]["color"] == DARK["--fg"]
    for axis in (option["xAxis"], option["yAxis"]):
        assert axis["axisLabel"]["color"] == DARK["--muted"]
        assert axis["axisLine"]["lineStyle"]["color"] == DARK["--muted"]
        assert axis["splitLine"]["lineStyle"]["color"] == DARK["--line"]


def test_gain_chart_shows_gain_and_loss_in_the_colours_of_the_theme() -> None:
    option = switch_theme(page_with(ANALYSIS_DATA, "gain-chart"))["options"]["gain-chart"]

    bars = [bar["itemStyle"]["color"] for bar in option["series"][0]["data"]]
    assert bars == [DARK["--pos"], DARK["--neg"]]
    assert option["yAxis"]["axisLabel"]["color"] == DARK["--muted"]
    assert option["xAxis"]["splitLine"]["lineStyle"]["color"] == DARK["--line"]


def test_history_and_rings_write_legend_and_labels_in_the_text_colour() -> None:
    options = switch_theme(page_with(ANALYSIS_DATA, *ANALYSIS_CHARTS))["options"]

    assert options["history-chart"]["legend"]["textStyle"]["color"] == DARK["--fg"]
    assert options["history-chart"]["xAxis"]["axisLabel"]["color"] == DARK["--muted"]
    for ring in ("security-chart", "type-chart"):
        assert options[ring]["legend"]["textStyle"]["color"] == DARK["--fg"]
        assert options[ring]["series"][0]["label"]["color"] == DARK["--fg"]


# The position of the question of 2026-12-19 (ext-0017): bought at 16,40 with 12,40 costs.
AVERAGES_DATA = {
    "prices": [
        {"day": "2026-12-01", "price": 16.4, "origin": "ORDER"},
        {"day": "2026-12-10", "price": 17.1, "origin": "MANUAL"},
        {"day": "2026-12-18", "price": 17.5, "origin": "MANUAL"},
    ],
    "marks": [{"day": "2026-12-01", "kind": "BUY", "price": 16.4, "quantity": 1}],
    "avg_price": 16.4,
    "avg_cost": 28.8,
}


def _series_named(option: dict[str, Any], name: str) -> dict[str, Any]:
    [series] = [s for s in option["series"] if s.get("name") == name]
    found: dict[str, Any] = series
    return found


def test_price_chart_draws_both_averages_across_its_width_as_in_ac_3() -> None:
    option = switch_theme(page_with(AVERAGES_DATA, "price-chart"))["options"]["price-chart"]

    price = _series_named(option, "Ø-Kaufkurs")
    cost = _series_named(option, "Ø-Einstandskurs")
    assert price["data"] == [["2026-12-01", 16.4], ["2026-12-18", 16.4]]
    assert cost["data"] == [["2026-12-01", 28.8], ["2026-12-18", 28.8]]
    for series in (price, cost):
        assert series["type"] == "line"
        assert series["symbol"] == "none"
    assert price["lineStyle"] == {"type": "dashed", "color": DARK["--muted"]}
    assert cost["lineStyle"] == {"type": "dotted", "color": DARK["--fg"]}
    assert option["legend"]["data"] == ["Kurs", "Kauf", "Verkauf", "Ø-Kaufkurs", "Ø-Einstandskurs"]


def test_price_chart_names_an_average_with_its_amount_in_the_tooltip_as_in_ac_3() -> None:
    params = {
        "marker": "*",
        "seriesName": "Ø-Kaufkurs",
        "seriesType": "line",
        "data": ["2026-12-01", 16.4],
    }
    scenario = {
        "before": page_with(AVERAGES_DATA, "price-chart"),
        "colours": LIGHT,
        "theme": LIGHT,
        "tooltips": [{"chart": "price-chart", "params": params}],
    }

    [tooltip] = run_node(HARNESS, str(CHARTS_JS), scenario)["tooltips"]

    assert tooltip == "*Ø-Kaufkurs: 16,40\N{NO-BREAK SPACE}€"


def test_price_chart_without_averages_draws_neither_line_as_in_ac_4() -> None:
    closed = AVERAGES_DATA | {"avg_price": None, "avg_cost": None}

    option = switch_theme(page_with(closed, "price-chart"))["options"]["price-chart"]

    assert [s["name"] for s in option["series"]] == ["Kurs", "Kauf", "Verkauf"]
    assert option["legend"]["data"] == ["Kurs", "Kauf", "Verkauf"]


RANGES = ["1W", "1M", "3M", "YTD", "1J", "5J"]
# The open securities of the wireframe of ext-0018; the Beispiel-Aktie was bought this year.
PERFORMANCE_DATA = {
    "performance": {
        "today": "2026-12-19",
        "series": [
            {
                "label": "Welt-ETF",
                "prices": [
                    ["2025-12-18", 80.0],
                    ["2026-09-18", 90.0],
                    ["2026-10-01", 99.0],
                    ["2026-12-18", 81.0],
                ],
            },
            {"label": "Beispiel-Aktie", "prices": [["2026-02-02", 50.0], ["2026-12-18", 55.0]]},
        ],
    }
}


def _range_button(key: str, pressed: bool) -> dict[str, Any]:
    attributes = {"data-range": key, "aria-pressed": "true" if pressed else "false"}
    return {"id": f"range-{key}", "attributes": attributes, "children": [{"id": f"label-{key}"}]}


def performance_page(data: dict[str, Any]) -> dict[str, Any]:
    """The section of the analysis with its buttons, 1J chosen as the page delivers them."""
    ranges = {"id": "ranges", "children": [_range_button(key, key == "1J") for key in RANGES]}
    return {
        "id": "page",
        "children": [
            {"id": "chart-data", "text": json.dumps(data)},
            ranges,
            {"id": "performance-chart", "classes": ["chart"]},
        ],
    }


def run_performance(
    data: dict[str, Any] = PERFORMANCE_DATA,
    clicks: tuple[str, ...] = (),
    theme: dict[str, str] | None = None,
) -> Any:
    """Draws the section in the light theme, clicks the given elements and maybe switches."""
    scenario: dict[str, Any] = {
        "before": performance_page(data),
        "colours": LIGHT,
        "clicks": list(clicks),
    }
    if theme is not None:
        scenario["theme"] = theme
    return run_node(HARNESS, str(CHARTS_JS), scenario)


def _performance_option(outcome: Any) -> dict[str, Any]:
    option: dict[str, Any] = outcome["options"]["performance-chart"]
    return option


def _lines(option: dict[str, Any]) -> dict[str, list[tuple[str, object]]]:
    return {
        s["name"]: [(day, pytest.approx(pct)) for day, pct in s["data"]] for s in option["series"]
    }


def _start_of(today: str, key: str) -> str:
    data = {"performance": {"today": today, "series": PERFORMANCE_DATA["performance"]["series"]}}
    option = _performance_option(run_performance(data, clicks=(f"range-{key}",)))
    start: str = option["xAxis"]["min"]
    return start


@pytest.mark.parametrize(
    ("today", "key", "start"),
    [
        ("2026-12-19", "1W", "2026-12-12"),
        ("2026-12-19", "1M", "2026-11-19"),
        ("2026-12-19", "3M", "2026-09-19"),
        ("2026-12-19", "YTD", "2025-12-31"),
        ("2026-12-19", "1J", "2025-12-19"),
        ("2026-12-19", "5J", "2021-12-19"),
        ("2026-03-03", "1W", "2026-02-24"),
        ("2026-01-05", "1M", "2025-12-05"),
        ("2024-03-31", "1M", "2024-02-29"),
        ("2026-05-31", "3M", "2026-02-28"),
        ("2024-02-29", "1J", "2023-02-28"),
        ("2024-02-29", "5J", "2019-02-28"),
        ("2026-01-01", "YTD", "2025-12-31"),
    ],
)
def test_range_starts_on_the_day_of_the_spec(today: str, key: str, start: str) -> None:
    assert _start_of(today, key) == start


def test_performance_chart_draws_one_line_per_security_from_100_in_one_year() -> None:
    option = _performance_option(run_performance())

    assert [s["name"] for s in option["series"]] == ["Welt-ETF", "Beispiel-Aktie"]
    for series in option["series"]:
        assert series["type"] == "line"
        assert series["symbol"] == "none"
        assert series["data"][0][1] == 100
    assert option["xAxis"]["min"] == "2025-12-19"
    assert option["xAxis"]["max"] == "2026-12-19"
    assert option["yAxis"]["scale"] is True


def test_line_with_a_price_before_the_start_begins_at_the_start_as_in_ac_3() -> None:
    lines = _lines(_performance_option(run_performance()))

    # The basis is the price of 18.12.2025, the last one on or before the start.
    assert lines["Welt-ETF"] == [
        ("2025-12-19", 100),
        ("2026-09-18", 112.5),
        ("2026-10-01", 123.75),
        ("2026-12-18", 101.25),
    ]


def test_line_without_a_price_before_the_start_begins_at_its_first_price_as_in_ac_4() -> None:
    lines = _lines(_performance_option(run_performance()))

    assert lines["Beispiel-Aktie"] == [("2026-02-02", 100), ("2026-12-18", 110)]


def test_performance_chart_marks_100_with_a_dashed_line_in_the_muted_colour() -> None:
    option = _performance_option(run_performance(theme=DARK))

    mark = option["series"][0]["markLine"]
    assert mark["data"] == [{"yAxis": 100}]
    assert mark["lineStyle"]["type"] == "dashed"
    assert mark["lineStyle"]["color"] == DARK["--muted"]
    assert option["legend"]["textStyle"]["color"] == DARK["--fg"]
    assert option["yAxis"]["axisLabel"]["color"] == DARK["--muted"]


def test_click_on_3m_redraws_from_its_start_and_presses_its_button() -> None:
    outcome = run_performance(clicks=("label-3M",))

    option = _performance_option(outcome)
    assert outcome["drawn"] == ["performance-chart"]
    assert option["xAxis"]["min"] == "2026-09-19"
    assert _lines(option) == {
        "Welt-ETF": [("2026-09-19", 100), ("2026-10-01", 110), ("2026-12-18", 90)],
        "Beispiel-Aktie": [("2026-09-19", 100), ("2026-12-18", 110)],
    }
    pressed = {key: outcome["attributes"][f"range-{key}"]["aria-pressed"] for key in RANGES}
    assert pressed == {key: "true" if key == "3M" else "false" for key in RANGES}


def test_click_beside_the_buttons_keeps_the_chart() -> None:
    outcome = run_performance(clicks=("ranges",))

    assert outcome["drawn"] == []
    assert outcome["attributes"]["range-1J"]["aria-pressed"] == "true"


def test_theme_switch_keeps_the_chosen_range_as_in_ac_6() -> None:
    outcome = run_performance(clicks=("range-3M",), theme=DARK)

    option = _performance_option(outcome)
    assert outcome["disposed"] == ["performance-chart"]
    assert option["xAxis"]["min"] == "2026-09-19"
    assert option["xAxis"]["axisLabel"]["color"] == DARK["--muted"]
    assert outcome["attributes"]["range-3M"]["aria-pressed"] == "true"


def test_performance_tooltip_names_day_security_and_percent_as_in_ac_3() -> None:
    params = [
        {"marker": "*", "seriesName": "Welt-ETF", "value": ["2026-11-14", 108.4]},
        {"marker": "+", "seriesName": "Beispiel-Aktie", "value": ["2026-11-14", 95]},
    ]
    scenario = {
        "before": performance_page(PERFORMANCE_DATA),
        "colours": LIGHT,
        "theme": LIGHT,
        "tooltips": [{"chart": "performance-chart", "params": params}],
    }

    [tooltip] = run_node(HARNESS, str(CHARTS_JS), scenario)["tooltips"]

    assert tooltip == "14.11.2026<br>*Welt-ETF: 108,40 %<br>+Beispiel-Aktie: 95,00 %"


HISTORY_KEYS = {"1J": "1J", "5J": "5J", "Alles": "all"}


def _month_ends(first: tuple[int, int], last: tuple[int, int]) -> list[str]:
    year, month = first
    days = []
    while (year, month) <= last:
        days.append(f"{year}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return days


def history_of(first: tuple[int, int]) -> list[dict[str, Any]]:
    """A point per month end up to November 2026 and one for today, the 20.12.2026."""
    days = [*_month_ends(first, (2026, 11)), "2026-12-20"]
    return [
        {"day": day, "market_value": 1000.0 + index, "cost": 900.0}
        for index, day in enumerate(days)
    ]


# The depot of the intent, with orders since 2019.
HISTORY = history_of((2019, 3))


def _history_button(label: str, pressed: bool) -> dict[str, Any]:
    key = HISTORY_KEYS[label]
    attributes = {"data-history-range": key, "aria-pressed": "true" if pressed else "false"}
    return {"id": f"history-{key}", "attributes": attributes, "children": [{"id": f"text-{key}"}]}


def history_section() -> dict[str, Any]:
    """The body of the depot as the server delivers it, with 1J pressed."""
    buttons = [_history_button(label, label == "1J") for label in HISTORY_KEYS]
    return {
        "id": "depot-body",
        "children": [
            {"id": "history-ranges", "children": buttons},
            {"id": "history-chart", "classes": ["chart"]},
        ],
    }


def history_page(history: list[dict[str, Any]] = HISTORY) -> dict[str, Any]:
    return {
        "id": "page",
        "children": [
            {"id": "chart-data", "text": json.dumps({"history": history})},
            history_section(),
        ],
    }


def run_history(scenario: dict[str, Any]) -> Any:
    return run_node(HARNESS, str(CHARTS_JS), {"colours": LIGHT} | scenario)


def _history_days(outcome: Any) -> list[str]:
    option = outcome["options"]["history-chart"]
    days: list[str] = option["xAxis"]["data"]
    for series in option["series"]:
        assert len(series["data"]) == len(days)
    return days


def _history_pressed(outcome: Any) -> dict[str, str]:
    return {
        key: outcome["attributes"][f"history-{key}"]["aria-pressed"] for key in ("1J", "5J", "all")
    }


def test_history_shows_one_year_when_the_page_loads_as_in_ext_0023_ac_1() -> None:
    outcome = run_history({"before": history_page()})

    days = _history_days(outcome)
    assert days[0] == "2025-12-31"
    assert days[-1] == "2026-12-20"
    # 31.12.2025, the month ends of January to November and today.
    shown = HISTORY[-13:]
    assert days == [p["day"] for p in shown]
    option = outcome["options"]["history-chart"]
    assert option["series"][0]["data"] == [p["market_value"] for p in shown]
    assert option["series"][1]["data"] == [p["cost"] for p in shown]
    assert _history_pressed(outcome) == {"1J": "true", "5J": "false", "all": "false"}


def test_history_replaces_the_points_of_the_range_before() -> None:
    outcome = run_history({"before": history_page(), "clicks": ["text-5J"]})

    assert outcome["replaced"]["history-chart"] is True


def test_click_on_5j_redraws_only_the_history_from_five_years_ago_as_in_ext_0023_ac_2() -> None:
    outcome = run_history({"before": history_page(), "clicks": ["text-5J"]})

    assert outcome["drawn"] == ["history-chart"]
    days = _history_days(outcome)
    assert days[0] == "2021-12-31"
    assert days == [p["day"] for p in HISTORY if p["day"] >= "2021-12-20"]
    assert _history_pressed(outcome) == {"1J": "false", "5J": "true", "all": "false"}


def test_click_on_alles_shows_every_point_as_in_ext_0023_ac_2() -> None:
    outcome = run_history({"before": history_page(), "clicks": ["text-5J", "history-all"]})

    assert _history_days(outcome) == [p["day"] for p in HISTORY]
    assert _history_pressed(outcome) == {"1J": "false", "5J": "false", "all": "true"}


@pytest.mark.parametrize("clicks", [[], ["text-5J"]])
def test_young_depot_shows_all_its_points_as_in_ext_0023_ac_3(clicks: list[str]) -> None:
    young = history_of((2026, 3))

    outcome = run_history({"before": history_page(young), "clicks": clicks})

    days = _history_days(outcome)
    assert days == [p["day"] for p in young]
    assert days[0] == "2026-03-31"


def test_theme_switch_keeps_the_history_range_as_in_ext_0023_ac_4() -> None:
    outcome = run_history({"before": history_page(), "clicks": ["text-5J"], "theme": DARK})

    assert outcome["disposed"] == ["history-chart"]
    assert _history_days(outcome)[0] == "2021-12-31"
    assert _history_pressed(outcome) == {"1J": "false", "5J": "true", "all": "false"}


def test_swap_that_brings_the_buttons_with_1j_keeps_5j_as_in_ext_0023_ac_4() -> None:
    page = history_page()

    outcome = run_history(
        {
            "before": page,
            "clicks": ["text-5J"],
            "target": "depot-body",
            "shouldSwap": True,
            "after": page,
        }
    )

    assert _history_days(outcome)[0] == "2021-12-31"
    assert _history_pressed(outcome) == {"1J": "false", "5J": "true", "all": "false"}


def analysis_with_both_ranges() -> dict[str, Any]:
    data = PERFORMANCE_DATA | {"history": HISTORY}
    page = performance_page(data)
    page["children"].append(history_section())
    return page


def test_click_on_a_history_button_keeps_the_performance_as_in_ext_0023_ac_5() -> None:
    outcome = run_history({"before": analysis_with_both_ranges(), "clicks": ["text-5J"]})

    assert outcome["drawn"] == ["history-chart"]
    assert outcome["options"]["performance-chart"]["xAxis"]["min"] == "2025-12-19"
    assert outcome["attributes"]["range-1J"]["aria-pressed"] == "true"
    assert outcome["attributes"]["range-5J"]["aria-pressed"] == "false"


def test_click_on_a_performance_button_keeps_the_history_as_in_ext_0023_ac_5() -> None:
    outcome = run_history(
        {"before": analysis_with_both_ranges(), "clicks": ["label-5J"], "theme": LIGHT}
    )

    assert outcome["options"]["performance-chart"]["xAxis"]["min"] == "2021-12-19"
    assert _history_days(outcome)[0] == "2025-12-31"
    assert _history_pressed(outcome) == {"1J": "true", "5J": "false", "all": "false"}
