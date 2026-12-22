from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import pytest

from orderbuch.adapters.web.format import pct
from orderbuch.domain.fifo import OpenLot
from orderbuch.domain.model import (
    DepotColumn,
    Dividend,
    FetchedPrice,
    ManualPrice,
    PriceOrigin,
    PricePoint,
    Security,
    SecurityType,
    Trade,
    TradeKind,
)
from orderbuch.domain.valuation import (
    PositionValue,
    Share,
    allocation,
    cash_flows,
    current_price,
    order_cost,
    price_series,
    sort_positions,
    trade_marks,
    value_depot,
    value_order,
    value_position,
)

WELT_ETF = Security(1, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF)
ORDER_1 = Trade(
    1, 1, TradeKind.BUY, date(2025, 2, 1), 10, Decimal("100.00"), Decimal("1.00"), None, None
)
ORDER_2 = Trade(
    2, 1, TradeKind.BUY, date(2025, 8, 1), 5, Decimal("120.00"), Decimal("1.00"), None, None
)
PRICE = Decimal("130.00")
# The valuation day of the examples of ext-0006.
VALUATION_DAY = date(2026, 3, 1)
# The price of AC-6 and AC-7, on the valuation day: a price after it is not known yet then.
AT_130 = ManualPrice(1, VALUATION_DAY, PRICE)
# A day after every trade and price of the examples.
LATER = date(2026, 12, 8)


def test_cost_of_an_order_is_quantity_times_price_plus_costs() -> None:
    assert order_cost(ORDER_1) == Decimal("1001.00")


def test_cost_keeps_full_precision() -> None:
    order = Trade(
        None,
        1,
        TradeKind.BUY,
        date(2025, 2, 1),
        3,
        Decimal("33.3333"),
        Decimal("0.995"),
        None,
        None,
    )
    assert order_cost(order) == Decimal("100.9949")


def test_current_price_without_manual_prices_is_the_price_of_the_newest_order() -> None:
    assert current_price([], [ORDER_2, ORDER_1], as_of=LATER) == PricePoint(
        date(2025, 8, 1), Decimal("120.00"), PriceOrigin.ORDER
    )


def test_current_price_on_the_same_day_is_the_order_recorded_last() -> None:
    later = Trade(
        3, 1, TradeKind.BUY, date(2025, 8, 1), 1, Decimal("121.50"), Decimal(0), None, None
    )

    point = current_price([], [ORDER_1, ORDER_2, later], as_of=LATER)

    assert point is not None
    assert point.price == Decimal("121.50")


def test_current_price_without_orders_is_none() -> None:
    assert current_price([], [], as_of=LATER) is None


def test_current_price_is_the_manual_price_with_the_newest_date() -> None:
    older = ManualPrice(1, date(2026, 2, 1), Decimal("125.00"))

    assert current_price([AT_130, older], [ORDER_1, ORDER_2], as_of=LATER) == PricePoint(
        VALUATION_DAY, PRICE, PriceOrigin.MANUAL
    )


def test_manual_price_beats_the_order_price_of_the_same_day() -> None:
    same_day = ManualPrice(1, ORDER_2.date, Decimal("118.00"))

    assert current_price([same_day], [ORDER_1, ORDER_2], as_of=LATER) == PricePoint(
        ORDER_2.date, Decimal("118.00"), PriceOrigin.MANUAL
    )


def test_later_order_price_beats_an_older_manual_price() -> None:
    older = ManualPrice(1, date(2025, 3, 1), Decimal("105.00"))

    assert current_price([older], [ORDER_1, ORDER_2], as_of=LATER) == PricePoint(
        ORDER_2.date, Decimal("120.00"), PriceOrigin.ORDER
    )


def test_manual_price_without_orders_is_the_current_price() -> None:
    assert current_price([AT_130], [], as_of=LATER) == PricePoint(
        VALUATION_DAY, PRICE, PriceOrigin.MANUAL
    )


def test_current_price_before_a_manual_price_is_the_newest_order_up_to_that_day() -> None:
    assert current_price([AT_130], [ORDER_1, ORDER_2], as_of=date(2026, 2, 28)) == PricePoint(
        date(2025, 8, 1), Decimal("120.00"), PriceOrigin.ORDER
    )


def test_current_price_on_the_day_of_a_manual_price_is_that_price() -> None:
    assert current_price([AT_130], [ORDER_1, ORDER_2], as_of=VALUATION_DAY) == PricePoint(
        VALUATION_DAY, PRICE, PriceOrigin.MANUAL
    )


def test_current_price_after_a_manual_price_is_that_price() -> None:
    assert current_price([AT_130], [ORDER_1, ORDER_2], as_of=date(2026, 3, 2)) == PricePoint(
        VALUATION_DAY, PRICE, PriceOrigin.MANUAL
    )


def test_current_price_ignores_orders_after_the_day() -> None:
    assert current_price([], [ORDER_1, ORDER_2], as_of=date(2025, 7, 31)) == PricePoint(
        date(2025, 2, 1), Decimal("100.00"), PriceOrigin.ORDER
    )


def test_current_price_before_every_order_and_price_is_none() -> None:
    assert current_price([AT_130], [ORDER_1], as_of=date(2025, 1, 31)) is None


def _unsold(p: Trade) -> OpenLot:
    return OpenLot(p, 0, p.quantity, order_cost(p))


def test_value_of_order_1_at_130() -> None:
    value = value_order(_unsold(ORDER_1), PRICE)

    assert value.purchase == ORDER_1
    assert value.sold == 0
    assert value.cost == Decimal("1001.00")
    assert value.market == Decimal("1300.00")
    assert value.gain == Decimal("299.00")
    assert value.gain_pct == Decimal("299.00") / Decimal("1001.00")


