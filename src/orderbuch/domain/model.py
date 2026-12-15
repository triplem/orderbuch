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
    FETCHED = "FETCHED"
    ORDER = "ORDER"


class DepotColumn(StrEnum):
    """The columns of the depot in the order they are shown."""

    NAME = "name"
    QUANTITY = "quantity"
    PRICE = "price"
    COST = "cost"
    MARKET_VALUE = "market_value"
    GAIN = "gain"
    GAIN_PCT = "gain_pct"
    REALIZED = "realized"
    DIVIDENDS = "dividends"
    TOTAL_GAIN = "total_gain"
    TOTAL_PCT = "total_pct"
    XIRR = "xirr"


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
class FetchedPrice:
    """A closing price fetched from a price source, kept apart from the manual one of its day."""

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
