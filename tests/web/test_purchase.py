import re

from conftest import ORDER_1_FIELDS
from fastapi.testclient import TestClient

HX = {"HX-Request": "true"}

NEW_PURCHASE = ORDER_1_FIELDS | {"note": "Sparplan <b>Start</b>"}


def _post(client: TestClient, changes: dict[str, str] | None = None, *, htmx: bool = False) -> str:
    """Post a purchase and return the location it leads to, or the body if it was rejected."""
    response = client.post(
        "/purchases", data=NEW_PURCHASE | (changes or {}), headers=HX if htmx else None
    )
    if response.status_code == 303:
        return str(response.headers["location"])
    assert response.status_code == 200
    return str(response.headers.get("HX-Redirect", response.text))


def test_purchase_page_shows_the_form(client: TestClient) -> None:
    response = client.get("/purchases/new")

    assert response.status_code == 200
    page = response.text
    assert "Kauf erfassen" in page
    assert 'hx-post="/purchases"' in page
    assert 'method="post"' in page
    assert 'action="/purchases"' in page
    assert 'hx-get="/purchases/new/security-fields"' in page
    assert 'hx-target="#security-fields"' in page
    for field in ("security_id", "name", "type", "isin", "date", "quantity", "price", "costs"):
        assert f'name="{field}"' in page
    assert 'name="venue"' in page
    assert 'name="note"' in page
    assert "Neues Wertpapier" in page
    assert "/static/htmx.min.js" in page


def test_quantity_hints_at_whole_shares_and_no_attribute_is_escaped(client: TestClient) -> None:
    page = client.get("/purchases/new").text

    quantity = re.search(r'<input id="quantity"[^>]*>', page)
    assert quantity is not None
    assert 'inputmode="numeric"' in quantity.group(0)
    assert 'placeholder="ganze Zahl"' in quantity.group(0)
    assert "&#34;" not in page


def test_new_security_fragment_has_name_type_isin(client: TestClient) -> None:
    response = client.get("/purchases/new/security-fields", headers=HX)

    assert response.status_code == 200
    fragment = response.text
    assert "<html" not in fragment
    for field in ("name", "type", "isin"):
        assert f'name="{field}"' in fragment
    assert 'value="ETF"' in fragment
    assert 'value="STOCK"' in fragment


def test_new_security_fragment_is_empty_for_a_known_security(client: TestClient) -> None:
    response = client.get("/purchases/new/security-fields", params={"security_id": "1"}, headers=HX)

    assert response.status_code == 200
    assert 'name="isin"' not in response.text


def test_static_htmx_is_served(client: TestClient) -> None:
    response = client.get("/static/htmx.min.js")
    assert response.status_code == 200
    assert "htmx" in response.text


def test_purchase_of_new_security_redirects_htmx_to_position(client: TestClient) -> None:
    response = client.post("/purchases", data=NEW_PURCHASE, headers=HX)

    assert response.status_code == 200
    assert response.headers["HX-Redirect"] == "/positions/1"


def test_purchase_without_htmx_redirects_with_303(client: TestClient) -> None:
    response = client.post("/purchases", data=NEW_PURCHASE)

    assert response.status_code == 303
    assert response.headers["location"] == "/positions/1"


def test_position_shows_the_order_with_its_cost(client: TestClient) -> None:
    location = _post(client)

    page = client.get(location).text

    assert "Welt-ETF" in page
    assert "IE00B4L5Y983" in page
    assert "01.02.2025" in page
    assert "100,00" in page
    assert "1.001,00" in page
    assert "Xetra" in page
    assert "Sparplan &lt;b&gt;Start&lt;/b&gt;" in page


def test_unknown_position_is_404(client: TestClient) -> None:
    assert client.get("/positions/99").status_code == 404


def test_security_is_selectable_at_the_next_purchase(client: TestClient) -> None:
    _post(client)

    page = client.get("/purchases/new").text

    assert '<option value="1"' in page
    assert "Welt-ETF (IE00B4L5Y983)" in page


def test_second_purchase_of_the_selected_security(client: TestClient) -> None:
    _post(client)

    location = _post(
        client,
        {
            "security_id": "1",
            "name": "",
            "isin": "",
            "date": "2025-08-01",
            "quantity": "5",
            "price": "120",
        },
    )

    assert location == "/positions/1"
    page = client.get(location).text
    assert "601,00" in page
    assert "1.001,00" in page


INVALID = {
    "isin": "IE00B4L5Y98X",
    "date": "01.01.2030",
    "quantity": "0,5",
    "price": "0",
    "costs": "-1,00",
}

MESSAGES = [
    "Der Kauf wurde nicht gespeichert. Bitte die markierten Felder prüfen.",
    "Ungültige ISIN: Prüfziffer stimmt nicht.",
    "Das Datum darf nicht in der Zukunft liegen.",
    "Nur ganze Stück sind erlaubt.",
    "Der Kaufkurs muss größer als 0 sein.",
    "Die Kosten dürfen nicht negativ sein.",
]


def test_invalid_purchase_returns_form_fragment_with_messages(client: TestClient) -> None:
    body = _post(client, INVALID, htmx=True)

    assert "<html" not in body
    assert "<form" in body
    assert '<form id="purchase-form"' in body
    assert '<div id="security-fields">' in body
    for message in MESSAGES:
        assert message in body
    assert 'value="IE00B4L5Y98X"' in body
    assert 'value="0,5"' in body
    assert client.get("/purchases/new/security-fields").status_code == 200
    assert '<option value="1"' not in client.get("/purchases/new").text


def test_invalid_purchase_without_htmx_returns_whole_page(client: TestClient) -> None:
    body = _post(client, INVALID)

    assert "<html" in body
    for message in MESSAGES:
        assert message in body
    assert client.get("/positions/1").status_code == 404


def test_fraction_of_a_share_is_rejected_and_nothing_saved(client: TestClient) -> None:
    body = _post(client, {"quantity": "0,5"}, htmx=True)

    assert "Nur ganze Stück sind erlaubt." in body
    assert client.get("/positions/1").status_code == 404


def test_rejected_known_security_stays_selected(client: TestClient) -> None:
    _post(client)

    body = _post(client, {"security_id": "1", "quantity": "0"}, htmx=True)

    assert "Die Stückzahl muss größer als 0 sein." in body
    assert '<option value="1" selected' in body
    assert 'name="isin"' not in body
