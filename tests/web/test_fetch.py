import re
from dataclasses import replace
from datetime import date
from decimal import Decimal

from conftest import (
    CLOSE_DAY,
    FETCH_DAY,
    ORDER_1_FIELDS,
    STOCK_ISIN,
    STOCK_XETRA,
    WELT_ISIN,
    WELT_LSE,
    WELT_XETRA,
    FakePriceSource,
)
from fastapi.testclient import TestClient
from test_depot import STOCK_FIELDS, _chart_data, assert_history_ranges_before_the_chart
from test_position import _text

HX = {"HX-Request": "true"}
UNKNOWN_FIELDS = ORDER_1_FIELDS | {"name": "Alter Fonds", "isin": "US0378331005"}


def _buy(client: TestClient, *forms: dict[str, str]) -> None:
    for fields in forms:
        assert client.post("/purchases", data=fields).status_code == 303


def _fetch(client: TestClient, headers: dict[str, str] | None = None) -> str:
    response = client.post("/prices/fetch", headers=HX | (headers or {}))
    assert response.status_code == 200
    return str(response.text)


def _result_lines(fragment: str) -> list[str]:
    match = re.search(r'<div class="result[^"]*">(.*?)</div>', fragment, re.DOTALL)
    assert match is not None
    return [_text(item) for item in re.findall(r"<(?:strong|li)[^>]*>(.*?)</", match.group(1))]


def _button(page: str) -> str:
    match = re.search(r"<button[^>]*>Kurse abrufen</button>", page)
    assert match is not None
    return match.group(0)


def test_depot_has_the_fetch_button_with_its_notice(fetch_client: TestClient) -> None:
    _buy(fetch_client, ORDER_1_FIELDS)

    page = fetch_client.get("/").text

    button = _button(page)
    assert 'hx-post="/prices/fetch"' in button
    assert 'hx-target="#depot-body"' in button
    assert "hx-disabled-elt" in button
    assert "hx-indicator" in button
    assert not re.search(r"\sdisabled[\s>]", button)
    assert "Kurse werden abgerufen …" in page
    assert 'id="depot-body"' in page
    assert "Kein Schlüssel für EODHD" not in page


def test_without_key_file_the_button_is_disabled_and_names_the_path(
    keyless_client: TestClient,
) -> None:
    _buy(keyless_client, ORDER_1_FIELDS)

    page = keyless_client.get("/").text

    # hx-disabled-elt also holds the word, so look for the attribute itself.
    assert re.search(r"\sdisabled[\s>]", _button(page))
    assert "Kein Schlüssel für EODHD: /home/anleger/.config/orderbuch/eodhd.key fehlt." in _text(
        page
    )


def test_an_empty_depot_has_no_fetch_button(fetch_client: TestClient) -> None:
    assert "Kurse abrufen" not in fetch_client.get("/").text


def test_fetch_lists_the_stored_price_and_values_the_table_with_it(
    fetch_client: TestClient,
) -> None:
    _buy(fetch_client, ORDER_1_FIELDS)

    fragment = _fetch(fetch_client)

    assert "<html" not in fragment
    assert fragment.lstrip().startswith('<div id="depot-body">')
    assert _result_lines(fragment) == [
        "Abruf vom 15.12.2026",
        "Welt-ETF: 98,76 € vom 14.12.2026",
    ]
    # 98,76 lies below the price of the purchase, so the name carries the mark of ext-0020.
    assert "Welt-ETF ETF unter Ø-Kaufkurs 10 98,76 abgerufen 1.001,00 987,60" in _text(fragment)


def test_the_depot_page_marks_a_fetched_price(fetch_client: TestClient) -> None:
    _buy(fetch_client, ORDER_1_FIELDS)
    _fetch(fetch_client)

    text = _text(fetch_client.get("/").text)

    assert "98,76 abgerufen" in text
    assert "Abruf vom" not in text


def test_problems_are_listed_as_errors(
    fetch_client: TestClient, price_source: FakePriceSource
) -> None:
    price_source.listings = {WELT_ISIN: [WELT_LSE], STOCK_ISIN: [STOCK_XETRA]}
    _buy(fetch_client, ORDER_1_FIELDS, STOCK_FIELDS, UNKNOWN_FIELDS)

    fragment = _fetch(fetch_client)

    assert _result_lines(fragment) == [
        "Abruf vom 15.12.2026",
        "Alter Fonds: bei EODHD nicht gefunden",
        "Beispiel-Aktie: 182,40 € vom 14.12.2026",
        "Welt-ETF: kein Kurs in EUR gefunden",
    ]
    assert '<li class="err">Welt-ETF: kein Kurs in EUR gefunden</li>' in fragment


def test_an_abort_names_its_reason_the_stored_and_the_missing_securities(
    fetch_client: TestClient, price_source: FakePriceSource
) -> None:
    price_source.listings = {WELT_ISIN: [WELT_XETRA], STOCK_ISIN: [STOCK_XETRA]}
    price_source.fail_on = WELT_ISIN
    _buy(fetch_client, ORDER_1_FIELDS, STOCK_FIELDS)

    fragment = _fetch(fetch_client)

    assert '<div class="result err">' in fragment
    assert _result_lines(fragment) == [
        "Abruf abgebrochen: EODHD meldet, dass das Tageslimit erreicht ist.",
        "Gespeichert: Beispiel-Aktie",
        "Ohne Kurs: Welt-ETF",
    ]
    assert "182,40 abgerufen" in _text(fragment)


