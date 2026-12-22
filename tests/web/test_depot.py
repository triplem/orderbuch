import json
import re
from decimal import Decimal
from typing import Any

from conftest import ORDER_1_FIELDS
from fastapi.testclient import TestClient
from test_dividends import DECEMBER, JUNE, _post_dividend
from test_position import (
    ORDER_2_FIELDS,
    _costly_position,
    _sell_the_rest,
    _text,
    _welt_etf_of_ext_0006,
)
from test_prices import AT_130
from test_sales import _post_sale

from orderbuch.domain.model import DepotColumn

MINUS = "\N{MINUS SIGN}"
DASH = "\N{EN DASH}"
HX = {"HX-Request": "true"}
# Without values in the address the depot stands by name A to Z, marked in its heading.
HEADER = (
    "Wertpapier \N{BLACK UP-POINTING TRIANGLE} Stück Aktueller Kurs (€) Einstand (€)"
    " Marktwert (€) Gewinn (€) Gewinn (%) Abstand zum Ø-Kaufkurs (%) Realisiert (€)"
    " Dividenden (€) Gesamt (€) Gesamt (%) Rendite p. a. (%)"
)

# The second position of the wireframe, valued at its order price.
STOCK_FIELDS = ORDER_1_FIELDS | {
    "name": "Beispiel-Aktie",
    "type": "STOCK",
    "isin": "DE0007164600",
    "date": "2025-03-01",
    "quantity": "20",
    "price": "45,00",
    "costs": "100,00",
}

STOCK_ROW = (
    f"Beispiel-Aktie Aktie 20 45,00 Order 1.000,00 900,00 {MINUS}100,00 {MINUS}10,00"
    f" 0,00 0,00 0,00 {MINUS}100,00 {MINUS}10,00 {MINUS}5,77"
)


def _chart_data(html: str) -> Any:
    found = re.search(
        r'<script type="application/json" id="chart-data">(.*?)</script>', html, re.DOTALL
    )
    assert found is not None
    return json.loads(found.group(1), parse_float=Decimal)


def _rows(html: str) -> list[str]:
    """The text of every row, including the sum row with its class."""
    return [_text(row) for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.DOTALL)]


def _depot_with_two_positions(client: TestClient) -> str:
    for fields in (ORDER_1_FIELDS, ORDER_2_FIELDS, STOCK_FIELDS):
        assert client.post("/purchases", data=fields).status_code == 303
    assert client.post("/positions/1/prices", data=AT_130).status_code == 303
    response = client.get("/")
    assert response.status_code == 200
    return str(response.text)


