from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from orderbuch.domain.fifo import OpenLot, RealizedSale, Uncovered, allocate_fifo
from orderbuch.domain.model import (
    DepotColumn,
    Dividend,
    FetchedPrice,
    Listing,
    ManualPrice,
    PriceOrigin,
    PricePoint,
    Security,
    SecurityType,
    Trade,
    TradeKind,
)
from orderbuch.domain.xirr import xirr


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
    purchases, so gain and base still match after a sale. The return per year is None while
    the payments span less than a year.
    """

    security: Security
    quantity: int
    avg_cost: Decimal | None
    # Without costs, so one sees from which price the security itself is in profit.
    avg_price: Decimal | None
    cost: Decimal
    market: Decimal | None
    gain: Decimal
    gain_pct: Decimal | None
    # Against avg_price without costs, so it shows where the price stands, unlike gain_pct.
    avg_price_gap: Decimal | None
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
    xirr: Decimal | None
    # Only the page of the position draws them, so the depot leaves them empty.
    prices: list[tuple[date, Decimal, PriceOrigin]] = field(default_factory=list)
    marks: list[tuple[date, TradeKind, int, Decimal]] = field(default_factory=list)
    # The costs of every purchase and sale, against quantity times price of the same orders.
    order_costs: Decimal = Decimal(0)
    order_volume: Decimal = Decimal(0)
    cost_ratio: Decimal = Decimal(0)


def order_cost(p: Trade) -> Decimal:
    return p.quantity * p.price + p.costs


def _newest_first(trades: Sequence[Trade]) -> list[Trade]:
    # Reversing before the stable sort puts the order recorded last first among
    # orders of the same day, assuming trades come in the order they were recorded.
    return sorted(reversed(trades), key=lambda p: p.date, reverse=True)


# On one day a manual price wins over a fetched one, and both win over the price of an order
# (ext-0011, AC-5).
_RANK = {PriceOrigin.MANUAL: 2, PriceOrigin.FETCHED: 1, PriceOrigin.ORDER: 0}


def current_price(
    manual: Sequence[ManualPrice],
    trades: Sequence[Trade],
    as_of: date,
    fetched: Sequence[FetchedPrice] = (),
) -> PricePoint | None:
    """The newest of the manual, fetched and order prices up to as_of, ranked within a day.

    Prices after as_of are not known yet on that day, so a past day is valued as it was then.
    """
    candidates = [
        PricePoint(m.date, m.price, PriceOrigin.MANUAL) for m in manual if m.date <= as_of
    ]
    candidates += [
        PricePoint(f.date, f.price, PriceOrigin.FETCHED) for f in fetched if f.date <= as_of
    ]
    known = [t for t in trades if t.date <= as_of]
    if known:
        newest = _newest_first(known)[0]
        candidates.append(PricePoint(newest.date, newest.price, PriceOrigin.ORDER))
    if not candidates:
        return None
    return max(candidates, key=lambda c: (c.date, _RANK[c.origin]))


def price_series(
    trades: Sequence[Trade],
    manual: Sequence[ManualPrice],
    fetched: Sequence[FetchedPrice] = (),
) -> list[tuple[date, Decimal, PriceOrigin]]:
    """Every known price by date, one per day, chosen as current_price chooses on that day."""
    by_day: dict[date, tuple[Decimal, PriceOrigin]] = {}
    # Later entries overwrite earlier ones, so the order recorded last, then a fetched and then a
    # manual price win their day, assuming trades come in the order they were recorded.
    for t in trades:
        by_day[t.date] = (t.price, PriceOrigin.ORDER)
    for f in fetched:
        by_day[f.date] = (f.price, PriceOrigin.FETCHED)
    for m in manual:
        by_day[m.date] = (m.price, PriceOrigin.MANUAL)
    return [(day, price, origin) for day, (price, origin) in sorted(by_day.items())]


def choose_listing(isin: str, listings: Sequence[Listing]) -> Listing | None:
    """The listing at XETRA in EUR, else the first in EUR; prices in other currencies stay out.

    A search may also return other securities, so only listings of this ISIN count.
    """
    in_eur = [x for x in listings if x.isin == isin and x.currency == "EUR"]
    return next((x for x in in_eur if x.exchange == "XETRA"), in_eur[0] if in_eur else None)


def trade_marks(trades: Sequence[Trade]) -> list[tuple[date, TradeKind, int, Decimal]]:
    """The purchases and sales by date, to mark them on the price chart."""
    ordered = sorted(trades, key=lambda t: t.date)
    return [(t.date, t.kind, t.quantity, t.price) for t in ordered]


def value_order(lot: OpenLot, price: Decimal) -> OrderValue:
    """Value the open shares of a purchase; one sold completely has no gain in percent."""
    market = lot.open * price
    gain = market - lot.open_cost
    gain_pct = gain / lot.open_cost if lot.open else None
    return OrderValue(lot.purchase, lot.sold, lot.open_cost, market, gain, gain_pct)


def _newest_dividends_first(dividends: Sequence[Dividend]) -> list[Dividend]:
    return sorted(dividends, key=lambda d: (d.date, d.id or 0), reverse=True)


def cash_flows(
    trades: Sequence[Trade], dividends: Sequence[Dividend], market_value: Decimal, today: date
) -> list[tuple[date, Decimal]]:
    """The payments of a position by date, as the investor sees them.

    The market value counts as a sale of the open shares today; a closed position has none,
    so its payments end with its last sale.
    """
    flows = [
        (t.date, -order_cost(t) if t.kind is TradeKind.BUY else t.quantity * t.price - t.costs)
        for t in trades
    ]
    flows += [(d.date, d.amount) for d in dividends]
    flows.sort(key=lambda flow: flow[0])
    held = sum(t.quantity if t.kind is TradeKind.BUY else -t.quantity for t in trades)
    if held:
        flows.append((today, market_value))
    return flows


def value_position(
    s: Security,
    trades: Sequence[Trade],
    manual: Sequence[ManualPrice],
    dividends: Sequence[Dividend] = (),
    *,
    today: date,
    fetched: Sequence[FetchedPrice] = (),
) -> PositionValue:
    """Value the open shares of a security at its current price and sum its realized gains.

    Nothing is rounded here (ADR-0005), and the gains in percent are weighted by cost. The
    return per year counts the market value on the day today.
    """
    point = current_price(manual, trades, today, fetched)
    if point is None or not trades:
        raise ValueError("Eine Position ohne Kauf hat keinen Wert.")
    allocation = allocate_fifo(trades)
    if isinstance(allocation, Uncovered):
        raise ValueError("Ein Verkauf der Position ist nicht gedeckt.")
    orders = [value_order(lot, point.price) for lot in reversed(allocation.lots)]
    sales = list(reversed(allocation.sales))
    realized = sum((sale.gain for sale in sales), Decimal(0))
    quantity = sum(lot.open for lot in allocation.lots)
    open_lots = [lot for lot in allocation.lots if lot.open]
    open_price = sum((lot.open * lot.purchase.price for lot in open_lots), Decimal(0))
    avg_price = open_price / quantity if quantity else None
    # From the sum, not from avg_price: a quotient such as 1.600,00 / 15 is not exact, and
    # dividing by it again would turn a gap of 21,875 % into one shown as 21,87.
    avg_price_gap = (quantity * point.price - open_price) / open_price if open_price else None
    cost = sum((o.cost for o in orders), Decimal(0))
    market = quantity * point.price if quantity else None
    gain = market - cost if market is not None else Decimal(0)
    dividend_sum = sum((d.amount for d in dividends), Decimal(0))
    total_cost = sum((order_cost(t) for t in trades if t.kind is TradeKind.BUY), Decimal(0))
    total_gain = gain + realized + dividend_sum
    order_costs = sum((t.costs for t in trades), Decimal(0))
    order_volume = sum((t.quantity * t.price for t in trades), Decimal(0))
    return PositionValue(
        s,
        quantity,
        cost / quantity if quantity else None,
        avg_price,
        cost,
        market,
        gain,
        gain / cost if quantity else None,
        avg_price_gap,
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
        xirr=xirr(cash_flows(trades, dividends, market or Decimal(0), today)),
        order_costs=order_costs,
        order_volume=order_volume,
        cost_ratio=order_costs / order_volume if order_volume else Decimal(0),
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
    xirr: Decimal | None
    order_costs: Decimal = Decimal(0)
    order_volume: Decimal = Decimal(0)
    cost_ratio: Decimal = Decimal(0)


def _position_flows(p: PositionValue, today: date) -> list[tuple[date, Decimal]]:
    # The orders list every purchase, also one sold completely, so with the sales they are all
    # trades of the position.
    trades = [o.purchase for o in p.orders] + [sale.sale for sale in p.sales]
    return cash_flows(trades, p.dividend_list, p.market or Decimal(0), today)


def value_depot(positions: Sequence[PositionValue], *, today: date) -> DepotValue:
    """Sum the positions, sorted by name; the gains in percent are weighted by cost (ADR-0005).

    A closed position adds nothing to cost, market and gain, but counts in the realized gain,
    the dividends, the totals and the return per year. That return comes from the payments of
    all positions together, not from the mean of their returns.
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
    order_costs = sum((p.order_costs for p in ordered), Decimal(0))
    order_volume = sum((p.order_volume for p in ordered), Decimal(0))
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
        xirr=xirr([flow for p in ordered for flow in _position_flows(p, today)]),
        order_costs=order_costs,
        order_volume=order_volume,
        cost_ratio=order_costs / order_volume if order_volume else Decimal(0),
    )


