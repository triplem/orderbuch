"""Display of amounts after ADR-0005: rounded half up to cents, in German notation."""

import json
from datetime import date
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


def chart_json(value: object) -> str:
    """JSON for the charts; an amount is a number with two decimals, rounded half up.

    The json module cannot write a Decimal as a number without passing it through a float, so the
    few types of the chart data are written here; the browser turns them into floats only to
    draw them (spec ext-0008).
    """
    if isinstance(value, Decimal):
        return f"{value.quantize(_CENT, rounding=ROUND_HALF_UP):f}"
    if isinstance(value, dict):
        items = (f"{json.dumps(str(k))}: {chart_json(v)}" for k, v in value.items())
        return "{" + ", ".join(items) + "}"
    if isinstance(value, list | tuple):
        return "[" + ", ".join(chart_json(v) for v in value) + "]"
    if isinstance(value, date):
        return json.dumps(value.isoformat())
    return json.dumps(value)
