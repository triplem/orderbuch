from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from conftest import KUPON, PURCHASE, SALE, SALE_30, TODAY, WELT_ISIN

from orderbuch.domain.imports import classify, item_from_fields
from orderbuch.domain.model import (
    Dividend,
    DividendCredit,
    ImportRow,
    ImportStatus,
    Security,
    SecurityType,
    Settlement,
    Trade,
    TradeKind,
)
from orderbuch.domain.validation import FieldError

WELT = Security(1, WELT_ISIN, "Welt-ETF", SecurityType.ETF)
KNOWN = {WELT_ISIN: WELT}
WELT_WKN = replace(WELT, wkn="A0RPWH")
BY_WKN = {"A0RPWH": WELT_WKN}
STOCK_ISIN = "DE0007164600"
STOCK_PURCHASE = replace(
    PURCHASE, isin=STOCK_ISIN, name="Beispiel-Aktie", order_number="000423456789-001"
)


def _trade(s: Settlement, trade_id: int) -> Trade:
    return Trade(trade_id, 1, s.kind, s.date, s.quantity, s.price, s.costs, s.venue, None)


def _statuses(rows: list[ImportRow]) -> list[ImportStatus]:
    return [row.status for row in rows]


def test_an_unknown_security_is_taken_and_marked_new() -> None:
    [row] = classify([PURCHASE], {}, {}, {}, {})

    assert row == ImportRow(
        PURCHASE,
        ImportStatus.TAKEN,
        new_security=True,
        detail=None,
        security_name="Welt-ETF",
        isin=WELT_ISIN,
    )


def test_a_known_security_is_not_marked_new() -> None:
    [row] = classify([PURCHASE], KNOWN, {}, {1: []}, {})

    assert row.status is ImportStatus.TAKEN
    assert not row.new_security


def test_an_order_stored_already_is_rejected_whatever_its_costs() -> None:
    stored = {1: [_trade(replace(PURCHASE, costs=Decimal("4.90")), 1)]}

    [row] = classify([PURCHASE], KNOWN, {}, stored, {})

    assert row.status is ImportStatus.STORED
    assert str(row.status) == "schon vorhanden"


@pytest.mark.parametrize(
    "change",
    [
        {"date": date(2019, 3, 13)},
        {"quantity": 21},
        {"price": Decimal("50.11")},
    ],
)
def test_an_order_differing_in_day_quantity_or_price_is_no_duplicate(
    change: dict[str, Any],
) -> None:
    stored = {1: [_trade(replace(PURCHASE, **change), 1)]}

    [row] = classify([PURCHASE], KNOWN, {}, stored, {})

    assert row.status is ImportStatus.TAKEN


def test_the_first_of_two_equal_orders_in_the_selection_is_taken() -> None:
    other = replace(PURCHASE, order_number="000999999999-001")

    rows = classify([PURCHASE, other], {}, {}, {}, {})

    assert _statuses(rows) == [ImportStatus.TAKEN, ImportStatus.TWICE]
    assert str(rows[1].status) == "doppelt in der Auswahl"


def test_a_sale_is_covered_by_a_purchase_of_the_same_selection() -> None:
    rows = classify([SALE, PURCHASE], {}, {}, {}, {})

    assert _statuses(rows) == [ImportStatus.TAKEN, ImportStatus.TAKEN]


def test_a_sale_the_stock_does_not_cover_is_rejected_with_the_stock() -> None:
    rows = classify([PURCHASE, SALE_30, STOCK_PURCHASE], {}, {}, {}, {})

    assert _statuses(rows) == [ImportStatus.TAKEN, ImportStatus.UNCOVERED, ImportStatus.TAKEN]
    assert str(rows[1].status) == "nicht gedeckt"
    assert rows[1].detail == "20 St. vorhanden, 30 St. verkauft"


def test_stored_orders_count_for_the_stock() -> None:
    stored = {1: [_trade(replace(PURCHASE, quantity=10, order_number="x"), 1)]}

    rows = classify([replace(PURCHASE, date=date(2019, 4, 1)), SALE_30], KNOWN, {}, stored, {})

    assert _statuses(rows) == [ImportStatus.TAKEN, ImportStatus.TAKEN]


