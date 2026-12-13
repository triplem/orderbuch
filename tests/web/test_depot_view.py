import re
from html import unescape

import pytest
from fastapi.testclient import TestClient
from test_depot import HX, OLD_FIELDS, OLD_SALE, _depot_of_ac_3, _rows

from orderbuch.adapters.web.app import DepotView, depot_url, parse_view
from orderbuch.domain.model import DepotColumn

UP = "\N{BLACK UP-POINTING TRIANGLE}"
DOWN = "\N{BLACK DOWN-POINTING TRIANGLE}"
DEFAULT = DepotView(DepotColumn.NAME, descending=False, closed=False)
LABELS = [
    (DepotColumn.NAME, "Wertpapier"),
    (DepotColumn.QUANTITY, "Stück"),
    (DepotColumn.PRICE, "Aktueller Kurs (€)"),
    (DepotColumn.COST, "Einstand (€)"),
    (DepotColumn.MARKET_VALUE, "Marktwert (€)"),
    (DepotColumn.GAIN, "Gewinn (€)"),
    (DepotColumn.GAIN_PCT, "Gewinn (%)"),
    (DepotColumn.REALIZED, "Realisiert (€)"),
    (DepotColumn.DIVIDENDS, "Dividenden (€)"),
    (DepotColumn.TOTAL_GAIN, "Gesamt (€)"),
    (DepotColumn.TOTAL_PCT, "Gesamt (%)"),
    (DepotColumn.XIRR, "Rendite p. a. (%)"),
]


def test_parse_view_without_values_is_the_default_view() -> None:
    assert parse_view("", "", "") == DEFAULT


@pytest.mark.parametrize(
    ("sort", "direction", "closed"),
    [("bogus", "up", "maybe"), ("Name", "DESC ", "2"), ("gain_pct;", "asc&", "")],
)
def test_parse_view_with_unknown_values_is_the_default_view_as_in_ac_6(
    sort: str, direction: str, closed: str
) -> None:
    assert parse_view(sort, direction, closed) == DEFAULT


def test_parse_view_reads_column_direction_and_closed() -> None:
    view = parse_view("gain_pct", "desc", "1")

    assert view == DepotView(DepotColumn.GAIN_PCT, descending=True, closed=True)


def test_parse_view_keeps_the_known_values_beside_an_unknown_one() -> None:
    assert parse_view("xirr", "sideways", "1") == DepotView(DepotColumn.XIRR, False, closed=True)
    assert parse_view("bogus", "desc", "") == DepotView(DepotColumn.NAME, True, closed=False)


def test_parse_view_takes_closed_as_the_switch_of_ext_0004_did() -> None:
    assert all(parse_view("", "", value).closed for value in ("1", "true", "on", "yes", "True"))
    assert not any(parse_view("", "", value).closed for value in ("0", "false", "off", "no"))


def test_depot_url_of_the_default_view_is_the_start_page() -> None:
    assert depot_url(DEFAULT) == "/"


def test_depot_url_names_sort_direction_and_closed() -> None:
    view = DepotView(DepotColumn.GAIN_PCT, descending=True, closed=True)

    assert depot_url(view) == "/?sort=gain_pct&dir=desc&closed=1"
    assert depot_url(DEFAULT, sort=DepotColumn.GAIN_PCT) == "/?sort=gain_pct&dir=asc"
    assert depot_url(DEFAULT, descending=True) == "/?sort=name&dir=desc"


def test_depot_url_changes_one_value_and_keeps_the_others() -> None:
    view = DepotView(DepotColumn.GAIN_PCT, descending=True, closed=True)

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

    url = _link(_page(valuation_client, "/"), label)
    page = _page(valuation_client, url)

    assert url == f"/?sort={column.value}&dir=asc"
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

    links = [_link(page, label) for _, label in LABELS]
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
