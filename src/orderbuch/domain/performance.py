"""How the price of an open security develops, apart from the gain of the position (ext-0018)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from orderbuch.domain.valuation import PositionValue

# 52 weeks back from today, today included.
_HIGH_DAYS = 364


@dataclass(frozen=True)
class Performance:
    """The ratios of one open position; nothing is rounded (ADR-0005)."""

    position: PositionValue
    # None without a price on or before the end of the year before.
    ytd: Decimal | None
    from_high: Decimal
    since_purchase: Decimal
    prices: list[tuple[date, Decimal]]


def performance(
    position: PositionValue, series: Sequence[tuple[date, Decimal]], today: date
) -> Performance:
    """Measure the last price of an open position against its known prices, sorted by date.

    The last price counts for the high even when it is older than 52 weeks, so the distance
    to the high is never above zero.
    """
    if position.avg_price is None:
        raise ValueError("Eine geschlossene Position hat keine Wertentwicklung.")
    price = position.price.price
    year_end = date(today.year - 1, 12, 31)
    basis = next((p for d, p in reversed(series) if d <= year_end), None)
    since = today - timedelta(days=_HIGH_DAYS)
    high = max([price, *(p for d, p in series if since <= d <= today)])
    return Performance(
        position,
        ytd=price / basis - 1 if basis is not None else None,
        from_high=price / high - 1,
        since_purchase=price / position.avg_price - 1,
        prices=list(series),
    )
