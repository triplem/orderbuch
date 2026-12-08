from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from orderbuch.domain.model import PriceOrigin, PricePoint, Purchase, Security


@dataclass(frozen=True)
class OrderValue:
    purchase: Purchase
    cost: Decimal
    market: Decimal
    gain: Decimal
    gain_pct: Decimal


@dataclass(frozen=True)
class PositionValue:
    security: Security
    quantity: int
    avg_cost: Decimal
    cost: Decimal
    market: Decimal
    gain: Decimal
    gain_pct: Decimal
    price: PricePoint
    orders: list[OrderValue]


def order_cost(p: Purchase) -> Decimal:
    return p.quantity * p.price + p.costs


def _newest_first(purchases: Sequence[Purchase]) -> list[Purchase]:
    # Reversing before the stable sort puts the order recorded last first among
    # orders of the same day, assuming purchases come in the order they were recorded.
    return sorted(reversed(purchases), key=lambda p: p.date, reverse=True)


def current_price(purchases: Sequence[Purchase]) -> PricePoint | None:
    """The price of the newest order, as long as no manual price exists (AC-5)."""
    if not purchases:
        return None
    newest = _newest_first(purchases)[0]
    return PricePoint(newest.date, newest.price, PriceOrigin.ORDER)


def value_order(p: Purchase, price: Decimal) -> OrderValue:
    cost = order_cost(p)
    market = p.quantity * price
    gain = market - cost
    return OrderValue(p, cost, market, gain, gain / cost)


def value_position(
    s: Security, purchases: Sequence[Purchase], price: PricePoint | None = None
) -> PositionValue:
    """Value all orders of a security at one price; without a price, at the current price.

    Nothing is rounded here (ADR-0005), and the gain in percent is weighted by cost.
    """
    point = price or current_price(purchases)
    if point is None:
        raise ValueError("Eine Position ohne Kauf hat keinen Wert.")
    orders = [value_order(p, point.price) for p in _newest_first(purchases)]
    quantity = sum(o.purchase.quantity for o in orders)
    cost = sum((o.cost for o in orders), Decimal(0))
    market = quantity * point.price
    gain = market - cost
    return PositionValue(
        s, quantity, cost / quantity, cost, market, gain, gain / cost, point, orders
    )
