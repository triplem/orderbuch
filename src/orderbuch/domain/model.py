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
    AVG_PRICE_GAP = "avg_price_gap"
    REALIZED = "realized"
    DIVIDENDS = "dividends"
    TOTAL_GAIN = "total_gain"
    TOTAL_PCT = "total_pct"
    XIRR = "xirr"
    ORDER_COSTS = "order_costs"
    COST_RATIO = "cost_ratio"


@dataclass(frozen=True)
class Security:
    id: int | None
    isin: str
    name: str
    type: SecurityType
    # Last and optional, so the many calls that know no WKN stay as they are.
    wkn: str | None = None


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
class Listing:
    """An entry of the search of a price source: one exchange that trades the security."""

    code: str
    exchange: str
    currency: str
    isin: str
    close: Decimal
    close_date: date


@dataclass(frozen=True)
class FetchResult:
    """The price stored for a security, or the problem that left it without one; note tells
    of a doubt about the stored prices that leaves the price in place."""

    security: Security
    price: PricePoint | None
    problem: str | None
    note: str | None = None


@dataclass(frozen=True)
class FetchReport:
    """A fetch of prices; aborted says why it stopped, missing names the securities not reached."""

    results: list[FetchResult]
    aborted: str | None
    missing: list[Security]


@dataclass(frozen=True)
class Settlement:
    """An order as a bank settlement states it; it has no field for the investor's own data."""

    kind: TradeKind
    isin: str
    name: str
    date: date
    quantity: int
    price: Decimal
    costs: Decimal
    venue: str
    order_number: str
    wkn: str = ""


@dataclass(frozen=True)
class DividendCredit:
    """A dividend as the account of the bank credits it, net; the WKN names its security."""

    wkn: str
    date: date
    amount: Decimal
    reference: str  # what follows "Ref." in the text of the bank, else empty


type ImportItem = Settlement | DividendCredit


class ImportStatus(StrEnum):
    """What the import does with an entry; the values are the marks of the preview."""

    TAKEN = "wird übernommen"
    STORED = "schon vorhanden"
    TWICE = "doppelt in der Auswahl"
    UNCOVERED = "nicht gedeckt"
    INVALID = "nicht übernehmbar"
    UNKNOWN = "unbekannt"


@dataclass(frozen=True)
class ImportRow:
    """An entry of the selection; detail says why an uncovered sale is not covered.

    security_name and isin are those of the security of the entry; a dividend whose WKN no
    security carries has "WKN X" as name and an empty ISIN.
    """

    item: ImportItem
    status: ImportStatus
    new_security: bool
    detail: str | None
    security_name: str
    isin: str


@dataclass(frozen=True)
class Unread:
    """A file of the selection that holds no settlement the orderbook can take."""

    filename: str
    reason: str


@dataclass(frozen=True)
class ImportPreview:
    rows: list[ImportRow]
    unread: list[Unread]


@dataclass(frozen=True)
class ImportResult:
    """The rows sent to the import; rejected ones were no longer to take when it stored."""

    taken: int
    rejected: int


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
