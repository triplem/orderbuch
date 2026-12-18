"""The exports "Abrechnungen" and "Umsätze" of the comdirect, read from invented rows in their
layout (ext-0015)."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from conftest import (
    CSV_PURCHASE,
    CSV_PURCHASE_LINE,
    KUPON_LINE,
    credits_csv,
    depot_csv,
    settlements_csv,
)

from orderbuch.adapters.csv.comdirect import parse_credits, parse_settlements
from orderbuch.domain.model import DividendCredit, TradeKind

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


# The coupon of the spec: the day of the credit, the WKN before the currency, the net amount.
KUPON = DividendCredit(
    wkn="A0RPWH", date=date(2026, 12, 11), amount=Decimal("1.75"), reference="7Q2X41AB9K0LMN3P/4"
)
# A coupon of a share with a WKN of digits, without the day of the credit and without reference.
SHARE_LINE = (
    '"20.11.2026";"20.11.2026";"Kupon";" Buchungstext: DIVIDENDENGUTSCHRIFT DEPOTBESTAND: 3,000 '
    'BEISPIEL AG 716460 EUR 0,04 Abr.Betrag Brutto 0,12 EUR";"1.100,11";'
)
SHARE = DividendCredit(
    wkn="716460", date=date(2026, 11, 20), amount=Decimal("1100.11"), reference=""
)
# Invented personal data as the account section of the export shows it (AC-7).
NAME = "Erika Mustermann"
IBAN = "DE02120300000000202051"
TRANSFER_LINE = (
    f'"02.12.2026";"02.12.2026";"Übertrag / Überweisung";" Auftraggeber: {NAME} '
    f'Buchungstext: Sparrate Ref. 5K3M88ZZ1A0B2C3D/1 IBAN {IBAN}";"250,00";'
)
FEE_LINE = '"01.12.2026";"01.12.2026";"Depotentgelt";" Buchungstext: Depotentgelt";"-1,00";'


def test_reads_the_coupon_of_the_spec() -> None:
    assert parse_credits(credits_csv(KUPON_LINE)) == [KUPON]


def test_without_the_day_of_the_credit_the_booking_day_counts() -> None:
    assert parse_credits(credits_csv(SHARE_LINE, KUPON_LINE)) == [SHARE, KUPON]


def test_other_rows_sections_and_balances_leave_nothing_behind() -> None:
    text = credits_csv(FEE_LINE, TRANSFER_LINE, KUPON_LINE)

    result = parse_credits(text)

    assert result == [KUPON]
    leaks = [p for p in (NAME, IBAN, "65,97", "64,22", "250,00", "Sparrate") if p in repr(result)]
    assert leaks == []


def test_an_export_of_the_depot_only_holds_no_dividend() -> None:
    assert parse_credits(depot_csv()) == []


def test_an_account_without_rows_holds_no_dividend() -> None:
    assert parse_credits(credits_csv(depot=False)) == []


def test_a_coupon_without_wkn_is_named_by_line_without_its_content() -> None:
    no_wkn = KUPON_LINE.replace("A0RPWH USD", "USD")
    broken_day = KUPON_LINE.replace("VOM 11.12.26", "VOM 31.02.26")
    broken_amount = KUPON_LINE.replace('"1,75"', '"1x75"')
    cut_off = KUPON_LINE[: KUPON_LINE.index('"1,75"')]
    short_day = KUPON_LINE.replace("VOM 11.12.26", "VOM 1.12.26")
    no_number = KUPON_LINE.replace('"1,75"', '"NaN"')
    broken_booking_day = SHARE_LINE.replace('"20.11.2026";"20.11', '"20.11.26";"20.11')
    lines = (no_wkn, broken_day, broken_amount, cut_off, short_day, no_number, broken_booking_day)

    result = parse_credits(credits_csv(lines[0], TRANSFER_LINE, *lines[1:]))

    assert result == [f"Zeile {n}: keine Dividende erkennbar" for n in (6, *range(8, 14))]
