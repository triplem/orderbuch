import logging

import pytest
from conftest import PURCHASE, PURCHASE_LINES
from pdf_writer import write_pdf

from orderbuch.adapters.pdf.comdirect import ComdirectReader
from orderbuch.domain.ports import ImportReader

UNREADABLE = "keine lesbare PDF"

# Invented personal data as a settlement prints it above and beside the order (AC-8).
PERSONAL = [
    "Erika Mustermann",
    "Heidestraße 17",
    "51147 Köln",
    "DE02120300000000202051",
    "Depotnummer 7654321 00",
]


def _reader() -> ImportReader:
    return ComdirectReader()


def test_reads_a_settlement_from_a_pdf() -> None:
    assert _reader().read(write_pdf(PURCHASE_LINES)) == [PURCHASE]


def test_bytes_without_a_pdf_are_not_for_this_reader() -> None:
    assert _reader().read(b"Ordernummer : 000123456789-001") is None


def test_bytes_with_the_mark_of_a_pdf_but_no_pdf_are_unreadable() -> None:
    assert _reader().read(b"%PDF-1.4 Ordernummer : 000123456789-001") == UNREADABLE


def test_a_truncated_pdf_is_unreadable() -> None:
    data = write_pdf(PURCHASE_LINES)
    assert _reader().read(data[: len(data) // 2]) == UNREADABLE


def test_a_pdf_without_pages_is_unreadable() -> None:
    # Same length, so the offsets of the cross-reference table stay right.
    data = write_pdf(PURCHASE_LINES).replace(b"/Kids [3 0 R] /Count 1", b"/Kids []      /Count 0")
    assert _reader().read(data) == UNREADABLE


def test_personal_data_stays_out_of_the_settlement() -> None:
    lines = [
        *PERSONAL[:3],
        *PURCHASE_LINES[:3],
        f"IBAN {PERSONAL[3]}        {PERSONAL[4]}",
        *PURCHASE_LINES[3:],
    ]
    settlement = _reader().read(write_pdf(lines))
    assert settlement == [PURCHASE]
    assert not [item for item in PERSONAL if item in repr(settlement)]


def test_warnings_of_pypdf_stay_out_of_the_log(caplog: pytest.LogCaptureFixture) -> None:
    # A wrong offset of the first object in the cross-reference table: pypdf warns and finds it.
    data = write_pdf(PURCHASE_LINES).replace(b"0000000009 00000 n", b"0000000019 00000 n")

    with caplog.at_level(logging.DEBUG):
        settlement = _reader().read(data)

    assert settlement == [PURCHASE]
    assert [
        r for r in caplog.records if r.name.startswith("pypdf") and r.levelno < logging.ERROR
    ] == []
