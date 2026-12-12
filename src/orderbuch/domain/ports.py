from datetime import date
from types import TracebackType
from typing import Protocol, Self

from orderbuch.domain.model import ManualPrice, Purchase, Security


class SecurityRepository(Protocol):
    def add(self, s: Security) -> Security: ...
    def get(self, id: int) -> Security | None: ...
    def by_isin(self, isin: str) -> Security | None: ...
    def all(self) -> list[Security]: ...


class PurchaseRepository(Protocol):
    def add(self, p: Purchase) -> Purchase: ...
    def for_security(self, id: int) -> list[Purchase]: ...


class PriceRepository(Protocol):
    def upsert_manual(self, mp: ManualPrice) -> None: ...
    def for_security(self, id: int) -> list[ManualPrice]: ...


class UnitOfWork(Protocol):
    """One transaction: leaving without an exception commits, with one rolls back."""

    @property
    def securities(self) -> SecurityRepository: ...
    @property
    def purchases(self) -> PurchaseRepository: ...
    @property
    def prices(self) -> PriceRepository: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        _exc: BaseException | None,
        _tb: TracebackType | None,
        /,
    ) -> None: ...


class Clock(Protocol):
    def today(self) -> date: ...
