from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum


class SecurityType(StrEnum):
    ETF = "ETF"
    STOCK = "STOCK"


class TradeKind(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class PriceOrigin(StrEnum):
    MANUAL = "MANUAL"
    ORDER = "ORDER"


@dataclass(frozen=True)
class Security:
    id: int | None
    isin: str
    name: str
    type: SecurityType


@dataclass(frozen=True)
class Trade:
    id: int | None
    security_id: int
    kind: TradeKind
    date: date
    quantity: int
    price: Decimal
    costs: Decimal
    venue: str | None
    note: str | None


@dataclass(frozen=True)
class Dividend:
    """A dividend as paid out, net; it has neither shares nor a price."""

    id: int | None
    security_id: int
    date: date
    amount: Decimal
    note: str | None


@dataclass(frozen=True)
class ManualPrice:
    security_id: int
    date: date
    price: Decimal


@dataclass(frozen=True)
class PricePoint:
    date: date
    price: Decimal
    origin: PriceOrigin


@dataclass(frozen=True)
class PurchaseForm:
    """The purchase form as typed, so a rejected form can be shown again unchanged."""

    security_id: str
    name: str
    type: str
    isin: str
    date: str
    quantity: str
    price: str
    costs: str
    venue: str
    note: str


@dataclass(frozen=True)
class SaleForm:
    """The sale form as typed, so a rejected form can be shown again unchanged."""

    date: str
    quantity: str
    price: str
    costs: str
    venue: str
    note: str


@dataclass(frozen=True)
class DividendForm:
    """The dividend form as typed, so a rejected form can be shown again unchanged."""

    date: str
    amount: str
    note: str
