import json
import re
from datetime import date
from decimal import Decimal
from sqlite3 import Connection
from typing import Any

from conftest import ORDER_1_FIELDS, SALE_FIELDS
from fastapi.testclient import TestClient

from orderbuch.adapters.sqlite import SqliteUnitOfWork
from orderbuch.domain.model import FetchedPrice

MINUS = "\N{MINUS SIGN}"
DASH = "\N{EN DASH}"

ORDER_2_FIELDS = ORDER_1_FIELDS | {
    "security_id": "1",
    "name": "",
    "isin": "",
    "date": "2025-08-01",
    "quantity": "5",
    "price": "120,00",
}


def _page_with_both_orders(client: TestClient) -> str:
    for fields in (ORDER_1_FIELDS, ORDER_2_FIELDS):
        assert client.post("/purchases", data=fields).status_code == 303
    response = client.get("/positions/1")
    assert response.status_code == 200
    return str(response.text)


def _text(html: str) -> str:
    """The visible text with single spaces, so assertions ignore markup and line breaks."""
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def _rows(html: str) -> list[str]:
    return [_text(row) for row in re.findall(r"<tr>(.*?)</tr>", html, re.DOTALL)]


def test_current_price_without_manual_price_is_the_newest_order(client: TestClient) -> None:
    text = _text(_page_with_both_orders(client))

    assert "Aktueller Kurs 120,00 € · 01.08.2025 · Order" in text


def test_position_shows_its_key_figures(client: TestClient) -> None:
    text = _text(_page_with_both_orders(client))

    assert "Stück 15" in text
    assert "Ø-Einstandskurs 106,80 €" in text
    assert "Einstand 1.602,00 €" in text
    assert "Marktwert 1.800,00 €" in text
    assert "Gewinn 198,00 € · 12,36 %" in text


def test_orders_show_their_value_newest_first(client: TestClient) -> None:
    rows = _rows(_page_with_both_orders(client))

    assert rows[1:] == [
        f"01.08.2025 5 0 120,00 1,00 601,00 600,00 {MINUS}1,00 {MINUS}0,17 Xetra"
        " Bearbeiten Löschen",
        "01.02.2025 10 0 100,00 1,00 1.001,00 1.200,00 199,00 19,88 Xetra Bearbeiten Löschen",
    ]


def test_gain_and_loss_are_marked(client: TestClient) -> None:
    page = _page_with_both_orders(client)

    assert f'class="neg">{MINUS}1,00<' in page
    assert f'class="neg">{MINUS}0,17<' in page
    assert 'class="pos">199,00<' in page
    assert 'class="pos">19,88<' in page


def _welt_etf_of_ext_0006(client: TestClient) -> None:
    """The Welt-ETF at the end of ext-0005, priced at 130,00 on the valuation day."""
    _page_with_both_orders(client)
    price = {"date": "2026-03-01", "price": "130,00"}
    assert client.post("/positions/1/prices", data=price).status_code == 303
    assert client.post("/positions/1/sales", data=SALE_FIELDS).status_code == 303
    for dividend in (
        {"date": "2025-06-15", "amount": "8,50", "note": "Halbjahr"},
        {"date": "2025-12-15", "amount": "2,10", "note": ""},
    ):
        assert client.post("/positions/1/dividends", data=dividend).status_code == 303


def _position_text(client: TestClient) -> str:
    response = client.get("/positions/1")
    assert response.status_code == 200
    return _text(response.text)


def test_welt_etf_shows_its_return_per_year_as_in_ac_1(valuation_client: TestClient) -> None:
    _welt_etf_of_ext_0006(valuation_client)

    text = _position_text(valuation_client)

    assert "Gesamtgewinn 476,60 € · 29,75 % Rendite p. a. 59,11 %" in text
    assert "ab einem Jahr Haltedauer" not in text


def test_return_per_year_is_marked_as_a_gain(valuation_client: TestClient) -> None:
    _welt_etf_of_ext_0006(valuation_client)

    assert 'class="pos">59,11 %<' in valuation_client.get("/positions/1").text


def test_position_held_less_than_a_year_shows_a_dash_as_in_ac_2(
    valuation_client: TestClient,
) -> None:
    stock = ORDER_1_FIELDS | {
        "name": "Beispiel-Aktie",
        "type": "STOCK",
        "isin": "DE0007164600",
        "date": "2025-04-01",
        "quantity": "20",
        "price": "45,00",
        "costs": "100,00",
    }
    assert valuation_client.post("/purchases", data=stock).status_code == 303

    text = _position_text(valuation_client)

    assert f"Rendite p. a. {DASH} ab einem Jahr Haltedauer" in text


