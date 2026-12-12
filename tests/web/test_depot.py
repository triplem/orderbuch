import re

from conftest import ORDER_1_FIELDS
from fastapi.testclient import TestClient
from test_position import ORDER_2_FIELDS, _text
from test_prices import AT_130

MINUS = "\N{MINUS SIGN}"

# The second position of the wireframe, valued at its order price.
STOCK_FIELDS = ORDER_1_FIELDS | {
    "name": "Beispiel-Aktie",
    "type": "STOCK",
    "isin": "DE0007164600",
    "date": "2025-03-01",
    "quantity": "20",
    "price": "45,00",
    "costs": "100,00",
}


def _rows(html: str) -> list[str]:
    """The text of every row, including the sum row with its class."""
    return [_text(row) for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.DOTALL)]


def _depot_with_two_positions(client: TestClient) -> str:
    for fields in (ORDER_1_FIELDS, ORDER_2_FIELDS, STOCK_FIELDS):
        assert client.post("/purchases", data=fields).status_code == 303
    assert client.post("/positions/1/prices", data=AT_130).status_code == 303
    response = client.get("/")
    assert response.status_code == 200
    return str(response.text)


def test_depot_is_the_start_page(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "<title>Depot · Orderbuch</title>" in response.text


def test_depot_shows_a_row_per_position_sorted_by_name_and_the_sum(client: TestClient) -> None:
    rows = _rows(_depot_with_two_positions(client))

    assert rows == [
        "Wertpapier Stück Aktueller Kurs (€) Einstand (€) Marktwert (€) Gewinn (€) Gewinn (%)",
        f"Beispiel-Aktie Aktie 20 45,00 Order 1.000,00 900,00 {MINUS}100,00 {MINUS}10,00",
        "Welt-ETF ETF 15 130,00 manuell 1.602,00 1.950,00 348,00 21,72",
        "Summe 2.602,00 2.850,00 248,00 9,53",
    ]


def test_sum_row_is_marked_and_gain_and_loss_are_coloured(client: TestClient) -> None:
    page = _depot_with_two_positions(client)

    assert '<tr class="sum">' in page
    assert f'class="neg">{MINUS}100,00<' in page
    assert f'class="neg">{MINUS}10,00<' in page
    assert 'class="pos">348,00<' in page
    assert 'class="pos">248,00<' in page
    assert 'class="pos">9,53<' in page


def test_positions_link_to_their_page(client: TestClient) -> None:
    page = _depot_with_two_positions(client)

    assert re.search(r'<a href="/positions/2">\s*Beispiel-Aktie\s*</a>', page)
    assert re.search(r'<a href="/positions/1">\s*Welt-ETF\s*</a>', page)


def test_depot_says_how_the_sum_is_computed(client: TestClient) -> None:
    text = _text(_depot_with_two_positions(client))

    assert "Nach Name sortiert." in text
    assert "Gewinn (%) der Summe = Summe Gewinn / Summe Einstand" in text


def test_empty_depot_invites_the_first_purchase(client: TestClient) -> None:
    page = client.get("/").text

    assert "<table" not in page
    assert "Noch keine Käufe erfasst." in _text(page)
    assert re.search(r'<a [^>]*href="/purchases/new"[^>]*>\s*Ersten Kauf erfassen\s*</a>', page)


def test_depot_offers_to_record_a_purchase(client: TestClient) -> None:
    page = _depot_with_two_positions(client)

    assert re.search(r'<a [^>]*href="/purchases/new"[^>]*>\s*Kauf erfassen\s*</a>', page)


def test_navigation_marks_the_depot_and_links_to_the_purchase(client: TestClient) -> None:
    page = client.get("/").text

    nav = re.search(r"<nav>(.*?)</nav>", page, re.DOTALL)
    assert nav is not None
    assert re.search(r'<a href="/" aria-current="page">\s*Depot\s*</a>', nav.group(1))
    assert re.search(r'<a href="/purchases/new">\s*Kauf erfassen\s*</a>', nav.group(1))


def test_navigation_on_the_purchase_marks_it_and_links_to_the_depot(client: TestClient) -> None:
    page = client.get("/purchases/new").text

    nav = re.search(r"<nav>(.*?)</nav>", page, re.DOTALL)
    assert nav is not None
    assert re.search(r'<a href="/">\s*Depot\s*</a>', nav.group(1))
    assert re.search(
        r'<a href="/purchases/new" aria-current="page">\s*Kauf erfassen\s*</a>', nav.group(1)
    )
