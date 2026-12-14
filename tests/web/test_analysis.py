import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from conftest import ORDER_1_FIELDS, SALE_FIELDS
from fastapi.testclient import TestClient
from test_position import ORDER_2_FIELDS

import orderbuch.adapters.web

STATIC = Path(orderbuch.adapters.web.__file__).parent / "static"
# The manual price of the intent, entered after the month end of December.
JANUARY_PRICE = {"date": "2026-01-15", "price": "130,00"}
EMPTY = "Noch keine Orders erfasst."

# Every page of the application once the Welt-ETF of the intent has its orders and a dividend.
PAGES = [
    "/",
    "/?closed=1",
    "/purchases/new",
    "/analysis",
    "/positions/1",
    "/positions/1/sales/new",
    "/positions/1/dividends/new",
    "/dividends/1/edit",
    "/orders/1/edit",
    "/securities/1/edit",
]


def _welt_etf_of_the_intent(client: TestClient) -> None:
    for fields in (ORDER_1_FIELDS, ORDER_2_FIELDS):
        assert client.post("/purchases", data=fields).status_code == 303
    assert client.post("/positions/1/prices", data=JANUARY_PRICE).status_code == 303
    assert client.post("/positions/1/sales", data=SALE_FIELDS).status_code == 303


def _page(client: TestClient, path: str = "/analysis") -> str:
    response = client.get(path)
    assert response.status_code == 200
    return str(response.text)


def _chart_data(page: str) -> Any:
    found = re.search(
        r'<script type="application/json" id="chart-data">(.*?)</script>', page, re.DOTALL
    )
    assert found is not None
    return json.loads(found.group(1), parse_float=Decimal)


def _nav(page: str) -> str:
    nav = re.search(r"<nav>(.*?)</nav>", page, re.DOTALL)
    assert nav is not None
    return nav.group(1)


def test_menu_links_to_the_analysis(client: TestClient) -> None:
    assert re.search(r'<a href="/analysis"\s*>Auswertung</a>', _nav(_page(client, "/")))


def test_analysis_marks_its_menu_item(client: TestClient) -> None:
    nav = _nav(_page(client))

    assert '<a href="/analysis" aria-current="page">Auswertung</a>' in nav
    assert "<title>Auswertung · Orderbuch</title>" in _page(client)


def test_chart_data_holds_the_history_of_ac_1(valuation_client: TestClient) -> None:
    _welt_etf_of_the_intent(valuation_client)

    history = _chart_data(_page(valuation_client))["history"]

    points = {p["day"]: (p["market_value"], p["cost"]) for p in history}
    assert points["2025-07-31"] == (Decimal("1000.00"), Decimal("1001.00"))
    assert points["2025-08-31"] == (Decimal("1800.00"), Decimal("1602.00"))
    assert points["2025-10-31"] == (Decimal("420.00"), Decimal("360.60"))
    assert points["2026-01-31"] == (Decimal("390.00"), Decimal("360.60"))
    assert history[0]["day"] == "2025-02-28"
    assert history[-1]["day"] == "2026-03-01"


def test_chart_data_writes_amounts_as_numbers_with_two_decimals(
    valuation_client: TestClient,
) -> None:
    _welt_etf_of_the_intent(valuation_client)

    page = _page(valuation_client)

    assert '"market_value": 1000.00' in page
    assert '"cost": 360.60' in page


def test_price_after_a_month_end_counts_from_its_day_as_in_ac_2(
    valuation_client: TestClient,
) -> None:
    _welt_etf_of_the_intent(valuation_client)

    history = _chart_data(_page(valuation_client))["history"]

    december = next(p for p in history if p["day"] == "2025-12-31")
    assert december["market_value"] == Decimal("420.00")


def test_analysis_loads_echarts_and_its_script(valuation_client: TestClient) -> None:
    _welt_etf_of_the_intent(valuation_client)

    page = _page(valuation_client)

    assert '<script src="/static/echarts.min.js"></script>' in page
    assert '<script src="/static/charts.js"></script>' in page
    assert 'id="history-chart"' in page


def test_empty_depot_shows_no_chart_as_in_ac_6(client: TestClient) -> None:
    page = _page(client)

    assert EMPTY in page
    assert "chart-data" not in page
    assert "echarts.min.js" not in page
    assert "charts.js" not in page


@pytest.mark.parametrize("path", PAGES)
def test_no_page_loads_anything_from_outside_as_in_ac_7(
    valuation_client: TestClient, path: str
) -> None:
    _welt_etf_of_the_intent(valuation_client)
    dividend = {"date": "2025-06-15", "amount": "8,50", "note": ""}
    assert valuation_client.post("/positions/1/dividends", data=dividend).status_code == 303

    page = _page(valuation_client, path)

    assert "http://" not in page
    assert "https://" not in page


def test_empty_analysis_loads_nothing_from_outside(client: TestClient) -> None:
    page = _page(client)

    assert "http://" not in page
    assert "https://" not in page


@pytest.mark.parametrize("name", ["echarts.min.js", "charts.js", "htmx.min.js"])
def test_scripts_are_served_by_the_application(client: TestClient, name: str) -> None:
    response = client.get(f"/static/{name}")

    assert response.status_code == 200
    assert response.content == (STATIC / name).read_bytes()


def _listed_checksums() -> dict[str, str]:
    readme = (STATIC / "README.md").read_text(encoding="utf-8")
    return dict(re.findall(r"`([\w.-]+\.js)`.*?`([0-9a-f]{64})`", readme))


def test_readme_names_the_checksum_of_every_library_as_in_ac_7() -> None:
    libraries = sorted(p.name for p in STATIC.glob("*.min.js"))

    assert libraries == ["echarts.min.js", "htmx.min.js"]
    assert _listed_checksums() == {
        name: hashlib.sha256((STATIC / name).read_bytes()).hexdigest() for name in libraries
    }


def test_readme_names_version_license_and_source_of_echarts() -> None:
    readme = (STATIC / "README.md").read_text(encoding="utf-8")
    row = next(line for line in readme.splitlines() if "`echarts.min.js`" in line)

    assert "Apache ECharts" in row
    assert re.search(r"\b6\.\d+\.\d+\b", row)
    assert "Apache-2.0" in row
    assert "npm" in row
