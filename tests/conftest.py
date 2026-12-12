from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from sqlite3 import Connection

import pytest
from fastapi.testclient import TestClient

from orderbuch.adapters.sqlite import SqliteUnitOfWork, open_database
from orderbuch.adapters.web.app import create_app
from orderbuch.application.orderbook import Orderbook
from orderbuch.domain.model import PurchaseForm, SaleForm

TODAY = date(2026, 12, 8)


class FixedClock:
    def today(self) -> date:
        return TODAY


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


@pytest.fixture
def orderbook(connection: Connection) -> Orderbook:
    factory: Callable[[], SqliteUnitOfWork] = lambda: SqliteUnitOfWork(connection)  # noqa: E731 - a one-line factory reads clearer than a def
    return Orderbook(factory, FixedClock())


@pytest.fixture
def client(orderbook: Orderbook) -> TestClient:
    return TestClient(create_app(orderbook), follow_redirects=False)
