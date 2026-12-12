from fastapi.testclient import TestClient
from test_position import _page_with_both_orders, _rows, _text

HX = {"HX-Request": "true"}
AT_130 = {"date": "2026-12-05", "price": "130,00"}


def _post_price(client: TestClient, fields: dict[str, str], *, htmx: bool = True) -> str:
    response = client.post("/positions/1/prices", data=fields, headers=HX if htmx else None)
    assert response.status_code == 200
    return str(response.text)


def test_position_page_has_the_price_form(client: TestClient) -> None:
    page = _page_with_both_orders(client)

    assert 'hx-post="/positions/1/prices"' in page
    assert 'method="post"' in page
    assert 'action="/positions/1/prices"' in page
    assert 'name="date"' in page
    assert 'name="price"' in page
    assert "Kurs speichern" in page


def test_manual_price_shows_as_current_price_with_date_and_origin(client: TestClient) -> None:
    _page_with_both_orders(client)

    fragment = _post_price(client, AT_130)

    assert "<html" not in fragment
    assert "Aktueller Kurs 130,00 € · 05.12.2026 · manuell" in _text(fragment)


def test_fragment_values_orders_and_position_at_the_manual_price(client: TestClient) -> None:
    _page_with_both_orders(client)

    fragment = _post_price(client, AT_130)

    text = _text(fragment)
    assert "Stück 15" in text
    assert "Ø-Einstandskurs 106,80 €" in text
    assert "Einstand 1.602,00 €" in text
    assert "Marktwert 1.950,00 €" in text
    assert "Gewinn 348,00 € · 21,72 %" in text
    assert _rows(fragment)[1:] == [
        "01.08.2025 5 0 120,00 1,00 601,00 650,00 49,00 8,15 Xetra Bearbeiten Löschen",
        "01.02.2025 10 0 100,00 1,00 1.001,00 1.300,00 299,00 29,87 Xetra Bearbeiten Löschen",
    ]


def test_second_price_of_the_same_day_replaces_the_first(client: TestClient) -> None:
    _page_with_both_orders(client)
    _post_price(client, AT_130 | {"price": "125,00"})

    _post_price(client, AT_130)

    text = _text(client.get("/positions/1").text)
    assert "Aktueller Kurs 130,00 € · 05.12.2026 · manuell" in text
    assert "125,00" not in text


def test_without_htmx_the_price_leads_back_to_the_position(client: TestClient) -> None:
    _page_with_both_orders(client)

    response = client.post("/positions/1/prices", data=AT_130)

    assert response.status_code == 303
    assert response.headers["location"] == "/positions/1"
    assert "Marktwert 1.950,00 €" in _text(client.get("/positions/1").text)


def test_invalid_price_is_reported_and_not_saved(client: TestClient) -> None:
    _page_with_both_orders(client)

    fragment = _post_price(client, {"date": "2026-12-09", "price": "0"})

    assert "<html" not in fragment
    assert "Das Datum darf nicht in der Zukunft liegen." in fragment
    assert "Der Kurs muss größer als 0 sein." in fragment
    assert 'value="2026-12-09"' in fragment
    assert "Aktueller Kurs 120,00 € · 01.08.2025 · Order" in _text(fragment)


def test_invalid_price_without_htmx_shows_the_whole_page(client: TestClient) -> None:
    _page_with_both_orders(client)

    page = _post_price(client, {"date": "", "price": "abc"}, htmx=False)

    assert "<html" in page
    assert "Bitte ein gültiges Datum angeben." in page
    assert "Bitte einen Betrag angeben, etwa 100,00." in page


def test_price_of_an_unknown_security_is_not_found(client: TestClient) -> None:
    response = client.post("/positions/7/prices", data=AT_130, headers=HX)

    assert response.status_code == 404
