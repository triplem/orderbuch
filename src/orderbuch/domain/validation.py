import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from orderbuch.domain.fifo import Uncovered
from orderbuch.domain.model import (
    Dividend,
    DividendForm,
    PurchaseForm,
    SaleForm,
    Security,
    SecurityType,
    Trade,
    TradeKind,
)

_ISIN_FORMAT = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")
# A letter in place of the check digit is reported as a wrong check digit, as in the wireframe.
_ISIN_SHAPE = re.compile(r"[A-Z]{2}[A-Z0-9]{10}")
_DECIMAL = re.compile(r"[+-]?[0-9]+(\.[0-9]+)?")
_INTEGER = re.compile(r"[+-]?[0-9]+")
_WKN = re.compile(r"[A-Z0-9]{6}")
_GERMAN_DATE = re.compile(r"([0-9]{1,2})\.([0-9]{1,2})\.([0-9]{4})")

# Sentinel for a security that is not stored yet; the application replaces it with the new id.
NEW_SECURITY_ID = 0

NOT_AN_AMOUNT = "Bitte einen Betrag angeben, etwa 100,00."
UNKNOWN_SECURITY = "Bitte ein Wertpapier wählen."
DUPLICATE_ISIN = "Diese ISIN gehört schon zu „{name}“."
DUPLICATE_WKN = "Diese WKN gehört schon zu „{name}“."
DIVIDENDS_FIRST = "Zuerst die Dividenden dieses Wertpapiers löschen."


@dataclass(frozen=True)
class FieldError:
    field: str
    message: str


def is_valid_isin(text: str) -> bool:
    if not _ISIN_FORMAT.fullmatch(text):
        return False
    digits = "".join(str(int(char, 36)) for char in text)
    # Luhn: from the right, every second digit is doubled.
    total = 0
    for position, char in enumerate(reversed(digits)):
        value = int(char) * (2 if position % 2 else 1)
        total += value - 9 if value > 9 else value  # noqa: PLR2004 - digit sum of a doubled digit
    return total % 10 == 0


def normalize_isin(text: str) -> str:
    return text.strip().upper()


def parse_decimal(text: str) -> Decimal | None:
    """Read an amount; with both separators the last one is the decimal separator (ADR-0005)."""
    text = text.strip().replace("\N{MINUS SIGN}", "-")
    if "," in text and "." in text:
        thousands = "." if text.rfind(",") > text.rfind(".") else ","
        text = text.replace(thousands, "")
    text = text.replace(",", ".")
    if not _DECIMAL.fullmatch(text):
        return None
    return Decimal(text)


def parse_quantity(text: str) -> int | None:
    text = text.strip()
    if not _INTEGER.fullmatch(text) or int(text) <= 0:
        return None
    return int(text)


COST_HINT_SHARE = Decimal("0.02")


@dataclass(frozen=True)
class CostHint:
    share: Decimal  # costs / volume, unrounded (ADR-0005)
    volume: Decimal  # quantity * price


def cost_hint(quantity: str, price: str, costs: str) -> CostHint | None:
    """The share of the costs in the volume of an order as typed, once it is 2 % or more."""
    shares = parse_quantity(quantity)
    unit_price = parse_decimal(price)
    amount = parse_decimal(costs)
    if shares is None or unit_price is None or amount is None or unit_price <= 0 or amount < 0:
        return None
    volume = shares * unit_price
    share = amount / volume
    return CostHint(share, volume) if share >= COST_HINT_SHARE else None


def _parse_date(text: str) -> date | None:
    text = text.strip()
    german = _GERMAN_DATE.fullmatch(text)
    if german:
        day, month, year = german.groups()
        text = f"{year}-{int(month):02d}-{int(day):02d}"
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


class Collector:
    """Collects one error per field so the form can name every problem at once."""

    def __init__(self) -> None:
        self.errors: list[FieldError] = []

    def fail(self, field: str, message: str) -> None:
        self.errors.append(FieldError(field, message))


def check_quantity(text: str, out: Collector) -> int:
    quantity = parse_quantity(text)
    if quantity is not None:
        return quantity
    if _INTEGER.fullmatch(text.strip()):
        out.fail("quantity", "Die Stückzahl muss größer als 0 sein.")
    elif parse_decimal(text) is not None:
        out.fail("quantity", "Nur ganze Stück sind erlaubt.")
    else:
        out.fail("quantity", "Bitte eine ganze Zahl angeben.")
    return 0


def check_positive(field: str, text: str, label: str, out: Collector) -> Decimal:
    if not text.strip():
        out.fail(field, f"Bitte einen {label} angeben.")
        return Decimal(0)
    amount = parse_decimal(text)
    if amount is None:
        out.fail(field, NOT_AN_AMOUNT)
    elif amount <= 0:
        out.fail(field, f"Der {label} muss größer als 0 sein.")
    return amount or Decimal(0)


def check_costs(text: str, out: Collector) -> Decimal:
    if not text.strip():
        return Decimal(0)
    costs = parse_decimal(text)
    if costs is None:
        out.fail("costs", NOT_AN_AMOUNT)
    elif costs < 0:
        out.fail("costs", "Die Kosten dürfen nicht negativ sein.")
    return costs or Decimal(0)


def check_date(text: str, today: date, out: Collector) -> date:
    parsed = _parse_date(text)
    if parsed is None:
        out.fail("date", "Bitte ein gültiges Datum angeben.")
        return today
    if parsed > today:
        out.fail("date", "Das Datum darf nicht in der Zukunft liegen.")
    return parsed