@dataclass(frozen=True)
class Share:
    """A part of the market value of the depot; pct is in percent, rounded to cents."""

    label: str
    value: Decimal
    pct: Decimal


_TYPE_LABELS = {SecurityType.STOCK: "Aktie", SecurityType.ETF: "ETF"}
_HUNDREDTH = Decimal("0.01")


def allocation(positions: Sequence[PositionValue], by: Literal["security", "type"]) -> list[Share]:
    """Split the market value of the open positions by security or by type, largest first.

    A closed position has no market value, so it has no share. The percentages are rounded
    here, because the browser that draws them must not compute with money (spec ext-0008).
    """
    values: dict[str, Decimal] = {}
    for p in positions:
        if p.market is None:
            continue
        label = p.security.name if by == "security" else _TYPE_LABELS[p.security.type]
        values[label] = values.get(label, Decimal(0)) + p.market
    total = sum(values.values(), Decimal(0))
    ordered = sorted(values.items(), key=lambda item: (-item[1], item[0].casefold()))
    return [
        Share(label, value, (value * 100 / total).quantize(_HUNDREDTH, rounding=ROUND_HALF_UP))
        for label, value in ordered
    ]


# The depot shows a dash in these columns for a closed position, so they sort like no value.
_OPEN_SHARE_COLUMNS = frozenset(
    {
        DepotColumn.PRICE,
        DepotColumn.COST,
        DepotColumn.MARKET_VALUE,
        DepotColumn.GAIN,
        DepotColumn.GAIN_PCT,
        DepotColumn.AVG_PRICE_GAP,
    }
)

