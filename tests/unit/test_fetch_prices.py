from dataclasses import replace
from datetime import date
from decimal import Decimal
from sqlite3 import Connection

import pytest
from conftest import (
    CLOSE_DAY,
    FETCH_DAY,
    LIMIT_REACHED,
    STOCK_ISIN,
    STOCK_XETRA,
    WELT_HISTORY,
    WELT_ISIN,
    WELT_LSE,
    WELT_XETRA,
    FakePriceSource,
    FormFactory,
    SaleFormFactory,
    _orderbook,
)

from orderbuch.adapters.sqlite import SqliteUnitOfWork
from orderbuch.application.orderbook import Orderbook
from orderbuch.domain.model import PriceOrigin, PricePoint
from orderbuch.domain.valuation import choose_listing

WELT_PARIS = replace(WELT_XETRA, code="IWDA", exchange="PA", close=Decimal("98.50"))
CLOSED_ISIN = "US0378331005"


def test_choose_listing_takes_xetra_in_eur_before_an_earlier_one_in_eur() -> None:
    assert choose_listing(WELT_ISIN, [WELT_LSE, WELT_PARIS, WELT_XETRA]) == WELT_XETRA


def test_choose_listing_takes_the_first_in_eur_without_xetra() -> None:
    second = replace(WELT_PARIS, exchange="AS")

    assert choose_listing(WELT_ISIN, [WELT_LSE, WELT_PARIS, second]) == WELT_PARIS


def test_choose_listing_takes_no_xetra_listing_in_another_currency() -> None:
    xetra_in_usd = replace(WELT_XETRA, currency="USD")

    assert choose_listing(WELT_ISIN, [xetra_in_usd, WELT_PARIS]) == WELT_PARIS


def test_choose_listing_finds_nothing_without_eur() -> None:
    assert choose_listing(WELT_ISIN, [WELT_LSE]) is None


def test_choose_listing_ignores_listings_of_another_isin() -> None:
    assert choose_listing(WELT_ISIN, [STOCK_XETRA]) is None
    assert choose_listing(WELT_ISIN, []) is None


def _fetched(connection: Connection, security_id: int) -> list[tuple[date, Decimal]]:
    with SqliteUnitOfWork(connection) as uow:
        return [(p.date, p.price) for p in uow.prices.fetched_for_security(security_id)]


def _buy(orderbook: Orderbook, purchase_form: FormFactory, **changes: str) -> int:
    security_id = orderbook.record_purchase(purchase_form(**changes))
    assert isinstance(security_id, int)
    return security_id


def _buy_stock(orderbook: Orderbook, purchase_form: FormFactory) -> int:
    return _buy(orderbook, purchase_form, name="Beispiel-Aktie", type="STOCK", isin=STOCK_ISIN)


def test_can_fetch_only_with_a_price_source(
    fetch_orderbook: Orderbook, orderbook: Orderbook
) -> None:
    assert fetch_orderbook.can_fetch()
    assert not orderbook.can_fetch()


