from datetime import date
from decimal import Decimal

from orderbuch.domain.model import Purchase
from orderbuch.domain.valuation import order_cost


def test_cost_of_an_order_is_quantity_times_price_plus_costs() -> None:
    order_1 = Purchase(
        None, 1, date(2025, 2, 1), 10, Decimal("100.00"), Decimal("1.00"), None, None
    )
    assert order_cost(order_1) == Decimal("1001.00")


def test_cost_keeps_full_precision() -> None:
    order = Purchase(None, 1, date(2025, 2, 1), 3, Decimal("33.3333"), Decimal("0.995"), None, None)
    assert order_cost(order) == Decimal("100.9949")