def test_a_rejected_sale_leaves_its_shares_to_the_next_sale() -> None:
    rows = classify([PURCHASE, SALE_30, SALE], {}, {}, {}, {})

    assert _statuses(rows) == [ImportStatus.TAKEN, ImportStatus.UNCOVERED, ImportStatus.TAKEN]


def test_a_duplicate_purchase_does_not_cover_a_sale() -> None:
    rows = classify([PURCHASE, PURCHASE, SALE_30], {}, {}, {}, {})

    assert _statuses(rows) == [ImportStatus.TAKEN, ImportStatus.TWICE, ImportStatus.UNCOVERED]
    assert rows[2].detail == "20 St. vorhanden, 30 St. verkauft"


def test_a_sale_that_uncovers_a_later_stored_sale_names_that_sale() -> None:
    stored_sale = Trade(
        2, 1, TradeKind.SELL, date(2021, 5, 3), 15, Decimal(60), Decimal(0), None, None
    )
    stored = {1: [_trade(PURCHASE, 1), stored_sale]}

    [row] = classify([replace(SALE, quantity=10)], KNOWN, {}, stored, {})

    assert row.status is ImportStatus.UNCOVERED
    assert row.detail == "danach wäre der Verkauf vom 03.05.2021 über 15 St. nicht mehr gedeckt"


def test_a_sale_of_an_unknown_security_without_purchase_is_uncovered() -> None:
    [row] = classify([SALE], {}, {}, {}, {})

    assert row.status is ImportStatus.UNCOVERED
    assert row.new_security
    assert row.detail == "0 St. vorhanden, 15 St. verkauft"


FIELDS = {
    "kind": "BUY",
    "isin": WELT_ISIN,
    "name": "Welt-ETF",
    "date": "2019-03-12",
    "quantity": "20",
    "price": "50.10",
    "costs": "5.90",
    "venue": "XETRA",
    "order_number": "000123456789-001",
    "wkn": "A0RPWH",
}


def test_item_from_fields_reads_the_hidden_fields() -> None:
    assert item_from_fields(FIELDS, TODAY) == PURCHASE


def test_item_from_fields_reads_the_wkn_in_capitals_and_without_one() -> None:
    assert item_from_fields(FIELDS | {"wkn": " a0rpwh "}, TODAY) == PURCHASE
    assert item_from_fields(FIELDS | {"wkn": ""}, TODAY) == replace(PURCHASE, wkn="")


def test_item_from_fields_rejects_a_wrong_wkn() -> None:
    result = item_from_fields(FIELDS | {"wkn": "A0RP"}, TODAY)

    assert isinstance(result, list)
    assert [e.field for e in result] == ["wkn"]


def test_item_from_fields_reads_a_sale_in_german_notation() -> None:
    fields = FIELDS | {"kind": "SELL", "date": "28.10.2020", "price": "55,20", "costs": "6,40"}

    result = item_from_fields(fields, TODAY)

    assert isinstance(result, Settlement)
    assert result.kind is TradeKind.SELL
    assert result.date == date(2020, 10, 28)
    assert result.price == Decimal("55.20")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("kind", "GIFT"),
        ("isin", "IE00B4L5Y984"),
        ("name", "  "),
        ("date", "2026-12-09"),
        ("date", "gestern"),
        ("quantity", "0"),
        ("quantity", "1,5"),
        ("price", "0"),
        ("costs", "-1"),
    ],
)
def test_item_from_fields_checks_like_the_forms(field: str, value: str) -> None:
    result = item_from_fields(FIELDS | {field: value}, TODAY)

    assert isinstance(result, list)
    assert [e.field for e in result] == [field]


def test_item_from_fields_names_every_wrong_field() -> None:
    result = item_from_fields(FIELDS | {"quantity": "0", "price": "x"}, TODAY)

    assert isinstance(result, list)
    assert all(isinstance(e, FieldError) for e in result)
    assert [e.field for e in result] == ["quantity", "price"]


def _dividend(credit: DividendCredit, dividend_id: int) -> Dividend:
    return Dividend(dividend_id, 1, credit.date, credit.amount, None)


