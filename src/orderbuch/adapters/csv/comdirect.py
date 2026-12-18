"""The CSV exports of the comdirect; only the fields of an order leave this module."""

import csv
import re
from collections.abc import Mapping
from datetime import date
from decimal import Decimal, InvalidOperation

from orderbuch.domain.model import ImportItem, Settlement, TradeKind

UNKNOWN_CSV = "keine bekannte CSV der comdirect"
NOT_IN_EUR = "Kurs nicht in EUR"
FRACTIONS = "Bruchstücke werden nicht unterstützt"
NO_ORDER = "keine Order erkennbar"

# The start of the header of the export "Abrechnungen"; the columns read are named below.
_SETTLEMENTS = "Abrechnungstag,Datum Ausführung,WKN,ISIN,Bezeichnung,Geschäftsart"
_FEES = "Entgelt (Summe eigen und fremd) EUR"
_KINDS = {"Kauf": TradeKind.BUY, "Verkauf": TradeKind.SELL}
_DAY = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_BOM = "﻿"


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
            return UNKNOWN_CSV
        if not text.removeprefix(_BOM).startswith(_SETTLEMENTS):
            return UNKNOWN_CSV
        return list(parse_settlements(text))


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
