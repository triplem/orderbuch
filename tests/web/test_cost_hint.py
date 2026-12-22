import re

import pytest
from conftest import ORDER_1_FIELDS
from fastapi.testclient import TestClient
from test_position import _rows, _text

HX = {"HX-Request": "true"}

EXPENSIVE = {"quantity": "1", "price": "16,40", "costs": "12,40"}
EXPENSIVE_PURCHASE = ORDER_1_FIELDS | EXPENSIVE
HINT = (
    "Die Kosten sind 75,61 % des Ordervolumens (16,40 €). "
    "Ab 2 % lohnt sich eine größere Order oder ein Sparplan."
)
SHOWN = '<p id="cost-hint" class="msg"'
HIDDEN = '<p id="cost-hint" hidden'


def _hint_tag(page: str) -> str:
    tag = re.search(r'<p id="cost-hint"[^>]*>', page)
    assert tag is not None
    return tag.group(0)


def test_fragment_shows_the_hint_for_an_expensive_order(client: TestClient) -> None:
    response = client.get("/orders/cost-hint", params=EXPENSIVE, headers=HX)

    assert response.status_code == 200
    assert "<html" not in response.text
    assert SHOWN in response.text
    assert HINT in _text(response.text)


@pytest.mark.parametrize(
    "fields",
    [
        {"quantity": "100", "price": "18,00", "costs": "12,40"},
        {"quantity": "abc", "price": "16,40", "costs": "12,40"},
        {},
    ],
)
def test_fragment_is_empty_and_hidden_without_a_hint(
    client: TestClient, fields: dict[str, str]
) -> None:
    response = client.get("/orders/cost-hint", params=fields, headers=HX)

    assert response.status_code == 200
    assert HIDDEN in response.text
    assert "class=" not in _hint_tag(response.text)
    assert _text(response.text) == ""


def test_fragment_names_exactly_two_percent(client: TestClient) -> None:
    fields = {"quantity": "10", "price": "62,00", "costs": "12,40"}

    text = _text(client.get("/orders/cost-hint", params=fields).text)

    assert "Die Kosten sind 2,00 % des Ordervolumens (620,00 €)." in text


def _assert_live_hint(page: str) -> None:
    tag = _hint_tag(page)
    assert 'hx-get="/orders/cost-hint"' in tag
    assert 'hx-trigger="input from:closest form delay:300ms"' in tag
    assert 'hx-include="closest form"' in tag
    assert 'hx-swap="outerHTML"' in tag
    # Without its own target the fragment inherits hx-target="this" of the form and replaces it.
    assert 'hx-target="this"' in tag
    # Below the field costs, before the next field.
    assert page.index('id="costs"') < page.index('id="cost-hint"') < page.index('id="venue"')


def test_purchase_page_has_the_hidden_live_hint(client: TestClient) -> None:
    page = client.get("/purchases/new").text

    _assert_live_hint(page)
    assert HIDDEN in page


def test_sale_page_has_the_live_hint(client: TestClient) -> None:
    assert client.post("/purchases", data=ORDER_1_FIELDS).status_code == 303

    page = client.get("/positions/1/sales/new").text

    _assert_live_hint(page)
    assert HIDDEN in page


def test_edit_page_of_an_expensive_order_shows_the_hint_at_once(client: TestClient) -> None:
    assert client.post("/purchases", data=EXPENSIVE_PURCHASE).status_code == 303

    page = client.get("/orders/1/edit").text

    _assert_live_hint(page)
    assert SHOWN in page
    assert HINT in _text(page)


def test_edit_page_of_a_cheap_order_hides_the_hint(client: TestClient) -> None:
    assert client.post("/purchases", data=ORDER_1_FIELDS).status_code == 303

    page = client.get("/orders/1/edit").text

    _assert_live_hint(page)
    assert HIDDEN in page


@pytest.mark.parametrize("headers", [None, HX])
def test_purchase_form_after_an_error_shows_the_hint(
    client: TestClient, headers: dict[str, str] | None
) -> None:
    response = client.post("/purchases", data=EXPENSIVE_PURCHASE | {"date": ""}, headers=headers)

    assert response.status_code == 200
    assert "Bitte ein gültiges Datum angeben." in response.text
    assert SHOWN in response.text
    assert HINT in _text(response.text)


def test_purchase_with_the_hint_is_saved_as_before(client: TestClient) -> None:
    response = client.post("/purchases", data=EXPENSIVE_PURCHASE)

    assert response.status_code == 303
    assert response.headers["location"] == "/positions/1"
    rows = _rows(client.get("/positions/1").text)
    assert any("16,40" in row and "12,40" in row for row in rows)
