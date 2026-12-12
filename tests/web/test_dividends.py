from conftest import SALE_FIELDS
from fastapi.testclient import TestClient
from test_position import _page_with_both_orders, _rows, _text

HX = {"HX-Request": "true"}

# The dividends of the intent, net (AC-3).
JUNE = {"date": "2025-06-15", "amount": "8,50", "note": "Halbjahr"}
DECEMBER = {"date": "15.12.2025", "amount": "2,10", "note": ""}


def _post_dividend(client: TestClient, fields: dict[str, str], *, htmx: bool = False) -> str:
    """Post a dividend of security 1; return where it leads, or the body if it was rejected."""
    response = client.post("/positions/1/dividends", data=fields, headers=HX if htmx else None)
    if response.status_code == 303:
        return str(response.headers["location"])
    assert response.status_code == 200
    return str(response.headers.get("HX-Redirect", response.text))


def _page_with_both_dividends(client: TestClient) -> str:
    """The position at the end of ext-0004 with both dividends of the intent."""
    _page_with_both_orders(client)
    price = {"date": "2026-12-05", "price": "130,00"}
    assert client.post("/positions/1/prices", data=price).status_code == 303
    assert client.post("/positions/1/sales", data=SALE_FIELDS).status_code == 303
    assert _post_dividend(client, JUNE) == "/positions/1"
    assert _post_dividend(client, DECEMBER) == "/positions/1"
    return str(client.get("/positions/1").text)


def test_position_page_links_to_the_dividend_form(client: TestClient) -> None:
    page = _page_with_both_orders(client)

    assert 'href="/positions/1/dividends/new"' in page
    assert "Dividende erfassen" in page


def test_position_without_dividends_says_so(client: TestClient) -> None:
    text = _text(_page_with_both_orders(client))

    assert "Dividenden Noch keine Dividenden erfasst." in text
    assert "Dividenden 0,00 €" in text


def test_dividend_page_shows_the_form_of_wireframe_2(client: TestClient) -> None:
    _page_with_both_orders(client)

    response = client.get("/positions/1/dividends/new")

    assert response.status_code == 200
    page = response.text
    assert "<html" in page
    assert "Dividende Welt-ETF" in _text(page)
    assert 'method="post"' in page
    assert 'action="/positions/1/dividends"' in page
    assert 'hx-post="/positions/1/dividends"' in page
    for field in ("date", "amount", "note"):
        assert f'name="{field}"' in page
    for label in ("Datum *", "Betrag netto (€) *", "Notiz", "Speichern", "Abbrechen"):
        assert label in page
    assert 'href="/positions/1"' in page


def test_dividend_form_alone_with_htmx(client: TestClient) -> None:
    _page_with_both_orders(client)

    response = client.get("/positions/1/dividends/new", headers=HX)

    assert response.status_code == 200
    assert "<html" not in response.text
    assert 'id="dividend-form"' in response.text


def test_dividend_page_of_unknown_security_is_not_found(client: TestClient) -> None:
    assert client.get("/positions/99/dividends/new").status_code == 404
    assert client.post("/positions/99/dividends", data=JUNE).status_code == 404


def test_saved_dividend_leads_to_the_position_with_htmx(client: TestClient) -> None:
    _page_with_both_orders(client)

    assert _post_dividend(client, JUNE, htmx=True) == "/positions/1"


def test_position_lists_the_dividends_newest_first(client: TestClient) -> None:
    page = _page_with_both_dividends(client)

    rows = _rows(page)
    header = rows.index("Datum Betrag netto (€) Notiz")
    assert rows[header + 1].startswith("15.12.2025 2,10")
    assert rows[header + 2].startswith("15.06.2025 8,50 Halbjahr")
    assert "Noch keine Dividenden erfasst." not in page


def test_position_shows_dividends_and_total_gain_of_wireframe_1(client: TestClient) -> None:
    text = _text(_page_with_both_dividends(client))

    assert "Stück 3" in text
    assert "Unrealisierter Gewinn 29,40 € · 8,15 %" in text
    assert "Realisierter Gewinn 436,60 €" in text
    assert "Dividenden 10,60 €" in text
    assert "Einstand aller Käufe 1.602,00 €" in text
    assert "Gesamtgewinn 476,60 € · 29,75 %" in text


def test_invalid_dividend_names_every_field_as_in_wireframe_2b(client: TestClient) -> None:
    _page_with_both_orders(client)

    page = _post_dividend(client, {"date": "01.01.2030", "amount": "0", "note": "x"})

    assert "<html" in page
    assert "Die Dividende wurde nicht gespeichert. Bitte die markierten Felder prüfen." in page
    assert "Das Datum darf nicht in der Zukunft liegen." in page
    assert "Der Betrag muss größer als 0 sein." in page
    assert page.count('aria-invalid="true"') == 2
    assert 'value="01.01.2030"' in page
    assert "Noch keine Dividenden erfasst." in client.get("/positions/1").text


def test_invalid_amount_returns_the_form_alone_with_htmx(client: TestClient) -> None:
    _page_with_both_orders(client)

    fragment = _post_dividend(client, JUNE | {"amount": "abc"}, htmx=True)

    assert "<html" not in fragment
    assert 'id="dividend-form"' in fragment
    assert "Bitte einen Betrag angeben, etwa 100,00." in fragment
    assert 'value="abc"' in fragment


def test_deleting_the_only_order_of_a_security_with_dividends_shows_the_message(
    client: TestClient,
) -> None:
    _page_with_both_orders(client)
    assert client.post("/orders/2/delete").status_code == 303
    assert _post_dividend(client, JUNE) == "/positions/1"

    response = client.post("/orders/1/delete")

    assert response.status_code == 200
    assert (
        "Die Order vom 01.02.2025 wurde nicht gelöscht: "
        "Zuerst die Dividenden dieses Wertpapiers löschen." in _text(response.text)
    )
    assert "01.02.2025" in _text(client.get("/positions/1").text)