_SORT_KEYS: dict[DepotColumn, Callable[[PositionValue], Decimal | int | None]] = {
    DepotColumn.QUANTITY: lambda p: p.quantity,
    DepotColumn.PRICE: lambda p: p.price.price,
    DepotColumn.COST: lambda p: p.cost,
    DepotColumn.MARKET_VALUE: lambda p: p.market,
    DepotColumn.GAIN: lambda p: p.gain,
    DepotColumn.GAIN_PCT: lambda p: p.gain_pct,
    DepotColumn.AVG_PRICE_GAP: lambda p: p.avg_price_gap,
    DepotColumn.REALIZED: lambda p: p.realized,
    DepotColumn.DIVIDENDS: lambda p: p.dividends,
    DepotColumn.TOTAL_GAIN: lambda p: p.total_gain,
    DepotColumn.TOTAL_PCT: lambda p: p.total_pct,
    DepotColumn.XIRR: lambda p: p.xirr,
    DepotColumn.ORDER_COSTS: lambda p: p.order_costs,
    DepotColumn.COST_RATIO: lambda p: p.cost_ratio,
}


def _name_key(p: PositionValue) -> str:
    return p.security.name.casefold()


def sort_positions(
    positions: list[PositionValue], column: DepotColumn, descending: bool
) -> list[PositionValue]:
    """Sort a copy by one column; positions without a value stand at the end in both directions.

    Equal values stand by name A to Z, also when sorting descending.
    """
    by_name = sorted(positions, key=_name_key)
    if column is DepotColumn.NAME:
        return by_name[::-1] if descending else by_name
    key = _SORT_KEYS[column]

    def value(p: PositionValue) -> Decimal | int | None:
        return None if p.closed and column in _OPEN_SHARE_COLUMNS else key(p)

    present = [(v, p) for p in by_name if (v := value(p)) is not None]
    missing = [p for p in by_name if value(p) is None]
    # sorted is stable also with reverse=True, so equal values keep their order by name.
    present.sort(key=lambda pair: pair[0], reverse=descending)
    return [p for _, p in present] + missing