def _sell_the_rest(client: TestClient, day: str) -> None:
    rest = SALE_FIELDS | {"date": day, "quantity": "3", "price": "135,00", "costs": "1,00"}
    assert client.post("/positions/1/sales", data=rest).status_code == 303


def test_closed_position_shows_its_return_up_to_the_last_sale_as_in_ac_4(
    valuation_client: TestClient,
) -> None:
    _welt_etf_of_ext_0006(valuation_client)

    _sell_the_rest(valuation_client, "2026-03-01")

    text = _position_text(valuation_client)
    assert "Stück 0" in text
    assert "Rendite p. a. 60,72 %" in text


def test_closed_position_sold_within_a_year_shows_a_dash_as_in_ac_4(
    valuation_client: TestClient,
) -> None:
    _welt_etf_of_ext_0006(valuation_client)

    _sell_the_rest(valuation_client, "2026-01-15")

    text = _position_text(valuation_client)
    assert "Stück 0" in text
    assert f"Rendite p. a. {DASH} ab einem Jahr Haltedauer" in text


def test_deleting_a_dividend_recomputes_the_return_per_year_as_in_ac_5(
    valuation_client: TestClient,
) -> None:
    _welt_etf_of_ext_0006(valuation_client)

    assert valuation_client.post("/dividends/1/delete").status_code == 303

    assert "Rendite p. a. 57,76 %" in _position_text(valuation_client)


def _position_chart(client: TestClient) -> Any:
    page = client.get("/positions/1").text
    script = re.search(
        r'<script type="application/json" id="chart-data">(.*?)</script>', page, re.S
    )
    assert script is not None
    return json.loads(script.group(1), parse_float=Decimal)


def _welt_etf_of_ac_5(client: TestClient) -> None:
    _page_with_both_orders(client)
    assert client.post("/positions/1/sales", data=SALE_FIELDS).status_code == 303
    price = {"date": "2026-01-15", "price": "130,00"}
    assert client.post("/positions/1/prices", data=price).status_code == 303


def test_chart_data_holds_the_known_prices_of_ac_5(valuation_client: TestClient) -> None:
    _welt_etf_of_ac_5(valuation_client)

    prices = _position_chart(valuation_client)["prices"]

    assert [(p["day"], p["price"], p["origin"]) for p in prices] == [
        ("2025-02-01", Decimal("100.00"), "ORDER"),
        ("2025-08-01", Decimal("120.00"), "ORDER"),
        ("2025-10-01", Decimal("140.00"), "ORDER"),
        ("2026-01-15", Decimal("130.00"), "MANUAL"),
    ]


def test_chart_data_marks_the_purchases_and_the_sale_of_ac_5(valuation_client: TestClient) -> None:
    _welt_etf_of_ac_5(valuation_client)

    marks = _position_chart(valuation_client)["marks"]

    assert [(m["day"], m["kind"], m["quantity"], m["price"]) for m in marks] == [
        ("2025-02-01", "BUY", 10, Decimal("100.00")),
        ("2025-08-01", "BUY", 5, Decimal("120.00")),
        ("2025-10-01", "SELL", 12, Decimal("140.00")),
    ]


def test_position_loads_echarts_and_its_script(client: TestClient) -> None:
    page = _page_with_both_orders(client)

    assert 'id="price-chart"' in page
    assert '<script src="/static/echarts.min.js"></script>' in page
    assert '<script src="/static/charts.js"></script>' in page


def test_position_body_swapped_by_htmx_brings_its_chart_data(client: TestClient) -> None:
    _page_with_both_orders(client)
    price = {"date": "2025-09-01", "price": "125,00"}

    response = client.post("/positions/1/prices", data=price, headers={"HX-Request": "true"})

    assert response.status_code == 200
    assert 'id="chart-data"' in response.text
    assert '"price": 125.00' in response.text


def _fetched_price(connection: Connection, day: date, price: str) -> None:
    with SqliteUnitOfWork(connection) as uow:
        uow.prices.upsert_fetched([FetchedPrice(1, day, Decimal(price))])