def test_value_of_order_2_at_130() -> None:
    value = value_order(_unsold(ORDER_2), PRICE)

    assert value.cost == Decimal("601.00")
    assert value.market == Decimal("650.00")
    assert value.gain == Decimal("49.00")
    assert value.gain_pct == Decimal("49.00") / Decimal("601.00")


def test_value_of_an_order_with_a_loss_is_negative() -> None:
    value = value_order(_unsold(ORDER_2), Decimal("120.00"))

    assert value.gain == Decimal("-1.00")
    assert value.gain_pct is not None
    assert value.gain_pct < 0


def test_value_of_the_position_at_130() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2], [AT_130], today=VALUATION_DAY)

    assert position.security == WELT_ETF
    assert position.quantity == 15
    assert position.avg_cost == Decimal("106.80")
    assert position.cost == Decimal("1602.00")
    assert position.market == Decimal("1950.00")
    assert position.gain == Decimal("348.00")
    assert position.gain_pct == Decimal("348.00") / Decimal("1602.00")
    assert position.price == PricePoint(VALUATION_DAY, PRICE, PriceOrigin.MANUAL)


def test_position_gain_pct_is_weighted_by_cost_not_the_mean_of_the_orders() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2], [AT_130], today=VALUATION_DAY)

    mean = sum((o.gain_pct for o in position.orders if o.gain_pct is not None), Decimal(0)) / 2
    assert position.gain_pct != mean


def test_position_without_manual_price_uses_the_newest_order() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2], [], today=VALUATION_DAY)

    assert position.price == PricePoint(date(2025, 8, 1), Decimal("120.00"), PriceOrigin.ORDER)
    assert position.market == Decimal("1800.00")
    assert position.gain == Decimal("198.00")


def test_position_lists_its_orders_newest_first() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2], [AT_130], today=VALUATION_DAY)

    assert [o.purchase for o in position.orders] == [ORDER_2, ORDER_1]
    assert [o.market for o in position.orders] == [Decimal("650.00"), Decimal("1300.00")]


def test_position_without_orders_cannot_be_valued() -> None:
    with pytest.raises(ValueError, match="Kauf"):
        value_position(WELT_ETF, [], [AT_130], today=VALUATION_DAY)


SALE = Trade(
    3, 1, TradeKind.SELL, date(2025, 10, 1), 12, Decimal("140.00"), Decimal("2.00"), None, None
)


def test_position_after_the_sale_values_only_the_open_shares() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2, SALE], [AT_130], today=VALUATION_DAY)

    assert position.quantity == 3
    assert position.avg_cost == Decimal("120.20")
    assert position.cost == Decimal("360.60")
    assert position.market == Decimal("390.00")
    assert position.gain == Decimal("29.40")
    assert position.gain_pct == Decimal("29.40") / Decimal("360.60")
    assert round(position.gain_pct * 100, 2) == Decimal("8.15")
    assert position.realized == Decimal("436.60")
    assert not position.closed


def test_position_after_the_sale_lists_the_sale_with_its_gain() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2, SALE], [AT_130], today=VALUATION_DAY)

    [sale] = position.sales
    assert sale.sale == SALE
    assert (sale.proceeds, sale.cost, sale.gain) == (
        Decimal("1678.00"),
        Decimal("1241.40"),
        Decimal("436.60"),
    )


def test_purchase_orders_after_the_sale_show_their_sold_and_open_shares() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2, SALE], [AT_130], today=VALUATION_DAY)

    order_2, order_1 = position.orders
    assert (order_2.purchase, order_2.sold) == (ORDER_2, 2)
    assert (order_2.cost, order_2.market, order_2.gain) == (
        Decimal("360.60"),
        Decimal("390.00"),
        Decimal("29.40"),
    )
    assert (order_1.purchase, order_1.sold) == (ORDER_1, 10)


def test_purchase_order_without_open_shares_has_zero_value_and_no_percentage() -> None:
    value = value_order(OpenLot(ORDER_1, 10, 0, Decimal(0)), PRICE)

    assert value.sold == 10
    assert (value.cost, value.market, value.gain) == (Decimal(0),) * 3
    assert value.gain_pct is None


def test_position_sold_completely_is_closed_and_keeps_its_realized_gain() -> None:
    rest = Trade(
        4, 1, TradeKind.SELL, date(2025, 11, 1), 3, Decimal("130.00"), Decimal(0), None, None
    )

    position = value_position(
        WELT_ETF, [ORDER_1, ORDER_2, SALE, rest], [AT_130], today=VALUATION_DAY
    )

    assert position.closed
    assert position.quantity == 0
    assert position.cost == Decimal(0)
    assert (position.avg_cost, position.market, position.gain_pct) == (None, None, None)
    assert position.realized == Decimal("436.60") + Decimal("390.00") - Decimal("360.60")


def test_position_with_an_uncovered_sale_cannot_be_valued() -> None:
    with pytest.raises(ValueError, match="gedeckt"):
        value_position(WELT_ETF, [ORDER_1, SALE], [AT_130], today=VALUATION_DAY)


def test_current_price_is_the_sale_price_when_the_sale_is_the_newest_order() -> None:
    assert current_price([], [ORDER_1, ORDER_2, SALE], as_of=LATER) == PricePoint(
        date(2025, 10, 1), Decimal("140.00"), PriceOrigin.ORDER
    )


def test_position_without_manual_price_is_valued_at_the_sale_price() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2, SALE], [], today=VALUATION_DAY)

    assert position.price == PricePoint(date(2025, 10, 1), Decimal("140.00"), PriceOrigin.ORDER)
    assert position.market == Decimal("420.00")


# The dividends of the intent, net (AC-3).
JUNE = Dividend(1, 1, date(2025, 6, 15), Decimal("8.50"), "Halbjahr")
DECEMBER = Dividend(2, 1, date(2025, 12, 15), Decimal("2.10"), None)


