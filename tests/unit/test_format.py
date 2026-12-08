from decimal import Decimal

import pytest

from orderbuch.adapters.web.format import eur, pct

MINUS = "\N{MINUS SIGN}"


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (Decimal("1001.00"), "1.001,00"),
        (Decimal("1950"), "1.950,00"),
        (Decimal("106.8"), "106,80"),
        (Decimal("1234567.891"), "1.234.567,89"),
        (Decimal("0.125"), "0,13"),
        (Decimal("2.675"), "2,68"),
        (Decimal("0.124999"), "0,12"),
        (Decimal(0), "0,00"),
        (Decimal("-1.00"), f"{MINUS}1,00"),
        (Decimal("-0.125"), f"{MINUS}0,13"),
        (Decimal("-0.004"), "0,00"),
    ],
)
def test_eur_rounds_half_up_and_writes_german(value: Decimal, text: str) -> None:
    assert eur(value) == text


@pytest.mark.parametrize(
    ("ratio", "text"),
    [
        (Decimal("299.00") / Decimal("1001.00"), "29,87"),
        (Decimal("49.00") / Decimal("601.00"), "8,15"),
        (Decimal("348.00") / Decimal("1602.00"), "21,72"),
        (Decimal("-1.00") / Decimal("601.00"), f"{MINUS}0,17"),
        (Decimal("0.00125"), "0,13"),
        (Decimal("12.5"), "1.250,00"),
    ],
)
def test_pct_writes_a_ratio_as_percent(ratio: Decimal, text: str) -> None:
    assert pct(ratio) == text
