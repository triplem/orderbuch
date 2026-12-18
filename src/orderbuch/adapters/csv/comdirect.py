"""The CSV exports of the comdirect; only the fields of an order or a dividend leave this module.

The export "Umsätze" holds the balance, transfers, names and IBANs of the account; nothing of it
leaves but date, WKN, amount and reference of a coupon, nor goes into a reason (AC-7).
"""

import csv
import re
from collections.abc import Mapping
from datetime import date
from decimal import Decimal, InvalidOperation

from orderbuch.domain.model import DividendCredit, ImportItem, Settlement, TradeKind

UNKNOWN_CSV = "keine bekannte CSV der comdirect"
NOT_IN_EUR = "Kurs nicht in EUR"
FRACTIONS = "Bruchstücke werden nicht unterstützt"
NO_ORDER = "keine Order erkennbar"
NO_DIVIDEND = "keine Dividende erkennbar"

# The start of the header of the export "Abrechnungen"; the columns read are named below.
_SETTLEMENTS = "Abrechnungstag,Datum Ausführung,WKN,ISIN,Bezeichnung,Geschäftsart"
_FEES = "Entgelt (Summe eigen und fremd) EUR"
_KINDS = {"Kauf": TradeKind.BUY, "Verkauf": TradeKind.SELL}
_DAY = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_BOM = "﻿"
# The export "Umsätze" begins each of its sections with such a line.
_CREDITS_MARK = '"Umsätze '
_CREDITS_HEADER = [
    "Buchungstag",
    "Wertstellung (Valuta)",
    "Vorgang",
    "Buchungstext",
    "Umsatz in EUR",
]
# The WKN holds a digit and stands right before the currency and the amount per share.
_WKN = re.compile(r"(?<!\S)(?=[A-Z]*[0-9])([A-Z0-9]{6})\s+[A-Z]{3}\s+[0-9]")
_CREDIT_DAY = "ERTRAEGNISGUTSCHRIFT VOM"
_SHORT_DAY = re.compile(_CREDIT_DAY + r" (\d{2})\.(\d{2})\.(\d{2})(?!\S)")
_REFERENCE = re.compile(r"Ref\. (.+)$")


class _NoOrderError(Exception):
    """A row the orderbook does not take; the reason is German and quotes nothing of the row."""


class ComdirectCsvReader:
    def read(self, data: bytes) -> list[ImportItem | str] | str | None:
        # A PDF belongs to the reader of settlements; every other file is a CSV or none.
        if data.startswith(b"%PDF"):
            return None
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = ""
        if text.removeprefix(_BOM).startswith(_SETTLEMENTS):
            return list(parse_settlements(text))
        # The export "Umsätze" is Latin-1, which decodes any bytes.
        text = data.decode("latin-1")
        if any(line.startswith(_CREDITS_MARK) for line in text.splitlines()):
            return list(parse_credits(text))
        return UNKNOWN_CSV


def parse_settlements(text: str) -> list[Settlement | str]:
    """The orders of the export "Abrechnungen", and "Zeile N: …" for a row the orderbook does
    not take, where N counts the lines of the file with the header as line 1."""
    rows = csv.DictReader(text.removeprefix(_BOM).splitlines())
    entries: list[Settlement | str] = []
    for row in rows:
        try:
            entries.append(_settlement(row))
        except _NoOrderError as reason:
            entries.append(f"Zeile {rows.line_num}: {reason}")
    return entries