def test_position_with_both_dividends_has_the_total_gain_of_the_intent() -> None:
    position = value_position(
        WELT_ETF, [ORDER_1, ORDER_2, SALE], [AT_130], [JUNE, DECEMBER], today=VALUATION_DAY
    )

    assert position.dividends == Decimal("10.60")
    assert position.total_cost == Decimal("1602.00")
    assert position.total_gain == Decimal("476.60")
    assert position.total_pct == Decimal("476.60") / Decimal("1602.00")
    assert round(position.total_pct * 100, 2) == Decimal("29.75")


def test_position_lists_its_dividends_newest_first() -> None:
    position = value_position(
        WELT_ETF, [ORDER_1, ORDER_2], [AT_130], [JUNE, DECEMBER], today=VALUATION_DAY
    )

    assert position.dividend_list == [DECEMBER, JUNE]


def test_dividends_of_the_same_day_list_the_one_recorded_last_first() -> None:
    again = Dividend(3, 1, JUNE.date, Decimal("1.00"), None)

    position = value_position(WELT_ETF, [ORDER_1], [], [again, JUNE], today=VALUATION_DAY)

    assert position.dividend_list == [again, JUNE]


def test_position_without_dividends_has_the_unrealized_gain_as_total() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2], [AT_130], [], today=VALUATION_DAY)

    assert position.dividends == Decimal(0)
    assert position.dividend_list == []
    assert position.total_cost == Decimal("1602.00")
    assert position.total_gain == Decimal("348.00")
    assert position.total_pct == position.gain_pct


def test_closed_position_totals_its_realized_gain_and_dividends() -> None:
    rest = Trade(
        4, 1, TradeKind.SELL, date(2025, 11, 1), 3, Decimal("130.00"), Decimal(0), None, None
    )

    position = value_position(
        WELT_ETF, [ORDER_1, ORDER_2, SALE, rest], [AT_130], [JUNE], today=VALUATION_DAY
    )

    assert position.closed
    assert position.gain == Decimal(0)
    assert position.total_cost == Decimal("1602.00")
    assert position.total_gain == position.realized + Decimal("8.50")
    assert position.total_pct == position.total_gain / Decimal("1602.00")


# The second position of the wireframe: 20 x 45,00 + 100,00 costs, valued at its order price.
EXAMPLE_STOCK = Security(2, "DE0007164600", "Beispiel-Aktie", SecurityType.STOCK)
STOCK_ORDER = Trade(
    3, 2, TradeKind.BUY, date(2025, 3, 1), 20, Decimal("45.00"), Decimal("100.00"), None, None
)


def _two_positions() -> list[PositionValue]:
    return [
        value_position(WELT_ETF, [ORDER_1, ORDER_2], [AT_130], today=VALUATION_DAY),
        value_position(EXAMPLE_STOCK, [STOCK_ORDER], [], today=VALUATION_DAY),
    ]


def test_depot_sums_cost_market_and_gain_of_its_positions() -> None:
    depot = value_depot(_two_positions(), today=VALUATION_DAY)

    assert depot.cost == Decimal("2602.00")
    assert depot.market == Decimal("2850.00")
    assert depot.gain == Decimal("248.00")


def test_depot_gain_pct_is_sum_of_gain_over_sum_of_cost_not_the_mean() -> None:
    positions = _two_positions()

    depot = value_depot(positions, today=VALUATION_DAY)

    assert depot.gain_pct == Decimal("248.00") / Decimal("2602.00")
    assert round(depot.gain_pct * 100, 2) == Decimal("9.53")
    mean = sum((p.gain_pct for p in positions if p.gain_pct is not None), Decimal(0)) / 2
    assert round(mean * 100, 2) == Decimal("5.86")
    assert depot.gain_pct != mean


def test_depot_sorts_its_positions_by_name() -> None:
    depot = value_depot(_two_positions(), today=VALUATION_DAY)

    assert [p.security.name for p in depot.positions] == ["Beispiel-Aktie", "Welt-ETF"]


def test_depot_sorts_names_regardless_of_case() -> None:
    lower = Security(3, "US0378331005", "apfel AG", SecurityType.STOCK)
    positions = [*_two_positions(), value_position(lower, [STOCK_ORDER], [], today=VALUATION_DAY)]

    depot = value_depot(positions, today=VALUATION_DAY)

    assert [p.security.name for p in depot.positions] == ["apfel AG", "Beispiel-Aktie", "Welt-ETF"]


def test_empty_depot_has_zero_sums() -> None:
    depot = value_depot([], today=VALUATION_DAY)

    assert depot.positions == []
    assert (depot.cost, depot.market, depot.gain, depot.gain_pct) == (Decimal(0),) * 4


def test_depot_values_only_the_open_shares_of_a_sold_position() -> None:
    rest = Trade(
        5, 2, TradeKind.SELL, date(2025, 4, 1), 20, Decimal("50.00"), Decimal(0), None, None
    )
    positions = [
        value_position(WELT_ETF, [ORDER_1, ORDER_2, SALE], [AT_130], today=VALUATION_DAY),
        value_position(EXAMPLE_STOCK, [STOCK_ORDER, rest], [], today=VALUATION_DAY),
    ]

    depot = value_depot(positions, today=VALUATION_DAY)

    assert depot.cost == Decimal("360.60")
    assert depot.market == Decimal("390.00")
    assert depot.gain == Decimal("29.40")


# The closed position of the wireframe: bought and sold completely with 50,00 gain.
OLD_STOCK = Security(4, "US0378331005", "Alt-Aktie", SecurityType.STOCK)
OLD_BUY = Trade(6, 4, TradeKind.BUY, date(2025, 1, 2), 10, Decimal("50.00"), Decimal(0), None, None)
OLD_SELL = Trade(
    7, 4, TradeKind.SELL, date(2025, 5, 2), 10, Decimal("55.00"), Decimal(0), None, None
)


