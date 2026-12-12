import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from orderbuch.adapters.sqlite import SqliteUnitOfWork, open_database
from orderbuch.domain.model import ManualPrice, Purchase, Security, SecurityType

WELT_ETF = Security(None, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF)


def _purchase(security_id: int) -> Purchase:
    return Purchase(
        None,
        security_id,
        date(2025, 2, 1),
        10,
        Decimal("100.10"),
        Decimal("0.995"),
        "Xetra",
        "erste",
    )


def test_security_and_purchase_survive_reopening(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        purchase = uow.purchases.add(_purchase(security.id))
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        assert uow.securities.all() == [security]
        assert uow.securities.get(security.id) == security
        assert uow.securities.by_isin("IE00B4L5Y983") == security
        [read] = uow.purchases.for_security(security.id)
    conn.close()

    assert read == purchase
    assert read.id is not None
    assert str(read.price) == "100.10"
    assert str(read.costs) == "0.995"


def test_schema_has_user_version_1(connection: sqlite3.Connection) -> None:
    assert connection.execute("PRAGMA user_version").fetchone() == (1,)


def test_duplicate_isin_is_rejected(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        uow.securities.add(WELT_ETF)

    with pytest.raises(sqlite3.IntegrityError), SqliteUnitOfWork(connection) as uow:
        uow.securities.add(WELT_ETF)


def _add_and_fail(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        uow.securities.add(WELT_ETF)
        raise RuntimeError


def test_failed_unit_of_work_is_rolled_back(connection: sqlite3.Connection) -> None:
    with pytest.raises(RuntimeError):
        _add_and_fail(connection)

    with SqliteUnitOfWork(connection) as uow:
        assert uow.securities.all() == []


def test_unknown_security_reads_as_none(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        assert uow.securities.get(1) is None
        assert uow.securities.by_isin("IE00B4L5Y983") is None
        assert uow.purchases.for_security(1) == []


def test_purchases_are_read_in_date_order(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        later = uow.purchases.add(
            Purchase(None, security.id, date(2025, 8, 1), 5, Decimal(120), Decimal(1), None, None)
        )
        earlier = uow.purchases.add(_purchase(security.id))

    with SqliteUnitOfWork(connection) as uow:
        assert uow.purchases.for_security(security.id) == [earlier, later]


def test_second_manual_price_of_a_day_replaces_the_first_and_survives_reopening(
    tmp_path: Path,
) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        uow.prices.upsert_manual(ManualPrice(security.id, date(2026, 12, 5), Decimal("129.5")))
    with SqliteUnitOfWork(conn) as uow:
        uow.prices.upsert_manual(ManualPrice(security.id, date(2026, 12, 5), Decimal("130.00")))
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        prices = uow.prices.for_security(security.id)
    rows = conn.execute("SELECT COUNT(*) FROM price").fetchone()
    conn.close()

    assert prices == [ManualPrice(security.id, date(2026, 12, 5), Decimal("130.00"))]
    assert str(prices[0].price) == "130.00"
    assert rows == (1,)


def test_manual_prices_are_kept_per_day_and_security(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        first = uow.securities.add(WELT_ETF)
        other = uow.securities.add(Security(None, "DE0005140008", "Bank", SecurityType.AKTIE))
        assert first.id is not None
        assert other.id is not None
        later = ManualPrice(first.id, date(2026, 12, 5), Decimal(130))
        earlier = ManualPrice(first.id, date(2026, 11, 2), Decimal(125))
        uow.prices.upsert_manual(later)
        uow.prices.upsert_manual(earlier)
        uow.prices.upsert_manual(ManualPrice(other.id, date(2026, 12, 5), Decimal(20)))

    with SqliteUnitOfWork(connection) as uow:
        assert uow.prices.for_security(first.id) == [earlier, later]
        assert uow.prices.for_security(99) == []


def test_path_that_is_no_database_file_raises(tmp_path: Path) -> None:
    with pytest.raises(sqlite3.Error):
        open_database(tmp_path)


def test_file_that_is_no_database_raises(tmp_path: Path) -> None:
    path = tmp_path / "notiz.txt"
    path.write_text("keine Datenbank, sondern Text" * 100)

    with pytest.raises(sqlite3.DatabaseError):
        open_database(path)


def test_purchase_is_read_by_id_and_unknown_id_is_none(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        purchase = uow.purchases.add(_purchase(security.id))
        assert purchase.id is not None

    with SqliteUnitOfWork(connection) as uow:
        assert uow.purchases.get(purchase.id) == purchase
        assert uow.purchases.get(99) is None


def test_updated_purchase_survives_reopening(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        first = uow.securities.add(WELT_ETF)
        other = uow.securities.add(Security(None, "DE0005140008", "Bank", SecurityType.AKTIE))
        assert first.id is not None
        assert other.id is not None
        purchase = uow.purchases.add(_purchase(first.id))
        untouched = uow.purchases.add(_purchase(first.id))
        assert purchase.id is not None
    corrected = Purchase(
        purchase.id, other.id, date(2025, 3, 3), 6, Decimal("99.995"), Decimal(0), None, "neu"
    )
    with SqliteUnitOfWork(conn) as uow:
        uow.purchases.update(corrected)
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        read = uow.purchases.get(purchase.id)
        of_first = uow.purchases.for_security(first.id)
        of_other = uow.purchases.for_security(other.id)
    conn.close()

    assert read == corrected
    assert read is not None
    assert str(read.price) == "99.995"
    assert of_first == [untouched]
    assert of_other == [corrected]


def test_updated_security_survives_reopening_with_its_purchases(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(WELT_ETF)
        untouched = uow.securities.add(Security(None, "DE0005140008", "Bank", SecurityType.AKTIE))
        assert security.id is not None
        purchase = uow.purchases.add(_purchase(security.id))
    corrected = Security(security.id, "US0378331005", "Beispiel-Aktie", SecurityType.AKTIE)
    with SqliteUnitOfWork(conn) as uow:
        uow.securities.update(corrected)
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        read = uow.securities.get(security.id)
        by_isin = uow.securities.by_isin("US0378331005")
        old_isin = uow.securities.by_isin("IE00B4L5Y983")
        others = uow.securities.all()
        purchases = uow.purchases.for_security(security.id)
    conn.close()

    assert read == corrected
    assert by_isin == corrected
    assert old_isin is None
    assert others == [untouched, corrected]
    assert purchases == [purchase]


def test_deleted_purchase_stays_deleted_and_keeps_security_and_prices(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        deleted = uow.purchases.add(_purchase(security.id))
        kept = uow.purchases.add(_purchase(security.id))
        assert deleted.id is not None
        price = ManualPrice(security.id, date(2026, 12, 5), Decimal("130.00"))
        uow.prices.upsert_manual(price)
    with SqliteUnitOfWork(conn) as uow:
        uow.purchases.delete(deleted.id)
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        read = uow.purchases.get(deleted.id)
        purchases = uow.purchases.for_security(security.id)
        securities = uow.securities.all()
        prices = uow.prices.for_security(security.id)
    conn.close()

    assert read is None
    assert purchases == [kept]
    assert securities == [security]
    assert prices == [price]


def test_deleting_the_last_purchase_keeps_the_security(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        purchase = uow.purchases.add(_purchase(security.id))
        assert purchase.id is not None

    with SqliteUnitOfWork(connection) as uow:
        uow.purchases.delete(purchase.id)
        uow.purchases.delete(99)

    with SqliteUnitOfWork(connection) as uow:
        assert uow.purchases.for_security(security.id) == []
        assert uow.securities.get(security.id) == security
