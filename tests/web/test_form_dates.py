import re
from datetime import date
from sqlite3 import Connection

import pytest
from conftest import ORDER_1_FIELDS, SALE_FIELDS, _orderbook
from fastapi.testclient import TestClient
from test_dividends import DECEMBER, JUNE, _page_with_both_dividends
from test_order_edit import ORDER_2_EDIT
from test_position import ORDER_2_FIELDS, _rows
from test_prices import AT_130

from orderbuch.adapters.web.app import create_app

HX = {"HX-Request": "true"}
INVALID_DATE = "Bitte ein gültiges Datum angeben."

# The five forms with a date; the dividend form records and corrects.
FORM_PAGES = [
    "/purchases/new",
    "/orders/2/edit",
    "/positions/1/sales/new",
    "/positions/1/dividends/new",
    "/dividends/1/edit",
    "/positions/1",
]

# What each form posts, valid apart from the date.
FORM_POSTS = [
    ("/purchases", ORDER_2_FIELDS),
    ("/orders/2/edit", ORDER_2_EDIT),
    ("/positions/1/sales", SALE_FIELDS | {"quantity": "1"}),
    ("/positions/1/dividends", DECEMBER),
    ("/dividends/1/edit", JUNE),
    ("/positions/1/prices", AT_130),
]


@pytest.fixture
def dated_client(connection: Connection) -> TestClient:
    """A client whose clock stands on 09.12.2026, the day of the examples of ext-0009."""
    orderbook = _orderbook(connection, date(2026, 12, 9))
    return TestClient(create_app(orderbook), follow_redirects=False)


def _date_input(page: str) -> str:
    match = re.search(r'<input id="date"[^>]*>', page)
    assert match is not None
    return match.group(0)


@pytest.mark.parametrize("url", FORM_PAGES)
def test_every_date_is_a_text_field_with_the_german_placeholder(
    dated_client: TestClient, url: str
) -> None:
    _page_with_both_dividends(dated_client)

    page = dated_client.get(url).text

    assert 'type="date"' not in page
    field = _date_input(page)
    assert 'type="text"' in field
    assert 'placeholder="TT.MM.JJJJ"' in field


@pytest.mark.parametrize(
    ("url", "value"),
    [
        ("/orders/2/edit", "01.08.2025"),
        ("/dividends/1/edit", "15.06.2025"),
        ("/positions/1", "09.12.2026"),
    ],
)
def test_filled_dates_are_german(dated_client: TestClient, url: str, value: str) -> None:
    _page_with_both_dividends(dated_client)

    field = _date_input(dated_client.get(url).text)

    assert f'value="{value}"' in field


def test_the_price_form_offers_the_day_of_the_clock_again_after_saving(
    dated_client: TestClient,
) -> None:
    _page_with_both_dividends(dated_client)

    response = dated_client.post("/positions/1/prices", data=AT_130, headers=HX)

    assert 'value="09.12.2026"' in _date_input(response.text)


@pytest.mark.parametrize("text", ["1.8.2025", "01.08.2025"])
def test_a_german_date_with_one_or_two_digits_is_stored(
    dated_client: TestClient, text: str
) -> None:
    response = dated_client.post("/purchases", data=ORDER_1_FIELDS | {"date": text})

    assert response.status_code == 303
    rows = _rows(dated_client.get("/positions/1").text)
    assert rows[1].startswith("01.08.2025 10 0 100,00 1,00 1.001,00")


@pytest.mark.parametrize("text", ["1.8.2025", "01.08.2025"])
def test_a_german_date_of_a_dividend_is_stored(dated_client: TestClient, text: str) -> None:
    _page_with_both_dividends(dated_client)

    location = dated_client.post("/positions/1/dividends", data=DECEMBER | {"date": text})

    assert location.status_code == 303
    assert "01.08.2025 2,10 Bearbeiten Löschen" in _rows(dated_client.get("/positions/1").text)


@pytest.mark.parametrize(("url", "fields"), FORM_POSTS)
@pytest.mark.parametrize("text", ["31.02.2025", "August"])
def test_an_invalid_date_is_named_kept_in_the_field_and_not_stored(
    dated_client: TestClient, url: str, fields: dict[str, str], text: str
) -> None:
    _page_with_both_dividends(dated_client)
    before = dated_client.get("/positions/1").text

    response = dated_client.post(url, data=fields | {"date": text}, headers=HX)

    assert response.status_code == 200
    assert INVALID_DATE in response.text
    assert f'value="{text}"' in _date_input(response.text)
    assert dated_client.get("/positions/1").text == before


@pytest.mark.parametrize(("url", "fields"), FORM_POSTS)
def test_after_another_error_the_field_keeps_the_date_as_typed(
    dated_client: TestClient, url: str, fields: dict[str, str]
) -> None:
    _page_with_both_dividends(dated_client)
    # Every form refuses a price or amount of zero and keeps its other fields.
    invalid = {"date": "1.8.2025", "price": "0", "amount": "0"}

    response = dated_client.post(url, data=fields | invalid, headers=HX)

    assert response.status_code == 200
    assert 'value="1.8.2025"' in _date_input(response.text)