def _open_positions_after_the_sale() -> list[PositionValue]:
    return [
        value_position(WELT_ETF, [ORDER_1, ORDER_2, SALE], [AT_130], today=VALUATION_DAY),
        value_position(EXAMPLE_STOCK, [STOCK_ORDER], [], today=VALUATION_DAY),
    ]


def _depot_with_a_closed_position() -> list[PositionValue]:
    return [
        *_open_positions_after_the_sale(),
        value_position(OLD_STOCK, [OLD_BUY, OLD_SELL], [], today=VALUATION_DAY),
    ]


def test_depot_sums_open_shares_and_the_realized_gain_of_every_position() -> None:
    depot = value_depot(_depot_with_a_closed_position(), today=VALUATION_DAY)

    assert depot.cost == Decimal("1360.60")
    assert depot.market == Decimal("1290.00")
    assert depot.gain == Decimal("-70.60")
    assert depot.gain_pct == Decimal("-70.60") / Decimal("1360.60")
    assert round(depot.gain_pct * 100, 2) == Decimal("-5.19")
    assert depot.realized == Decimal("486.60")


def test_depot_lists_the_closed_position_by_name() -> None:
    depot = value_depot(_depot_with_a_closed_position(), today=VALUATION_DAY)

    assert [(p.security.name, p.closed) for p in depot.positions] == [
        ("Alt-Aktie", True),
        ("Beispiel-Aktie", False),
        ("Welt-ETF", False),
    ]


def test_closed_position_changes_only_the_realized_sum_of_the_depot() -> None:
    with_closed = value_depot(_depot_with_a_closed_position(), today=VALUATION_DAY)
    without = value_depot(_open_positions_after_the_sale(), today=VALUATION_DAY)

    sums = (with_closed.cost, with_closed.market, with_closed.gain, with_closed.gain_pct)
    assert sums == (without.cost, without.market, without.gain, without.gain_pct)
    assert with_closed.realized - without.realized == Decimal("50.00")


def test_empty_depot_has_no_realized_gain() -> None:
    assert value_depot([], today=VALUATION_DAY).realized == Decimal(0)


def _depot_of_ac_6() -> list[PositionValue]:
    """Welt-ETF after the sale with both dividends, and Beispiel-Aktie without dividends."""
    return [
        value_position(
            WELT_ETF, [ORDER_1, ORDER_2, SALE], [AT_130], [JUNE, DECEMBER], today=VALUATION_DAY
        ),
        value_position(EXAMPLE_STOCK, [STOCK_ORDER], [], today=VALUATION_DAY),
    ]


def test_depot_sums_dividends_and_total_gain_of_ac_6() -> None:
    depot = value_depot(_depot_of_ac_6(), today=VALUATION_DAY)

    assert depot.dividends == Decimal("10.60")
    assert depot.total_cost == Decimal("2602.00")
    assert depot.total_gain == Decimal("376.60")
    assert depot.total_pct == Decimal("376.60") / Decimal("2602.00")
    assert round(depot.total_pct * 100, 2) == Decimal("14.47")


def test_depot_total_pct_is_weighted_by_cost_not_the_mean() -> None:
    positions = _depot_of_ac_6()

    depot = value_depot(positions, today=VALUATION_DAY)

    mean = sum((p.total_pct for p in positions), Decimal(0)) / 2
    assert round(mean * 100, 2) == Decimal("9.88")
    assert depot.total_pct != mean


def test_depot_total_is_gain_plus_realized_plus_dividends() -> None:
    depot = value_depot(_depot_of_ac_6(), today=VALUATION_DAY)

    assert depot.total_gain == depot.gain + depot.realized + depot.dividends


def test_closed_position_counts_in_the_dividends_and_totals_of_the_depot() -> None:
    old_dividend = Dividend(3, 4, date(2025, 4, 1), Decimal("5.00"), None)
    positions = [
        *_depot_of_ac_6(),
        value_position(OLD_STOCK, [OLD_BUY, OLD_SELL], [], [old_dividend], today=VALUATION_DAY),
    ]

    depot = value_depot(positions, today=VALUATION_DAY)

    assert depot.dividends == Decimal("15.60")
    assert depot.total_cost == Decimal("3102.00")
    assert depot.total_gain == Decimal("431.60")
    assert depot.total_pct == Decimal("431.60") / Decimal("3102.00")


def test_empty_depot_has_zero_totals() -> None:
    depot = value_depot([], today=VALUATION_DAY)

    sums = (depot.dividends, depot.total_cost, depot.total_gain, depot.total_pct)
    assert sums == (Decimal(0),) * 4


def test_cash_flows_of_the_welt_etf_with_its_market_value() -> None:
    flows = cash_flows([ORDER_1, ORDER_2, SALE], [JUNE, DECEMBER], Decimal("390.00"), VALUATION_DAY)

    assert flows == [
        (date(2025, 2, 1), Decimal("-1001.00")),
        (date(2025, 6, 15), Decimal("8.50")),
        (date(2025, 8, 1), Decimal("-601.00")),
        (date(2025, 10, 1), Decimal("1678.00")),
        (date(2025, 12, 15), Decimal("2.10")),
        (VALUATION_DAY, Decimal("390.00")),
    ]


def test_cash_flows_of_a_closed_position_have_no_market_value() -> None:
    rest = Trade(
        4, 1, TradeKind.SELL, VALUATION_DAY, 3, Decimal("135.00"), Decimal("1.00"), None, None
    )

    flows = cash_flows([ORDER_1, ORDER_2, SALE, rest], [], Decimal(0), VALUATION_DAY)

    assert flows == [
        (date(2025, 2, 1), Decimal("-1001.00")),
        (date(2025, 8, 1), Decimal("-601.00")),
        (date(2025, 10, 1), Decimal("1678.00")),
        (VALUATION_DAY, Decimal("404.00")),
    ]


