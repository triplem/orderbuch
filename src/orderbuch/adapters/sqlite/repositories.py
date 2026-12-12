import sqlite3
from datetime import date
from decimal import Decimal

from orderbuch.domain.model import ManualPrice, Purchase, Security, SecurityType


def _security(row: tuple[int, str, str, str]) -> Security:
    id_, isin, name, type_ = row
    return Security(id_, isin, name, SecurityType(type_))


def _purchase(row: tuple[int, int, str, int, str, str, str | None, str | None]) -> Purchase:
    id_, security_id, day, quantity, price, costs, venue, note = row
    return Purchase(
        id_,
        security_id,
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
            "INSERT INTO security (isin, name, type) VALUES (?, ?, ?)",
            (s.isin, s.name, s.type.value),
        )
        return Security(cursor.lastrowid, s.isin, s.name, s.type)

    def get(self, id: int) -> Security | None:
        row = self._conn.execute(
            "SELECT id, isin, name, type FROM security WHERE id = ?",
            (id,),
        ).fetchone()
        return _security(row) if row else None

    def by_isin(self, isin: str) -> Security | None:
        row = self._conn.execute(
            "SELECT id, isin, name, type FROM security WHERE isin = ?",
            (isin,),
        ).fetchone()
        return _security(row) if row else None

    def update(self, s: Security) -> None:
        self._conn.execute(
            "UPDATE security SET isin = ?, name = ?, type = ? WHERE id = ?",
            (s.isin, s.name, s.type.value, s.id),
        )

    def all(self) -> list[Security]:
        rows = self._conn.execute(
            "SELECT id, isin, name, type FROM security ORDER BY name, id"
        ).fetchall()
        return [_security(row) for row in rows]


class SqlitePurchaseRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, p: Purchase) -> Purchase:
        # str(Decimal) is exact and reads back as the same Decimal (ADR-0005).
        cursor = self._conn.execute(
            "INSERT INTO trade (security_id, kind, date, quantity, price, costs, venue, note)"
            " VALUES (?, 'KAUF', ?, ?, ?, ?, ?, ?)",
            (
                p.security_id,
                p.date.isoformat(),
                p.quantity,
                str(p.price),
                str(p.costs),
                p.venue,
                p.note,
            ),
        )
        return Purchase(
            cursor.lastrowid, p.security_id, p.date, p.quantity, p.price, p.costs, p.venue, p.note
        )

    def get(self, id: int) -> Purchase | None:
        row = self._conn.execute(
            "SELECT id, security_id, date, quantity, price, costs, venue, note FROM trade"
            " WHERE id = ? AND kind = 'KAUF'",
            (id,),
        ).fetchone()
        return _purchase(row) if row else None

    def update(self, p: Purchase) -> None:
        self._conn.execute(
            "UPDATE trade SET security_id = ?, date = ?, quantity = ?, price = ?, costs = ?,"
            " venue = ?, note = ? WHERE id = ? AND kind = 'KAUF'",
            (
                p.security_id,
                p.date.isoformat(),
                p.quantity,
                str(p.price),
                str(p.costs),
                p.venue,
                p.note,
                p.id,
            ),
        )

    def delete(self, id: int) -> None:
        self._conn.execute("DELETE FROM trade WHERE id = ? AND kind = 'KAUF'", (id,))

    def for_security(self, id: int) -> list[Purchase]:
        rows = self._conn.execute(
            "SELECT id, security_id, date, quantity, price, costs, venue, note FROM trade"
            " WHERE security_id = ? AND kind = 'KAUF' ORDER BY date, id",
            (id,),
        ).fetchall()
        return [_purchase(row) for row in rows]


class SqlitePriceRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def upsert_manual(self, mp: ManualPrice) -> None:
        self._conn.execute(
            "INSERT INTO price (security_id, date, price, source) VALUES (?, ?, ?, 'MANUELL')"
            " ON CONFLICT (security_id, date, source) DO UPDATE SET price = excluded.price",
            (mp.security_id, mp.date.isoformat(), str(mp.price)),
        )

    def for_security(self, id: int) -> list[ManualPrice]:
        rows = self._conn.execute(
            "SELECT date, price FROM price WHERE security_id = ? AND source = 'MANUELL'"
            " ORDER BY date",
            (id,),
        ).fetchall()
        return [ManualPrice(id, date.fromisoformat(day), Decimal(price)) for day, price in rows]
