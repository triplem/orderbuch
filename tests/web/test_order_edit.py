from conftest import ORDER_1_FIELDS, SALE_FIELDS
from fastapi.testclient import TestClient
from test_position import _page_with_both_orders, _rows, _text

HX = {"HX-Request": "true"}

# Order 2 as the edit form sends it, corrected to 6 shares (AC-1).
ORDER_2_EDIT = {
    "security_id": "1",
    "date": "2025-08-01",
    "quantity": "6",
    "price": "120,00",
    "costs": "1,00",
    "venue": "Xetra",
    "note": "",
}

INVALID = {"date": "01.01.2030", "quantity": "0,5", "price": "0", "costs": "\N{MINUS SIGN}1,00"}

MESSAGES = [
    "Die Order wurde nicht geändert. Bitte die markierten Felder prüfen.",
    "Das Datum darf nicht in der Zukunft liegen.",
    "Nur ganze Stück sind erlaubt.",
    "Der Kaufkurs muss größer als 0 sein.",
    "Die Kosten dürfen nicht negativ sein.",
]


def _with_price_130(client: TestClient) -> None:
    _page_with_both_orders(client)
    data = {"date": "2026-12-05", "price": "130,00"}
    assert client.post("/positions/1/prices", data=data).status_code == 303


def _edit(
    client: TestClient, order_id: int, changes: dict[str, str] | None = None, *, htmx: bool = False
) -> str:
    """Post the edit form and return the location it leads to, or the body if it was rejected."""
    response = client.post(
        f"/orders/{order_id}/edit",
        data=ORDER_2_EDIT | (changes or {}),
        headers=HX if htmx else None,
    )
    if response.status_code == 303:
        return str(response.headers["location"])
    assert response.status_code == 200
    return str(response.headers.get("HX-Redirect", response.text))


def test_edit_page_shows_the_filled_form(client: TestClient) -> None:
    _page_with_both_orders(client)

    response = client.get("/orders/2/edit")

    assert response.status_code == 200
    page = response.text
    assert "<html" in page
    assert "Order vom 01.08.2025 bearbeiten" in page
    assert '<form id="order-form"' in page
    assert 'method="post"' in page
    assert 'action="/orders/2/edit"' in page
    assert 'hx-post="/orders/2/edit"' in page
    assert '<option value="1" selected>Welt-ETF (IE00B4L5Y983)</option>' in page
    assert "Neues Wertpapier" not in page
    assert 'name="isin"' not in page
    assert 'name="date" type="text" value="01.08.2025"' in page
    assert 'name="quantity" type="text" value="5"' in page
    assert 'name="price" type="text" value="120,00"' in page
    assert 'name="costs" type="text" value="1,00"' in page
    assert 'name="venue" type="text" value="Xetra"' in page
    assert 'name="note" type="text" value=""' in page
    assert "Speichern" in page
    assert 'href="/positions/1">Abbrechen</a>' in page


def test_edit_page_with_htmx_is_only_the_form(client: TestClient) -> None:
    _page_with_both_orders(client)

    response = client.get("/orders/2/edit", headers=HX)

    assert response.status_code == 200
    assert "<html" not in response.text
    assert '<form id="order-form"' in response.text


def test_edit_of_unknown_order_is_404(client: TestClient) -> None:
    _page_with_both_orders(client)

    assert client.get("/orders/99/edit").status_code == 404
    assert client.post("/orders/99/edit", data=ORDER_2_EDIT).status_code == 404
    assert client.post("/orders/99/edit", data=ORDER_2_EDIT | INVALID).status_code == 404


def test_corrected_quantity_revalues_order_and_position(client: TestClient) -> None:
    _with_price_130(client)

    location = _edit(client, 2)

    assert location == "/positions/1"
    page = client.get(location).text
    text = _text(page)
    assert "Stück 16" in text
    assert "Ø-Einstandskurs 107,63 €" in text
    assert "Einstand 1.722,00 €" in text
    assert "Marktwert 2.080,00 €" in text
    assert "Gewinn 358,00 € · 20,79 %" in text
    assert _rows(page)[1].startswith("01.08.2025 6 0 120,00 1,00 721,00 780,00 59,00")