def test_current_fetched_price_is_marked_fetched(
    client: TestClient, connection: Connection
) -> None:
    _page_with_both_orders(client)
    _fetched_price(connection, date(2026, 12, 7), "131.20")

    text = _position_text(client)

    assert "Aktueller Kurs 131,20 € · 07.12.2026 · abgerufen" in text
    assert "Marktwert 1.968,00 €" in text


def test_manual_price_of_the_same_day_beats_the_fetched_one_on_the_page(
    client: TestClient, connection: Connection
) -> None:
    _page_with_both_orders(client)
    _fetched_price(connection, date(2026, 12, 7), "131.20")
    price = {"date": "2026-12-07", "price": "130,00"}
    assert client.post("/positions/1/prices", data=price).status_code == 303

    assert "Aktueller Kurs 130,00 € · 07.12.2026 · manuell" in _position_text(client)


def test_chart_data_holds_the_fetched_prices(client: TestClient, connection: Connection) -> None:
    _page_with_both_orders(client)
    _fetched_price(connection, date(2026, 12, 7), "131.20")

    prices = _position_chart(client)["prices"]

    assert (prices[-1]["day"], prices[-1]["price"], prices[-1]["origin"]) == (
        "2026-12-07",
        Decimal("131.20"),
        "FETCHED",
    )


def _small_buy_of_the_question(client: TestClient) -> None:
    """The purchase of the question of 2026-12-19 (ext-0017), whose costs exceed its price."""
    small = ORDER_1_FIELDS | {"quantity": "1", "price": "16,40", "costs": "12,40"}
    assert client.post("/purchases", data=small).status_code == 303


def test_average_price_stands_before_the_average_cost_as_in_ac_1(client: TestClient) -> None:
    _small_buy_of_the_question(client)

    text = _position_text(client)

    assert "Ø-Kaufkurs 16,40 € Ø-Einstandskurs 28,80 €" in text


def test_closed_position_shows_a_dash_as_average_price_as_in_ac_4(
    valuation_client: TestClient,
) -> None:
    _welt_etf_of_ext_0006(valuation_client)
    _sell_the_rest(valuation_client, "2026-03-01")

    text = _position_text(valuation_client)

    assert f"Ø-Kaufkurs {DASH} €" in text
    assert f"Ø-Einstandskurs {DASH} €" in text


def test_chart_data_holds_average_price_and_cost_as_in_ac_3(client: TestClient) -> None:
    _small_buy_of_the_question(client)

    chart = _position_chart(client)

    assert (chart["avg_price"], chart["avg_cost"]) == (Decimal("16.40"), Decimal("28.80"))


def test_chart_data_of_a_closed_position_has_no_averages_as_in_ac_4(
    valuation_client: TestClient,
) -> None:
    _welt_etf_of_ext_0006(valuation_client)
    _sell_the_rest(valuation_client, "2026-03-01")

    chart = _position_chart(valuation_client)

    assert (chart["avg_price"], chart["avg_cost"]) == (None, None)


# The position of AC-1 of ext-0027: two purchases and a sale, each with costs.
COSTLY_FIELDS = ORDER_1_FIELDS | {
    "name": "Kosten-Aktie",
    "type": "STOCK",
    "isin": "DE000BASF111",
    "date": "2025-03-03",
    "quantity": "10",
    "price": "50,00",
    "costs": "5,00",
}
COSTLY_BUY_2 = COSTLY_FIELDS | {
    "security_id": "1",
    "name": "",
    "isin": "",
    "date": "2025-06-02",
    "price": "60,00",
    "costs": "7,00",
}
COSTLY_SALE = SALE_FIELDS | {
    "date": "2025-09-01",
    "quantity": "5",
    "price": "70,00",
    "costs": "4,90",
}


def _costly_position(client: TestClient) -> None:
    """The Kosten-Aktie of AC-1 as security 1."""
    for fields in (COSTLY_FIELDS, COSTLY_BUY_2):
        assert client.post("/purchases", data=fields).status_code == 303
    response = client.post("/positions/1/sales", data=COSTLY_SALE)
    assert response.headers["location"] == "/positions/1"


def test_position_shows_its_order_fees_and_their_ratio_as_in_ext_0027_ac_1(
    client: TestClient,
) -> None:
    _costly_position(client)

    text = _text(client.get("/positions/1").text)

    assert "Ordergebühren 16,90 € · 1,17 %" in text
    assert text.index("Rendite p. a.") < text.index("Ordergebühren")
