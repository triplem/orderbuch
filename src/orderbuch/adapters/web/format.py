"""Display of amounts after ADR-0005: rounded half up to cents, in German notation."""

from decimal import ROUND_HALF_UP, Decimal

_CENT = Decimal("0.01")


def eur(value: Decimal) -> str:
    rounded = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return f"{rounded:,.2f}".translate(str.maketrans(",.", ".,"))
