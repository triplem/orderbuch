from datetime import date
from decimal import Decimal

import pytest

from orderbuch.domain.model import ManualPrice, Security, SecurityType, Trade, TradeKind
from orderbuch.domain.performance import performance
from orderbuch.domain.valuation import PositionValue, price_series, value_position

# The today of the intent of ext-0018.
TODAY = date(2026, 12, 19)
WELT_ETF = Security(1, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF)


def _purchase(day: date, price: str) -> Trade:
    return Trade(1, 1, TradeKind.BUY, day, 10, Decimal(price), Decimal("1.00"), None, None)


def _manual(day: date, price: str) -> ManualPrice:
    return ManualPrice(1, day, Decimal(price))


def _position(
    trades: list[Trade], manual: list[ManualPrice]
) -> tuple[PositionValue, list[tuple[date, Decimal]]]:
    position = value_position(WELT_ETF, trades, manual, today=TODAY)
    return position, [(d, p) for d, p, _ in price_series(trades, manual)]


def test_example_of_ac_1() -> None:
    position, series = _position(
        [_purchase(date(2025, 6, 2), "80.00")],
        [_manual(date(2026, 6, 1), "100.00"), _manual(date(2026, 12, 18), "88.00")],
    )

    result = performance(position, series, TODAY)

    assert result.position == position
    assert result.ytd == Decimal("0.1")
    assert result.from_high == Decimal("-0.12")
    assert result.since_purchase == Decimal("0.1")
    assert result.prices == series


def test_ytd_counts_the_last_price_on_or_before_the_year_end() -> None:
    position, series = _position(
        [_purchase(date(2025, 6, 2), "70.00")],
        [
            _manual(date(2025, 12, 31), "80.00"),
            _manual(date(2026, 1, 2), "60.00"),
            _manual(date(2026, 12, 18), "88.00"),
        ],
    )

    assert performance(position, series, TODAY).ytd == Decimal("0.1")


def test_without_a_price_before_the_year_end_ytd_is_none_as_in_ac_2() -> None:
    position, series = _position(
        [_purchase(date(2026, 1, 2), "80.00")], [_manual(date(2026, 12, 18), "88.00")]
    )

    assert performance(position, series, TODAY).ytd is None


def test_a_price_before_52_weeks_does_not_count_for_the_high() -> None:
    position, series = _position(
        [_purchase(date(2025, 6, 2), "80.00")],
        [
            _manual(date(2025, 12, 19), "150.00"),
            _manual(date(2025, 12, 20), "110.00"),
            _manual(date(2026, 12, 18), "88.00"),
        ],
    )

    assert performance(position, series, TODAY).from_high == Decimal("-0.2")


def test_the_last_price_always_counts_for_the_high() -> None:
    position, series = _position([_purchase(date(2024, 3, 1), "50.00")], [])

    result = performance(position, series, TODAY)

    assert result.from_high == Decimal(0)
    assert result.since_purchase == Decimal(0)


def test_since_purchase_is_against_the_average_price_without_costs() -> None:
    trades = [
        _purchase(date(2026, 2, 2), "80.00"),
        Trade(2, 1, TradeKind.BUY, date(2026, 3, 2), 10, Decimal("120.00"), Decimal(5), None, None),
    ]
    position, series = _position(trades, [_manual(date(2026, 12, 18), "110.00")])

    assert performance(position, series, TODAY).since_purchase == Decimal("0.1")


def test_a_closed_position_has_no_performance() -> None:
    sale = Trade(
        2, 1, TradeKind.SELL, date(2026, 3, 2), 10, Decimal("90.00"), Decimal(0), None, None
    )
    position, series = _position([_purchase(date(2026, 2, 2), "80.00"), sale], [])

    with pytest.raises(ValueError, match="geschlossene Position"):
        performance(position, series, TODAY)
