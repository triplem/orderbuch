"""The preview checks each read settlement and dividend as the form would (ext-0013, ext-0015)."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from sqlite3 import Connection

import pytest
from conftest import (
    FUTURE,
    KUPON,
    PURCHASE,
    SALE,
    TODAY,
    FakeImportReader,
    ReadFile,
    _orderbook,
    upload,
)

from orderbuch.domain.imports import check_settlement
from orderbuch.domain.model import ImportItem, ImportRow, ImportStatus
from orderbuch.domain.validation import FieldError

FUTURE_DATE = "Das Datum darf nicht in der Zukunft liegen."
ZERO_PRICE = "Der Kurs muss größer als 0 sein."
ZERO_QUANTITY = "Die Stückzahl muss größer als 0 sein."
WRONG_CHECK_DIGIT = "Ungültige ISIN: Prüfziffer stimmt nicht."
NEGATIVE_COSTS = "Die Kosten dürfen nicht negativ sein."

# The purchase of AC-2 with costs below 0: the key of a duplicate leaves the costs out.
NEGATIVE = replace(PURCHASE, costs=Decimal("-1.00"))


def _rows(connection: Connection, *items: ImportItem) -> list[ImportRow]:
    files: dict[str, ReadFile] = {f"{number}.pdf": [s] for number, s in enumerate(items)}
    orderbook = _orderbook(connection, TODAY, import_readers=[FakeImportReader(files)])
    return orderbook.preview_import(upload(*files)).rows


def test_a_valid_settlement_passes_the_check() -> None:
    assert check_settlement(PURCHASE, TODAY) == []


def test_a_settlement_of_today_passes_the_check() -> None:
    assert check_settlement(replace(PURCHASE, date=TODAY), TODAY) == []


def test_the_check_names_each_field_with_the_text_of_the_form() -> None:
    s = replace(FUTURE, price=Decimal(0))

    assert check_settlement(s, TODAY) == [
        FieldError("date", FUTURE_DATE),
        FieldError("price", ZERO_PRICE),
    ]


def test_a_settlement_after_today_is_not_takeable(connection: Connection) -> None:
    assert _rows(connection, FUTURE) == [
        ImportRow(
            FUTURE,
            ImportStatus.INVALID,
            new_security=False,
            detail=FUTURE_DATE,
            security_name="Welt-ETF",
            isin=FUTURE.isin,
        )
    ]
    assert ImportStatus.INVALID.value == "nicht übernehmbar"


@pytest.mark.parametrize(
    ("settlement", "detail"),
    [
        (replace(PURCHASE, price=Decimal(0)), ZERO_PRICE),
        (replace(PURCHASE, quantity=0), ZERO_QUANTITY),
        (replace(PURCHASE, isin="IE00B4L5Y984"), WRONG_CHECK_DIGIT),
        (NEGATIVE, NEGATIVE_COSTS),
        (replace(FUTURE, quantity=0), f"{FUTURE_DATE} {ZERO_QUANTITY}"),
    ],
)
def test_each_reason_of_the_form_marks_the_row(
    connection: Connection, settlement: ImportItem, detail: str
) -> None:
    [row] = _rows(connection, settlement)

    assert (row.status, row.detail) == (ImportStatus.INVALID, detail)


def test_an_invalid_row_makes_no_duplicate(connection: Connection) -> None:
    rows = _rows(connection, NEGATIVE, PURCHASE)

    assert [(r.item, r.status) for r in rows] == [
        (NEGATIVE, ImportStatus.INVALID),
        (PURCHASE, ImportStatus.TAKEN),
    ]


def test_an_invalid_purchase_covers_no_sale(connection: Connection) -> None:
    rows = _rows(connection, NEGATIVE, SALE)

    assert [(r.status, r.detail) for r in rows] == [
        (ImportStatus.INVALID, NEGATIVE_COSTS),
        (ImportStatus.UNCOVERED, "0 St. vorhanden, 15 St. verkauft"),
    ]


def test_a_dividend_after_today_or_without_amount_is_not_takeable(connection: Connection) -> None:
    future = replace(KUPON, date=date(2026, 12, 11))
    debit = replace(KUPON, amount=Decimal("-1.75"))

    rows = _rows(connection, future, debit, PURCHASE)

    assert [(r.item, r.status, r.detail, r.security_name) for r in rows[:2]] == [
        (future, ImportStatus.INVALID, FUTURE_DATE, "WKN A0RPWH"),
        (debit, ImportStatus.INVALID, "Der Betrag muss größer als 0 sein.", "WKN A0RPWH"),
    ]
    assert check_settlement(KUPON, TODAY) == []
