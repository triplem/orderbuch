"""Settlements of the comdirect read with pypdf; only the fields of the order leave this module."""

import logging
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from io import BytesIO

from pypdf import PdfReader

from orderbuch.domain.model import ImportItem, Settlement, TradeKind

UNREADABLE = "keine lesbare PDF"
NOT_A_SETTLEMENT = "keine Wertpapierabrechnung"
NOT_IN_EUR = "Kurs nicht in EUR"
FRACTIONS = "Bruchstücke werden nicht unterstützt"

# pypdf warns about every flaw it repairs, on real settlements with the whole font directory;
# the result is the same, so only its errors reach the log (ext-0013, AC-4).
logging.getLogger("pypdf").setLevel(logging.ERROR)

_KINDS = {"Wertpapierkauf": TradeKind.BUY, "Wertpapierverkauf": TradeKind.SELL}
_ORDER_NUMBER = re.compile(r"Ordernummer\s*:\s*(\S+)")
_DAY = re.compile(r"Geschäftstag\s*:\s*(\d{2}\.\d{2}\.\d{4})")
_VENUE = re.compile(r"Ausführungsplatz\s*:\s*(\S+)")
_NAME_HEADER = re.compile(r"^\s*Wertpapier-Bezeichnung\b")
# The WKN closes the line of the name; it has six characters, at least one a digit.
_NAME = re.compile(r"^\s*(\S.*?)\s+((?=[A-Z0-9]*\d)[A-Z0-9]{6})\s*$")
_ISIN = re.compile(r"(?:^|\s)([A-Z]{2}[A-Z0-9]{9}\d)\s*$", re.MULTILINE)
_SHARES = re.compile(r"St\.\s+([\d.,]+)\s+([A-Z]{3})\s+([\d.,]+)")
_FEES_LINE = re.compile(r"Summe Entgelte")
_FEES = re.compile(r"Summe Entgelte\s*:\s*EUR\s+([\d.,]+)-?(?:\s|$)")


class _NoSettlementError(Exception):
    """The text lacks a field or holds one the orderbook does not read; the reason is German."""


class ComdirectReader:
    def read(self, data: bytes) -> list[ImportItem | str] | str | None:
        # Every PDF starts with this mark; a file without it is left to the other readers.
        if not data.startswith(b"%PDF"):
            return None
        try:
            text = extract_text(data)
        except Exception:
            # pypdf raises errors of many kinds whose texts may quote the file; none leaves (AC-8).
            return UNREADABLE
        settlement = parse_settlement(text)
        return settlement if isinstance(settlement, str) else [settlement]


def extract_text(data: bytes) -> str:
    """The text of the first page, laid out as printed; for real settlements, bottom to top."""
    reader = PdfReader(BytesIO(data))
    if not reader.pages:
        raise ValueError(UNREADABLE)
    return reader.pages[0].extract_text(extraction_mode="layout")


def parse_settlement(text: str) -> Settlement | str:
    """Searches for patterns rather than positions, so the order of the lines does not matter."""
    lines = text.splitlines()
    kind = next((_KINDS[line.strip()] for line in lines if line.strip() in _KINDS), None)
    if kind is None:
        return NOT_A_SETTLEMENT
    try:
        quantity, price = _shares(text)
        name, wkn = _name_and_wkn(lines)
        return Settlement(
            kind=kind,
            isin=_search(_ISIN, text),
            name=name,
            date=_day(_search(_DAY, text)),
            quantity=quantity,
            price=price,
            costs=_fees(text),
            venue=_search(_VENUE, text),
            order_number=_search(_ORDER_NUMBER, text),
            wkn=wkn,
        )
    except _NoSettlementError as reason:
        return str(reason)


def _search(pattern: re.Pattern[str], text: str) -> str:
    match = pattern.search(text)
    if match is None:
        raise _NoSettlementError(NOT_A_SETTLEMENT)
    return match.group(1)


def _name_and_wkn(lines: list[str]) -> tuple[str, str]:
    # The name stands next to its header: below it as printed, above it as pypdf gives it.
    for index, line in enumerate(lines):
        if _NAME_HEADER.match(line):
            for neighbour in lines[index + 1 : index + 2] + lines[max(index - 1, 0) : index]:
                match = _NAME.match(neighbour)
                if match:
                    return " ".join(match.group(1).split()), match.group(2)
    raise _NoSettlementError(NOT_A_SETTLEMENT)


def _day(text: str) -> date:
    day, month, year = text.split(".")
    try:
        return date(int(year), int(month), int(day))
    except ValueError:
        raise _NoSettlementError(NOT_A_SETTLEMENT) from None


def _shares(text: str) -> tuple[int, Decimal]:
    match = _SHARES.search(text)
    if match is None:
        raise _NoSettlementError(NOT_A_SETTLEMENT)
    quantity, currency, price = match.groups()
    if currency != "EUR":
        raise _NoSettlementError(NOT_IN_EUR)
    if "," in quantity:
        raise _NoSettlementError(FRACTIONS)
    return int(_amount(quantity)), _amount(price)


def _fees(text: str) -> Decimal:
    if not _FEES_LINE.search(text):
        return Decimal("0.00")
    return _amount(_search(_FEES, text))


def _amount(text: str) -> Decimal:
    """A number as the comdirect prints it: point for thousands, comma for decimals."""
    try:
        return Decimal(text.replace(".", "").replace(",", "."))
    except InvalidOperation:
        raise _NoSettlementError(NOT_A_SETTLEMENT) from None