def test_welt_etf_has_the_return_per_year_of_ac_1() -> None:
    position = value_position(
        WELT_ETF, [ORDER_1, ORDER_2, SALE], [AT_130], [JUNE, DECEMBER], today=VALUATION_DAY
    )

    assert position.xirr == Decimal("0.5911")


# The Beispiel-Aktie of ext-0006: bought 334 days before the valuation day.
APRIL_STOCK_ORDER = Trade(
    8, 2, TradeKind.BUY, date(2025, 4, 1), 20, Decimal("45.00"), Decimal("100.00"), None, None
)


def test_position_held_less_than_a_year_has_no_return_per_year() -> None:
    position = value_position(EXAMPLE_STOCK, [APRIL_STOCK_ORDER], [], today=VALUATION_DAY)

    assert position.market == Decimal("900.00")
    assert position.xirr is None


def _welt_etf_sold_on(day: date) -> PositionValue:
    rest = Trade(4, 1, TradeKind.SELL, day, 3, Decimal("135.00"), Decimal("1.00"), None, None)
    trades = [ORDER_1, ORDER_2, SALE, rest]
    return value_position(WELT_ETF, trades, [AT_130], [JUNE, DECEMBER], today=VALUATION_DAY)


def test_closed_position_yields_its_return_up_to_the_last_sale() -> None:
    position = _welt_etf_sold_on(VALUATION_DAY)

    assert position.closed
    assert position.xirr == Decimal("0.6072")


def test_closed_position_sold_within_a_year_has_no_return_per_year() -> None:
    position = _welt_etf_sold_on(date(2026, 1, 15))

    assert position.closed
    assert position.xirr is None


def test_return_per_year_counts_the_market_value_on_the_valuation_day() -> None:
    later = date(2027, 3, 1)
    trades = [ORDER_1, ORDER_2, SALE]

    on_valuation_day = value_position(WELT_ETF, trades, [AT_130], today=VALUATION_DAY)
    a_year_later = value_position(WELT_ETF, trades, [AT_130], today=later)

    assert on_valuation_day.xirr is not None
    assert a_year_later.xirr is not None
    assert a_year_later.xirr < on_valuation_day.xirr


def _depot_of_ac_3() -> list[PositionValue]:
    """Welt-ETF at the end of ext-0005, and Beispiel-Aktie bought 334 days ago."""
    return [
        value_position(
            WELT_ETF, [ORDER_1, ORDER_2, SALE], [AT_130], [JUNE, DECEMBER], today=VALUATION_DAY
        ),
        value_position(EXAMPLE_STOCK, [APRIL_STOCK_ORDER], [], today=VALUATION_DAY),
    ]


def test_depot_return_per_year_comes_from_all_payments_of_ac_3() -> None:
    positions = _depot_of_ac_3()

    depot = value_depot(positions, today=VALUATION_DAY)

    assert [p.xirr for p in depot.positions] == [None, Decimal("0.5911")]
    assert depot.xirr == Decimal("0.2257")


def test_depot_return_per_year_counts_the_market_value_on_the_valuation_day() -> None:
    positions = _depot_of_ac_3()

    a_year_later = value_depot(positions, today=date(2027, 3, 1))

    assert a_year_later.xirr is not None
    assert a_year_later.xirr < Decimal("0.2257")


def test_depot_return_per_year_counts_the_payments_of_a_closed_position_as_in_ac_4() -> None:
    stock = value_position(EXAMPLE_STOCK, [APRIL_STOCK_ORDER], [], today=VALUATION_DAY)
    closed = _welt_etf_sold_on(VALUATION_DAY)

    with_closed = value_depot([closed, stock], today=VALUATION_DAY)
    without = value_depot([stock], today=VALUATION_DAY)

    assert with_closed.xirr == Decimal("0.2340")
    assert without.xirr is None


def test_depot_with_a_position_sold_within_a_year_still_counts_its_payments() -> None:
    stock = value_position(EXAMPLE_STOCK, [APRIL_STOCK_ORDER], [], today=VALUATION_DAY)

    depot = value_depot([_welt_etf_sold_on(date(2026, 1, 15)), stock], today=VALUATION_DAY)

    assert depot.xirr == Decimal("0.2404")


def test_empty_depot_has_no_return_per_year() -> None:
    assert value_depot([], today=VALUATION_DAY).xirr is None


def _depot_to_sort() -> list[PositionValue]:
    """The depot of the intent: Welt-ETF, Beispiel-Aktie without a return per year, Alt-Aktie."""
    return [
        *_depot_of_ac_3(),
        value_position(OLD_STOCK, [OLD_BUY, OLD_SELL], [], today=VALUATION_DAY),
    ]


A, B, W = "Alt-Aktie", "Beispiel-Aktie", "Welt-ETF"


# The closed Alt-Aktie shows a dash for price, cost, market value and gain, so it stands at the
# end of those columns like a value that does not exist. Equal values stand by name A to Z.
@pytest.mark.parametrize(
    ("column", "ascending", "descending"),
    [
        (DepotColumn.NAME, [A, B, W], [W, B, A]),
        (DepotColumn.QUANTITY, [A, W, B], [B, W, A]),
        (DepotColumn.PRICE, [B, W, A], [W, B, A]),
        (DepotColumn.COST, [W, B, A], [B, W, A]),
        (DepotColumn.MARKET_VALUE, [W, B, A], [B, W, A]),
        (DepotColumn.GAIN, [B, W, A], [W, B, A]),
        (DepotColumn.GAIN_PCT, [B, W, A], [W, B, A]),
        (DepotColumn.AVG_PRICE_GAP, [B, W, A], [W, B, A]),
        (DepotColumn.REALIZED, [B, A, W], [W, A, B]),
        (DepotColumn.DIVIDENDS, [A, B, W], [W, A, B]),
        (DepotColumn.TOTAL_GAIN, [B, A, W], [W, A, B]),
        (DepotColumn.TOTAL_PCT, [B, A, W], [W, A, B]),
        (DepotColumn.XIRR, [W, A, B], [W, A, B]),
        # A closed position has paid its costs, so it sorts by them like an open one.
        (DepotColumn.ORDER_COSTS, [A, W, B], [B, W, A]),
        (DepotColumn.COST_RATIO, [A, W, B], [B, W, A]),
    ],
)
def test_sort_positions_by_every_column_in_both_directions(
    column: DepotColumn, ascending: list[str], descending: list[str]
) -> None:
    positions = _depot_to_sort()

    up = sort_positions(positions, column, descending=False)
    down = sort_positions(positions, column, descending=True)

    assert [p.security.name for p in up] == ascending
    assert [p.security.name for p in down] == descending


