from datetime import date
from decimal import Decimal

from orderbuch.domain.history import HistoryPoint, SecurityData, depot_history, month_ends
from orderbuch.domain.model import (
    FetchedPrice,
    ManualPrice,
    Security,
    SecurityType,
    Trade,
    TradeKind,
)

WELT_ETF = Security(1, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF)
ORDER_1 = Trade(
    1, 1, TradeKind.BUY, date(2025, 2, 1), 10, Decimal("100.00"), Decimal("1.00"), None, None
)
ORDER_2 = Trade(
    2, 1, TradeKind.BUY, date(2025, 8, 1), 5, Decimal("120.00"), Decimal("1.00"), None, None
)
SALE = Trade(
    3, 1, TradeKind.SELL, date(2025, 10, 1), 12, Decimal("140.00"), Decimal("2.00"), None, None
)
# The manual price of the intent, entered after the month end of December.
JANUARY_PRICE = ManualPrice(1, date(2026, 1, 15), Decimal("130.00"))
TODAY = date(2026, 3, 1)
WELT_ETF_DATA = SecurityData(WELT_ETF, [ORDER_1, ORDER_2, SALE], [JANUARY_PRICE])


def _points(holdings: list[SecurityData]) -> dict[date, HistoryPoint]:
    return {p.day: p for p in depot_history(holdings, TODAY)}


def test_month_ends_run_from_the_month_of_the_first_order_to_today() -> None:
    assert month_ends(date(2025, 2, 1), TODAY) == [
        date(2025, 2, 28),
        date(2025, 3, 31),
        date(2025, 4, 30),
        date(2025, 5, 31),
        date(2025, 6, 30),
        date(2025, 7, 31),
        date(2025, 8, 31),
        date(2025, 9, 30),
        date(2025, 10, 31),
        date(2025, 11, 30),
        date(2025, 12, 31),
        date(2026, 1, 31),
        date(2026, 2, 28),
        TODAY,
    ]


def test_month_ends_cross_the_turn_of_the_year() -> None:
    assert month_ends(date(2025, 12, 10), date(2026, 1, 5)) == [
        date(2025, 12, 31),
        date(2026, 1, 5),
    ]


def test_month_ends_know_the_29th_of_february_of_a_leap_year() -> None:
    assert month_ends(date(2028, 1, 15), date(2028, 3, 10)) == [
        date(2028, 1, 31),
        date(2028, 2, 29),
        date(2028, 3, 10),
    ]


def test_month_end_on_the_day_today_counts_once() -> None:
    assert month_ends(date(2026, 1, 3), date(2026, 2, 28)) == [
        date(2026, 1, 31),
        date(2026, 2, 28),
    ]


def test_month_ends_of_a_first_order_today_are_only_today() -> None:
    assert month_ends(TODAY, TODAY) == [TODAY]


def test_history_of_the_welt_etf_has_the_points_of_ac_1() -> None:
    points = _points([WELT_ETF_DATA])

    assert points[date(2025, 7, 31)] == HistoryPoint(
        date(2025, 7, 31), Decimal("1000.00"), Decimal("1001.00")
    )
    assert points[date(2025, 8, 31)] == HistoryPoint(
        date(2025, 8, 31), Decimal("1800.00"), Decimal("1602.00")
    )
    assert points[date(2025, 10, 31)] == HistoryPoint(
        date(2025, 10, 31), Decimal("420.00"), Decimal("360.60")
    )
    assert points[date(2026, 1, 31)] == HistoryPoint(
        date(2026, 1, 31), Decimal("390.00"), Decimal("360.60")
    )


def test_history_starts_with_the_first_month_end_and_ends_today() -> None:
    history = depot_history([WELT_ETF_DATA], TODAY)

    assert history[0].day == date(2025, 2, 28)
    assert history[-1] == HistoryPoint(TODAY, Decimal("390.00"), Decimal("360.60"))


def test_price_entered_after_a_month_end_counts_only_from_its_day_as_in_ac_2() -> None:
    points = _points([WELT_ETF_DATA])

    assert points[date(2025, 12, 31)].market_value == Decimal("420.00")


def test_history_sums_the_securities_and_counts_one_without_shares_as_zero() -> None:
    stock = Security(2, "DE0007164600", "Beispiel-Aktie", SecurityType.STOCK)
    stock_order = Trade(
        4, 2, TradeKind.BUY, date(2025, 4, 1), 20, Decimal("49.95"), Decimal("1.00"), None, None
    )
    stock_price = ManualPrice(2, date(2026, 2, 15), Decimal("45.00"))
    points = _points([WELT_ETF_DATA, SecurityData(stock, [stock_order], [stock_price])])

    assert points[date(2025, 3, 31)] == HistoryPoint(
        date(2025, 3, 31), Decimal("1000.00"), Decimal("1001.00")
    )
    assert points[TODAY] == HistoryPoint(
        TODAY, Decimal("390.00") + Decimal("900.00"), Decimal("360.60") + Decimal("1000.00")
    )


def test_history_without_orders_is_empty() -> None:
    assert depot_history([SecurityData(WELT_ETF, [], [])], TODAY) == []


def test_history_values_a_month_end_at_the_fetched_price() -> None:
    fetched = FetchedPrice(1, date(2026, 1, 30), Decimal("135.00"))
    data = SecurityData(WELT_ETF, [ORDER_1, ORDER_2, SALE], [JANUARY_PRICE], [fetched])

    assert _points([data])[date(2026, 1, 31)].market_value == Decimal("405.00")


def test_security_data_has_no_fetched_prices_by_default() -> None:
    assert WELT_ETF_DATA.fetched == []