# The dividend of December as the edit form sends it, corrected to 3,10 (AC-4).
DECEMBER_EDIT = {"date": "2025-12-15", "amount": "3,10", "note": ""}


def _edit_dividend(
    client: TestClient, dividend_id: int, fields: dict[str, str], *, htmx: bool = False
) -> str:
    """Post the edit form; return where it leads, or the body if it was rejected."""
    response = client.post(
        f"/dividends/{dividend_id}/edit", data=fields, headers=HX if htmx else None
    )
    if response.status_code == 303:
        return str(response.headers["location"])
    assert response.status_code == 200
    return str(response.headers.get("HX-Redirect", response.text))


def _delete_dividend(client: TestClient, dividend_id: int, *, htmx: bool = False) -> str:
    """Delete a dividend and return the location the page leads to."""
    response = client.post(f"/dividends/{dividend_id}/delete", headers=HX if htmx else None)
    if htmx:
        assert response.status_code == 200
        return str(response.headers["HX-Redirect"])
    assert response.status_code == 303
    return str(response.headers["location"])


def test_each_dividend_has_an_edit_link_and_a_delete_button_that_asks_first(
    client: TestClient,
) -> None:
    page = _page_with_both_dividends(client)

    assert 'href="/dividends/1/edit"' in page
    assert 'href="/dividends/2/edit"' in page
    assert 'method="post" action="/dividends/1/delete"' in page
    assert 'hx-post="/dividends/1/delete"' in page
    assert 'hx-confirm="Dividende vom 15.06.2025 über 8,50 € löschen?"' in page
    assert 'hx-confirm="Dividende vom 15.12.2025 über 2,10 € löschen?"' in page
    rows = _rows(page)
    header = rows.index("Datum Betrag netto (€) Notiz")
    assert rows[header + 1] == "15.12.2025 2,10 Bearbeiten Löschen"
    assert rows[header + 2] == "15.06.2025 8,50 Halbjahr Bearbeiten Löschen"


def test_edit_page_shows_the_filled_form_of_wireframe_2(client: TestClient) -> None:
    _page_with_both_dividends(client)

    response = client.get("/dividends/1/edit")

    assert response.status_code == 200
    page = response.text
    assert "<html" in page
    assert "Dividende Welt-ETF" in _text(page)
    assert 'id="dividend-form"' in page
    assert 'action="/dividends/1/edit"' in page
    assert 'hx-post="/dividends/1/edit"' in page
    assert 'value="2025-06-15"' in page
    assert 'value="8,50"' in page
    assert 'value="Halbjahr"' in page
    assert 'href="/positions/1"' in page


def test_edit_form_alone_with_htmx(client: TestClient) -> None:
    _page_with_both_dividends(client)

    response = client.get("/dividends/2/edit", headers=HX)

    assert response.status_code == 200
    assert "<html" not in response.text
    assert 'id="dividend-form"' in response.text
    assert 'value="2,10"' in response.text


def test_corrected_dividend_revalues_the_position_as_in_ac_4(client: TestClient) -> None:
    _page_with_both_dividends(client)

    location = _edit_dividend(client, 2, DECEMBER_EDIT)

    assert location == "/positions/1"
    text = _text(client.get(location).text)
    assert "15.12.2025 3,10" in text
    assert "Dividenden 11,60 €" in text
    assert "Gesamtgewinn 477,60 € · 29,81 %" in text


def test_corrected_dividend_leads_to_the_position_with_htmx(client: TestClient) -> None:
    _page_with_both_dividends(client)

    assert _edit_dividend(client, 2, DECEMBER_EDIT, htmx=True) == "/positions/1"


def test_invalid_correction_names_the_field_and_changes_nothing(client: TestClient) -> None:
    _page_with_both_dividends(client)

    fragment = _edit_dividend(client, 2, DECEMBER_EDIT | {"amount": "0"}, htmx=True)

    assert "<html" not in fragment
    assert 'id="dividend-form"' in fragment
    assert "Die Dividende wurde nicht gespeichert. Bitte die markierten Felder prüfen." in fragment
    assert "Der Betrag muss größer als 0 sein." in fragment
    assert 'action="/dividends/2/edit"' in fragment
    assert "Dividenden 10,60 €" in _text(client.get("/positions/1").text)


def test_deleting_the_june_dividend_revalues_the_position_as_in_ac_5(client: TestClient) -> None:
    _page_with_both_dividends(client)

    location = _delete_dividend(client, 1)

    assert location == "/positions/1"
    page = client.get(location).text
    text = _text(page)
    assert "15.06.2025" not in text
    assert "Dividenden 2,10 €" in text
    assert "Gesamtgewinn 468,10 € · 29,22 %" in text


def test_delete_with_htmx_redirects_to_the_position(client: TestClient) -> None:
    _page_with_both_dividends(client)

    assert _delete_dividend(client, 1, htmx=True) == "/positions/1"
    assert "Dividenden 2,10 €" in _text(client.get("/positions/1").text)


def test_unknown_dividend_is_not_found(client: TestClient) -> None:
    _page_with_both_dividends(client)

    assert client.get("/dividends/99/edit").status_code == 404
    assert client.post("/dividends/99/edit", data=DECEMBER_EDIT).status_code == 404
    assert client.post("/dividends/99/edit", data={"amount": "abc"}).status_code == 404
    assert client.post("/dividends/99/delete").status_code == 404
    assert "Dividenden 10,60 €" in _text(client.get("/positions/1").text)
