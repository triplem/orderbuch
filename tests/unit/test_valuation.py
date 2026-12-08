from datetime import date
from decimal import Decimal

import pytest

from orderbuch.domain.model import PriceOrigin, PricePoint, Purchase, Security, SecurityType
from orderbuch.domain.valuation import current_price, order_cost, value_order, value_position

WELT_ETF = Security(1, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF)
ORDER_1 = Purchase(1, 1, date(2025, 2, 1), 10, Decimal("100.00"), Decimal("1.00"), None, None)
ORDER_2 = Purchase(2, 1, date(2025, 8, 1), 5, Decimal("120.00"), Decimal("1.00"), None, None)
PRICE = Decimal("130.00")
# The price of AC-6 and AC-7; manual prices are recorded from INC-3 on.
AT_130 = PricePoint(date(2026, 12, 5), PRICE, PriceOrigin.MANUELL)


def test_cost_of_an_order_is_quantity_times_price_plus_costs() -> None:
    assert order_cost(ORDER_1) == Decimal("1001.00")


def test_cost_keeps_full_precision() -> None:
    order = Purchase(None, 1, date(2025, 2, 1), 3, Decimal("33.3333"), Decimal("0.995"), None, None)
    assert order_cost(order) == Decimal("100.9949")


def test_current_price_without_manual_prices_is_the_price_of_the_newest_order() -> None:
    assert current_price([ORDER_2, ORDER_1]) == PricePoint(
        date(2025, 8, 1), Decimal("120.00"), PriceOrigin.ORDER
    )


def test_current_price_on_the_same_day_is_the_order_recorded_last() -> None:
    later = Purchase(3, 1, date(2025, 8, 1), 1, Decimal("121.50"), Decimal(0), None, None)

    point = current_price([ORDER_1, ORDER_2, later])

    assert point is not None
    assert point.price == Decimal("121.50")


def test_current_price_without_orders_is_none() -> None:
    assert current_price([]) is None


def test_value_of_order_1_at_130() -> None:
    value = value_order(ORDER_1, PRICE)

    assert value.purchase == ORDER_1
    assert value.cost == Decimal("1001.00")
    assert value.market == Decimal("1300.00")
    assert value.gain == Decimal("299.00")
    assert value.gain_pct == Decimal("299.00") / Decimal("1001.00")


def test_value_of_order_2_at_130() -> None:
    value = value_order(ORDER_2, PRICE)

    assert value.cost == Decimal("601.00")
    assert value.market == Decimal("650.00")
    assert value.gain == Decimal("49.00")
    assert value.gain_pct == Decimal("49.00") / Decimal("601.00")


def test_value_of_an_order_with_a_loss_is_negative() -> None:
    value = value_order(ORDER_2, Decimal("120.00"))

    assert value.gain == Decimal("-1.00")
    assert value.gain_pct < 0


def test_value_of_the_position_at_130() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2], AT_130)

    assert position.security == WELT_ETF
    assert position.quantity == 15
    assert position.avg_cost == Decimal("106.80")
    assert position.cost == Decimal("1602.00")
    assert position.market == Decimal("1950.00")
    assert position.gain == Decimal("348.00")
    assert position.gain_pct == Decimal("348.00") / Decimal("1602.00")
    assert position.price == AT_130


def test_position_gain_pct_is_weighted_by_cost_not_the_mean_of_the_orders() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2], AT_130)

    mean = sum((o.gain_pct for o in position.orders), Decimal(0)) / 2
    assert position.gain_pct != mean


def test_position_without_manual_price_uses_the_newest_order() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2])

    assert position.price == PricePoint(date(2025, 8, 1), Decimal("120.00"), PriceOrigin.ORDER)
    assert position.market == Decimal("1800.00")
    assert position.gain == Decimal("198.00")


def test_position_lists_its_orders_newest_first() -> None:
    position = value_position(WELT_ETF, [ORDER_1, ORDER_2], AT_130)

    assert [o.purchase for o in position.orders] == [ORDER_2, ORDER_1]
    assert [o.market for o in position.orders] == [Decimal("650.00"), Decimal("1300.00")]


def test_position_without_orders_cannot_be_valued() -> None:
    with pytest.raises(ValueError, match="Kauf"):
        value_position(WELT_ETF, [])
