from collections.abc import Callable, Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from sqlite3 import Connection

import pytest
from fastapi.testclient import TestClient

from orderbuch.adapters.sqlite import SqliteUnitOfWork, open_database
from orderbuch.adapters.web.app import create_app
from orderbuch.application.orderbook import Orderbook
from orderbuch.domain.model import Listing, PurchaseForm, SaleForm, Settlement, TradeKind
from orderbuch.domain.ports import PriceSourceError

TODAY = date(2026, 12, 8)
# The valuation day of the examples of ext-0006; their returns per year hold only on this day.
VALUATION_DAY = date(2026, 3, 1)


class FixedClock:
    def __init__(self, day: date = TODAY) -> None:
        self._day = day

    def today(self) -> date:
        return self._day


# Order 1 of the example in the intent, for a new security.
ORDER_1_FIELDS = {
    "security_id": "",
    "name": "Welt-ETF",
    "type": "ETF",
    "isin": "IE00B4L5Y983",
    "date": "2025-02-01",
    "quantity": "10",
    "price": "100,00",
    "costs": "1,00",
    "venue": "Xetra",
    "note": "",
}


def _purchase_form(**changes: str) -> PurchaseForm:
    return PurchaseForm(**(ORDER_1_FIELDS | changes))


FormFactory = Callable[..., PurchaseForm]


@pytest.fixture
def purchase_form() -> FormFactory:
    """Build the purchase form; keyword arguments replace single fields."""
    return _purchase_form


# The sale of the example in the intent.
SALE_FIELDS = {
    "date": "2025-10-01",
    "quantity": "12",
    "price": "140,00",
    "costs": "2,00",
    "venue": "Xetra",
    "note": "Teilverkauf",
}


def _sale_form(**changes: str) -> SaleForm:
    return SaleForm(**(SALE_FIELDS | changes))


SaleFormFactory = Callable[..., SaleForm]


@pytest.fixture
def sale_form() -> SaleFormFactory:
    """Build the sale form; keyword arguments replace single fields."""
    return _sale_form


@pytest.fixture
def today() -> date:
    return TODAY


@pytest.fixture
def connection(tmp_path: Path) -> Iterator[Connection]:
    conn = open_database(tmp_path / "orderbuch.db")
    yield conn
    conn.close()


def _orderbook(
    connection: Connection, day: date, price_source: FakePriceSource | None = None
) -> Orderbook:
    factory: Callable[[], SqliteUnitOfWork] = lambda: SqliteUnitOfWork(connection)  # noqa: E731 - a one-line factory reads clearer than a def
    return Orderbook(factory, FixedClock(day), price_source)


@pytest.fixture
def orderbook(connection: Connection) -> Orderbook:
    return _orderbook(connection, TODAY)


@pytest.fixture
def client(orderbook: Orderbook) -> TestClient:
    return TestClient(create_app(orderbook), follow_redirects=False)


@pytest.fixture
def valuation_client(connection: Connection) -> TestClient:
    """A client whose clock stands on the valuation day of ext-0006."""
    return TestClient(create_app(_orderbook(connection, VALUATION_DAY)), follow_redirects=False)


# The day of the examples of ext-0011 and the key path of its wireframe.
FETCH_DAY = date(2026, 12, 15)
KEY_PATH = Path("/home/anleger/.config/orderbuch/eodhd.key")
WELT_ISIN = "IE00B4L5Y983"
STOCK_ISIN = "DE0007164600"
CLOSE_DAY = date(2026, 12, 14)

WELT_XETRA = Listing("EUNL", "XETRA", "EUR", WELT_ISIN, Decimal("98.76"), CLOSE_DAY)
WELT_LSE = Listing("SWDA", "LSE", "GBP", WELT_ISIN, Decimal("84.10"), CLOSE_DAY)
STOCK_XETRA = Listing("SAP", "XETRA", "EUR", STOCK_ISIN, Decimal("182.40"), CLOSE_DAY)
# Closing prices before the last one; EODHD lists the last one too.
WELT_HISTORY = [
    (date(2025, 12, 15), Decimal("80.00")),
    (date(2026, 6, 1), Decimal("90.50")),
    (CLOSE_DAY, Decimal("98.76")),
]
LIMIT_REACHED = "EODHD meldet, dass das Tageslimit erreicht ist."


class FakePriceSource:
    """Answers like EODHD from fixed listings and records every call, so tests can count them."""

    def __init__(
        self,
        listings: dict[str, list[Listing]] | None = None,
        history: dict[tuple[str, str], list[tuple[date, Decimal]]] | None = None,
        fail_on: str | None = None,
    ) -> None:
        self.listings = listings if listings is not None else {}
        self.prices = history if history is not None else {}
        self.fail_on = fail_on  # the ISIN whose search reports the daily limit
        self.searches: list[str] = []
        self.histories: list[tuple[str, str, date]] = []

    def search(self, isin: str) -> list[Listing]:
        self.searches.append(isin)
        if isin == self.fail_on:
            raise PriceSourceError(LIMIT_REACHED)
        return self.listings.get(isin, [])

    def history(self, code: str, exchange: str, since: date) -> list[tuple[date, Decimal]]:
        self.histories.append((code, exchange, since))
        return self.prices.get((code, exchange), [])


@pytest.fixture
def price_source() -> FakePriceSource:
    """The answers of AC-2: the world ETF at XETRA in EUR and at LSE in GBP."""
    return FakePriceSource(
        {WELT_ISIN: [WELT_LSE, WELT_XETRA]},
        {("EUNL", "XETRA"): WELT_HISTORY, ("SWDA", "LSE"): [(CLOSE_DAY, Decimal("84.10"))]},
    )


@pytest.fixture
def fetch_orderbook(connection: Connection, price_source: FakePriceSource) -> Orderbook:
    return _orderbook(connection, FETCH_DAY, price_source)


@pytest.fixture
def fetch_client(fetch_orderbook: Orderbook) -> TestClient:
    return TestClient(create_app(fetch_orderbook, KEY_PATH), follow_redirects=False)


@pytest.fixture
def keyless_client(connection: Connection) -> TestClient:
    """A client of an orderbook that found no key file at KEY_PATH."""
    orderbook = _orderbook(connection, FETCH_DAY)
    return TestClient(create_app(orderbook, KEY_PATH), follow_redirects=False)


# An invented purchase settlement of AC-2 of ext-0012, line by line in the layout of the comdirect.
PURCHASE_LINES = [
    "Wertpapierkauf",
    "Geschäftstag      : 12.03.2019        Ausführungsplatz : XETRA",
    "Ordernummer       : 000123456789-001",
    "Wertpapier-Bezeichnung                              WPKNR/ISIN",
    "Welt-ETF                                            A0RPWH",
    "Registered Shares o.N.                              IE00B4L5Y983",
    "St. 20                 EUR 50,10",
    "Kurswert          : EUR 1.002,00",
    "Summe Entgelte    : EUR 5,90",
]
PURCHASE = Settlement(
    kind=TradeKind.BUY,
    isin=WELT_ISIN,
    name="Welt-ETF",
    date=date(2019, 3, 12),
    quantity=20,
    price=Decimal("50.10"),
    costs=Decimal("5.90"),
    venue="XETRA",
    order_number="000123456789-001",
)