def test_depot_is_the_start_page(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "<title>Depot · Orderbuch</title>" in response.text


def test_depot_shows_a_row_per_position_sorted_by_name_and_the_sum(client: TestClient) -> None:
    rows = _rows(_depot_with_two_positions(client))

    assert rows == [
        HEADER,
        STOCK_ROW,
        "Welt-ETF ETF 15 130,00 manuell 1.602,00 1.950,00 348,00 21,72 21,88 0,00 0,00 348,00"
        " 21,72 12,52",
        "Summe 2.602,00 2.850,00 248,00 9,53 0,00 0,00 248,00 9,53 5,48",
    ]


def test_sum_row_is_marked_and_gain_and_loss_are_coloured(client: TestClient) -> None:
    page = _depot_with_two_positions(client)

    assert '<tr class="sum">' in page
    assert f'class="neg">{MINUS}100,00<' in page
    assert f'class="neg">{MINUS}10,00<' in page
    assert 'class="pos">348,00<' in page
    assert 'class="pos">248,00<' in page
    assert 'class="pos">9,53<' in page


def test_positions_link_to_their_page(client: TestClient) -> None:
    page = _depot_with_two_positions(client)

    assert re.search(r'<a href="/positions/2">\s*Beispiel-Aktie\s*</a>', page)
    assert re.search(r'<a href="/positions/1">\s*Welt-ETF\s*</a>', page)


def test_depot_says_how_the_sum_is_computed(client: TestClient) -> None:
    text = _text(_depot_with_two_positions(client))

    assert "Sortiert nach der Spalte mit ▲ (aufsteigend) oder ▼ (absteigend)" in text
    assert f"„{DASH}“ steht immer am Ende, die Summenzeile immer unten" in text
    assert "Gewinn (%) der Summe = Summe Gewinn / Summe Einstand" in text


def test_empty_depot_invites_the_first_purchase(client: TestClient) -> None:
    page = client.get("/").text

    assert "<table" not in page
    assert "Noch keine Käufe erfasst." in _text(page)
    assert re.search(r'<a [^>]*href="/purchases/new"[^>]*>\s*Ersten Kauf erfassen\s*</a>', page)


def test_empty_depot_has_no_history_as_in_ext_0022_ac_4(client: TestClient) -> None:
    page = client.get("/").text

    assert "Noch keine Käufe erfasst." in _text(page)
    assert 'id="history-chart"' not in page
    assert "chart-data" not in page
    assert "<h2>Verlauf</h2>" not in page


def test_depot_shows_the_history_between_the_button_and_the_table_as_in_ext_0022_ac_1(
    client: TestClient,
) -> None:
    page = _depot_with_two_positions(client)

    button = page.index("Kurse abrufen</button>")
    heading = page.index("<h2>Verlauf</h2>")
    chart = page.index('<div id="history-chart" class="chart" role="img"')
    table = page.index('id="depot-table"')
    assert button < heading < chart < table
    assert page.count('id="history-chart"') == 1


def test_depot_history_has_the_points_of_the_analysis_as_in_ext_0022_ac_1(
    client: TestClient,
) -> None:
    page = _depot_with_two_positions(client)

    history = _chart_data(page)["history"]
    assert history == _chart_data(client.get("/analysis").text)["history"]
    assert len(history) > 1
    assert history[-1]["day"] == "2026-12-08"
    assert set(_chart_data(page)) == {"history"}


HISTORY_RANGES = '<div class="ranges" role="group" aria-label="Zeitraum des Verlaufs">'
HISTORY_BUTTONS = [
    '<button type="button" data-history-range="1J" aria-pressed="true">1J</button>',
    '<button type="button" data-history-range="5J" aria-pressed="false">5J</button>',
    '<button type="button" data-history-range="all" aria-pressed="false">Alles</button>',
]


def assert_history_ranges_before_the_chart(page: str) -> None:
    """The three buttons of the history stand right above its chart, 1J pressed."""
    start = page.index(HISTORY_RANGES)
    chart = page.index('<div id="history-chart"')
    buttons = re.findall(r"<button [^>]*data-history-range=[^>]*>[^<]*</button>", page)
    assert buttons == HISTORY_BUTTONS
    after_buttons = page.index(HISTORY_BUTTONS[-1]) + len(HISTORY_BUTTONS[-1])
    assert start < after_buttons < chart
    assert page[after_buttons:chart].strip() == "</div>"
    assert page.count(HISTORY_RANGES) == 1


def test_depot_has_the_ranges_of_the_history_as_in_ext_0023_ac_1(client: TestClient) -> None:
    assert_history_ranges_before_the_chart(_depot_with_two_positions(client))


def test_depot_loads_the_chart_scripts_as_in_ext_0022_ac_1(client: TestClient) -> None:
    page = _depot_with_two_positions(client)

    assert '<script src="/static/echarts.min.js"></script>' in page
    assert '<script src="/static/charts.js"></script>' in page


def test_depot_offers_to_record_a_purchase(client: TestClient) -> None:
    page = _depot_with_two_positions(client)

    assert re.search(r'<a [^>]*href="/purchases/new"[^>]*>\s*Kauf erfassen\s*</a>', page)


def test_navigation_marks_the_depot_and_links_to_the_purchase(client: TestClient) -> None:
    page = client.get("/").text

    nav = re.search(r"<nav>(.*?)</nav>", page, re.DOTALL)
    assert nav is not None
    assert re.search(r'<a href="/" aria-current="page">\s*Depot\s*</a>', nav.group(1))
    assert re.search(r'<a href="/purchases/new">\s*Kauf erfassen\s*</a>', nav.group(1))


def test_navigation_on_the_purchase_marks_it_and_links_to_the_depot(client: TestClient) -> None:
    page = client.get("/purchases/new").text

    nav = re.search(r"<nav>(.*?)</nav>", page, re.DOTALL)
    assert nav is not None
    assert re.search(r'<a href="/">\s*Depot\s*</a>', nav.group(1))
    assert re.search(
        r'<a href="/purchases/new" aria-current="page">\s*Kauf erfassen\s*</a>', nav.group(1)
    )


# The closed position of the wireframe: bought and sold completely with 50,00 gain.
OLD_FIELDS = ORDER_1_FIELDS | {
    "name": "Alt-Aktie",
    "type": "STOCK",
    "isin": "US0378331005",
    "date": "2025-01-02",
    "quantity": "10",
    "price": "50,00",
    "costs": "0",
}
OLD_SALE = {"date": "2025-05-02", "quantity": "10", "price": "55,00", "costs": "0"}
OPEN_ROWS = [
    STOCK_ROW,
    "Welt-ETF ETF 3 130,00 manuell 360,60 390,00 29,40 8,15 8,33 436,60 0,00 466,00 29,09 46,03",
    # The return per year of the sum counts the payments of the Alt-Aktie, also when hidden.
    f"Summe 1.360,60 1.290,00 {MINUS}70,60 {MINUS}5,19 486,60 0,00 416,00 13,41 15,01",
]
CLOSED_ROW = (
    f"Alt-Aktie Aktie geschlossen 0 {DASH} {DASH} {DASH} {DASH} {DASH} {DASH}"
    f" 50,00 0,00 50,00 10,00 {DASH}"
)


def _depot_with_a_closed_position(client: TestClient) -> None:
    """Welt-ETF after the sale, Beispiel-Aktie, and Alt-Aktie sold completely."""
    for fields in (ORDER_1_FIELDS, ORDER_2_FIELDS, STOCK_FIELDS, OLD_FIELDS):
        assert client.post("/purchases", data=fields).status_code == 303
    assert client.post("/positions/1/prices", data=AT_130).status_code == 303
    assert _post_sale(client) == "/positions/1"
    response = client.post("/positions/3/sales", data=OLD_SALE)
    assert response.headers["location"] == "/positions/3"


def test_depot_hides_the_closed_position_but_counts_its_realized_gain(
    client: TestClient,
) -> None:
    _depot_with_a_closed_position(client)

    rows = _rows(client.get("/").text)

    assert rows == [HEADER, *OPEN_ROWS]


def test_depot_with_closed_shows_the_closed_position_with_zero_shares(client: TestClient) -> None:
    _depot_with_a_closed_position(client)

    page = client.get("/?closed=1").text

    assert _rows(page) == [HEADER, CLOSED_ROW, *OPEN_ROWS]
    assert '<tr class="closed">' in page
    assert re.search(r'<a href="/positions/3">\s*Alt-Aktie\s*</a>', page)
    assert 'class="pos">50,00<' in page
    assert 'class="pos">486,60<' in page


def test_switch_links_to_the_depot_with_and_without_closed_positions(client: TestClient) -> None:
    _depot_with_a_closed_position(client)

    hidden = client.get("/").text
    shown = client.get("/?closed=1").text

    switch = r'<a [^>]*href="{}"[^>]*aria-checked="{}"[^>]*>\s*Geschlossene Positionen einblenden'
    assert re.search(switch.format(r"/\?closed=1", "false"), hidden)
    assert re.search(switch.format("/", "true"), shown)


def test_switch_swaps_only_the_table_with_htmx(client: TestClient) -> None:
    _depot_with_a_closed_position(client)

    fragment = client.get("/?closed=1", headers=HX).text

    assert "<nav>" not in fragment
    assert "<h1>" not in fragment
    assert 'id="depot-table"' in fragment
    assert 'hx-target="#depot-table"' in fragment
    assert _rows(fragment) == [HEADER, CLOSED_ROW, *OPEN_ROWS]


def test_depot_page_has_the_table_to_swap(client: TestClient) -> None:
    _depot_with_a_closed_position(client)

    page = client.get("/").text

    assert "<h1>Depot</h1>" in page
    assert 'id="depot-table"' in page


def test_depot_of_only_closed_positions_offers_the_switch(client: TestClient) -> None:
    assert client.post("/purchases", data=OLD_FIELDS).status_code == 303
    assert client.post("/positions/1/sales", data=OLD_SALE).status_code == 303

    page = client.get("/").text

    assert "Noch keine Käufe erfasst." not in _text(page)
    assert _rows(page) == [HEADER, f"Summe 0,00 0,00 0,00 0,00 50,00 0,00 50,00 10,00 {DASH}"]
    assert "Geschlossene Positionen einblenden" in page


def test_depot_of_a_closed_position_without_gain_but_with_a_dividend_shows_its_table(
    client: TestClient,
) -> None:
    assert client.post("/purchases", data=OLD_FIELDS).status_code == 303
    dividend = {"date": "2025-03-01", "amount": "5,00", "note": ""}
    assert _post_dividend(client, dividend) == "/positions/1"
    sale = OLD_SALE | {"price": "50,00"}
    assert client.post("/positions/1/sales", data=sale).status_code == 303

    page = client.get("/").text

    assert "Noch keine Käufe erfasst." not in _text(page)
    assert _rows(page) == [HEADER, f"Summe 0,00 0,00 0,00 0,00 0,00 5,00 5,00 1,00 {DASH}"]
    assert "Geschlossene Positionen einblenden" in page


def test_depot_of_a_security_without_orders_invites_the_first_purchase(
    client: TestClient,
) -> None:
    assert client.post("/purchases", data=OLD_FIELDS).status_code == 303
    assert client.post("/orders/1/delete").status_code == 303

    page = client.get("/").text

    assert "<table" not in page
    assert "Noch keine Käufe erfasst." in _text(page)


def _depot_of_ac_6(client: TestClient) -> str:
    """Welt-ETF after the sale with both dividends of the intent, and Beispiel-Aktie."""
    for fields in (ORDER_1_FIELDS, ORDER_2_FIELDS, STOCK_FIELDS):
        assert client.post("/purchases", data=fields).status_code == 303
    assert client.post("/positions/1/prices", data=AT_130).status_code == 303
    assert _post_sale(client) == "/positions/1"
    assert _post_dividend(client, JUNE) == "/positions/1"
    assert _post_dividend(client, DECEMBER) == "/positions/1"
    response = client.get("/")
    assert response.status_code == 200
    return str(response.text)


def test_depot_shows_dividends_and_totals_of_wireframe_3(client: TestClient) -> None:
    rows = _rows(_depot_of_ac_6(client))

    assert rows == [
        HEADER,
        STOCK_ROW,
        "Welt-ETF ETF 3 130,00 manuell 360,60 390,00 29,40 8,15 8,33 436,60 10,60 476,60 29,75"
        " 47,37",
        f"Summe 1.360,60 1.290,00 {MINUS}70,60 {MINUS}5,19 436,60 10,60 376,60 14,47 14,30",
    ]


def test_totals_of_the_depot_are_coloured(client: TestClient) -> None:
    page = _depot_of_ac_6(client)

    assert 'class="pos">10,60<' in page
    assert 'class="pos">476,60<' in page
    assert 'class="pos">29,75<' in page
    assert 'class="pos">376,60<' in page
    assert 'class="pos">14,47<' in page


def test_depot_says_how_the_total_is_computed(client: TestClient) -> None:
    text = _text(_depot_of_ac_6(client))

    assert "Gesamt (%) = Gesamt (€) / Einstand aller Käufe" in text
    assert "Gesamt (%) der Summe = Summe Gesamt / Summe Einstand aller Käufe" in text


# The Beispiel-Aktie of ext-0006, bought 334 days before the valuation day.
APRIL_STOCK_FIELDS = STOCK_FIELDS | {"date": "2025-04-01"}
APRIL_STOCK_ROW = (
    f"Beispiel-Aktie Aktie 20 45,00 Order 1.000,00 900,00 {MINUS}100,00 {MINUS}10,00"
    f" 0,00 0,00 0,00 {MINUS}100,00 {MINUS}10,00 {DASH}"
)


def _depot_of_ac_3(client: TestClient) -> None:
    """The depot of wireframe 2 of ext-0006 on the valuation day."""
    _welt_etf_of_ext_0006(client)
    assert client.post("/purchases", data=APRIL_STOCK_FIELDS).status_code == 303


def test_depot_shows_the_return_per_year_of_wireframe_2_as_in_ac_3(
    valuation_client: TestClient,
) -> None:
    _depot_of_ac_3(valuation_client)

    rows = _rows(valuation_client.get("/").text)

    assert rows == [
        HEADER,
        APRIL_STOCK_ROW,
        "Welt-ETF ETF 3 130,00 manuell 360,60 390,00 29,40 8,15 8,33 436,60 10,60 476,60 29,75"
        " 59,11",
        f"Summe 1.360,60 1.290,00 {MINUS}70,60 {MINUS}5,19 436,60 10,60 376,60 14,47 22,57",
    ]


def test_return_per_year_of_the_depot_is_coloured_and_a_dash_is_not(
    valuation_client: TestClient,
) -> None:
    _depot_of_ac_3(valuation_client)

    page = valuation_client.get("/").text

    assert 'class="pos">59,11<' in page
    assert 'class="pos">22,57<' in page
    assert f"<td>{DASH}</td></tr>" in page


def test_depot_says_how_the_return_per_year_is_computed(valuation_client: TestClient) -> None:
    _depot_of_ac_3(valuation_client)

    text = _text(valuation_client.get("/").text)

    assert "Rendite p. a. (%) der Summe = XIRR aus allen Zahlungen aller Positionen" in text
    assert f"„{DASH}“: weniger als 365 Tage zwischen erster und letzter Zahlung" in text


# The Welt-ETF sold completely on the valuation day, as in AC-4.
CLOSED_ETF_ROW = (
    f"Welt-ETF ETF geschlossen 0 {DASH} {DASH} {DASH} {DASH} {DASH} {DASH} 480,00 10,60 490,60"
    " 30,62 60,72"
)
AC_4_SUM = f"Summe 1.000,00 900,00 {MINUS}100,00 {MINUS}10,00 480,00 10,60 390,60 15,01 23,40"


def test_depot_counts_the_payments_of_a_hidden_closed_position_as_in_ac_4(
    valuation_client: TestClient,
) -> None:
    _depot_of_ac_3(valuation_client)
    _sell_the_rest(valuation_client, "2026-03-01")

    hidden = _rows(valuation_client.get("/").text)
    shown = _rows(valuation_client.get("/?closed=1").text)

    assert hidden == [HEADER, APRIL_STOCK_ROW, AC_4_SUM]
    assert shown == [HEADER, APRIL_STOCK_ROW, CLOSED_ETF_ROW, AC_4_SUM]


# The examples of ext-0020: three securities bought at 16,40, priced below, above and on it,
# and the Alt-Aktie sold completely.
GAP_PRICES = {"Alpha-ETF": "15,06", "Beta-Aktie": "19,42", "Gamma-Aktie": "16,40"}
GAP_ISINS = {
    "Alpha-ETF": "IE00B3YLTY66",
    "Beta-Aktie": "DE0007164600",
    "Gamma-Aktie": "IE00B4L5Y983",
}
BELOW = '<span class="tag below">unter Ø-Kaufkurs</span>'


def _depot_around_the_avg_price(client: TestClient) -> None:
    for security_id, (name, price) in enumerate(GAP_PRICES.items(), start=1):
        fields = STOCK_FIELDS | {"name": name, "isin": GAP_ISINS[name], "price": "16,40"}
        assert client.post("/purchases", data=fields).status_code == 303
        manual = AT_130 | {"price": price}
        assert client.post(f"/positions/{security_id}/prices", data=manual).status_code == 303
    assert client.post("/purchases", data=OLD_FIELDS).status_code == 303
    assert client.post("/positions/4/sales", data=OLD_SALE).status_code == 303


def _gap_cells(page: str) -> dict[str, tuple[str, str]]:
    """The class and the text of the cell below the heading of the gap, by the name of the row."""
    index = list(DepotColumn).index(DepotColumn.AVG_PRICE_GAP)
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.DOTALL)[1:]
    cells = [re.findall(r'<td(?: class="([^"]*)")?>(.*?)</td>', row, re.DOTALL) for row in rows]
    return {_text(row[0][1]).split()[0]: (row[index][0], _text(row[index][1])) for row in cells}


