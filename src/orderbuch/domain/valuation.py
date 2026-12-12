from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from orderbuch.domain.fifo import OpenLot, RealizedSale, Uncovered, allocate_fifo
from orderbuch.domain.model import ManualPrice, PriceOrigin, PricePoint, Security, Trade


@dataclass(frozen=True)
class OrderValue:
    """A purchase order; cost, market and gain are those of its open shares."""

    purchase: Trade
    sold: int
    cost: Decimal
    market: Decimal
    gain: Decimal
    gain_pct: Decimal | None


@dataclass(frozen=True)
class PositionValue:
    """A position; cost, market and gain are those of its open shares."""

    security: Security
    quantity: int
    avg_cost: Decimal | None
    cost: Decimal
    market: Decimal | None
    gain: Decimal
    gain_pct: Decimal | None
    price: PricePoint
    orders: list[OrderValue]
    realized: Decimal
    sales: list[RealizedSale]
    closed: bool


def order_cost(p: Trade) -> Decimal:
    return p.quantity * p.price + p.costs


def _newest_first(trades: Sequence[Trade]) -> list[Trade]:
    # Reversing before the stable sort puts the order recorded last first among
    # orders of the same day, assuming trades come in the order they were recorded.
    return sorted(reversed(trades), key=lambda p: p.date, reverse=True)


def current_price(manual: Sequence[ManualPrice], trades: Sequence[Trade]) -> PricePoint | None:
    """The newest of the manual prices and the order price; a manual price wins its day."""
    candidates = [PricePoint(m.date, m.price, PriceOrigin.MANUAL) for m in manual]
    if trades:
        newest = _newest_first(trades)[0]
        candidates.append(PricePoint(newest.date, newest.price, PriceOrigin.ORDER))
    if not candidates:
        return None
    return max(candidates, key=lambda c: (c.date, c.origin is PriceOrigin.MANUAL))


def value_order(lot: OpenLot, price: Decimal) -> OrderValue:
    """Value the open shares of a purchase; one sold completely has no gain in percent."""
    market = lot.open * price
    gain = market - lot.open_cost
    gain_pct = gain / lot.open_cost if lot.open else None
    return OrderValue(lot.purchase, lot.sold, lot.open_cost, market, gain, gain_pct)


def value_position(
    s: Security, trades: Sequence[Trade], manual: Sequence[ManualPrice]
) -> PositionValue:
    """Value the open shares of a security at its current price and sum its realized gains.

    Nothing is rounded here (ADR-0005), and the gain in percent is weighted by cost.
    """
    point = current_price(manual, trades)
    if point is None or not trades:
        raise ValueError("Eine Position ohne Kauf hat keinen Wert.")
    allocation = allocate_fifo(trades)
    if isinstance(allocation, Uncovered):
        raise ValueError("Ein Verkauf der Position ist nicht gedeckt.")
    orders = [value_order(lot, point.price) for lot in reversed(allocation.lots)]
    sales = list(reversed(allocation.sales))
    realized = sum((sale.gain for sale in sales), Decimal(0))
    quantity = sum(lot.open for lot in allocation.lots)
    cost = sum((o.cost for o in orders), Decimal(0))
    if not quantity:
        return PositionValue(
            s, 0, None, cost, None, Decimal(0), None, point, orders, realized, sales, closed=True
        )
    market = quantity * point.price
    gain = market - cost
    return PositionValue(
        s,
        quantity,
        cost / quantity,
        cost,
        market,
        gain,
        gain / cost,
        point,
        orders,
        realized,
        sales,
        closed=False,
    )


@dataclass(frozen=True)
class DepotValue:
    positions: list[PositionValue]
    cost: Decimal
    market: Decimal
    gain: Decimal
    gain_pct: Decimal
    realized: Decimal


def value_depot(positions: Sequence[PositionValue]) -> DepotValue:
    """Sum the positions, sorted by name; the gain in percent is weighted by cost (ADR-0005).

    A closed position adds nothing to cost, market and gain, only its realized gain.
    """
    ordered = sorted(positions, key=lambda p: p.security.name.casefold())
    cost = sum((p.cost for p in ordered), Decimal(0))
    market = sum((p.market for p in ordered if p.market is not None), Decimal(0))
    gain = market - cost
    # An empty depot has no cost to divide by; zero shows that nothing is gained.
    gain_pct = gain / cost if cost else Decimal(0)
    realized = sum((p.realized for p in ordered), Decimal(0))
    return DepotValue(ordered, cost, market, gain, gain_pct, realized)
