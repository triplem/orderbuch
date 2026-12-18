"""The export "Abrechnungen" of the comdirect, read from invented rows in its layout (ext-0015)."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from conftest import CSV_PURCHASE, CSV_PURCHASE_LINE, settlements_csv

from orderbuch.adapters.csv.comdirect import parse_settlements
from orderbuch.domain.model import TradeKind

# A sale of US numbers above a thousand, with fees of several kinds; a sale adds to the account.
SALE_LINE = (
    '15.12.2022,14.12.2022,A0RPWH,IE00B4L5Y983,Welt-ETF,Verkauf,"1,200.000","1,105.250",EUR,'
    '"1,326,300.00","1,326,251.86",-48.14,-39.90,-2.50,-1.50,,,,,,,-4.24,,,,,0000331234567,'
)
SALE = replace(
    CSV_PURCHASE,
    kind=TradeKind.SELL,
    date=date(2022, 12, 14),
    quantity=1200,
    price=Decimal("1105.25"),
    costs=Decimal("48.14"),
    order_number="0000331234567",
)
# A savings plan without any fee.
NO_FEES_LINE = (
    "03.01.2023,02.01.2023,A1JX52,IE00B3RBWM25,All-World-ETF,Kauf,5.000,98.000,EUR,-490.00,"
    "-490.00,,,,,,,,,,,,,,,,0000341234567,"
)
NO_FEES = replace(
    CSV_PURCHASE,
    isin="IE00B3RBWM25",
    name="All-World-ETF",
    date=date(2023, 1, 2),
    quantity=5,
    price=Decimal("98.00"),
    costs=Decimal(0),
    order_number="0000341234567",
    wkn="A1JX52",
)
USD_LINE = (
    '05.05.2023,04.05.2023,865985,US0378331005,Apfel-Aktie,Kauf,10.000,170.500,USD,"-1,548.31",'
    '"-1,558.21",-9.90,-9.90,,,,,,,,,,,,,,0000351234567,1.1012'
)
FRACTION_LINE = (
    "06.06.2023,05.06.2023,A0RPWH,IE00B4L5Y983,Welt-ETF,Kauf,0.512,97.660,EUR,-50.00,-51.50,"
    "-1.50,-1.50,,,,,,,,,,,,,,0000361234567,"
)


def test_reads_the_purchase_of_ac_1() -> None:
    assert parse_settlements(settlements_csv(CSV_PURCHASE_LINE)) == [CSV_PURCHASE]


def test_reads_the_rows_in_their_order() -> None:
    text = settlements_csv(CSV_PURCHASE_LINE, SALE_LINE, NO_FEES_LINE)

    assert parse_settlements(text) == [CSV_PURCHASE, SALE, NO_FEES]


def test_a_byte_order_mark_and_crlf_change_nothing() -> None:
    text = "﻿" + settlements_csv(CSV_PURCHASE_LINE, SALE_LINE).replace("\n", "\r\n")

    assert parse_settlements(text) == [CSV_PURCHASE, SALE]


def test_the_costs_are_the_sum_of_the_fees_without_sign() -> None:
    [sale] = parse_settlements(settlements_csv(SALE_LINE))

    assert not isinstance(sale, str)
    assert sale.costs == Decimal("48.14")


def test_the_venue_stays_empty() -> None:
    [purchase] = parse_settlements(settlements_csv(CSV_PURCHASE_LINE))

    assert not isinstance(purchase, str)
    assert purchase.venue == ""


def test_a_row_in_another_currency_and_one_with_fractions_are_named_by_line() -> None:
    text = settlements_csv(CSV_PURCHASE_LINE, USD_LINE, FRACTION_LINE, SALE_LINE)

    assert parse_settlements(text) == [
        CSV_PURCHASE,
        "Zeile 3: Kurs nicht in EUR",
        "Zeile 4: Bruchstücke werden nicht unterstützt",
        SALE,
    ]


def test_a_row_without_an_order_is_named_by_line_without_its_content() -> None:
    broken_day = CSV_PURCHASE_LINE.replace("09.06.2021,09.06.2021", "09.06.2021,31.02.2021")
    other_kind = CSV_PURCHASE_LINE.replace(",Kauf,", ",Umtausch,")
    broken_price = CSV_PURCHASE_LINE.replace(",112.420,", ",1x2.420,")
    short_day = CSV_PURCHASE_LINE.replace("09.06.2021,09.06.2021", "09.06.2021,9.6.2021")
    no_number = CSV_PURCHASE_LINE.replace(",112.420,", ",NaN,")
    cut_off = CSV_PURCHASE_LINE[: CSV_PURCHASE_LINE.index(",Kauf,")]
    lines = (broken_day, other_kind, broken_price, short_day, no_number, cut_off)

    result = parse_settlements(settlements_csv(*lines))

    assert result == [f"Zeile {n}: keine Order erkennbar" for n in range(2, 8)]


def test_empty_lines_are_left_out_and_the_numbers_stay_those_of_the_file() -> None:
    text = settlements_csv(CSV_PURCHASE_LINE, "", USD_LINE)

    assert parse_settlements(text) == [CSV_PURCHASE, "Zeile 4: Kurs nicht in EUR"]


def test_a_file_with_the_header_only_holds_no_order() -> None:
    assert parse_settlements(settlements_csv()) == []
