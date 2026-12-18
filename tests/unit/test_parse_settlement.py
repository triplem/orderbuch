from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from conftest import PURCHASE, PURCHASE_LINES

from orderbuch.adapters.pdf.comdirect import parse_settlement
from orderbuch.domain.model import TradeKind

NOT_A_SETTLEMENT = "keine Wertpapierabrechnung"

# The sale of AC-5: the comdirect writes the fees of a sale with a trailing minus.
SALE_LINES = [
    "Wertpapierverkauf",
    "Geschäftstag      : 28.10.2020        Ausführungsplatz : TRADEGATE",
    "Ordernummer       : 000987654321-001",
    "Wertpapier-Bezeichnung                              WPKNR/ISIN",
    "Welt-ETF                                            A0RPWH",
    "Registered Shares o.N.                              IE00B4L5Y983",
    "St. 15                 EUR 55,20",
    "Summe Entgelte    : EUR 6,40-",
]


def _text(lines: list[str]) -> str:
    return "\n".join(lines)


def _changed(old: str, new: str) -> str:
    return _text([line.replace(old, new) for line in PURCHASE_LINES])


def _without(start: str) -> str:
    return _text([line for line in PURCHASE_LINES if not line.startswith(start)])


def test_reads_every_field_of_a_purchase() -> None:
    assert parse_settlement(_text(PURCHASE_LINES)) == PURCHASE


def test_reads_the_fees_of_a_sale_without_their_minus() -> None:
    assert parse_settlement(_text(SALE_LINES)) == replace(
        PURCHASE,
        kind=TradeKind.SELL,
        date=date(2020, 10, 28),
        quantity=15,
        price=Decimal("55.20"),
        costs=Decimal("6.40"),
        venue="TRADEGATE",
        order_number="000987654321-001",
    )


def test_reads_the_wkn_from_the_line_of_the_name() -> None:
    text = _changed(
        "Welt-ETF                                            A0RPWH", "Welt-ETF  A1JA1R"
    )

    settlement = parse_settlement(text)

    assert not isinstance(settlement, str)
    assert settlement.wkn == "A1JA1R"
    assert settlement.name == "Welt-ETF"


def test_reads_lines_from_bottom_to_top_as_pypdf_gives_them() -> None:
    assert parse_settlement(_text(PURCHASE_LINES[::-1])) == PURCHASE


def test_reads_lines_indented_by_the_layout() -> None:
    assert parse_settlement(_text([f"    {line}  " for line in PURCHASE_LINES])) == PURCHASE


def test_without_fees_costs_are_zero() -> None:
    settlement = parse_settlement(_without("Summe Entgelte"))
    assert settlement == replace(PURCHASE, costs=Decimal("0.00"))


def test_reads_thousands_separators() -> None:
    text = _changed("St. 20                 EUR 50,10", "St. 1.000   EUR 1.050,125")
    assert parse_settlement(text) == replace(PURCHASE, quantity=1000, price=Decimal("1050.125"))


def test_a_dividend_is_no_settlement() -> None:
    text = _text(["Ertragsgutschrift", *PURCHASE_LINES[1:]])
    assert parse_settlement(text) == NOT_A_SETTLEMENT


@pytest.mark.parametrize(
    "start",
    ["Geschäftstag", "Ordernummer", "Welt-ETF", "Registered Shares", "St. 20"],
)
def test_a_missing_field_makes_no_settlement(start: str) -> None:
    assert parse_settlement(_without(start)) == NOT_A_SETTLEMENT


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("Ausführungsplatz : XETRA", ""),
        ("12.03.2019", "31.02.2019"),
        ("EUR 5,90", "EUR fünf"),
        ("EUR 50,10", "EUR 50,1,0"),
    ],
)
def test_an_unreadable_field_makes_no_settlement(old: str, new: str) -> None:
    assert parse_settlement(_changed(old, new)) == NOT_A_SETTLEMENT


def test_a_price_in_another_currency_is_rejected() -> None:
    assert parse_settlement(_changed("EUR 50,10", "USD 50,10")) == "Kurs nicht in EUR"


def test_fractional_shares_are_rejected() -> None:
    text = _changed("St. 20 ", "St. 1,234 ")
    assert parse_settlement(text) == "Bruchstücke werden nicht unterstützt"
