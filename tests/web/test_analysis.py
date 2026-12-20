import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from conftest import ORDER_1_FIELDS, SALE_FIELDS
from fastapi.testclient import TestClient
from test_depot import OLD_FIELDS, OLD_SALE, assert_history_ranges_before_the_chart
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


def test_analysis_has_the_ranges_of_the_history_as_in_ext_0023_ac_1(
    valuation_client: TestClient,
) -> None:
    _welt_etf_of_the_intent(valuation_client)

    assert_history_ranges_before_the_chart(_page(valuation_client))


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


# The Beispiel-Aktie of the intent; the Welt-ETF has id 1, the Alt-Aktie gets id 3.
EXAMPLE_STOCK_FIELDS = ORDER_1_FIELDS | {
    "name": "Beispiel-Aktie",
    "type": "STOCK",
    "isin": "DE0007164600",
    "date": "2025-04-01",
    "quantity": "20",
    "price": "49,95",
    "costs": "1,00",
}
EXAMPLE_STOCK_PRICE = {"date": "2026-02-15", "price": "45,00"}
DIVIDENDS = [
    {"date": "2025-06-15", "amount": "8,50", "note": ""},
    {"date": "2025-12-15", "amount": "2,10", "note": ""},
]


def _depot_of_ac_3(client: TestClient) -> None:
    """Welt-ETF with its dividends, Beispiel-Aktie, and Alt-Aktie sold completely."""
    _welt_etf_of_the_intent(client)
    for dividend in DIVIDENDS:
        assert client.post("/positions/1/dividends", data=dividend).status_code == 303
    assert client.post("/purchases", data=EXAMPLE_STOCK_FIELDS).status_code == 303
    assert client.post("/positions/2/prices", data=EXAMPLE_STOCK_PRICE).status_code == 303
    assert client.post("/purchases", data=OLD_FIELDS).status_code == 303
    assert client.post("/positions/3/sales", data=OLD_SALE).status_code == 303


def _shares(ring: list[dict[str, Any]]) -> list[tuple[str, Decimal, Decimal]]:
    return [(s["label"], s["value"], s["pct"]) for s in ring]


def test_chart_data_holds_the_ring_by_security_of_ac_3(valuation_client: TestClient) -> None:
    _depot_of_ac_3(valuation_client)

    ring = _chart_data(_page(valuation_client))["by_security"]

    assert _shares(ring) == [
        ("Beispiel-Aktie", Decimal("900.00"), Decimal("69.77")),
        ("Welt-ETF", Decimal("390.00"), Decimal("30.23")),
    ]


def test_chart_data_holds_the_ring_by_type_of_ac_3(valuation_client: TestClient) -> None:
    _depot_of_ac_3(valuation_client)

    ring = _chart_data(_page(valuation_client))["by_type"]

    assert _shares(ring) == [
        ("Aktie", Decimal("900.00"), Decimal("69.77")),
        ("ETF", Decimal("390.00"), Decimal("30.23")),
    ]


def test_chart_data_holds_the_total_gain_of_every_position_as_in_ac_4(
    valuation_client: TestClient,
) -> None:
    _depot_of_ac_3(valuation_client)

    gains = _chart_data(_page(valuation_client))["gains"]

    assert [(g["label"], g["value"]) for g in gains] == [
        ("Welt-ETF", Decimal("476.60")),
        ("Alt-Aktie", Decimal("50.00")),
        ("Beispiel-Aktie", Decimal("-100.00")),
    ]


def test_analysis_has_a_place_for_the_rings_and_the_bars(valuation_client: TestClient) -> None:
    _depot_of_ac_3(valuation_client)

    page = _page(valuation_client)

    assert 'id="security-chart"' in page
    assert 'id="type-chart"' in page
    assert 'id="gain-chart"' in page


PERFORMANCE = "<h2>Wertentwicklung</h2>"
PERFORMANCE_HEADINGS = (
    "<tr><th>Wertpapier</th><th>Kurs (€)</th><th>YTD (%)</th>"
    "<th>Abstand zum 52-W.-Hoch (%)</th><th>Seit Kauf (%)</th></tr>"
)
# The Welt-ETF of AC-1 of ext-0018, moved to the clock of the client on 08.12.2026.
PERFORMANCE_WELT = ORDER_1_FIELDS | {"date": "2025-06-02", "price": "80,00"}
PERFORMANCE_PRICES = [
    {"date": "2026-06-01", "price": "100,00"},
    {"date": "2026-12-07", "price": "88,00"},
]
PERFORMANCE_WELT_ROW = (
    '<tr><td><a href="/positions/1">Welt-ETF</a></td><td>88,00</td>'
    '<td class="pos">10,00</td><td class="neg">\N{MINUS SIGN}12,00</td>'
    '<td class="pos">10,00</td></tr>'
)
# Bought this year, so it has no price on or before the end of the year before (AC-2).
PERFORMANCE_STOCK = EXAMPLE_STOCK_FIELDS | {"date": "2026-02-02", "price": "120,00"}
PERFORMANCE_STOCK_PRICE = {"date": "2026-12-07", "price": "110,00"}
PERFORMANCE_STOCK_ROW = (
    '<tr><td><a href="/positions/2">Beispiel-Aktie</a></td><td>110,00</td>'
    '<td>\N{EN DASH}</td><td class="neg">\N{MINUS SIGN}8,33</td>'
    '<td class="neg">\N{MINUS SIGN}8,33</td></tr>'
)
STORED_ONLY = "Es zählen nur gespeicherte Kurse; ältere werden nicht nachgeladen"
NO_OPEN = '<div class="empty">Keine offenen Positionen.</div>'


