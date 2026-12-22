import re
from dataclasses import replace
from html import unescape

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from test_depot import (
    BELOW,
    HX,
    OLD_FIELDS,
    OLD_SALE,
    _depot_around_the_avg_price,
    _depot_of_ac_3,
    _rows,
)
from test_position import _text

from orderbuch.adapters.web.app import DepotView, depot_url, parse_view
from orderbuch.domain.model import DepotColumn

UP = "\N{BLACK UP-POINTING TRIANGLE}"
DOWN = "\N{BLACK DOWN-POINTING TRIANGLE}"
NONE: frozenset[DepotColumn] = frozenset()
# Without a chosen view the costs and their ratio stay hidden (ext-0027).
COSTS = frozenset({DepotColumn.ORDER_COSTS, DepotColumn.COST_RATIO})
DEFAULT = DepotView(DepotColumn.NAME, descending=False, hidden=COSTS, closed=False)
LABELS = [
    (DepotColumn.NAME, "Wertpapier"),
    (DepotColumn.QUANTITY, "Stück"),
    (DepotColumn.PRICE, "Aktueller Kurs (€)"),
    (DepotColumn.COST, "Einstand (€)"),
    (DepotColumn.MARKET_VALUE, "Marktwert (€)"),
    (DepotColumn.GAIN, "Gewinn (€)"),
    (DepotColumn.GAIN_PCT, "Gewinn (%)"),
    (DepotColumn.AVG_PRICE_GAP, "Abstand zum Ø-Kaufkurs (%)"),
    (DepotColumn.REALIZED, "Realisiert (€)"),
    (DepotColumn.DIVIDENDS, "Dividenden (€)"),
    (DepotColumn.TOTAL_GAIN, "Gesamt (€)"),
    (DepotColumn.TOTAL_PCT, "Gesamt (%)"),
    (DepotColumn.XIRR, "Rendite p. a. (%)"),
    (DepotColumn.ORDER_COSTS, "Kosten (€)"),
    (DepotColumn.COST_RATIO, "Kostenquote (%)"),
]
SHOWN = [(column, label) for column, label in LABELS if column not in COSTS]


def test_parse_view_without_values_is_the_default_view() -> None:
    assert parse_view("", "", None, "") == DEFAULT


def test_parse_view_with_an_empty_hide_shows_every_column_as_in_ext_0027_ac_3() -> None:
    assert parse_view("", "", "", "") == replace(DEFAULT, hidden=NONE)


@pytest.mark.parametrize(
    ("sort", "direction", "hide", "closed"),
    [
        ("bogus", "up", "bogus", "maybe"),
        ("Name", "DESC ", "Realized,", "2"),
        ("gain_pct;", "asc&", " xirr;,,", ""),
    ],
)
def test_parse_view_with_unknown_values_is_the_default_view_as_in_ac_6(
    sort: str, direction: str, hide: str, closed: str
) -> None:
    # A hide that names no known column hides none, as an empty one does.
    assert parse_view(sort, direction, hide, closed) == replace(DEFAULT, hidden=NONE)
    assert parse_view(sort, direction, None, closed) == DEFAULT


def test_parse_view_reads_column_direction_and_closed() -> None:
    view = parse_view("gain_pct", "desc", "", "1")

    assert view == DepotView(DepotColumn.GAIN_PCT, descending=True, hidden=NONE, closed=True)


def test_parse_view_keeps_the_known_values_beside_an_unknown_one() -> None:
    assert parse_view("xirr", "sideways", "", "1") == DepotView(
        DepotColumn.XIRR, False, NONE, closed=True
    )
    assert parse_view("bogus", "desc", "", "") == DepotView(DepotColumn.NAME, True, NONE, False)


def test_parse_view_takes_closed_as_the_switch_of_ext_0004_did() -> None:
    assert all(parse_view("", "", "", value).closed for value in ("1", "true", "on", "yes", "True"))
    assert not any(parse_view("", "", "", value).closed for value in ("0", "false", "off", "no"))


