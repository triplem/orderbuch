from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from orderbuch.domain.fifo import OpenLot, RealizedSale, Uncovered, allocate_fifo
from orderbuch.domain.model import (
    Dividend,
    ManualPrice,
    PriceOrigin,
    PricePoint,
    Security,
    Trade,
    TradeKind,
)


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
    """A position; cost, market and gain are those of its open shares.

    The total gain adds the realized gain and the dividends and is divided by the cost of all
    purchases, so gain and base still match after a sale.
    """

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
    dividends: Decimal
    total_cost: Decimal
    total_gain: Decimal
    total_pct: Decimal
    dividend_list: list[Dividend]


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


def _newest_dividends_first(dividends: Sequence[Dividend]) -> list[Dividend]:
    return sorted(dividends, key=lambda d: (d.date, d.id or 0), reverse=True)


def value_position(
    s: Security,
    trades: Sequence[Trade],
    manual: Sequence[ManualPrice],
    dividends: Sequence[Dividend] = (),
) -> PositionValue:
    """Value the open shares of a security at its current price and sum its realized gains.

    Nothing is rounded here (ADR-0005), and the gains in percent are weighted by cost.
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
    market = quantity * point.price if quantity else None
    gain = market - cost if market is not None else Decimal(0)
    dividend_sum = sum((d.amount for d in dividends), Decimal(0))
    total_cost = sum((order_cost(t) for t in trades if t.kind is TradeKind.BUY), Decimal(0))
    total_gain = gain + realized + dividend_sum
    return PositionValue(
        s,
        quantity,
        cost / quantity if quantity else None,
        cost,
        market,
        gain,
        gain / cost if quantity else None,
        point,
        orders,
        realized,
        sales,
        closed=not quantity,
        dividends=dividend_sum,
        total_cost=total_cost,
        total_gain=total_gain,
        total_pct=total_gain / total_cost,
        dividend_list=_newest_dividends_first(dividends),
    )


@dataclass(frozen=True)
class DepotValue:
    positions: list[PositionValue]
    cost: Decimal
    market: Decimal
    gain: Decimal
    gain_pct: Decimal
    realized: Decimal
    dividends: Decimal
    total_cost: Decimal
    total_gain: Decimal
    total_pct: Decimal


def value_depot(positions: Sequence[PositionValue]) -> DepotValue:
    """Sum the positions, sorted by name; the gains in percent are weighted by cost (ADR-0005).

    A closed position adds nothing to cost, market and gain, but counts in the realized gain,
    the dividends and the totals.
    """
    ordered = sorted(positions, key=lambda p: p.security.name.casefold())
    cost = sum((p.cost for p in ordered), Decimal(0))
    market = sum((p.market for p in ordered if p.market is not None), Decimal(0))
    gain = market - cost
    # An empty depot has no cost to divide by; zero shows that nothing is gained.
    gain_pct = gain / cost if cost else Decimal(0)
    realized = sum((p.realized for p in ordered), Decimal(0))
    dividends = sum((p.dividends for p in ordered), Decimal(0))
    total_cost = sum((p.total_cost for p in ordered), Decimal(0))
    total_gain = sum((p.total_gain for p in ordered), Decimal(0))
    return DepotValue(
        ordered,
        cost,
        market,
        gain,
        gain_pct,
        realized,
        dividends=dividends,
        total_cost=total_cost,
        total_gain=total_gain,
        total_pct=total_gain / total_cost if total_cost else Decimal(0),
    )