def test_fetch_without_a_price_source_is_refused(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    _buy(orderbook, purchase_form)

    with pytest.raises(ValueError, match="Kursquelle"):
        orderbook.fetch_prices()


def test_fetch_stores_the_close_of_xetra_and_values_the_position_with_it(
    fetch_orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _buy(fetch_orderbook, purchase_form)

    report = fetch_orderbook.fetch_prices()

    [result] = report.results
    assert result.security.isin == WELT_ISIN
    assert result.price == PricePoint(CLOSE_DAY, Decimal("98.76"), PriceOrigin.FETCHED)
    assert result.problem is None
    assert report.aborted is None
    assert report.missing == []
    position = fetch_orderbook.position(security_id)
    assert position is not None
    assert position.price == PricePoint(CLOSE_DAY, Decimal("98.76"), PriceOrigin.FETCHED)


def test_first_fetch_stores_a_year_of_closes_from_the_same_exchange(
    fetch_orderbook: Orderbook,
    price_source: FakePriceSource,
    connection: Connection,
    purchase_form: FormFactory,
) -> None:
    security_id = _buy(fetch_orderbook, purchase_form)

    fetch_orderbook.fetch_prices()

    assert price_source.histories == [("EUNL", "XETRA", date(2025, 12, 15))]
    assert _fetched(connection, security_id) == WELT_HISTORY
    position = fetch_orderbook.position(security_id)
    assert position is not None
    fetched_days = [day for day, _, origin in position.prices if origin is PriceOrigin.FETCHED]
    assert fetched_days == [day for day, _ in WELT_HISTORY]


def test_next_fetch_takes_only_the_last_close_with_one_call_per_security(
    connection: Connection, purchase_form: FormFactory
) -> None:
    source = FakePriceSource({WELT_ISIN: [WELT_XETRA]}, {("EUNL", "XETRA"): WELT_HISTORY[:1]})
    orderbook = _orderbook(connection, FETCH_DAY, source)
    security_id = _buy(orderbook, purchase_form)
    orderbook.fetch_prices()
    newer = replace(WELT_XETRA, close=Decimal("99.10"), close_date=FETCH_DAY)
    source.listings = {WELT_ISIN: [newer]}

    report = orderbook.fetch_prices()

    assert source.searches == [WELT_ISIN, WELT_ISIN]
    assert len(source.histories) == 1
    assert report.results[0].price == PricePoint(FETCH_DAY, Decimal("99.10"), PriceOrigin.FETCHED)
    assert _fetched(connection, security_id) == [
        WELT_HISTORY[0],
        (CLOSE_DAY, Decimal("98.76")),
        (FETCH_DAY, Decimal("99.10")),
    ]


def test_the_close_of_the_search_replaces_the_history_of_its_day(
    connection: Connection, purchase_form: FormFactory
) -> None:
    stale = [(CLOSE_DAY, Decimal("97.00"))]
    source = FakePriceSource({WELT_ISIN: [WELT_XETRA]}, {("EUNL", "XETRA"): stale})
    orderbook = _orderbook(connection, FETCH_DAY, source)
    security_id = _buy(orderbook, purchase_form)

    orderbook.fetch_prices()

    assert _fetched(connection, security_id) == [(CLOSE_DAY, Decimal("98.76"))]


def test_fetch_skips_closed_positions(
    connection: Connection,
    purchase_form: FormFactory,
    sale_form: SaleFormFactory,
) -> None:
    source = FakePriceSource({WELT_ISIN: [WELT_XETRA]})
    orderbook = _orderbook(connection, FETCH_DAY, source)
    closed_id = _buy(orderbook, purchase_form, name="Alter Fonds", isin=CLOSED_ISIN)
    assert orderbook.record_sale(closed_id, sale_form(quantity="10")) == []
    _buy(orderbook, purchase_form)

    report = orderbook.fetch_prices()

    assert source.searches == [WELT_ISIN]
    assert [r.security.name for r in report.results] == ["Welt-ETF"]
    assert _fetched(connection, closed_id) == []


def test_no_listing_in_eur_and_none_at_all_store_nothing_and_the_rest_goes_on(
    connection: Connection, purchase_form: FormFactory
) -> None:
    source = FakePriceSource({WELT_ISIN: [WELT_LSE], STOCK_ISIN: [STOCK_XETRA]})
    orderbook = _orderbook(connection, FETCH_DAY, source)
    unknown_id = _buy(orderbook, purchase_form, name="Alter Fonds", isin=CLOSED_ISIN)
    stock_id = _buy_stock(orderbook, purchase_form)
    welt_id = _buy(orderbook, purchase_form)

    report = orderbook.fetch_prices()

    assert [(r.security.name, r.problem) for r in report.results] == [
        ("Alter Fonds", "bei EODHD nicht gefunden"),
        ("Beispiel-Aktie", None),
        ("Welt-ETF", "kein Kurs in EUR gefunden"),
    ]
    assert [r.price is None for r in report.results] == [True, False, True]
    assert report.aborted is None
    assert _fetched(connection, unknown_id) == []
    assert _fetched(connection, welt_id) == []
    assert _fetched(connection, stock_id) == [(CLOSE_DAY, Decimal("182.40"))]
    assert source.histories == [("SAP", "XETRA", date(2025, 12, 15))]


def test_an_error_of_the_source_aborts_and_keeps_what_was_stored(
    connection: Connection, purchase_form: FormFactory
) -> None:
    source = FakePriceSource(
        {WELT_ISIN: [WELT_XETRA], STOCK_ISIN: [STOCK_XETRA]}, fail_on=WELT_ISIN
    )
    orderbook = _orderbook(connection, FETCH_DAY, source)
    stock_id = _buy_stock(orderbook, purchase_form)
    _buy(orderbook, purchase_form)
    later_id = _buy(orderbook, purchase_form, name="Zukunfts-ETF", isin=CLOSED_ISIN)

    report = orderbook.fetch_prices()

    assert [r.security.name for r in report.results] == ["Beispiel-Aktie"]
    assert report.aborted == LIMIT_REACHED
    assert [s.name for s in report.missing] == ["Welt-ETF", "Zukunfts-ETF"]
    assert source.searches == [STOCK_ISIN, WELT_ISIN]
    assert _fetched(connection, stock_id) == [(CLOSE_DAY, Decimal("182.40"))]
    assert _fetched(connection, later_id) == []


def test_an_error_at_the_first_security_names_every_one_missing(
    connection: Connection, purchase_form: FormFactory
) -> None:
    source = FakePriceSource({STOCK_ISIN: [STOCK_XETRA]}, fail_on=STOCK_ISIN)
    orderbook = _orderbook(connection, FETCH_DAY, source)
    _buy_stock(orderbook, purchase_form)
    _buy(orderbook, purchase_form)

    report = orderbook.fetch_prices()

    assert report.results == []
    assert [s.name for s in report.missing] == ["Beispiel-Aktie", "Welt-ETF"]
