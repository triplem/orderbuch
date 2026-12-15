"""charts.js runs in Node against fakes of echarts, the document and the events of htmx (ext-0010).

The build has no browser (ADR-0007), so these fakes model only what charts.js touches: elements
with an id, classes and children, the instances echarts keeps per element, and the listeners of
the document.
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

CHARTS_JS = (
    Path(__file__).parents[2] / "src" / "orderbuch" / "adapters" / "web" / "static" / "charts.js"
)

HARNESS = r"""
"use strict";
const fs = require("fs");
const vm = require("vm");
const [scriptPath, scenarioJson] = process.argv.slice(1);
const scenario = JSON.parse(scenarioJson);

function element(spec) {
  const node = {
    id: spec.id,
    classes: spec.classes || [],
    children: (spec.children || []).map(element),
    textContent: spec.text || "",
  };
  node.classList = { contains: function (name) { return node.classes.includes(name); } };
  node.matches = function (selector) { return selects(node, selector); };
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
  throw new Error("the fake document knows no selector " + selector);
}

function descendants(node) {
  return node.children.flatMap(function (child) { return [child].concat(descendants(child)); });
}

const instances = new Map();
const disposed = [];
const drawn = [];
const echarts = {
  init: function (node) {
    if (instances.has(node)) {
      throw new Error("a second init on " + node.id);
    }
    const chart = {
      node: node,
      setOption: function () { drawn.push(node.id); },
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

let page = element(scenario.before);
const listeners = {};
function on(type, listener) {
  (listeners[type] = listeners[type] || []).push(listener);
}
function fire(type, detail) {
  (listeners[type] || []).forEach(function (listener) {
    listener({ type: type, detail: detail });
  });
}
const document = {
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
  console: console,
});

fire("DOMContentLoaded", {});
drawn.length = 0;

function find(id) {
  return document.getElementById(id);
}
const target = find(scenario.target);
fire("htmx:beforeSwap", { target: target, shouldSwap: scenario.shouldSwap });
const disposedBeforeSwap = disposed.slice();
if (scenario.shouldSwap) {
  page = element(scenario.after);
  fire("htmx:afterSwap", { target: find(scenario.target) });
}
const live = [page].concat(descendants(page))
  .filter(function (n) { return instances.has(n); })
  .map(function (n) { return n.id; });
process.stdout.write(JSON.stringify({ disposed: disposedBeforeSwap, drawn: drawn, live: live }));
"""

CHART_DATA = json.dumps(
    {"prices": [{"day": "2026-12-01", "price": 130.0, "origin": "MANUAL"}], "marks": []}
)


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
    node = shutil.which("node")
    # A build without Node must fail rather than skip, so that it never passes unchecked.
    assert node is not None, "charts.js is tested in Node, which is not installed"
    scenario = {"before": before, "after": after, "target": target, "shouldSwap": should_swap}
    result = subprocess.run(  # noqa: S603 - the arguments are the harness and its own scenario
        [node, "-e", HARNESS, str(CHARTS_JS), json.dumps(scenario)],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    outcome: dict[str, list[str]] = json.loads(result.stdout)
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