def test_a_dividend_finds_its_stored_security_by_the_wkn() -> None:
    [row] = classify([KUPON], {}, BY_WKN, {1: []}, {1: []})

    assert row == ImportRow(
        KUPON,
        ImportStatus.TAKEN,
        new_security=False,
        detail=None,
        security_name="Welt-ETF",
        isin=WELT_ISIN,
    )


def test_a_dividend_finds_the_new_security_of_an_order_of_the_selection() -> None:
    rows = classify([KUPON, PURCHASE], {}, {}, {}, {})

    assert [(r.status, r.security_name, r.isin, r.new_security) for r in rows] == [
        (ImportStatus.TAKEN, "Welt-ETF", WELT_ISIN, False),
        (ImportStatus.TAKEN, "Welt-ETF", WELT_ISIN, True),
    ]


def test_a_dividend_of_an_unknown_wkn_is_not_taken() -> None:
    other = replace(KUPON, wkn="A0HGV0")

    [row, _] = classify([other, PURCHASE], {}, BY_WKN, {1: []}, {})

    assert row == ImportRow(
        other,
        ImportStatus.UNKNOWN,
        new_security=False,
        detail=None,
        security_name="WKN A0HGV0",
        isin="",
    )
    assert str(row.status) == "unbekannt"


def test_an_order_that_is_not_taken_gives_a_dividend_no_security() -> None:
    rows = classify([PURCHASE, PURCHASE, SALE_30, KUPON], {}, {}, {}, {})

    assert _statuses(rows)[3] is ImportStatus.TAKEN
    only_sale = classify([SALE, KUPON], {}, {}, {}, {})
    assert _statuses(only_sale) == [ImportStatus.UNCOVERED, ImportStatus.UNKNOWN]


def test_a_dividend_stored_already_is_rejected_whatever_its_reference() -> None:
    stored = {1: [_dividend(KUPON, 7)]}

    [row] = classify([replace(KUPON, reference="")], {}, BY_WKN, {1: []}, stored)

    assert row.status is ImportStatus.STORED


@pytest.mark.parametrize(
    "change",
    [{"date": date(2026, 12, 3)}, {"amount": Decimal("1.76")}],
)
def test_a_dividend_differing_in_day_or_amount_is_no_duplicate(change: dict[str, Any]) -> None:
    stored = {1: [_dividend(replace(KUPON, **change), 7)]}

    [row] = classify([KUPON], {}, BY_WKN, {1: []}, stored)

    assert row.status is ImportStatus.TAKEN


def test_the_first_of_two_equal_dividends_in_the_selection_is_taken() -> None:
    rows = classify([KUPON, PURCHASE, replace(KUPON, reference="")], {}, {}, {}, {})

    assert _statuses(rows) == [ImportStatus.TAKEN, ImportStatus.TAKEN, ImportStatus.TWICE]


DIVIDEND_FIELDS = {
    "kind": "DIVIDEND",
    "isin": WELT_ISIN,
    "name": "",
    "date": "2026-12-04",
    "quantity": "",
    "price": "",
    "costs": "",
    "venue": "",
    "order_number": "7Q2X41AB9K0LMN3P/4",
    "wkn": "A0RPWH",
    "amount": "1.75",
}


def test_item_from_fields_reads_a_dividend() -> None:
    assert item_from_fields(DIVIDEND_FIELDS, TODAY) == KUPON


def test_item_from_fields_reads_a_dividend_without_reference_in_german_notation() -> None:
    fields = DIVIDEND_FIELDS | {"order_number": "", "amount": "1,75", "wkn": "a0rpwh"}

    assert item_from_fields(fields, TODAY) == replace(KUPON, reference="")


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("date", "2026-12-09", "Das Datum darf nicht in der Zukunft liegen."),
        ("amount", "0", "Der Betrag muss größer als 0 sein."),
        ("amount", "", "Bitte einen Betrag angeben."),
        ("wkn", "", "Bitte eine WKN angeben."),
        ("wkn", "A0RP", "Ungültige WKN: sechs Buchstaben oder Ziffern."),
    ],
)
def test_item_from_fields_checks_a_dividend_like_the_form(
    field: str, value: str, message: str
) -> None:
    result = item_from_fields(DIVIDEND_FIELDS | {field: value}, TODAY)

    assert result == [FieldError(field, message)]
