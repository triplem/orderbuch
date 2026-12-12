import re

from conftest import ORDER_1_FIELDS
from fastapi.testclient import TestClient
from test_dividends import DECEMBER, JUNE, _post_dividend
from test_position import ORDER_2_FIELDS, _text
from test_prices import AT_130
from test_sales import _post_sale

MINUS = "\N{MINUS SIGN}"
DASH = "\N{EN DASH}"
HX = {"HX-Request": "true"}
HEADER = (
    "Wertpapier Stück Aktueller Kurs (€) Einstand (€) Marktwert (€) Gewinn (€) Gewinn (%)"
    " Realisiert (€) Dividenden (€) Gesamt (€) Gesamt (%)"
)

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

STOCK_ROW = (
    f"Beispiel-Aktie Aktie 20 45,00 Order 1.000,00 900,00 {MINUS}100,00 {MINUS}10,00"
    f" 0,00 0,00 {MINUS}100,00 {MINUS}10,00"
)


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
        HEADER,
        STOCK_ROW,
        "Welt-ETF ETF 15 130,00 manuell 1.602,00 1.950,00 348,00 21,72 0,00 0,00 348,00 21,72",
        "Summe 2.602,00 2.850,00 248,00 9,53 0,00 0,00 248,00 9,53",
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


# The closed position of the wireframe: bought and sold completely with 50,00 gain.
OLD_FIELDS = ORDER_1_FIELDS | {
    "name": "Alt-Aktie",
    "type": "STOCK",
    "isin": "US0378331005",
    "date": "2025-01-02",
    "quantity": "10",
    "price": "50,00",
    "costs": "0",
}
OLD_SALE = {"date": "2025-05-02", "quantity": "10", "price": "55,00", "costs": "0"}
OPEN_ROWS = [
    STOCK_ROW,
    "Welt-ETF ETF 3 130,00 manuell 360,60 390,00 29,40 8,15 436,60 0,00 466,00 29,09",
    f"Summe 1.360,60 1.290,00 {MINUS}70,60 {MINUS}5,19 486,60 0,00 416,00 13,41",
]
CLOSED_ROW = (
    f"Alt-Aktie Aktie geschlossen 0 {DASH} {DASH} {DASH} {DASH} {DASH} 50,00 0,00 50,00 10,00"
)


def _depot_with_a_closed_position(client: TestClient) -> None:
    """Welt-ETF after the sale, Beispiel-Aktie, and Alt-Aktie sold completely."""
    for fields in (ORDER_1_FIELDS, ORDER_2_FIELDS, STOCK_FIELDS, OLD_FIELDS):
        assert client.post("/purchases", data=fields).status_code == 303
    assert client.post("/positions/1/prices", data=AT_130).status_code == 303
    assert _post_sale(client) == "/positions/1"
    response = client.post("/positions/3/sales", data=OLD_SALE)
    assert response.headers["location"] == "/positions/3"


def test_depot_hides_the_closed_position_but_counts_its_realized_gain(
    client: TestClient,
) -> None:
    _depot_with_a_closed_position(client)

    rows = _rows(client.get("/").text)

    assert rows == [HEADER, *OPEN_ROWS]


def test_depot_with_closed_shows_the_closed_position_with_zero_shares(client: TestClient) -> None:
    _depot_with_a_closed_position(client)

    page = client.get("/?closed=1").text

    assert _rows(page) == [HEADER, CLOSED_ROW, *OPEN_ROWS]
    assert '<tr class="closed">' in page
    assert re.search(r'<a href="/positions/3">\s*Alt-Aktie\s*</a>', page)
    assert 'class="pos">50,00<' in page
    assert 'class="pos">486,60<' in page


def test_switch_links_to_the_depot_with_and_without_closed_positions(client: TestClient) -> None:
    _depot_with_a_closed_position(client)

    hidden = client.get("/").text
    shown = client.get("/?closed=1").text

    switch = r'<a [^>]*href="{}"[^>]*aria-checked="{}"[^>]*>\s*Geschlossene Positionen einblenden'
    assert re.search(switch.format(r"/\?closed=1", "false"), hidden)
    assert re.search(switch.format("/", "true"), shown)


def test_switch_swaps_only_the_table_with_htmx(client: TestClient) -> None:
    _depot_with_a_closed_position(client)

    fragment = client.get("/?closed=1", headers=HX).text

    assert "<nav>" not in fragment
    assert "<h1>" not in fragment
    assert 'id="depot-table"' in fragment
    assert 'hx-target="#depot-table"' in fragment
    assert _rows(fragment) == [HEADER, CLOSED_ROW, *OPEN_ROWS]


def test_depot_page_has_the_table_to_swap(client: TestClient) -> None:
    _depot_with_a_closed_position(client)

    page = client.get("/").text

    assert "<h1>Depot</h1>" in page
    assert 'id="depot-table"' in page


def test_depot_of_only_closed_positions_offers_the_switch(client: TestClient) -> None:
    assert client.post("/purchases", data=OLD_FIELDS).status_code == 303
    assert client.post("/positions/1/sales", data=OLD_SALE).status_code == 303

    page = client.get("/").text

    assert "Noch keine Käufe erfasst." not in _text(page)
    assert _rows(page) == [HEADER, "Summe 0,00 0,00 0,00 0,00 50,00 0,00 50,00 10,00"]
    assert "Geschlossene Positionen einblenden" in page


def _depot_of_ac_6(client: TestClient) -> str:
    """Welt-ETF after the sale with both dividends of the intent, and Beispiel-Aktie."""
    for fields in (ORDER_1_FIELDS, ORDER_2_FIELDS, STOCK_FIELDS):
        assert client.post("/purchases", data=fields).status_code == 303
    assert client.post("/positions/1/prices", data=AT_130).status_code == 303
    assert _post_sale(client) == "/positions/1"
    assert _post_dividend(client, JUNE) == "/positions/1"
    assert _post_dividend(client, DECEMBER) == "/positions/1"
    response = client.get("/")
    assert response.status_code == 200
    return str(response.text)


def test_depot_shows_dividends_and_totals_of_wireframe_3(client: TestClient) -> None:
    rows = _rows(_depot_of_ac_6(client))

    assert rows == [
        HEADER,
        STOCK_ROW,
        "Welt-ETF ETF 3 130,00 manuell 360,60 390,00 29,40 8,15 436,60 10,60 476,60 29,75",
        f"Summe 1.360,60 1.290,00 {MINUS}70,60 {MINUS}5,19 436,60 10,60 376,60 14,47",
    ]


def test_totals_of_the_depot_are_coloured(client: TestClient) -> None:
    page = _depot_of_ac_6(client)

    assert 'class="pos">10,60<' in page
    assert 'class="pos">476,60<' in page
    assert 'class="pos">29,75<' in page
    assert 'class="pos">376,60<' in page
    assert 'class="pos">14,47<' in page


def test_depot_says_how_the_total_is_computed(client: TestClient) -> None:
    text = _text(_depot_of_ac_6(client))

    assert "Gesamt (%) = Gesamt (€) / Einstand aller Käufe" in text
    assert "Gesamt (%) der Summe = Summe Gesamt / Summe Einstand aller Käufe" in text