def test_depot_url_of_the_default_view_is_the_start_page() -> None:
    assert depot_url(DEFAULT) == "/"


def test_depot_url_names_sort_direction_and_closed() -> None:
    view = DepotView(DepotColumn.GAIN_PCT, descending=True, hidden=COSTS, closed=True)

    assert depot_url(view) == "/?sort=gain_pct&dir=desc&closed=1"
    assert depot_url(DEFAULT, sort=DepotColumn.GAIN_PCT) == "/?sort=gain_pct&dir=asc"
    assert depot_url(DEFAULT, descending=True) == "/?sort=name&dir=desc"


def test_depot_url_changes_one_value_and_keeps_the_others() -> None:
    view = DepotView(DepotColumn.GAIN_PCT, descending=True, hidden=COSTS, closed=True)

    assert depot_url(view, closed=False) == "/?sort=gain_pct&dir=desc"
    assert (
        depot_url(view, sort=DepotColumn.XIRR, descending=False) == "/?sort=xirr&dir=asc&closed=1"
    )


def _depot_of_the_intent(client: TestClient) -> None:
    """Beispiel-Aktie with a dash as return per year, Welt-ETF, and Alt-Aktie closed."""
    _depot_of_ac_3(client)
    assert client.post("/purchases", data=OLD_FIELDS).status_code == 303
    assert client.post("/positions/3/sales", data=OLD_SALE).status_code == 303


def _page(client: TestClient, url: str, headers: dict[str, str] | None = None) -> str:
    response = client.get(url, headers=headers)
    assert response.status_code == 200
    return str(response.text)


def _link(page: str, label: str) -> str:
    """The address the heading of a column links to."""
    heading = re.search(
        rf'<th[^>]*><a href="([^"]*)"[^>]*>\s*{re.escape(label)}( [{UP}{DOWN}])?\s*</a></th>', page
    )
    assert heading is not None, label
    return unescape(heading.group(1))


def _names(page: str) -> list[str]:
    """The first word of every row between the heading and the sum row."""
    return [row.split()[0] for row in _rows(page)[1:-1]]


def _arrows(page: str) -> list[str]:
    return re.findall(rf"\S+ [{UP}{DOWN}]", _rows(page)[0])