def check_wkn(text: str, out: Collector) -> str | None:
    """Read an optional WKN in capitals; None stands for none."""
    wkn = text.strip().upper()
    if not wkn:
        return None
    if not _WKN.fullmatch(wkn):
        out.fail("wkn", "Ungültige WKN: sechs Buchstaben oder Ziffern.")
        return None
    return wkn


def validate_security(
    name: str, type_text: str, isin: str, security_id: int | None, wkn: str = ""
) -> Security | list[FieldError]:
    """Check the master data of a security; ISIN and WKN are read in capitals."""
    out = Collector()
    name = name.strip()
    if not name:
        out.fail("name", "Bitte einen Namen angeben.")
    if type_text not in SecurityType:
        out.fail("type", "Bitte ETF oder Aktie wählen.")
    isin = normalize_isin(isin)
    if not _ISIN_SHAPE.fullmatch(isin):
        out.fail("isin", "Ungültige ISIN: zwei Buchstaben, neun Zeichen, eine Prüfziffer.")
    elif not is_valid_isin(isin):
        out.fail("isin", "Ungültige ISIN: Prüfziffer stimmt nicht.")
    checked_wkn = check_wkn(wkn, out)
    return out.errors or Security(security_id, isin, name, SecurityType(type_text), checked_wkn)


def _known_security_id(text: str, out: Collector) -> int:
    if text.strip().isdigit():
        return int(text)
    out.fail("security_id", UNKNOWN_SECURITY)
    return NEW_SECURITY_ID


def _purchase(
    form: PurchaseForm, purchase_id: int | None, security_id: int, today: date, out: Collector
) -> Trade:
    return Trade(
        id=purchase_id,
        security_id=security_id,
        kind=TradeKind.BUY,
        date=check_date(form.date, today, out),
        quantity=check_quantity(form.quantity, out),
        price=check_positive("price", form.price, "Kaufkurs", out),
        costs=check_costs(form.costs, out),
        venue=form.venue.strip() or None,
        note=form.note.strip() or None,
    )


def validate_purchase(
    form: PurchaseForm, today: date
) -> tuple[Trade | None, Security | None, list[FieldError]]:
    """Check a purchase; an empty security id asks for a new security from the form's fields."""
    out = Collector()
    security: Security | None = None
    if form.security_id.strip():
        security_id = _known_security_id(form.security_id, out)
    else:
        checked = validate_security(form.name, form.type, form.isin, None)
        if isinstance(checked, list):
            out.errors.extend(checked)
        else:
            security = checked
        security_id = NEW_SECURITY_ID
    purchase = _purchase(form, None, security_id, today, out)
    if out.errors:
        return None, None, out.errors
    return purchase, security, []


def validate_purchase_edit(
    form: PurchaseForm, purchase_id: int, today: date
) -> Trade | list[FieldError]:
    """Check a corrected purchase; it must name a known security, as no new one is made here."""
    out = Collector()
    security_id = _known_security_id(form.security_id, out)
    purchase = _purchase(form, purchase_id, security_id, today, out)
    return out.errors or purchase


def validate_sale(form: SaleForm, security_id: int, today: date) -> Trade | list[FieldError]:
    """Check a sale on its own; whether the stock covers it needs the other orders."""
    out = Collector()
    sale = Trade(
        id=None,
        security_id=security_id,
        kind=TradeKind.SELL,
        date=check_date(form.date, today, out),
        quantity=check_quantity(form.quantity, out),
        price=check_positive("price", form.price, "Verkaufskurs", out),
        costs=check_costs(form.costs, out),
        venue=form.venue.strip() or None,
        note=form.note.strip() or None,
    )
    return out.errors or sale


def validate_dividend(
    form: DividendForm, security_id: int, dividend_id: int | None, today: date
) -> Dividend | list[FieldError]:
    """Check date and amount only; ex-date and pay date lie apart, so the stock is not asked."""
    out = Collector()
    dividend = Dividend(
        id=dividend_id,
        security_id=security_id,
        date=check_date(form.date, today, out),
        amount=check_positive("amount", form.amount, "Betrag", out),
        note=form.note.strip() or None,
    )
    return out.errors or dividend


def uncovered_error(u: Uncovered, new_sale: Trade | None) -> FieldError:
    """Name the stock if the new sale is uncovered itself, else the sale it leaves uncovered."""
    day = u.sale.date.strftime("%d.%m.%Y")
    if new_sale is not None and u.sale == new_sale:
        return FieldError("quantity", f"Am {day} sind nur {u.available} Stück im Bestand.")
    return FieldError(
        "quantity",
        f"Danach wäre der Verkauf vom {day} über {u.sale.quantity} Stück nicht mehr gedeckt.",
    )


def validate_price(
    date_text: str, price_text: str, today: date
) -> tuple[date, Decimal] | list[FieldError]:
    out = Collector()
    day = check_date(date_text, today, out)
    price = parse_decimal(price_text)
    if not price_text.strip():
        out.fail("price", "Bitte einen Kurs angeben.")
    elif price is None:
        out.fail("price", NOT_AN_AMOUNT)
    elif price <= 0:
        out.fail("price", "Der Kurs muss größer als 0 sein.")
    if out.errors or price is None:
        return out.errors
    return day, price