def _performance(page: str) -> str:
    # The section ends before the data of the charts, whose gains name closed positions too.
    start = page.index(PERFORMANCE)
    return page[start : page.index('<script type="application/json"', start)]


def _performance_depot(client: TestClient) -> None:
    assert client.post("/purchases", data=PERFORMANCE_WELT).status_code == 303
    for price in PERFORMANCE_PRICES:
        assert client.post("/positions/1/prices", data=price).status_code == 303
    assert client.post("/purchases", data=PERFORMANCE_STOCK).status_code == 303
    assert client.post("/positions/2/prices", data=PERFORMANCE_STOCK_PRICE).status_code == 303


def test_performance_shows_the_row_of_ac_1(client: TestClient) -> None:
    _performance_depot(client)

    section = _performance(_page(client))

    assert PERFORMANCE_HEADINGS in section
    assert PERFORMANCE_WELT_ROW in section


def test_performance_shows_a_dash_and_the_note_of_ac_2(client: TestClient) -> None:
    _performance_depot(client)

    section = _performance(_page(client))

    assert PERFORMANCE_STOCK_ROW in section
    assert STORED_ONLY in section


def test_performance_lists_the_open_positions_by_name(client: TestClient) -> None:
    _performance_depot(client)

    section = _performance(_page(client))

    assert section.index("Beispiel-Aktie") < section.index("Welt-ETF")
    assert NO_OPEN not in section


def test_performance_without_open_positions_as_in_ac_5(client: TestClient) -> None:
    assert client.post("/purchases", data=OLD_FIELDS).status_code == 303
    assert client.post("/positions/1/sales", data=OLD_SALE).status_code == 303

    section = _performance(_page(client))

    assert NO_OPEN in section
    assert "<table>" not in section
    assert "Alt-Aktie" not in section


def test_empty_analysis_has_no_performance(client: TestClient) -> None:
    assert PERFORMANCE not in _page(client)


RANGE_KEYS = ["1W", "1M", "3M", "YTD", "1J", "5J"]
RANGES = '<div class="ranges" role="group" aria-label="Zeitraum">'
FIRST_PRICE_NOTE = (
    "Jede Linie steht am Beginn des Zeitraums auf 100 %. Ein Papier ohne Kurs am Beginn "
    "beginnt mit seinem ersten Kurs im Zeitraum bei 100 %."
)


def _range_button(key: str) -> str:
    pressed = "true" if key == "1J" else "false"
    return f'<button type="button" data-range="{key}" aria-pressed="{pressed}">{key}</button>'


def test_performance_has_the_six_ranges_with_one_year_chosen_as_in_ac_3(
    client: TestClient,
) -> None:
    _performance_depot(client)

    section = _performance(_page(client))

    assert RANGES in section
    buttons = re.findall(r"<button [^>]*data-range=[^>]*>[^<]*</button>", section)
    assert buttons == [_range_button(key) for key in RANGE_KEYS]
    assert section.index(RANGES) < section.index('id="performance-chart"')


def test_performance_has_a_chart_and_the_note_of_ac_4(client: TestClient) -> None:
    _performance_depot(client)

    section = _performance(_page(client))

    assert re.search(
        r'<div id="performance-chart" class="chart" role="img" aria-label="[^"]+">', section
    )
    assert FIRST_PRICE_NOTE in section
    assert section.index('id="performance-chart"') < section.index(FIRST_PRICE_NOTE)


def test_chart_data_holds_today_and_the_prices_of_every_open_security(
    client: TestClient,
) -> None:
    _performance_depot(client)

    performance = _chart_data(_page(client))["performance"]

    assert performance["today"] == "2026-12-08"
    assert performance["series"] == [
        {
            "label": "Beispiel-Aktie",
            "prices": [["2026-02-02", Decimal("120.00")], ["2026-12-07", Decimal("110.00")]],
        },
        {
            "label": "Welt-ETF",
            "prices": [
                ["2025-06-02", Decimal("80.00")],
                ["2026-06-01", Decimal("100.00")],
                ["2026-12-07", Decimal("88.00")],
            ],
        },
    ]


def test_performance_without_open_positions_has_neither_ranges_nor_chart(
    client: TestClient,
) -> None:
    assert client.post("/purchases", data=OLD_FIELDS).status_code == 303
    assert client.post("/positions/1/sales", data=OLD_SALE).status_code == 303

    section = _performance(_page(client))

    assert RANGES not in section
    assert "performance-chart" not in section
