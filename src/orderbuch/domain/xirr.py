"""The return per year of dated payments, as the internal rate of return (XIRR)."""

from collections.abc import Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

_DAYS_PER_YEAR = 365
_LOWEST = Decimal("-0.9999")
_HIGHEST = Decimal(100)
_TOLERANCE = Decimal("0.000001")
_RESULT_STEP = Decimal("0.0001")


def _present_value(flows: Sequence[tuple[Decimal, Decimal]], rate: Decimal) -> Decimal:
    return sum((amount / (1 + rate) ** years for years, amount in flows), Decimal(0))


def xirr(flows: list[tuple[date, Decimal]]) -> Decimal | None:
    """The rate r with sum of amount / (1 + r) ^ (days since the first payment / 365) = 0.

    None if first and last payment lie less than a year apart, or if no rate between -99.99 %
    and 10,000 % makes the sum change its sign. Bisection needs no derivative and always
    converges once the sign changes between the bounds (spec of ext-0006).
    """
    if not flows:
        return None
    first = min(day for day, _ in flows)
    last = max(day for day, _ in flows)
    if (last - first).days < _DAYS_PER_YEAR:
        return None
    years = [(Decimal((day - first).days) / _DAYS_PER_YEAR, amount) for day, amount in flows]
    low, high = _LOWEST, _HIGHEST
    low_positive = _present_value(years, low) > 0
    if low_positive == (_present_value(years, high) > 0):
        return None
    while high - low >= _TOLERANCE:
        middle = (low + high) / 2
        if (_present_value(years, middle) > 0) == low_positive:
            low = middle
        else:
            high = middle
    return ((low + high) / 2).quantize(_RESULT_STEP, rounding=ROUND_HALF_UP)