def test_depot_shows_the_gap_behind_the_gain_in_percent_as_in_ac_1(client: TestClient) -> None:
    _depot_around_the_avg_price(client)

    heading = _rows(client.get("/").text)[0]

    assert "Gewinn (%) Abstand zum Ø-Kaufkurs (%) Realisiert (€)" in heading


def test_depot_colours_the_gap_as_in_ac_1_and_ac_2(client: TestClient) -> None:
    _depot_around_the_avg_price(client)

    cells = _gap_cells(client.get("/").text)

    assert cells == {
        "Alpha-ETF": ("neg", f"{MINUS}8,17"),
        "Beta-Aktie": ("pos", "18,41"),
        "Gamma-Aktie": ("", "0,00"),
        "Summe": ("", ""),
    }


def test_only_the_position_below_its_avg_price_is_marked_as_in_ac_1_and_ac_2(
    client: TestClient,
) -> None:
    _depot_around_the_avg_price(client)

    page = client.get("/?closed=1").text

    rows = _rows(page)
    assert rows[1].startswith("Alpha-ETF Aktie unter Ø-Kaufkurs 20 15,06 manuell")
    assert page.count(BELOW) == 1
    assert [row.split()[0] for row in rows if "unter Ø-Kaufkurs" in row] == ["Alpha-ETF"]


