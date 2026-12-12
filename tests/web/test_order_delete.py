from conftest import SALE_FIELDS
from fastapi.testclient import TestClient
from test_depot import STOCK_FIELDS
from test_position import _page_with_both_orders, _rows, _text
from test_prices import AT_130

HX = {"HX-Request": "true"}


def _delete(client: TestClient, order_id: int, *, htmx: bool = False) -> str:
    """Delete an order and return the location the page leads to."""
    response = client.post(f"/orders/{order_id}/delete", headers=HX if htmx else None)
    if htmx:
        assert response.status_code == 200
        return str(response.headers["HX-Redirect"])
    assert response.status_code == 303
    return str(response.headers["location"])


def test_each_order_has_a_delete_button_that_asks_first(client: TestClient) -> None:
    page = _page_with_both_orders(client)

    assert 'method="post" action="/orders/2/delete"' in page
    assert 'hx-post="/orders/2/delete"' in page
    assert 'hx-confirm="Order vom 01.08.2025 über 5 Stück Welt-ETF löschen?"' in page
    assert 'hx-confirm="Order vom 01.02.2025 über 10 Stück Welt-ETF löschen?"' in page
    assert ">Löschen</button>" in page


def test_deleting_order_2_revalues_the_position(client: TestClient) -> None:
    _page_with_both_orders(client)
    assert client.post("/positions/1/prices", data=AT_130).status_code == 303

    location = _delete(client, 2)

    assert location == "/positions/1"
    page = client.get(location).text
    text = _text(page)
    assert "Stück 10" in text
    assert "Einstand 1.001,00 €" in text
    assert "Marktwert 1.300,00 €" in text
    assert "Gewinn 299,00 € · 29,87 %" in text
    assert "01.08.2025" not in page
    assert len(_rows(page)) == 2


def test_delete_with_htmx_redirects_to_the_position(client: TestClient) -> None:
    _page_with_both_orders(client)

    assert _delete(client, 2, htmx=True) == "/positions/1"
    assert "Stück 10" in _text(client.get("/positions/1").text)


def _delete_the_only_order(client: TestClient, *, htmx: bool) -> str:
    _page_with_both_orders(client)
    assert client.post("/purchases", data=STOCK_FIELDS).status_code == 303
    return _delete(client, 3, htmx=htmx)


def test_deleting_the_only_order_leads_to_the_depot_without_the_position(
    client: TestClient,
) -> None:
    assert _delete_the_only_order(client, htmx=False) == "/"

    depot = client.get("/").text
    assert "Beispiel-Aktie" not in depot
    assert "Welt-ETF" in depot
    assert "Summe 1.602,00" in _text(depot)
    form = client.get("/purchases/new").text
    assert '<option value="2">Beispiel-Aktie (DE0007164600)</option>' in form


def test_deleting_the_only_order_with_htmx_redirects_to_the_depot(client: TestClient) -> None:
    assert _delete_the_only_order(client, htmx=True) == "/"
    assert "Beispiel-Aktie" not in client.get("/").text


def test_position_without_orders_leads_to_the_depot(client: TestClient) -> None:
    _delete_the_only_order(client, htmx=False)

    response = client.get("/positions/2")
    assert response.status_code == 303
    assert response.headers["location"] == "/"

    response = client.get("/positions/2", headers=HX)
    assert response.status_code == 200
    assert response.headers["HX-Redirect"] == "/"


def test_delete_of_unknown_order_is_404(client: TestClient) -> None:
    _page_with_both_orders(client)

    assert client.post("/orders/99/delete").status_code == 404
    assert client.post("/orders/99/delete", headers=HX).status_code == 404
    assert "Stück 15" in _text(client.get("/positions/1").text)


def test_position_of_unknown_security_is_still_404(client: TestClient) -> None:
    assert client.get("/positions/99").status_code == 404


# Wireframe 3: the delete is refused on the position page.
REFUSED = (
    "Die Order vom 01.08.2025 wurde nicht gelöscht: "
    "Danach wäre der Verkauf vom 01.10.2025 über 12 Stück nicht mehr gedeckt."
)


def _with_the_sale(client: TestClient) -> None:
    _page_with_both_orders(client)
    assert client.post("/positions/1/sales", data=SALE_FIELDS).status_code == 303


def test_delete_that_uncovers_the_sale_shows_the_message_on_the_position(
    client: TestClient,
) -> None:
    _with_the_sale(client)

    response = client.post("/orders/2/delete")

    assert response.status_code == 200
    assert "<html" in response.text
    assert REFUSED in _text(response.text)
    assert "Stück 3" in _text(response.text)
    assert "01.08.2025" in _text(client.get("/positions/1").text)


def test_refused_delete_with_htmx_swaps_the_position_body(client: TestClient) -> None:
    page = _page_with_both_orders(client)
    assert 'hx-target="#position-body"' in page
    assert client.post("/positions/1/sales", data=SALE_FIELDS).status_code == 303

    response = client.post("/orders/2/delete", headers=HX)

    assert response.status_code == 200
    assert "HX-Redirect" not in response.headers
    assert "<html" not in response.text
    assert '<div id="position-body">' in response.text
    assert REFUSED in _text(response.text)


def test_a_sale_cannot_be_deleted(client: TestClient) -> None:
    _with_the_sale(client)

    assert client.post("/orders/3/delete").status_code == 404
    assert "Verkäufe" in client.get("/positions/1").text
