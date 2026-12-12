from conftest import SALE_FIELDS
from fastapi.testclient import TestClient
from test_position import _page_with_both_orders, _rows, _text

HX = {"HX-Request": "true"}
# A value that does not exist, such as the gain in percent of a purchase sold completely.
DASH = "\N{EN DASH}"


def _post_sale(
    client: TestClient, changes: dict[str, str] | None = None, *, htmx: bool = False
) -> str:
    """Post a sale of security 1; return where it leads, or the body if it was rejected."""
    response = client.post(
        "/positions/1/sales", data=SALE_FIELDS | (changes or {}), headers=HX if htmx else None
    )
    if response.status_code == 303:
        return str(response.headers["location"])
    assert response.status_code == 200
    return str(response.headers.get("HX-Redirect", response.text))


def _page_after_the_sale(client: TestClient) -> str:
    _page_with_both_orders(client)
    price = {"date": "2026-12-05", "price": "130,00"}
    assert client.post("/positions/1/prices", data=price).status_code == 303
    assert _post_sale(client) == "/positions/1"
    return str(client.get("/positions/1").text)


def test_position_page_links_to_the_sale_form(client: TestClient) -> None:
    page = _page_with_both_orders(client)

    assert 'href="/positions/1/sales/new"' in page
    assert "Verkauf erfassen" in page


def test_sale_page_shows_the_form_with_the_stock(client: TestClient) -> None:
    _page_with_both_orders(client)

    response = client.get("/positions/1/sales/new")

    assert response.status_code == 200
    page = response.text
    assert "<html" in page
    assert "Verkauf Welt-ETF 15 Stück im Bestand" in _text(page)
    assert 'method="post"' in page
    assert 'action="/positions/1/sales"' in page
    assert 'hx-post="/positions/1/sales"' in page
    for field in ("date", "quantity", "price", "costs", "venue", "note"):
        assert f'name="{field}"' in page
    for label in ("Datum *", "Stück *", "Verkaufskurs (€) *", "Kosten (€)", "Handelsplatz"):
        assert label in page
    assert 'href="/positions/1"' in page


def test_sale_form_alone_with_htmx(client: TestClient) -> None:
    _page_with_both_orders(client)

    response = client.get("/positions/1/sales/new", headers=HX)

    assert response.status_code == 200
    assert "<html" not in response.text
    assert 'id="sale-form"' in response.text


def test_sale_page_of_unknown_security_is_not_found(client: TestClient) -> None:
    assert client.get("/positions/99/sales/new").status_code == 404
    assert client.post("/positions/99/sales", data=SALE_FIELDS).status_code == 404


def test_saved_sale_leads_to_the_position_with_htmx(client: TestClient) -> None:
    _page_with_both_orders(client)

    assert _post_sale(client, htmx=True) == "/positions/1"


def test_position_after_the_sale_lists_the_sale(client: TestClient) -> None:
    page = _page_after_the_sale(client)

    assert "Verkäufe" in page
    assert (
        "Datum Stück Verkaufskurs (€) Kosten (€) Erlös (€) Einstand FIFO (€) Realisiert (€)"
        " Realisiert (%) Handelsplatz Notiz" in _rows(page)
    )
    assert "01.10.2025 12 140,00 2,00 1.678,00 1.241,40 436,60 35,17 Xetra Teilverkauf" in _rows(
        page
    )


def test_position_after_the_sale_shows_its_key_figures(client: TestClient) -> None:
    text = _text(_page_after_the_sale(client))

    assert "Stück 3" in text
    assert "Ø-Einstandskurs 120,20 €" in text
    assert "Aktueller Kurs 130,00 € · 05.12.2026 · manuell" in text
    assert "Einstand 360,60 €" in text
    assert "Marktwert 390,00 €" in text
    assert "Unrealisierter Gewinn 29,40 € · 8,15 %" in text
    assert "Realisierter Gewinn 436,60 €" in text


def test_purchase_orders_after_the_sale_show_how_many_were_sold(client: TestClient) -> None:
    rows = _rows(_page_after_the_sale(client))

    assert rows[0] == (
        "Datum Stück davon verkauft Kaufkurs (€) Kosten (€) Einstand offen (€) Marktwert (€)"
        " Gewinn (€) Gewinn (%) Handelsplatz Notiz"
    )
    assert rows[1:3] == [
        "01.08.2025 5 2 120,00 1,00 360,60 390,00 29,40 8,15 Xetra Bearbeiten Löschen",
        f"01.02.2025 10 10 100,00 1,00 0,00 0,00 0,00 {DASH} Xetra Bearbeiten Löschen",
    ]


def test_invalid_sale_names_every_field_and_its_reason(client: TestClient) -> None:
    _page_with_both_orders(client)

    page = _post_sale(client, {"quantity": "1,5", "price": "0", "costs": "\N{MINUS SIGN}1,00"})

    assert "<html" in page
    assert "Der Verkauf wurde nicht gespeichert. Bitte die markierten Felder prüfen." in page
    assert "Nur ganze Stück sind erlaubt." in page
    assert "Der Verkaufskurs muss größer als 0 sein." in page
    assert "Die Kosten dürfen nicht negativ sein." in page
    assert page.count('aria-invalid="true"') == 3
    assert 'value="1,5"' in page
    assert "Verkäufe" not in _text(client.get("/positions/1").text)


def test_uncovered_sale_names_the_stock_in_the_form_alone_with_htmx(client: TestClient) -> None:
    _page_with_both_orders(client)

    fragment = _post_sale(client, {"date": "01.03.2025"}, htmx=True)

    assert "<html" not in fragment
    assert 'id="sale-form"' in fragment
    assert "Am 01.03.2025 sind nur 10 Stück im Bestand." in fragment
    assert 'value="01.03.2025"' in fragment
    assert "Stück 15" in _text(client.get("/positions/1").text)


def test_sale_that_uncovers_a_later_sale_names_it(client: TestClient) -> None:
    _page_after_the_sale(client)

    page = _post_sale(client, {"date": "2025-09-01", "quantity": "5"})

    assert "Danach wäre der Verkauf vom 01.10.2025 über 12 Stück nicht mehr gedeckt." in page
    assert "Stück 3" in _text(client.get("/positions/1").text)
