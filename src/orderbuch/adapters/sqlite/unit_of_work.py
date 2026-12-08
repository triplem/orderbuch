import sqlite3
import threading
from types import TracebackType
from typing import Self

from orderbuch.adapters.sqlite.repositories import (
    SqlitePriceRepository,
    SqlitePurchaseRepository,
    SqliteSecurityRepository,
)

# One connection serves all requests; a transaction must not interleave with another thread's.
_LOCK = threading.Lock()


class SqliteUnitOfWork:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self.securities = SqliteSecurityRepository(conn)
        self.purchases = SqlitePurchaseRepository(conn)
        self.prices = SqlitePriceRepository(conn)

    def __enter__(self) -> Self:
        _LOCK.acquire()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        _exc: BaseException | None,
        _tb: TracebackType | None,
        /,
    ) -> None:
        try:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            _LOCK.release()
