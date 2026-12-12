"""Allocation of sales to the oldest open shares of the purchases (FIFO)."""

from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from orderbuch.domain.model import Trade, TradeKind


@dataclass(frozen=True)
class Match:
    """The shares of one purchase that a sale took, with their part of its cost."""

    purchase_id: int
    quantity: int
    cost: Decimal


@dataclass(frozen=True)
class RealizedSale:
    sale: Trade
    matches: list[Match]
    proceeds: Decimal
    cost: Decimal
    gain: Decimal
    gain_pct: Decimal


@dataclass(frozen=True)
class OpenLot:
    purchase: Trade
    sold: int
    open: int
    open_cost: Decimal


@dataclass(frozen=True)
class Allocation:
    lots: list[OpenLot]
    sales: list[RealizedSale]


@dataclass(frozen=True)
class Uncovered:
    """The first sale that sells more shares than are open before it."""

    sale: Trade
    available: int


class _Lot:
    def __init__(self, purchase: Trade) -> None:
        if purchase.id is None:
            raise ValueError("Ein Kauf ohne id lässt sich keinem Verkauf zuordnen.")
        self.purchase = purchase
        self.purchase_id = purchase.id
        self.open = purchase.quantity
        self.open_cost = purchase.quantity * purchase.price + purchase.costs

    def take(self, quantity: int) -> Match:
        """Take shares with their part of the costs; the part that empties the lot takes the rest.

        Proportional parts can be endless fractions that the decimal context rounds; giving the
        last part the rest keeps the parts of a purchase summing exactly to its cost (ADR-0005).
        """
        p = self.purchase
        if quantity == self.open:
            cost = self.open_cost
        else:
            cost = quantity * p.price + p.costs * quantity / p.quantity
        self.open -= quantity
        self.open_cost -= cost
        return Match(self.purchase_id, quantity, cost)


def _order(t: Trade) -> tuple[date, bool, int]:
    # A trade without an id is the one being recorded, so it comes last on its day.
    return (t.date, t.id is None, t.id or 0)


def _sell(queue: deque[_Lot], sale: Trade) -> RealizedSale:
    matches: list[Match] = []
    wanted = sale.quantity
    while wanted:
        lot = queue[0]
        match = lot.take(min(wanted, lot.open))
        matches.append(match)
        wanted -= match.quantity
        if not lot.open:
            queue.popleft()
    proceeds = sale.quantity * sale.price - sale.costs
    cost = sum((m.cost for m in matches), Decimal(0))
    gain = proceeds - cost
    return RealizedSale(sale, matches, proceeds, cost, gain, gain / cost)


def allocate_fifo(trades: Sequence[Trade]) -> Allocation | Uncovered:
    """Play the trades by date, then by id, and give each sale the oldest open shares.

    Nothing is stored: the allocation follows the trades as they are now (ADR-0002).
    """
    lots: list[_Lot] = []
    queue: deque[_Lot] = deque()
    sales: list[RealizedSale] = []
    for trade in sorted(trades, key=_order):
        if trade.kind is TradeKind.BUY:
            lot = _Lot(trade)
            lots.append(lot)
            queue.append(lot)
            continue
        available = sum(lot.open for lot in queue)
        if trade.quantity > available:
            return Uncovered(trade, available)
        sales.append(_sell(queue, trade))
    return Allocation(
        [
            OpenLot(lot.purchase, lot.purchase.quantity - lot.open, lot.open, lot.open_cost)
            for lot in lots
        ],
        sales,
    )
