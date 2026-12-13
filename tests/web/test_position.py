import re

from conftest import ORDER_1_FIELDS, SALE_FIELDS
from fastapi.testclient import TestClient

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
