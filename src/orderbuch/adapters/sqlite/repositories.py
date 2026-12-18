import sqlite3
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal

from orderbuch.domain.model import (
    Dividend,
    FetchedPrice,
    ManualPrice,
    Security,
    SecurityType,
    Trade,
    TradeKind,
)

_SELECT_TRADE = "SELECT id, security_id, kind, date, quantity, price, costs, venue, note FROM trade"


_SELECT_SECURITY = "SELECT id, isin, name, type, wkn FROM security"


def _security(row: tuple[int, str, str, str, str | None]) -> Security:
    id_, isin, name, type_, wkn = row
    return Security(id_, isin, name, SecurityType(type_), wkn)


def _trade(row: tuple[int, int, str, str, int, str, str, str | None, str | None]) -> Trade:
    id_, security_id, kind, day, quantity, price, costs, venue, note = row
    return Trade(
        id_,
        security_id,
        TradeKind(kind),
        date.fromisoformat(day),
        quantity,
        Decimal(price),
        Decimal(costs),
        venue,
        note,
    )


class SqliteSecurityRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, s: Security) -> Security:
        cursor = self._conn.execute(
            "INSERT INTO security (isin, name, type, wkn) VALUES (?, ?, ?, ?)",
            (s.isin, s.name, s.type.value, s.wkn),
        )
        return replace(s, id=cursor.lastrowid)

    def get(self, id: int) -> Security | None:
        row = self._conn.execute(
            _SELECT_SECURITY + " WHERE id = ?",
            (id,),
        ).fetchone()
        return _security(row) if row else None

    def by_isin(self, isin: str) -> Security | None:
        row = self._conn.execute(
            _SELECT_SECURITY + " WHERE isin = ?",
            (isin,),
        ).fetchone()
        return _security(row) if row else None

    def by_wkn(self, wkn: str) -> Security | None:
        row = self._conn.execute(
            _SELECT_SECURITY + " WHERE wkn = ?",
            (wkn,),
        ).fetchone()
        return _security(row) if row else None

    def update(self, s: Security) -> None:
        self._conn.execute(
            "UPDATE security SET isin = ?, name = ?, type = ?, wkn = ? WHERE id = ?",
            (s.isin, s.name, s.type.value, s.wkn, s.id),
        )

    def all(self) -> list[Security]:
        rows = self._conn.execute(_SELECT_SECURITY + " ORDER BY name, id").fetchall()
        return [_security(row) for row in rows]


class SqliteTradeRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, t: Trade) -> Trade:
        # str(Decimal) is exact and reads back as the same Decimal (ADR-0005).
        cursor = self._conn.execute(
            "INSERT INTO trade (security_id, kind, date, quantity, price, costs, venue, note)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                t.security_id,
                t.kind.value,
                t.date.isoformat(),
                t.quantity,
                str(t.price),
                str(t.costs),
                t.venue,
                t.note,
            ),
        )
        return replace(t, id=cursor.lastrowid)

    def get(self, id: int) -> Trade | None:
        row = self._conn.execute(
            _SELECT_TRADE + " WHERE id = ?",
            (id,),
        ).fetchone()
        return _trade(row) if row else None

    def update(self, t: Trade) -> None:
        self._conn.execute(
            "UPDATE trade SET security_id = ?, kind = ?, date = ?, quantity = ?, price = ?,"
            " costs = ?, venue = ?, note = ? WHERE id = ?",
            (
                t.security_id,
                t.kind.value,
                t.date.isoformat(),
                t.quantity,
                str(t.price),
                str(t.costs),
                t.venue,
                t.note,
                t.id,
            ),
        )

    def delete(self, id: int) -> None:
        self._conn.execute("DELETE FROM trade WHERE id = ?", (id,))

    def for_security(self, id: int) -> list[Trade]:
        rows = self._conn.execute(
            _SELECT_TRADE + " WHERE security_id = ? ORDER BY date, id",
            (id,),
        ).fetchall()
        return [_trade(row) for row in rows]


class SqlitePriceRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def upsert_manual(self, mp: ManualPrice) -> None:
        self._conn.execute(
            "INSERT INTO price (security_id, date, price, source) VALUES (?, ?, ?, 'MANUAL')"
            " ON CONFLICT (security_id, date, source) DO UPDATE SET price = excluded.price",
            (mp.security_id, mp.date.isoformat(), str(mp.price)),
        )

    def for_security(self, id: int) -> list[ManualPrice]:
        rows = self._conn.execute(
            "SELECT date, price FROM price WHERE security_id = ? AND source = 'MANUAL'"
            " ORDER BY date",
            (id,),
        ).fetchall()
        return [ManualPrice(id, date.fromisoformat(day), Decimal(price)) for day, price in rows]

    def upsert_fetched(self, prices: Sequence[FetchedPrice]) -> None:
        self._conn.executemany(
            "INSERT INTO price (security_id, date, price, source) VALUES (?, ?, ?, 'FETCHED')"
            " ON CONFLICT (security_id, date, source) DO UPDATE SET price = excluded.price",
            [(fp.security_id, fp.date.isoformat(), str(fp.price)) for fp in prices],
        )

    def fetched_for_security(self, id: int) -> list[FetchedPrice]:
        rows = self._conn.execute(
            "SELECT date, price FROM price WHERE security_id = ? AND source = 'FETCHED'"
            " ORDER BY date",
            (id,),
        ).fetchall()
        return [FetchedPrice(id, date.fromisoformat(day), Decimal(price)) for day, price in rows]


class SqliteDividendRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, d: Dividend) -> Dividend:
        cursor = self._conn.execute(
            "INSERT INTO dividend (security_id, date, amount, note) VALUES (?, ?, ?, ?)",
            (d.security_id, d.date.isoformat(), str(d.amount), d.note),
        )
        return replace(d, id=cursor.lastrowid)

    def get(self, id: int) -> Dividend | None:
        row = self._conn.execute(
            "SELECT id, security_id, date, amount, note FROM dividend WHERE id = ?",
            (id,),
        ).fetchone()
        if row is None:
            return None
        id_, security_id, day, amount, note = row
        return Dividend(id_, security_id, date.fromisoformat(day), Decimal(amount), note)

    def update(self, d: Dividend) -> None:
        self._conn.execute(
            "UPDATE dividend SET security_id = ?, date = ?, amount = ?, note = ? WHERE id = ?",
            (d.security_id, d.date.isoformat(), str(d.amount), d.note, d.id),
        )

    def delete(self, id: int) -> None:
        self._conn.execute("DELETE FROM dividend WHERE id = ?", (id,))

    def for_security(self, id: int) -> list[Dividend]:
        rows = self._conn.execute(
            "SELECT id, date, amount, note FROM dividend WHERE security_id = ? ORDER BY date, id",
            (id,),
        ).fetchall()
        return [
            Dividend(id_, id, date.fromisoformat(day), Decimal(amount), note)
            for id_, day, amount, note in rows
        ]