def test_closed_position_shows_a_dash_and_the_sum_row_an_empty_cell_as_in_ac_3(
    client: TestClient,
) -> None:
    _depot_around_the_avg_price(client)

    page = client.get("/?closed=1").text

    assert _rows(page)[2] == CLOSED_ROW
    assert _gap_cells(page)["Alt-Aktie"] == ("", DASH)
    assert _gap_cells(page)["Summe"] == ("", "")


# The Alt-Aktie with costs on both orders: 2,00 of 1.050,00, as in AC-2 of ext-0027.
COSTLY_OLD_FIELDS = OLD_FIELDS | {"costs": "1,00"}
COSTLY_OLD_SALE = OLD_SALE | {"costs": "1,00"}
# 16,90 + 2,00 of 1.450,00 + 1.050,00; the mean of 1,17 % and 0,19 % would be 0,68.
COSTS_OF_THE_SUM = "18,90 0,76"


def _depot_with_costs(client: TestClient) -> None:
    """The Kosten-Aktie of AC-1 open and the Alt-Aktie closed."""
    _costly_position(client)
    assert client.post("/purchases", data=COSTLY_OLD_FIELDS).status_code == 303
    response = client.post("/positions/2/sales", data=COSTLY_OLD_SALE)
    assert response.headers["location"] == "/positions/2"