def test_an_abort_lists_the_problems_found_before_it(
    fetch_client: TestClient, price_source: FakePriceSource
) -> None:
    price_source.listings = {STOCK_ISIN: [STOCK_XETRA]}
    price_source.fail_on = WELT_ISIN
    _buy(fetch_client, ORDER_1_FIELDS, STOCK_FIELDS, UNKNOWN_FIELDS)

    lines = _result_lines(_fetch(fetch_client))

    assert lines == [
        "Abruf abgebrochen: EODHD meldet, dass das Tageslimit erreicht ist.",
        "Alter Fonds: bei EODHD nicht gefunden",
        "Gespeichert: Beispiel-Aktie",
        "Ohne Kurs: Welt-ETF",
    ]


def test_fetch_keeps_the_view_of_the_current_address(fetch_client: TestClient) -> None:
    _buy(fetch_client, ORDER_1_FIELDS, STOCK_FIELDS)

    fragment = _fetch(fetch_client, {"HX-Current-URL": "http://testserver/?sort=quantity&dir=desc"})

    assert "Stück \N{BLACK DOWN-POINTING TRIANGLE}" in _text(fragment)


def test_fetch_keeps_an_empty_hide_apart_from_none_as_in_ext_0027(
    fetch_client: TestClient,
) -> None:
    _buy(fetch_client, ORDER_1_FIELDS)
    heading = re.compile(r"<th[^>]*><a [^>]*>\s*Kostenquote \(%\)\s*</a></th>")

    shown = _fetch(fetch_client, {"HX-Current-URL": "http://testserver/?hide="})
    hidden = _fetch(fetch_client, {"HX-Current-URL": "http://testserver/"})

    assert heading.search(shown)
    assert not heading.search(hidden)


def test_fetch_without_htmx_redirects_to_the_depot(
    fetch_client: TestClient, price_source: FakePriceSource
) -> None:
    _buy(fetch_client, ORDER_1_FIELDS)

    response = fetch_client.post("/prices/fetch")

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert price_source.searches == [WELT_ISIN]


def test_fetch_without_key_file_is_refused(keyless_client: TestClient) -> None:
    _buy(keyless_client, ORDER_1_FIELDS)

    response = keyless_client.post("/prices/fetch", headers=HX)

    assert response.status_code == 409


def test_fetch_draws_the_history_with_the_new_price_as_in_ext_0022_ac_2(
    fetch_client: TestClient,
) -> None:
    _buy(fetch_client, ORDER_1_FIELDS)
    before = _chart_data(fetch_client.get("/").text)["history"][-1]

    fragment = _fetch(fetch_client)

    assert fragment.count('id="history-chart"') == 1
    assert fragment.index('id="history-chart"') < fragment.index('id="depot-table"')
    today = _chart_data(fragment)["history"][-1]
    assert today["day"] == FETCH_DAY.isoformat()
    assert today["market_value"] == Decimal("987.60")
    assert today["market_value"] != before["market_value"]
    assert (
        _chart_data(fragment)["history"]
        == _chart_data(fetch_client.get("/analysis").text)["history"]
    )
    # The page keeps the scripts it loaded; the body brings only the new data.
    assert "charts.js" not in fragment


def test_position_chart_shows_the_fetched_history(fetch_client: TestClient) -> None:
    _buy(fetch_client, ORDER_1_FIELDS)
    _fetch(fetch_client)

    page = fetch_client.get("/positions/1").text

    assert '"day": "2026-06-01"' in page
    assert f"Aktueller Kurs 98,76 € · {CLOSE_DAY:%d.%m.%Y} · abgerufen" in _text(page)


def test_the_report_shows_a_note_after_the_price_of_its_security(
    fetch_client: TestClient, price_source: FakePriceSource
) -> None:
    price_source.listings = {WELT_ISIN: [replace(WELT_XETRA, close=Decimal("10.50"))]}
    price_source.prices = {
        ("EUNL", "XETRA"): [
            (date(2026, 2, 20), Decimal("258.00")),
            (date(2026, 2, 23), Decimal("10.31")),
        ]
    }
    _buy(fetch_client, ORDER_1_FIELDS)

    fragment = _fetch(fetch_client)

    note = "Möglicher Split am 23.02.2026 nicht bestätigt: EODHD meldet keinen Split."
    assert _result_lines(fragment) == [
        "Abruf vom 15.12.2026",
        f"Welt-ETF: 10,50 € vom 14.12.2026 {note}",
    ]
    assert f'<span class="note">{note}</span>' in fragment


def test_fetch_brings_the_ranges_of_the_history_again_as_in_ext_0023_ac_4(
    fetch_client: TestClient,
) -> None:
    _buy(fetch_client, ORDER_1_FIELDS)

    assert_history_ranges_before_the_chart(_fetch(fetch_client))
