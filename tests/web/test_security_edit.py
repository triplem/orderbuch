from conftest import ORDER_1_FIELDS
from fastapi.testclient import TestClient
from test_position import _page_with_both_orders, _rows, _text

HX = {"HX-Request": "true"}

CORRECTED = {"name": "Welt-ETF Acc", "type": "STOCK", "isin": "de0005140008"}

# The second security of wireframe 3b, whose ISIN the first one must not take.
STOCK_FIELDS = ORDER_1_FIELDS | {
    "name": "Beispiel-Aktie",
    "type": "STOCK",
    "isin": "US0378331005",
    "price": "45,00",
}

INVALID = {"name": " ", "type": "ETF", "isin": "US0378331005"}

MESSAGES = [
    "Das Wertpapier wurde nicht geändert. Bitte die markierten Felder prüfen.",
    "Bitte einen Namen angeben.",
    "Diese ISIN gehört schon zu „Beispiel-Aktie“.",
]


def _with_second_security(client: TestClient) -> None:
    _page_with_both_orders(client)
    assert client.post("/purchases", data=STOCK_FIELDS).status_code == 303


def _edit(client: TestClient, fields: dict[str, str], *, htmx: bool = False) -> str:
    """Post the edit form and return the location it leads to, or the body if it was rejected."""
    response = client.post("/securities/1/edit", data=fields, headers=HX if htmx else None)
    if response.status_code == 303:
        return str(response.headers["location"])
    assert response.status_code == 200
    return str(response.headers.get("HX-Redirect", response.text))


def test_edit_page_shows_the_filled_form(client: TestClient) -> None:
    _page_with_both_orders(client)

    response = client.get("/securities/1/edit")

    assert response.status_code == 200
    page = response.text
    assert "<html" in page
    assert "<h1>Wertpapier bearbeiten</h1>" in page
    assert '<form id="security-form"' in page
    assert 'method="post"' in page
    assert 'action="/securities/1/edit"' in page
    assert 'hx-post="/securities/1/edit"' in page
    assert 'name="name" type="text" value="Welt-ETF"' in page
    assert '<option value="ETF" selected>ETF</option>' in page
    assert '<option value="STOCK">Aktie</option>' in page
    assert 'name="isin" type="text" value="IE00B4L5Y983"' in page
    assert "Speichern" in page
    assert 'href="/positions/1">Abbrechen</a>' in page
    assert "nicht geändert" not in page


def test_edit_page_with_htmx_is_only_the_form(client: TestClient) -> None:
    _page_with_both_orders(client)

    response = client.get("/securities/1/edit", headers=HX)

    assert response.status_code == 200
    assert "<html" not in response.text
    assert '<form id="security-form"' in response.text


def test_edit_of_unknown_security_is_404(client: TestClient) -> None:
    _page_with_both_orders(client)

    assert client.get("/securities/99/edit").status_code == 404
    assert client.post("/securities/99/edit", data=CORRECTED).status_code == 404
    assert client.post("/securities/99/edit", data=INVALID).status_code == 404


def test_corrected_security_shows_everywhere_and_keeps_its_orders(client: TestClient) -> None:
    _page_with_both_orders(client)

    location = _edit(client, CORRECTED)

    assert location == "/positions/1"
    position = client.get(location).text
    assert "Welt-ETF Acc" in position
    assert "DE0005140008" in position
    assert '<span class="tag">Aktie</span>' in position
    assert "Stück 15" in _text(position)
    assert len(_rows(position)) == 3
    depot = client.get("/").text
    assert "Welt-ETF Acc" in depot
    assert "IE00B4L5Y983" not in depot
    purchase = client.get("/purchases/new").text
    assert '<option value="1">Welt-ETF Acc (DE0005140008)</option>' in purchase


def test_correction_with_htmx_redirects_to_the_position(client: TestClient) -> None:
    _page_with_both_orders(client)

    assert _edit(client, CORRECTED, htmx=True) == "/positions/1"
    assert "Welt-ETF Acc" in client.get("/positions/1").text


def test_saving_the_security_unchanged_is_no_error(client: TestClient) -> None:
    _with_second_security(client)

    fields = {"name": "Welt-ETF", "type": "ETF", "isin": "IE00B4L5Y983"}
    assert _edit(client, fields) == "/positions/1"


def test_invalid_correction_returns_form_fragment_with_messages(client: TestClient) -> None:
    _with_second_security(client)

    body = _edit(client, INVALID, htmx=True)

    assert "<html" not in body
    assert '<form id="security-form"' in body
    for message in MESSAGES:
        assert message in body
    assert 'name="isin" type="text" value="US0378331005" class="err"' in body
    assert "Welt-ETF" in client.get("/positions/1").text


def test_invalid_correction_without_htmx_returns_whole_page(client: TestClient) -> None:
    _with_second_security(client)

    body = _edit(client, INVALID | {"isin": "IE00B4L5Y98X"})

    assert "<html" in body
    assert "<h1>Wertpapier bearbeiten</h1>" in body
    assert "Ungültige ISIN: Prüfziffer stimmt nicht." in body
    assert "Bitte einen Namen angeben." in body
    assert "IE00B4L5Y983" in client.get("/positions/1").text


def test_position_links_to_the_security_edit(client: TestClient) -> None:
    page = _page_with_both_orders(client)

    assert '<a href="/securities/1/edit">Wertpapier bearbeiten</a>' in page


def test_edit_page_shows_the_field_wkn(client: TestClient) -> None:
    _page_with_both_orders(client)

    page = client.get("/securities/1/edit").text

    assert '<label for="wkn">WKN</label>' in page
    assert 'name="wkn" type="text" value=""' in page


def test_corrected_wkn_is_stored_in_capitals_and_shown_again(client: TestClient) -> None:
    _page_with_both_orders(client)

    assert _edit(client, CORRECTED | {"wkn": "a0rpwh"}) == "/positions/1"

    assert 'name="wkn" type="text" value="A0RPWH"' in client.get("/securities/1/edit").text


def test_emptied_wkn_removes_it(client: TestClient) -> None:
    _page_with_both_orders(client)
    assert _edit(client, CORRECTED | {"wkn": "A0RPWH"}) == "/positions/1"

    assert _edit(client, CORRECTED | {"wkn": ""}) == "/positions/1"

    assert 'name="wkn" type="text" value=""' in client.get("/securities/1/edit").text


def test_wkn_of_another_security_is_rejected(client: TestClient) -> None:
    _with_second_security(client)
    stock = {"name": "Beispiel-Aktie", "type": "STOCK", "isin": "US0378331005", "wkn": "865985"}
    assert client.post("/securities/2/edit", data=stock).status_code == 303

    body = _edit(client, CORRECTED | {"wkn": "865985"}, htmx=True)

    assert "Diese WKN gehört schon zu „Beispiel-Aktie“." in body
    assert 'name="wkn" type="text" value="865985" class="err"' in body
    assert "Welt-ETF Acc" not in client.get("/positions/1").text


def test_invalid_wkn_is_named_in_the_form(client: TestClient) -> None:
    _page_with_both_orders(client)

    body = _edit(client, CORRECTED | {"wkn": "A0RP"}, htmx=True)

    assert "Ungültige WKN: sechs Buchstaben oder Ziffern." in body


def test_purchase_form_has_no_field_wkn(client: TestClient) -> None:
    assert 'name="wkn"' not in client.get("/purchases/new").text