def test_depot_columns_are_the_fifteen_columns_of_the_depot() -> None:
    assert [c.value for c in DepotColumn] == [
        "name",
        "quantity",
        "price",
        "cost",
        "market_value",
        "gain",
        "gain_pct",
        "avg_price_gap",
        "realized",
        "dividends",
        "total_gain",
        "total_pct",
        "xirr",
        "order_costs",
        "cost_ratio",
    ]


@pytest.mark.parametrize("descending", [False, True])
def test_positions_without_a_return_per_year_stand_at_the_end_as_in_ac_2(
    descending: bool,
) -> None:
    ordered = sort_positions(_depot_to_sort(), DepotColumn.XIRR, descending=descending)

    assert [p.xirr for p in ordered] == [Decimal("0.5911"), None, None]


@pytest.mark.parametrize("descending", [False, True])
def test_positions_without_a_gain_in_percent_stand_at_the_end(descending: bool) -> None:
    ordered = sort_positions(_depot_to_sort(), DepotColumn.GAIN_PCT, descending=descending)

    assert ordered[-1].gain_pct is None
    assert all(p.gain_pct is not None for p in ordered[:-1])


def test_positions_with_equal_values_stand_by_name() -> None:
    lower = Security(3, "US0378331005", "apfel AG", SecurityType.STOCK)
    same = value_position(lower, [APRIL_STOCK_ORDER], [], today=VALUATION_DAY)
    positions = [*_depot_of_ac_3(), same]

    up = sort_positions(positions, DepotColumn.GAIN, descending=False)
    down = sort_positions(positions, DepotColumn.GAIN, descending=True)

    assert [p.security.name for p in up] == ["apfel AG", B, W]
    assert [p.security.name for p in down] == [W, "apfel AG", B]


def test_sort_by_name_ignores_case_as_in_ac_6() -> None:
    lower = Security(3, "US0378331005", "apfel AG", SecurityType.STOCK)
    positions = [*_depot_of_ac_3(), value_position(lower, [STOCK_ORDER], [], today=VALUATION_DAY)]

    up = sort_positions(positions, DepotColumn.NAME, descending=False)
    down = sort_positions(positions, DepotColumn.NAME, descending=True)

    assert [p.security.name for p in up] == ["apfel AG", B, W]
    assert [p.security.name for p in down] == [W, B, "apfel AG"]


def test_sort_positions_keeps_the_list_it_sorts() -> None:
    positions = _depot_to_sort()

    sort_positions(positions, DepotColumn.GAIN, descending=True)

    assert [p.security.name for p in positions] == [W, B, A]


def test_allocation_by_security_has_the_shares_of_ac_3_without_the_closed_position() -> None:
    shares = allocation(_depot_with_a_closed_position(), "security")

    assert shares == [
        Share("Beispiel-Aktie", Decimal("900.00"), Decimal("69.77")),
        Share("Welt-ETF", Decimal("390.00"), Decimal("30.23")),
    ]
    assert sum(s.pct for s in shares) == Decimal("100.00")


def test_allocation_by_type_has_the_shares_of_ac_3_without_the_closed_position() -> None:
    shares = allocation(_depot_with_a_closed_position(), "type")

    assert shares == [
        Share("Aktie", Decimal("900.00"), Decimal("69.77")),
        Share("ETF", Decimal("390.00"), Decimal("30.23")),
    ]
    assert sum(s.pct for s in shares) == Decimal("100.00")


def test_allocation_by_type_sums_the_positions_of_one_type() -> None:
    other_stock = Security(5, "US5949181045", "Zweit-Aktie", SecurityType.STOCK)
    positions = [
        *_depot_with_a_closed_position(),
        value_position(other_stock, [STOCK_ORDER], [], today=VALUATION_DAY),
    ]

    shares = allocation(positions, "type")

    assert [(s.label, s.value, s.pct) for s in shares] == [
        ("Aktie", Decimal("1800.00"), Decimal("82.19")),
        ("ETF", Decimal("390.00"), Decimal("17.81")),
    ]


def test_allocation_of_only_closed_positions_is_empty() -> None:
    closed = value_position(OLD_STOCK, [OLD_BUY, OLD_SELL], [], today=VALUATION_DAY)

    assert allocation([closed], "security") == []
    assert allocation([closed], "type") == []


# The manual price of the intent, after the sale; a price after it moves the chart, not the trades.
JANUARY_PRICE = ManualPrice(1, date(2026, 1, 15), PRICE)


def test_price_series_of_the_welt_etf_has_the_four_known_prices_of_ac_5() -> None:
    series = price_series([ORDER_1, ORDER_2, SALE], [JANUARY_PRICE])

    assert series == [
        (date(2025, 2, 1), Decimal("100.00"), PriceOrigin.ORDER),
        (date(2025, 8, 1), Decimal("120.00"), PriceOrigin.ORDER),
        (date(2025, 10, 1), Decimal("140.00"), PriceOrigin.ORDER),
        (date(2026, 1, 15), Decimal("130.00"), PriceOrigin.MANUAL),
    ]


