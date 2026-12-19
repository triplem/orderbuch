"""Splits in fetched prices: EODHD delivers closes unadjusted (ext-0019)."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from itertools import pairwise

from orderbuch.domain.model import FetchedPrice

# Catches splits from 2:1 on and leaves the daily moves of funds and stocks out (spec ext-0019).
JUMP = Decimal("1.8")
# EODHD delivers closes with four places (spec ext-0019, Q1).
_PLACES = Decimal("0.0001")
NO_SPLIT = "EODHD meldet keinen Split."


def find_jumps(prices: Sequence[FetchedPrice]) -> list[tuple[date, date]]:
    """Each jump as the last day before it and the day of the jump."""
    ordered = sorted(prices, key=lambda p: p.date)
    return [
        (before.date, after.date)
        for before, after in pairwise(ordered)
        if after.price > before.price * JUMP or before.price > after.price * JUMP
    ]


def adjust(
    prices: Sequence[FetchedPrice], splits: Sequence[tuple[date, Decimal]]
) -> tuple[list[FetchedPrice], date | None]:
    """The adjusted prices and the earliest jump no split confirms."""
    confirmed: list[tuple[date, Decimal]] = []
    open_jump = None
    for before, at in find_jumps(prices):
        found = [(day, factor) for day, factor in splits if before < day <= at]
        confirmed.extend(found)
        if not found and open_jump is None:
            open_jump = at
    adjusted = []
    for price in prices:
        factor = Decimal(1)
        for day, split in confirmed:
            if day > price.date:
                factor *= split
        if factor != 1:
            value = (price.price * factor).quantize(_PLACES, ROUND_HALF_UP)
            adjusted.append(replace(price, price=value))
    return adjusted, open_jump


def unconfirmed(day: date, reason: str) -> str:
    """The note of the fetch report on a jump at day that no split confirms."""
    return f"Möglicher Split am {day:%d.%m.%Y} nicht bestätigt: {reason}"
