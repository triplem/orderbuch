"""The value of the depot at past days, computed again from the trades and prices (ADR-0002)."""

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from orderbuch.domain.fifo import Uncovered, allocate_fifo
from orderbuch.domain.model import FetchedPrice, ManualPrice, Security, Trade
from orderbuch.domain.valuation import current_price


@dataclass(frozen=True)
class SecurityData:
    """A security with everything the history needs to value it on any day."""

    security: Security
    trades: list[Trade]
    manual: list[ManualPrice]
    fetched: list[FetchedPrice] = field(default_factory=list)


@dataclass(frozen=True)
class HistoryPoint:
    """The depot on one day; cost is that of the shares still open on that day."""

    day: date
    market_value: Decimal
    cost: Decimal


def _month_end(day: date) -> date:
    return day.replace(day=calendar.monthrange(day.year, day.month)[1])


def month_ends(first: date, today: date) -> list[date]:
    """The month ends from the month of first up to before today, then today itself."""
    days: list[date] = []
    end = _month_end(first)
    while end < today:
        days.append(end)
        end = _month_end(end + timedelta(days=1))
    days.append(today)
    return days


def _value_on(data: SecurityData, day: date) -> tuple[Decimal, Decimal]:
    """Market value and cost of the open shares on the day; a security without shares adds 0."""
    trades = [t for t in data.trades if t.date <= day]
    allocation = allocate_fifo(trades)
    if isinstance(allocation, Uncovered):
        raise ValueError("Ein Verkauf der Position ist nicht gedeckt.")
    quantity = sum(lot.open for lot in allocation.lots)
    point = current_price(data.manual, trades, day, data.fetched)
    if not quantity or point is None:
        return Decimal(0), Decimal(0)
    cost = sum((lot.open_cost for lot in allocation.lots), Decimal(0))
    return quantity * point.price, cost


def depot_history(holdings: list[SecurityData], today: date) -> list[HistoryPoint]:
    """The depot at each month end from its first order on, and today; empty without orders."""
    dates = [t.date for data in holdings for t in data.trades]
    if not dates:
        return []
    points = []
    for day in month_ends(min(dates), today):
        values = [_value_on(data, day) for data in holdings]
        points.append(
            HistoryPoint(
                day,
                sum((market for market, _ in values), Decimal(0)),
                sum((cost for _, cost in values), Decimal(0)),
            )
        )
    return points