def test_correction_with_htmx_redirects_to_the_position(client: TestClient) -> None:
    _page_with_both_orders(client)

    assert _edit(client, 2, htmx=True) == "/positions/1"
    assert "Stück 16" in _text(client.get("/positions/1").text)


def test_invalid_correction_returns_form_fragment_with_messages(client: TestClient) -> None:
    _page_with_both_orders(client)

    body = _edit(client, 2, INVALID, htmx=True)

    assert "<html" not in body
    assert '<form id="order-form"' in body
    for message in MESSAGES:
        assert message in body
    assert 'value="0,5"' in body
    assert 'value="01.01.2030"' in body
    assert "Stück 15" in _text(client.get("/positions/1").text)


def test_invalid_correction_without_htmx_returns_whole_page(client: TestClient) -> None:
    _page_with_both_orders(client)

    body = _edit(client, 2, INVALID)

    assert "<html" in body
    assert "Order vom 01.08.2025 bearbeiten" in body
    for message in MESSAGES:
        assert message in body
    assert "Stück 15" in _text(client.get("/positions/1").text)


def test_order_moved_to_another_security_changes_both_positions(client: TestClient) -> None:
    _with_price_130(client)
    aktie = ORDER_1_FIELDS | {"name": "Beispiel-Aktie", "type": "STOCK", "isin": "DE0007164600"}
    assert client.post("/purchases", data=aktie | {"price": "45,00"}).status_code == 303

    location = _edit(client, 2, {"security_id": "2", "quantity": "5"})

    assert location == "/positions/2"
    first = client.get("/positions/1").text
    second = client.get(location).text
    assert "01.08.2025" not in first
    assert "Stück 10" in _text(first)
    assert "Einstand 1.001,00 €" in _text(first)
    assert "01.08.2025" in second
    assert "Stück 15" in _text(second)
    assert "Einstand 1.052,00 €" in _text(second)
    depot = _text(client.get("/").text)
    assert "Summe 2.053,00" in depot


def test_position_has_an_edit_link_per_order(client: TestClient) -> None:
    page = _page_with_both_orders(client)

    assert '<a href="/orders/2/edit">Bearbeiten</a>' in page
    assert '<a href="/orders/1/edit">Bearbeiten</a>' in page


UNCOVERED = "Danach wäre der Verkauf vom 01.10.2025 über 12 Stück nicht mehr gedeckt."


def _with_the_sale(client: TestClient) -> None:
    _page_with_both_orders(client)
    assert client.post("/positions/1/sales", data=SALE_FIELDS).status_code == 303


def test_correction_that_uncovers_the_sale_shows_the_message_in_the_form(
    client: TestClient,
) -> None:
    _with_the_sale(client)

    body = _edit(client, 2, {"quantity": "1"}, htmx=True)

    assert "<html" not in body
    assert '<form id="order-form"' in body
    assert "Die Order wurde nicht geändert." in body
    assert UNCOVERED in body
    assert 'value="1"' in body
    assert "Stück 3" in _text(client.get("/positions/1").text)


def test_moving_an_order_that_uncovers_the_sale_shows_the_message_on_the_page(
    client: TestClient,
) -> None:
    _with_the_sale(client)
    aktie = ORDER_1_FIELDS | {"name": "Beispiel-Aktie", "type": "STOCK", "isin": "DE0007164600"}
    assert client.post("/purchases", data=aktie).status_code == 303

    body = _edit(client, 2, {"security_id": "2", "quantity": "5"})

    assert "<html" in body
    assert "Order vom 01.08.2025 bearbeiten" in body
    assert UNCOVERED in body
    assert "Stück 3" in _text(client.get("/positions/1").text)
    assert "Stück 10" in _text(client.get("/positions/2").text)


def test_a_sale_has_no_edit_form(client: TestClient) -> None:
    _with_the_sale(client)

    assert client.get("/orders/3/edit").status_code == 404
    assert client.post("/orders/3/edit", data=ORDER_2_EDIT).status_code == 404