def test_price_series_takes_the_manual_price_on_the_day_of_an_order() -> None:
    same_day = ManualPrice(1, ORDER_2.date, Decimal("119.00"))

    series = price_series([ORDER_1, ORDER_2], [same_day])

    assert series[-1] == (ORDER_2.date, Decimal("119.00"), PriceOrigin.MANUAL)
    assert len(series) == 2


def test_price_series_takes_the_order_recorded_last_on_one_day() -> None:
    later = Trade(4, 1, TradeKind.BUY, ORDER_2.date, 1, Decimal("121.50"), Decimal(0), None, None)

    series = price_series([ORDER_1, ORDER_2, later], [])

    assert series[-1] == (ORDER_2.date, Decimal("121.50"), PriceOrigin.ORDER)


def test_trade_marks_of_the_welt_etf_are_the_two_purchases_and_the_sale_of_ac_5() -> None:
    marks = trade_marks([SALE, ORDER_2, ORDER_1])

    assert marks == [
        (date(2025, 2, 1), TradeKind.BUY, 10, Decimal("100.00")),
        (date(2025, 8, 1), TradeKind.BUY, 5, Decimal("120.00")),
        (date(2025, 10, 1), TradeKind.SELL, 12, Decimal("140.00")),
    ]


# AC-5 of ext-0011: a manual, a fetched and an order price on the day of order 2.
SAME_DAY_MANUAL = ManualPrice(1, ORDER_2.date, Decimal("118.00"))
SAME_DAY_FETCHED = FetchedPrice(1, ORDER_2.date, Decimal("119.00"))


def test_manual_price_beats_fetched_and_order_price_of_the_same_day() -> None:
    point = current_price([SAME_DAY_MANUAL], [ORDER_1, ORDER_2], LATER, [SAME_DAY_FETCHED])

    assert point == PricePoint(ORDER_2.date, Decimal("118.00"), PriceOrigin.MANUAL)


def test_manual_price_beats_a_fetched_price_of_the_same_day() -> None:
    point = current_price([SAME_DAY_MANUAL], [ORDER_1], LATER, [SAME_DAY_FETCHED])

    assert point == PricePoint(ORDER_2.date, Decimal("118.00"), PriceOrigin.MANUAL)


def test_fetched_price_beats_the_order_price_of_the_same_day() -> None:
    point = current_price([], [ORDER_1, ORDER_2], LATER, [SAME_DAY_FETCHED])

    assert point == PricePoint(ORDER_2.date, Decimal("119.00"), PriceOrigin.FETCHED)


def test_newest_fetched_price_up_to_the_day_is_the_current_price() -> None:
    older = FetchedPrice(1, date(2026, 12, 1), Decimal("128.00"))
    newer = FetchedPrice(1, date(2026, 12, 14), Decimal("131.20"))

    point = current_price([AT_130], [ORDER_1, ORDER_2], date(2026, 12, 10), [newer, older])

    assert point == PricePoint(date(2026, 12, 1), Decimal("128.00"), PriceOrigin.FETCHED)


def test_later_order_price_beats_an_older_fetched_price() -> None:
    older = FetchedPrice(1, date(2025, 3, 1), Decimal("105.00"))

    point = current_price([], [ORDER_1, ORDER_2], LATER, [older])

    assert point == PricePoint(ORDER_2.date, Decimal("120.00"), PriceOrigin.ORDER)


def test_price_series_ranks_manual_over_fetched_over_order_on_one_day() -> None:
    fetched_alone = FetchedPrice(1, date(2025, 9, 1), Decimal("125.00"))
    fetched_on_order_1 = FetchedPrice(1, ORDER_1.date, Decimal("100.50"))

    series = price_series(
        [ORDER_1, ORDER_2], [SAME_DAY_MANUAL], [SAME_DAY_FETCHED, fetched_alone, fetched_on_order_1]
    )

    assert series == [
        (ORDER_1.date, Decimal("100.50"), PriceOrigin.FETCHED),
        (ORDER_2.date, Decimal("118.00"), PriceOrigin.MANUAL),
        (date(2025, 9, 1), Decimal("125.00"), PriceOrigin.FETCHED),
    ]


def test_value_position_values_at_the_fetched_price() -> None:
    fetched = FetchedPrice(1, date(2026, 12, 5), Decimal("131.20"))

    value = value_position(WELT_ETF, [ORDER_1, ORDER_2], [AT_130], fetched=[fetched], today=LATER)

    assert value.price == PricePoint(date(2026, 12, 5), Decimal("131.20"), PriceOrigin.FETCHED)
    assert value.market == Decimal("1968.00")


# The purchase of the question of 2026-12-19 (ext-0017): the costs of the bank exceed the price.
SMALL_BUY = Trade(
    5, 1, TradeKind.BUY, date(2026, 12, 1), 1, Decimal("16.40"), Decimal("12.40"), None, None
)


def test_average_price_leaves_out_the_costs_that_the_average_cost_holds_as_in_ac_1() -> None:
    position = value_position(WELT_ETF, [SMALL_BUY], [], today=LATER)

    assert position.avg_price == Decimal("16.40")
    assert position.avg_cost == Decimal("28.80")


def test_average_price_counts_only_the_open_shares_by_fifo_as_in_ac_2() -> None:
    first = Trade(
        6, 1, TradeKind.BUY, date(2025, 2, 1), 10, Decimal("100.00"), Decimal("1.00"), None, None
    )
    second = Trade(
        7, 1, TradeKind.BUY, date(2025, 3, 1), 10, Decimal("120.00"), Decimal("1.00"), None, None
    )
    sale = Trade(
        8, 1, TradeKind.SELL, date(2025, 4, 1), 15, Decimal("130.00"), Decimal("1.00"), None, None
    )

    position = value_position(WELT_ETF, [first, second, sale], [], today=LATER)

    assert position.quantity == 5
    assert position.avg_price == Decimal("120.00")


