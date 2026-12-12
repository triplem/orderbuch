from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from orderbuch.domain.model import ManualPrice, PriceOrigin, PricePoint, Purchase, Security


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


def current_price(
    manual: Sequence[ManualPrice], purchases: Sequence[Purchase]
) -> PricePoint | None:
    """The newest of the manual prices and the order price; a manual price wins its day."""
    candidates = [PricePoint(m.date, m.price, PriceOrigin.MANUELL) for m in manual]
    if purchases:
        newest = _newest_first(purchases)[0]
        candidates.append(PricePoint(newest.date, newest.price, PriceOrigin.ORDER))
    if not candidates:
        return None
    return max(candidates, key=lambda c: (c.date, c.origin is PriceOrigin.MANUELL))


def value_order(p: Purchase, price: Decimal) -> OrderValue:
    cost = order_cost(p)
    market = p.quantity * price
    gain = market - cost
    return OrderValue(p, cost, market, gain, gain / cost)


def value_position(
    s: Security, purchases: Sequence[Purchase], manual: Sequence[ManualPrice]
) -> PositionValue:
    """Value all orders of a security at its current price.

    Nothing is rounded here (ADR-0005), and the gain in percent is weighted by cost.
    """
    point = current_price(manual, purchases)
    if point is None or not purchases:
        raise ValueError("Eine Position ohne Kauf hat keinen Wert.")
    orders = [value_order(p, point.price) for p in _newest_first(purchases)]
    quantity = sum(o.purchase.quantity for o in orders)
    cost = sum((o.cost for o in orders), Decimal(0))
    market = quantity * point.price
    gain = market - cost
    return PositionValue(
        s, quantity, cost / quantity, cost, market, gain, gain / cost, point, orders
    )


@dataclass(frozen=True)
class DepotValue:
    positions: list[PositionValue]
    cost: Decimal
    market: Decimal
    gain: Decimal
    gain_pct: Decimal


def value_depot(positions: Sequence[PositionValue]) -> DepotValue:
    """Sum the positions, sorted by name; the gain in percent is weighted by cost (ADR-0005)."""
    ordered = sorted(positions, key=lambda p: p.security.name.casefold())
    cost = sum((p.cost for p in ordered), Decimal(0))
    market = sum((p.market for p in ordered), Decimal(0))
    gain = market - cost
    # An empty depot has no cost to divide by; zero shows that nothing is gained.
    gain_pct = gain / cost if cost else Decimal(0)
    return DepotValue(ordered, cost, market, gain, gain_pct)
