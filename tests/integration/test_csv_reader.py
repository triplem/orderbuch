"""The reader of the CSV exports of the comdirect tells its files by their content (ext-0015)."""

from datetime import date
from decimal import Decimal

import pytest
from conftest import (
    CSV_PURCHASE,
    CSV_PURCHASE_LINE,
    KUPON_LINE,
    credits_csv,
    depot_csv,
    settlements_csv,
)
from pdf_writer import write_pdf

from orderbuch.adapters.csv.comdirect import ComdirectCsvReader
from orderbuch.domain.model import DividendCredit
from orderbuch.domain.ports import ImportReader

UNKNOWN_CSV = "keine bekannte CSV der comdirect"


def _reader() -> ImportReader:
    return ComdirectCsvReader()


def test_a_pdf_is_not_for_this_reader() -> None:
    assert _reader().read(write_pdf(["Wertpapierkauf"])) is None


def test_bytes_with_the_mark_of_a_pdf_are_not_for_this_reader() -> None:
    assert _reader().read(b"%PDF-1.4 kaputt") is None


@pytest.mark.parametrize(
    "data",
    [
        b"Datum,Betrag\n01.01.2026,1.00\n",
        b"",
        b"Abrechnungstag,Datum\n",
        "Datum;Betrag\n".encode("utf-16"),
    ],
    ids=["other-csv", "empty", "part-of-the-header", "not-utf-8"],
)
def test_a_csv_of_another_kind_is_no_known_csv(data: bytes) -> None:
    assert _reader().read(data) == UNKNOWN_CSV


@pytest.mark.parametrize("bom", [b"", b"\xef\xbb\xbf"], ids=["without-bom", "with-bom"])
def test_reads_the_settlements_of_the_export_abrechnungen(bom: bytes) -> None:
    data = bom + settlements_csv(CSV_PURCHASE_LINE).encode()

    assert _reader().read(data) == [CSV_PURCHASE]


def test_the_rows_it_cannot_take_come_with_the_others() -> None:
    usd = CSV_PURCHASE_LINE.replace(",EUR,", ",USD,")

    assert _reader().read(settlements_csv(usd, CSV_PURCHASE_LINE).encode()) == [
        "Zeile 2: Kurs nicht in EUR",
        CSV_PURCHASE,
    ]


def test_reads_the_dividends_of_the_export_umsaetze_in_latin_1() -> None:
    data = credits_csv(KUPON_LINE).encode("latin-1")

    assert _reader().read(data) == [
        DividendCredit("A0RPWH", date(2026, 12, 11), Decimal("1.75"), "7Q2X41AB9K0LMN3P/4")
    ]


def test_an_export_umsaetze_of_the_depot_only_is_known_and_holds_nothing() -> None:
    assert _reader().read(depot_csv().encode("latin-1")) == []