def test_depot_shows_costs_and_cost_ratio_behind_the_return_as_in_ext_0027_ac_1_and_ac_2(
    client: TestClient,
) -> None:
    _depot_with_costs(client)

    rows = _rows(client.get("/?hide=&closed=1").text)

    assert rows[0].endswith("Rendite p. a. (%) Kosten (€) Kostenquote (%)")
    assert rows[1].startswith("Alt-Aktie Aktie geschlossen")
    assert rows[1].endswith(" 2,00 0,19")
    assert rows[2].startswith("Kosten-Aktie Aktie")
    assert rows[2].endswith(" 16,90 1,17")
    assert rows[3].startswith("Summe")
    assert rows[3].endswith(" " + COSTS_OF_THE_SUM)


def test_sum_row_counts_the_costs_of_a_hidden_closed_position_as_in_ext_0027_ac_2(
    client: TestClient,
) -> None:
    _depot_with_costs(client)

    rows = _rows(client.get("/?hide=").text)

    assert [row.split()[0] for row in rows[1:]] == ["Kosten-Aktie", "Summe"]
    assert rows[-1].endswith(" " + COSTS_OF_THE_SUM)


def test_costs_and_cost_ratio_are_not_coloured_as_in_ext_0027(client: TestClient) -> None:
    _depot_with_costs(client)

    page = client.get("/?hide=").text

    assert "<td>16,90</td><td>1,17</td>" in page
    assert f"<td>{COSTS_OF_THE_SUM.replace(' ', '</td><td>')}</td>" in page