def test_closed_position_has_no_average_price_as_in_ac_4() -> None:
    rest = Trade(
        4, 1, TradeKind.SELL, date(2025, 11, 1), 3, Decimal("130.00"), Decimal(0), None, None
    )

    position = value_position(
        WELT_ETF, [ORDER_1, ORDER_2, SALE, rest], [AT_130], today=VALUATION_DAY
    )

    assert position.avg_price is None


# The examples of ext-0020: bought at 16,40 and priced below, above and on that price.
SPDR = Security(5, "IE00B3YLTY66", "SPDR ACWI IMI", SecurityType.ETF)
SPDR_BUY = Trade(
    9, 5, TradeKind.BUY, date(2025, 6, 2), 10, Decimal("16.40"), Decimal("1.00"), None, None
)


def _spdr_at(price: str) -> PositionValue:
    return value_position(
        SPDR, [SPDR_BUY], [ManualPrice(5, VALUATION_DAY, Decimal(price))], today=VALUATION_DAY
    )


@pytest.mark.parametrize(
    ("price", "percent"),
    [("15.06", "-8.17"), ("19.42", "18.41"), ("16.40", "0.00")],
)
def test_avg_price_gap_of_ac_1_and_ac_2_rounds_to_the_percent_of_the_intent(
    price: str, percent: str
) -> None:
    gap = _spdr_at(price).avg_price_gap

    assert gap is not None
    assert (gap * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal(percent)


def test_avg_price_gap_is_not_rounded() -> None:
    assert _spdr_at("15.06").avg_price_gap == Decimal("-1.34") / Decimal("16.40")
    assert _spdr_at("16.40").avg_price_gap == 0


def test_avg_price_gap_compares_with_the_average_price_without_costs() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2], [AT_130], today=VALUATION_DAY)

    # 15 shares bought at 1.600,00 without costs: 130,00 is 21,875 % above 106,67, exactly,
    # although 1.600,00 / 15 has no exact Decimal, so the gap shows as 21,88 (ADR-0005).
    assert position.avg_price_gap == Decimal("0.21875")


def test_closed_position_has_no_avg_price_gap_as_in_ac_3() -> None:
    closed = value_position(OLD_STOCK, [OLD_BUY, OLD_SELL], [], today=VALUATION_DAY)

    assert closed.avg_price_gap is None


@pytest.mark.parametrize(
    ("descending", "names"),
    [
        (False, ["SPDR ACWI IMI", "apfel AG", B, W, A]),
        (True, [W, "apfel AG", B, "SPDR ACWI IMI", A]),
    ],
)
def test_sort_by_avg_price_gap_puts_the_closed_position_last_as_in_ac_4(
    descending: bool, names: list[str]
) -> None:
    # apfel AG and Beispiel-Aktie stand on their average price, so they stand by name.
    lower = Security(3, "US0378331005", "apfel AG", SecurityType.STOCK)
    positions = [
        *_depot_to_sort(),
        _spdr_at("15.06"),
        value_position(lower, [APRIL_STOCK_ORDER], [], today=VALUATION_DAY),
    ]

    ordered = sort_positions(positions, DepotColumn.AVG_PRICE_GAP, descending=descending)

    assert [p.security.name for p in ordered] == names


# The position of AC-1 of ext-0027: two purchases and a sale, each with costs.
COSTLY = Security(6, "DE000BASF111", "Kosten-Aktie", SecurityType.STOCK)
COSTLY_TRADES = [
    Trade(
        10, 6, TradeKind.BUY, date(2025, 3, 3), 10, Decimal("50.00"), Decimal("5.00"), None, None
    ),
    Trade(
        11, 6, TradeKind.BUY, date(2025, 6, 2), 10, Decimal("60.00"), Decimal("7.00"), None, None
    ),
    Trade(
        12, 6, TradeKind.SELL, date(2025, 9, 1), 5, Decimal("70.00"), Decimal("4.90"), None, None
    ),
]


def _costly() -> PositionValue:
    return value_position(COSTLY, COSTLY_TRADES, [], today=VALUATION_DAY)


def test_order_costs_sum_the_costs_of_purchases_and_sales_as_in_ac_1() -> None:
    position = _costly()

    assert position.order_costs == Decimal("16.90")
    assert position.order_volume == Decimal("1450.00")
    assert position.cost_ratio == Decimal("16.90") / Decimal("1450.00")
    assert pct(position.cost_ratio) == "1,17"


def test_orders_without_costs_have_no_costs_and_no_cost_ratio_as_in_ac_4() -> None:
    closed = value_position(OLD_STOCK, [OLD_BUY, OLD_SELL], [], today=VALUATION_DAY)

    assert closed.order_costs == 0
    assert closed.order_volume == Decimal("1050.00")
    assert closed.cost_ratio == 0
    assert pct(closed.cost_ratio) == "0,00"


def test_depot_divides_the_sums_of_costs_and_volume_also_of_a_closed_position_as_in_ac_2() -> None:
    buy = Trade(
        13, 4, TradeKind.BUY, date(2025, 1, 2), 10, Decimal("50.00"), Decimal("1.00"), None, None
    )
    sell = Trade(
        14, 4, TradeKind.SELL, date(2025, 5, 2), 10, Decimal("55.00"), Decimal("1.00"), None, None
    )
    closed = value_position(OLD_STOCK, [buy, sell], [], today=VALUATION_DAY)

    depot = value_depot([_costly(), closed], today=VALUATION_DAY)

    assert depot.order_costs == Decimal("18.90")
    assert depot.order_volume == Decimal("2500.00")
    # From the sums, not the mean of 1,17 % and 0,19 %, which would show 0,68.
    assert depot.cost_ratio == Decimal("18.90") / Decimal("2500.00")
    assert pct(depot.cost_ratio) == "0,76"


def test_empty_depot_has_a_cost_ratio_of_zero() -> None:
    depot = value_depot([], today=VALUATION_DAY)

    assert depot.order_costs == 0
    assert depot.cost_ratio == 0