def test_click_on_gain_pct_sorts_ascending_and_again_descending_as_in_ac_1(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    ascending = _page(valuation_client, _link(_page(valuation_client, "/"), "Gewinn (%)"))
    descending = _page(valuation_client, _link(ascending, "Gewinn (%)"))

    assert _names(ascending) == ["Beispiel-Aktie", "Welt-ETF"]
    assert _arrows(ascending) == [f"(%) {UP}"]
    assert f"Gewinn (%) {UP}" in _rows(ascending)[0]
    assert _names(descending) == ["Welt-ETF", "Beispiel-Aktie"]
    assert f"Gewinn (%) {DOWN}" in _rows(descending)[0]
    assert _arrows(descending) == [f"(%) {DOWN}"]


def test_sorted_depot_has_the_sum_row_at_the_bottom_with_the_same_values_as_in_ac_3(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    unsorted = _rows(_page(valuation_client, "/"))

    for url in ("/?sort=gain_pct&dir=asc", "/?sort=gain_pct&dir=desc", "/?sort=xirr&dir=desc"):
        rows = _rows(_page(valuation_client, url))

        assert rows[-1].startswith("Summe")
        assert rows[-1] == unsorted[-1]
        assert sorted(rows[1:-1]) == sorted(unsorted[1:-1])


@pytest.mark.parametrize("direction", ["asc", "desc"])
def test_positions_without_a_return_per_year_stand_at_the_end_as_in_ac_2(
    valuation_client: TestClient, direction: str
) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, f"/?sort=xirr&dir={direction}&closed=1")

    assert _names(page) == ["Welt-ETF", "Alt-Aktie", "Beispiel-Aktie"]


def test_depot_without_values_is_sorted_by_name_as_in_ac_6(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, "/?closed=1")

    assert _names(page) == ["Alt-Aktie", "Beispiel-Aktie", "Welt-ETF"]
    assert _arrows(page) == [f"Wertpapier {UP}"]
    assert '<th aria-sort="ascending">' in page


def test_depot_with_unknown_values_shows_the_default_view_without_error_as_in_ac_6(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, "/?sort=bogus&dir=up&closed=maybe&color=red")

    assert _rows(page) == _rows(_page(valuation_client, "/"))
    assert _arrows(page) == [f"Wertpapier {UP}"]


@pytest.mark.parametrize(("column", "label"), LABELS[1:])
def test_every_heading_sorts_its_column_ascending_first(
    valuation_client: TestClient, column: DepotColumn, label: str
) -> None:
    _depot_of_the_intent(valuation_client)

    url = _link(_page(valuation_client, "/?hide="), label)
    page = _page(valuation_client, url)

    assert url == f"/?sort={column.value}&dir=asc&hide="
    assert f"{label} {UP}" in _rows(page)[0]
    assert len(_arrows(page)) == 1
    assert '<th aria-sort="ascending">' in page


def test_heading_of_the_name_reverses_the_default_order(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)

    url = _link(_page(valuation_client, "/"), "Wertpapier")
    page = _page(valuation_client, url)

    assert url == "/?sort=name&dir=desc"
    assert _names(page) == ["Welt-ETF", "Beispiel-Aktie"]
    assert _arrows(page) == [f"Wertpapier {DOWN}"]
    assert '<th aria-sort="descending">' in page


def test_headings_keep_the_closed_positions_in_their_links(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/?closed=1")

    links = [_link(page, label) for _, label in SHOWN]
    sorted_page = _page(valuation_client, _link(page, "Gewinn (%)"))

    assert all(link.endswith("&closed=1") for link in links)
    assert _names(sorted_page) == ["Beispiel-Aktie", "Welt-ETF", "Alt-Aktie"]
    assert _link(sorted_page, "Gewinn (%)") == "/?sort=gain_pct&dir=desc&closed=1"


def test_switch_for_closed_positions_keeps_the_sort(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)

    hidden = _page(valuation_client, "/?sort=gain_pct&dir=desc")
    shown = _page(valuation_client, "/?sort=gain_pct&dir=desc&closed=1")

    switch = r'<a [^>]*href="{}"[^>]*>\s*Geschlossene Positionen einblenden'
    assert re.search(switch.format(r"/\?sort=gain_pct&amp;dir=desc&amp;closed=1"), hidden)
    assert re.search(switch.format(r"/\?sort=gain_pct&amp;dir=desc"), shown)


def test_headings_load_only_the_table_and_put_the_view_in_the_address(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, "/")

    heading = re.search(r"<th[^>]*>(<a [^>]*>)\s*Gewinn \(%\)", page)
    assert heading is not None
    link = heading.group(1)
    assert 'hx-get="/?sort=gain_pct&amp;dir=asc"' in link
    assert 'hx-target="#depot-table"' in link
    assert 'hx-swap="outerHTML"' in link
    assert 'hx-push-url="true"' in link


def test_sorting_with_htmx_answers_with_only_the_table(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)

    fragment = _page(valuation_client, "/?sort=gain_pct&dir=desc", headers=HX)

    assert "<nav>" not in fragment
    assert "<h1>" not in fragment
    assert 'id="depot-table"' in fragment
    assert _names(fragment) == ["Welt-ETF", "Beispiel-Aktie"]
    assert _arrows(fragment) == [f"(%) {DOWN}"]


def _without_history(fragment: str) -> None:
    assert 'id="depot-table"' in fragment
    assert 'id="history-chart"' not in fragment
    assert "chart-data" not in fragment
    assert "Verlauf" not in fragment


def test_sorting_leaves_the_history_standing_as_in_ext_0022_ac_3(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    _without_history(_page(valuation_client, "/?sort=gain_pct&dir=desc", headers=HX))


def test_switch_for_closed_positions_leaves_the_history_standing_as_in_ext_0022_ac_3(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    _without_history(_page(valuation_client, "/?closed=1", headers=HX))


def test_menu_leaves_the_history_standing_as_in_ext_0022_ac_3(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/")
    assert page.count('id="history-chart"') == 1

    response = _submit(valuation_client, page, {DepotColumn.REALIZED}, hx=True)

    assert response.status_code == 200
    _without_history(response.text)


def test_going_back_to_a_view_htmx_no_longer_holds_loads_the_whole_page(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    restore = HX | {"HX-History-Restore-Request": "true"}

    page = _page(valuation_client, "/?sort=gain_pct&dir=desc", headers=restore)

    assert "<nav>" in page
    assert "<h1>Depot</h1>" in page
    assert _names(page) == ["Welt-ETF", "Beispiel-Aktie"]


def test_depot_tells_caches_that_it_answers_htmx_with_only_the_table(
    valuation_client: TestClient,
) -> None:
    response = valuation_client.get("/")

    assert "HX-Request" in response.headers["vary"]


def test_parse_view_reads_the_hidden_columns_and_ignores_the_name_and_unknown_ones() -> None:
    view = parse_view("", "", "dividends,bogus,name,realized", "")

    assert view.hidden == {DepotColumn.REALIZED, DepotColumn.DIVIDENDS}


def test_depot_url_names_the_hidden_columns_in_the_order_of_the_table() -> None:
    hidden = frozenset({DepotColumn.DIVIDENDS, DepotColumn.REALIZED})
    view = DepotView(DepotColumn.GAIN_PCT, descending=True, hidden=hidden, closed=True)

    assert depot_url(view) == "/?sort=gain_pct&dir=desc&hide=realized,dividends&closed=1"
    assert depot_url(DEFAULT, hidden=frozenset({DepotColumn.XIRR})) == "/?hide=xirr"
    assert depot_url(view, hidden=COSTS, closed=False) == "/?sort=gain_pct&dir=desc"


def test_depot_url_names_an_empty_hide_when_every_column_shows_as_in_ext_0027_ac_3() -> None:
    assert depot_url(DEFAULT, hidden=NONE) == "/?hide="
    assert depot_url(DEFAULT, hidden=NONE, closed=True) == "/?hide=&closed=1"
    assert depot_url(DEFAULT, hidden=frozenset({DepotColumn.COST_RATIO})) == "/?hide=cost_ratio"


def _cells(row: str) -> list[str]:
    return [_text(cell) for cell in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.DOTALL)]


def _table(page: str) -> list[list[str]]:
    """The text of every cell, row by row, including the heading and the sum row."""
    return [_cells(row) for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.DOTALL)]


def _without(table: list[list[str]], *columns: DepotColumn) -> list[list[str]]:
    gone = {list(DepotColumn).index(column) for column in columns}
    return [[cell for i, cell in enumerate(row) if i not in gone] for row in table]


def _menu(page: str) -> str:
    menu = re.search(
        r"<details[^>]*>\s*<summary>\s*Spalten\s*</summary>(.*?)</details>", page, re.S
    )
    assert menu is not None
    return menu.group(1)


def _checkboxes(page: str) -> dict[str, bool]:
    """The column of every checkbox in the menu and whether it is ticked."""
    boxes = re.findall(r'<input type="checkbox" name="show" value="([^"]*)"( checked)?>', page)
    return {value: bool(checked) for value, checked in boxes}


def _submit(client: TestClient, page: str, untick: set[DepotColumn], hx: bool = False) -> Response:
    """Send the menu as a browser would, with every box ticked except those in untick."""
    form = _menu(page)
    fields = re.findall(r'<input type="hidden" name="([^"]*)" value="([^"]*)">', form)
    fields += [
        ("show", value)
        for value, _ in _checkboxes(form).items()
        if DepotColumn(value) not in untick
    ]
    response: Response = client.get("/", params=fields, headers=HX if hx else None)
    return response


def test_depot_without_realized_and_dividends_leaves_them_out_everywhere_as_in_ac_4(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    full = _table(_page(valuation_client, "/?hide=&closed=1"))

    table = _table(_page(valuation_client, "/?hide=realized,dividends&closed=1"))

    assert table == _without(full, DepotColumn.REALIZED, DepotColumn.DIVIDENDS)
    assert [len(row) for row in table] == [13] * 5
    assert table[-1][0] == "Summe"
    assert "Realisiert (€)" not in table[0]
    assert "Dividenden (€)" not in table[0]


@pytest.mark.parametrize(("column", "label"), LABELS[1:])
def test_every_column_but_the_name_can_be_hidden(
    valuation_client: TestClient, column: DepotColumn, label: str
) -> None:
    _depot_of_the_intent(valuation_client)
    full = _table(_page(valuation_client, "/?hide=&closed=1"))

    table = _table(_page(valuation_client, f"/?hide={column.value}&closed=1"))

    assert table == _without(full, column)
    assert all(not cell.startswith(label) for cell in table[0])


def test_the_name_in_hide_is_ignored_as_in_ac_4(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, "/?hide=name")

    assert _table(page) == _table(_page(valuation_client, "/?hide="))
    assert _table(page)[0][0] == f"Wertpapier {UP}"


def test_menu_has_a_ticked_box_for_every_shown_column_but_the_name(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    boxes = _checkboxes(_menu(_page(valuation_client, "/?hide=realized,dividends")))

    assert list(boxes) == [column.value for column, _ in LABELS[1:]]
    assert [value for value, ticked in boxes.items() if not ticked] == ["realized", "dividends"]
    menu = _text(_menu(_page(valuation_client, "/")))
    assert all(label in menu for _, label in LABELS[1:])
    assert "Wertpapier" not in menu


def test_unticking_realized_and_dividends_leads_to_the_address_with_hide_as_in_ac_4(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/?hide=")

    response = _submit(valuation_client, page, {DepotColumn.REALIZED, DepotColumn.DIVIDENDS})

    assert response.status_code == 303
    assert response.headers["location"] == "/?hide=realized,dividends"
    hidden = _table(_page(valuation_client, response.headers["location"]))
    assert hidden == _without(_table(page), DepotColumn.REALIZED, DepotColumn.DIVIDENDS)


def test_ticking_them_again_shows_them_again_as_in_ac_4(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/?hide=realized,dividends")

    response = _submit(valuation_client, page, untick=set())

    assert response.status_code == 303
    assert response.headers["location"] == "/?hide="


def test_menu_without_costs_and_cost_ratio_leads_to_the_start_page_as_in_ext_0027_ac_3(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/?hide=realized,dividends")

    response = _submit(valuation_client, page, untick=set(COSTS))

    assert response.status_code == 303
    assert response.headers["location"] == "/"


def test_unticking_every_box_leaves_only_the_name(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/")

    response = _submit(valuation_client, page, untick=set(DepotColumn))
    table = _table(_page(valuation_client, response.headers["location"]))

    assert response.headers["location"] == "/?hide=" + ",".join(c for c, _ in LABELS[1:])
    assert table == [[f"Wertpapier {UP}"], ["Beispiel-Aktie Aktie"], ["Welt-ETF ETF"], ["Summe"]]


def test_menu_with_htmx_answers_with_only_the_table_and_the_address_to_push(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/?sort=gain_pct&dir=desc")

    response = _submit(valuation_client, page, {DepotColumn.REALIZED}, hx=True)

    assert response.status_code == 200
    assert response.headers["hx-push-url"] == "/?sort=gain_pct&dir=desc&hide=realized"
    assert "HX-Request" in response.headers["vary"]
    assert "<h1>" not in response.text
    assert _table(response.text) == _table(
        _page(valuation_client, "/?sort=gain_pct&dir=desc&hide=realized")
    )


def test_menu_loads_only_the_table_and_puts_the_view_in_the_address(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, "/")

    form = re.search(r"<form [^>]*>", _menu(page))
    assert form is not None
    assert 'method="get"' in form.group(0)
    assert 'action="/"' in form.group(0)
    assert 'hx-get="/"' in form.group(0)
    assert 'hx-target="#depot-table"' in form.group(0)
    assert 'hx-push-url="true"' in form.group(0)
    assert re.search(r"<button[^>]*>\s*Übernehmen\s*</button>", _menu(page))


def test_view_of_ac_5_reached_by_clicks_is_the_same_after_reloading_its_address(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    start = _page(valuation_client, "/?hide=")
    switch = re.search(r'<a class="switch"[^>]*href="([^"]*)"', start)
    assert switch is not None
    with_closed = _page(valuation_client, unescape(switch.group(1)))
    ascending = _page(valuation_client, _link(with_closed, "Gewinn (%)"))
    descending = _page(valuation_client, _link(ascending, "Gewinn (%)"))

    response = _submit(valuation_client, descending, {DepotColumn.REALIZED})
    address = response.headers["location"]
    first, again = _page(valuation_client, address), _page(valuation_client, address)

    assert address == "/?sort=gain_pct&dir=desc&hide=realized&closed=1"
    assert _table(first) == _table(again)
    assert _table(first) == _without(_table(descending), DepotColumn.REALIZED)
    assert _names(first) == ["Welt-ETF", "Beispiel-Aktie", "Alt-Aktie"]
    assert _arrows(first) == [f"(%) {DOWN}"]
    assert _checkboxes(_menu(first))["realized"] is False


def test_headings_keep_the_hidden_columns_in_their_links(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/?hide=realized&closed=1")

    sorted_page = _page(valuation_client, _link(page, "Gewinn (%)"))

    assert _link(page, "Gewinn (%)") == "/?sort=gain_pct&dir=asc&hide=realized&closed=1"
    assert _link(page, "Wertpapier") == "/?sort=name&dir=desc&hide=realized&closed=1"
    assert len(_table(sorted_page)[0]) == 14


def test_menu_keeps_the_sort_and_the_closed_positions(valuation_client: TestClient) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/?sort=xirr&dir=desc&closed=1")

    response = _submit(valuation_client, page, {DepotColumn.DIVIDENDS})

    assert response.headers["location"] == "/?sort=xirr&dir=desc&hide=dividends&closed=1"


def test_switch_for_closed_positions_keeps_the_hidden_columns_and_puts_them_in_the_address(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, "/?sort=gain_pct&dir=desc&hide=realized")

    switch = re.search(r'<a class="switch"[^>]*>', page)
    assert switch is not None
    assert 'href="/?sort=gain_pct&amp;dir=desc&amp;hide=realized&amp;closed=1"' in switch.group(0)
    assert 'hx-push-url="true"' in switch.group(0)


@pytest.mark.parametrize(
    ("direction", "names"),
    [
        ("asc", ["Alpha-ETF", "Gamma-Aktie", "Beta-Aktie", "Alt-Aktie"]),
        ("desc", ["Beta-Aktie", "Gamma-Aktie", "Alpha-ETF", "Alt-Aktie"]),
    ],
)
def test_depot_sorts_by_the_gap_with_the_closed_position_last_as_in_ac_4(
    client: TestClient, direction: str, names: list[str]
) -> None:
    _depot_around_the_avg_price(client)

    page = _page(client, f"/?sort=avg_price_gap&dir={direction}&closed=1")

    assert _names(page) == names
    assert _arrows(page) == [f"(%) {UP if direction == 'asc' else DOWN}"]


def test_hiding_the_gap_keeps_the_mark_at_the_name_as_in_ac_5(client: TestClient) -> None:
    _depot_around_the_avg_price(client)
    page = _page(client, "/?hide=")

    response = _submit(client, page, {DepotColumn.AVG_PRICE_GAP})
    hidden = _page(client, response.headers["location"])

    assert response.headers["location"] == "/?hide=avg_price_gap"
    assert _table(hidden) == _without(_table(page), DepotColumn.AVG_PRICE_GAP)
    assert "Abstand zum Ø-Kaufkurs (%)" not in _table(hidden)[0]
    assert hidden.count(BELOW) == 1
    assert _checkboxes(_menu(hidden))["avg_price_gap"] is False


def test_depot_without_hide_leaves_out_costs_and_cost_ratio_as_in_ext_0027_ac_3(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, "/?closed=1")

    assert _table(page)[0] == [f"Wertpapier {UP}", *(label for _, label in SHOWN[1:])]
    assert all(len(row) == len(SHOWN) for row in _table(page))
    assert {value for value, ticked in _checkboxes(_menu(page)).items() if not ticked} == {
        "order_costs",
        "cost_ratio",
    }


def test_depot_with_an_empty_hide_shows_costs_and_cost_ratio_as_in_ext_0027_ac_3(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, "/?hide=&closed=1")

    assert _table(page)[0] == [f"Wertpapier {UP}", *(label for _, label in LABELS[1:])]
    assert all(_checkboxes(_menu(page)).values())


def test_old_bookmark_with_hide_shows_costs_and_hides_only_its_column_as_in_ext_0027(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    full = _table(_page(valuation_client, "/?hide=&closed=1"))

    table = _table(_page(valuation_client, "/?hide=gain&closed=1"))

    assert table == _without(full, DepotColumn.GAIN)
    assert "Gewinn (€)" not in table[0]
    assert table[0][-2:] == ["Kosten (€)", "Kostenquote (%)"]


@pytest.mark.parametrize(
    ("direction", "names", "arrow"),
    [
        ("asc", ["Alt-Aktie", "Welt-ETF", "Beispiel-Aktie"], UP),
        ("desc", ["Beispiel-Aktie", "Welt-ETF", "Alt-Aktie"], DOWN),
    ],
)
def test_depot_sorts_by_the_cost_ratio_with_the_closed_position_by_its_value_as_in_ext_0027_ac_3(
    valuation_client: TestClient, direction: str, names: list[str], arrow: str
) -> None:
    _depot_of_the_intent(valuation_client)

    page = _page(valuation_client, f"/?sort=cost_ratio&dir={direction}&hide=&closed=1")

    assert _names(page) == names
    assert _arrows(page) == [f"(%) {arrow}"]
    sorted_heading = "ascending" if direction == "asc" else "descending"
    assert re.search(rf'<th aria-sort="{sorted_heading}"><a [^>]*>\s*Kostenquote \(%\)', page)


def test_heading_of_the_costs_sorts_by_them_and_keeps_the_empty_hide_as_in_ext_0027_ac_3(
    valuation_client: TestClient,
) -> None:
    _depot_of_the_intent(valuation_client)
    page = _page(valuation_client, "/?hide=&closed=1")

    url = _link(page, "Kosten (€)")
    sorted_page = _page(valuation_client, url)

    assert url == "/?sort=order_costs&dir=asc&hide=&closed=1"
    assert _names(sorted_page) == ["Alt-Aktie", "Welt-ETF", "Beispiel-Aktie"]
    assert _table(sorted_page)[0][-2:] == [f"Kosten (€) {UP}", "Kostenquote (%)"]
    assert _table(_page(valuation_client, url)) == _table(sorted_page)
