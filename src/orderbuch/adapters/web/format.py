"""Display of amounts after ADR-0005: rounded half up to cents, in German notation."""

from decimal import ROUND_HALF_UP, Decimal

_CENT = Decimal("0.01")
_GERMAN = str.maketrans(",.", ".,")


def eur(value: Decimal) -> str:
    rounded = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    # A loss that rounds to zero shows as 0,00, not as a negative zero.
    sign = "\N{MINUS SIGN}" if rounded < 0 else ""
    return sign + f"{abs(rounded):,.2f}".translate(_GERMAN)


def pct(ratio: Decimal) -> str:
    """A ratio such as gain / cost, shown in percent without the sign %."""
    return eur(ratio * 100)