def _settlement(row: Mapping[str, str | None]) -> Settlement:
    kind = _KINDS.get(_field(row, "Geschäftsart"))
    if kind is None:
        raise _NoOrderError(NO_ORDER)
    # The price is in this currency; the fees are always in EUR.
    if _field(row, "Währung") != "EUR":
        raise _NoOrderError(NOT_IN_EUR)
    shares = _number(_field(row, "Stücke/Nom."))
    if shares != shares.to_integral_value():
        raise _NoOrderError(FRACTIONS)
    fees = _field(row, _FEES)
    return Settlement(
        kind=kind,
        isin=_field(row, "ISIN"),
        name=" ".join(_field(row, "Bezeichnung").split()),
        date=_day(_field(row, "Datum Ausführung")),
        quantity=int(shares),
        price=_number(_field(row, "Kurs")),
        # Fees are negative as debits; the costs of an order are their amount.
        costs=abs(_number(fees)) if fees else Decimal(0),
        venue="",
        order_number=_field(row, "Ordernummer"),
        wkn=_field(row, "WKN"),
    )


def _field(row: Mapping[str, str | None], column: str) -> str:
    value = row.get(column)
    if value is None:
        raise _NoOrderError(NO_ORDER)
    return value.strip()


def _day(text: str) -> date:
    match = _DAY.fullmatch(text)
    if match is None:
        raise _NoOrderError(NO_ORDER)
    day, month, year = (int(part) for part in match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        raise _NoOrderError(NO_ORDER) from None


def _number(text: str) -> Decimal:
    """A number as the export writes it: comma for thousands, point for decimals."""
    try:
        number = Decimal(text.replace(",", ""))
    except InvalidOperation:
        raise _NoOrderError(NO_ORDER) from None
    if not number.is_finite():
        raise _NoOrderError(NO_ORDER)
    return number


class _NoDividendError(Exception):
    """A coupon the orderbook cannot read; the row is named by its number only."""


def parse_credits(text: str) -> list[DividendCredit | str]:
    """The coupons of the account of the export "Umsätze", and "Zeile N: …" for a coupon the
    orderbook cannot read, where N counts the lines of the file from 1.

    Only the rows below the header of the account up to the next empty line are read, and of
    them only coupons; every other row and section is passed over unseen.
    """
    entries: list[DividendCredit | str] = []
    header: list[str] | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        fields = next(csv.reader([line], delimiter=";"), [])
        if not any(field.strip() for field in fields):
            header = None
        elif fields[: len(_CREDITS_HEADER)] == _CREDITS_HEADER:
            header = fields
        elif header is not None:
            row = dict(zip(header, fields, strict=False))
            if row.get("Vorgang", "").strip() != "Kupon":
                continue
            try:
                entries.append(_credit(row))
            except _NoDividendError:
                entries.append(f"Zeile {number}: {NO_DIVIDEND}")
    return entries


def _credit(row: Mapping[str, str]) -> DividendCredit:
    text = row.get("Buchungstext", "")
    wkn = _WKN.search(text)
    if wkn is None:
        raise _NoDividendError
    reference = _REFERENCE.search(text)
    return DividendCredit(
        wkn=wkn.group(1),
        date=_credit_day(text, row.get("Buchungstag", "").strip()),
        amount=_german_number(row.get("Umsatz in EUR", "").strip()),
        reference=reference.group(1).strip() if reference else "",
    )


def _credit_day(text: str, booking_day: str) -> date:
    """The day of the credit the text names, else the day of the booking (AC-2)."""
    if _CREDIT_DAY not in text:
        return _calendar_day(_DAY.fullmatch(booking_day), 0)
    # Two-digit years are of this century; the export knows no older coupon.
    return _calendar_day(_SHORT_DAY.search(text), 2000)


def _calendar_day(match: re.Match[str] | None, century: int) -> date:
    if match is None:
        raise _NoDividendError
    day, month, year = (int(part) for part in match.groups())
    try:
        return date(century + year, month, day)
    except ValueError:
        raise _NoDividendError from None


def _german_number(text: str) -> Decimal:
    """An amount as the export "Umsätze" writes it: point for thousands, comma for decimals."""
    try:
        number = Decimal(text.replace(".", "").replace(",", "."))
    except InvalidOperation:
        raise _NoDividendError from None
    if not number.is_finite():
        raise _NoDividendError
    return number
