import sqlite3
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from orderbuch.adapters.sqlite import OutdatedDataFile, SqliteUnitOfWork, open_database
from orderbuch.domain.model import (
    Dividend,
    FetchedPrice,
    ManualPrice,
    Security,
    SecurityType,
    Trade,
    TradeKind,
)

WELT_ETF = Security(None, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF)


def _purchase(security_id: int) -> Trade:
    return Trade(
        None,
        security_id,
        TradeKind.BUY,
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
        purchase = uow.trades.add(_purchase(security.id))
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        assert uow.securities.all() == [security]
        assert uow.securities.get(security.id) == security
        assert uow.securities.by_isin("IE00B4L5Y983") == security
        [read] = uow.trades.for_security(security.id)
    conn.close()

    assert read == purchase
    assert read.id is not None
    assert str(read.price) == "100.10"
    assert str(read.costs) == "0.995"


def test_schema_has_user_version_5(connection: sqlite3.Connection) -> None:
    assert connection.execute("PRAGMA user_version").fetchone() == (5,)


def test_new_data_file_has_the_column_wkn(connection: sqlite3.Connection) -> None:
    columns = [row[1] for row in connection.execute("PRAGMA table_info(security)")]

    assert "wkn" in columns


def _file_of_version(path: Path, version: int) -> None:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE trade (id INTEGER PRIMARY KEY, kind TEXT CHECK (kind IN ('KAUF')))")
    conn.execute(f"PRAGMA user_version = {version}")
    conn.commit()
    conn.close()


@pytest.mark.parametrize("version", [1, 2, 3, 4, 6])
def test_file_of_another_version_is_rejected_and_left_unchanged(
    tmp_path: Path, version: int
) -> None:
    path = tmp_path / "alt.db"
    _file_of_version(path, version)

    with pytest.raises(OutdatedDataFile):
        open_database(path)

    conn = sqlite3.connect(path)
    assert conn.execute("PRAGMA user_version").fetchone() == (version,)
    assert conn.execute("SELECT name FROM sqlite_master").fetchall() == [("trade",)]
    conn.close()


def test_schema_takes_the_english_values(connection: sqlite3.Connection) -> None:
    connection.execute(
        "INSERT INTO security (id, isin, name, type) VALUES"
        " (1, 'IE00B4L5Y983', 'Welt-ETF', 'ETF'), (2, 'DE0007164600', 'Beispiel-Aktie', 'STOCK')"
    )
    connection.execute(
        "INSERT INTO trade (security_id, kind, date, quantity, price, costs) VALUES"
        " (1, 'BUY', '2025-02-01', 10, '100', '1'), (1, 'SELL', '2025-10-01', 2, '140', '2')"
    )
    connection.execute(
        "INSERT INTO price (security_id, date, price, source)"
        " VALUES (1, '2026-12-05', '130', 'MANUAL'), (1, '2026-12-05', '131', 'FETCHED')"
    )

    kinds = connection.execute("SELECT kind FROM trade ORDER BY id").fetchall()
    assert kinds == [("BUY",), ("SELL",)]


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO security (isin, name, type) VALUES ('DE0007164600', 'Aktie', 'AKTIE')",
        "INSERT INTO trade (security_id, kind, date, quantity, price, costs)"
        " VALUES (1, 'KAUF', '2025-02-01', 10, '100', '1')",
        "INSERT INTO price (security_id, date, price, source)"
        " VALUES (1, '2026-12-05', '130', 'MANUELL')",
    ],
)
def test_schema_rejects_the_german_values(connection: sqlite3.Connection, statement: str) -> None:
    connection.execute(
        "INSERT INTO security (id, isin, name, type) VALUES (1, 'IE00B4L5Y983', 'Welt-ETF', 'ETF')"
    )

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(statement)


def test_trades_are_read_with_their_kind(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        buy = uow.trades.add(_purchase(security.id))
        sell = uow.trades.add(
            Trade(
                None,
                security.id,
                TradeKind.SELL,
                date(2025, 10, 1),
                2,
                Decimal("140.00"),
                Decimal("2.00"),
                None,
                None,
            )
        )

    with SqliteUnitOfWork(connection) as uow:
        assert uow.trades.for_security(security.id) == [buy, sell]
        assert sell.id is not None
        assert uow.trades.get(sell.id) == sell


def test_duplicate_isin_is_rejected(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        uow.securities.add(WELT_ETF)

    with pytest.raises(sqlite3.IntegrityError), SqliteUnitOfWork(connection) as uow:
        uow.securities.add(WELT_ETF)


def test_security_is_found_by_its_wkn(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(replace(WELT_ETF, wkn="A0RPWH"))
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        found = uow.securities.by_wkn("A0RPWH")
        missing = uow.securities.by_wkn("A1JA1R")
        read = uow.securities.get(security.id or 0)
    conn.close()

    assert found == security
    assert found is not None
    assert found.wkn == "A0RPWH"
    assert missing is None
    assert read == security


def test_updated_wkn_survives_reopening(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(WELT_ETF)
    with SqliteUnitOfWork(conn) as uow:
        uow.securities.update(replace(security, wkn="A0RPWH"))
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        [read] = uow.securities.all()
    conn.close()

    assert read == replace(security, wkn="A0RPWH")


def test_two_securities_without_wkn_are_allowed(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        uow.securities.add(WELT_ETF)
        uow.securities.add(Security(None, "DE0005140008", "Bank", SecurityType.STOCK))

    with SqliteUnitOfWork(connection) as uow:
        securities = uow.securities.all()

    assert [s.wkn for s in securities] == [None, None]


def test_two_securities_with_the_same_wkn_are_rejected(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        uow.securities.add(replace(WELT_ETF, wkn="A0RPWH"))

    bank = Security(None, "DE0005140008", "Bank", SecurityType.STOCK, wkn="A0RPWH")
    with pytest.raises(sqlite3.IntegrityError), SqliteUnitOfWork(connection) as uow:
        uow.securities.add(bank)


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
        assert uow.trades.for_security(1) == []


def test_purchases_are_read_in_date_order(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        later = uow.trades.add(
            Trade(
                None,
                security.id,
                TradeKind.BUY,
                date(2025, 8, 1),
                5,
                Decimal(120),
                Decimal(1),
                None,
                None,
            )
        )
        earlier = uow.trades.add(_purchase(security.id))

    with SqliteUnitOfWork(connection) as uow:
        assert uow.trades.for_security(security.id) == [earlier, later]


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
        other = uow.securities.add(Security(None, "DE0005140008", "Bank", SecurityType.STOCK))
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
        purchase = uow.trades.add(_purchase(security.id))
        assert purchase.id is not None

    with SqliteUnitOfWork(connection) as uow:
        assert uow.trades.get(purchase.id) == purchase
        assert uow.trades.get(99) is None


def test_updated_purchase_survives_reopening(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        first = uow.securities.add(WELT_ETF)
        other = uow.securities.add(Security(None, "DE0005140008", "Bank", SecurityType.STOCK))
        assert first.id is not None
        assert other.id is not None
        purchase = uow.trades.add(_purchase(first.id))
        untouched = uow.trades.add(_purchase(first.id))
        assert purchase.id is not None
    corrected = Trade(
        purchase.id,
        other.id,
        TradeKind.BUY,
        date(2025, 3, 3),
        6,
        Decimal("99.995"),
        Decimal(0),
        None,
        "neu",
    )
    with SqliteUnitOfWork(conn) as uow:
        uow.trades.update(corrected)
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        read = uow.trades.get(purchase.id)
        of_first = uow.trades.for_security(first.id)
        of_other = uow.trades.for_security(other.id)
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
        untouched = uow.securities.add(Security(None, "DE0005140008", "Bank", SecurityType.STOCK))
        assert security.id is not None
        purchase = uow.trades.add(_purchase(security.id))
    corrected = Security(security.id, "US0378331005", "Beispiel-Aktie", SecurityType.STOCK)
    with SqliteUnitOfWork(conn) as uow:
        uow.securities.update(corrected)
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        read = uow.securities.get(security.id)
        by_isin = uow.securities.by_isin("US0378331005")
        old_isin = uow.securities.by_isin("IE00B4L5Y983")
        others = uow.securities.all()
        purchases = uow.trades.for_security(security.id)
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
        deleted = uow.trades.add(_purchase(security.id))
        kept = uow.trades.add(_purchase(security.id))
        assert deleted.id is not None
        price = ManualPrice(security.id, date(2026, 12, 5), Decimal("130.00"))
        uow.prices.upsert_manual(price)
    with SqliteUnitOfWork(conn) as uow:
        uow.trades.delete(deleted.id)
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        read = uow.trades.get(deleted.id)
        purchases = uow.trades.for_security(security.id)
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
        purchase = uow.trades.add(_purchase(security.id))
        assert purchase.id is not None

    with SqliteUnitOfWork(connection) as uow:
        uow.trades.delete(purchase.id)
        uow.trades.delete(99)

    with SqliteUnitOfWork(connection) as uow:
        assert uow.trades.for_security(security.id) == []
        assert uow.securities.get(security.id) == security


def test_sales_survive_reopening(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        buy = uow.trades.add(_purchase(security.id))
        sales = [
            uow.trades.add(
                Trade(
                    None,
                    security.id,
                    TradeKind.SELL,
                    date(2025, 10, n),
                    n,
                    Decimal("140.05"),
                    Decimal("2.005"),
                    "Tradegate",
                    f"Verkauf {n}",
                )
            )
            for n in (1, 2)
        ]
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        read = uow.trades.for_security(security.id)
    conn.close()

    assert read == [buy, *sales]
    assert [str(t.costs) for t in read[1:]] == ["2.005", "2.005"]


def test_schema_has_the_dividend_table(connection: sqlite3.Connection) -> None:
    columns = connection.execute(
        "SELECT name, type, \"notnull\" FROM pragma_table_info('dividend')"
    )

    assert columns.fetchall() == [
        ("id", "INTEGER", 0),
        ("security_id", "INTEGER", 1),
        ("date", "TEXT", 1),
        ("amount", "TEXT", 1),
        ("note", "TEXT", 0),
    ]


def test_dividend_of_an_unknown_security_is_rejected(connection: sqlite3.Connection) -> None:
    dividend = Dividend(None, 99, date(2025, 6, 15), Decimal("8.50"), None)

    with pytest.raises(sqlite3.IntegrityError), SqliteUnitOfWork(connection) as uow:
        uow.dividends.add(dividend)


def test_dividends_survive_reopening_exactly_and_per_security(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(WELT_ETF)
        other = uow.securities.add(
            Security(None, "DE0007164600", "Beispiel-Aktie", SecurityType.STOCK)
        )
        assert security.id is not None
        assert other.id is not None
        december = uow.dividends.add(
            Dividend(None, security.id, date(2025, 12, 15), Decimal("2.10"), None)
        )
        june = uow.dividends.add(
            Dividend(None, security.id, date(2025, 6, 15), Decimal("8.505"), "Halbjahr")
        )
        uow.dividends.add(Dividend(None, other.id, date(2025, 6, 15), Decimal("1"), None))
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        read = uow.dividends.for_security(security.id)
        unknown = uow.dividends.for_security(99)
    conn.close()

    assert december.id is not None
    assert read == [june, december]
    assert str(read[0].amount) == "8.505"
    assert unknown == []


def test_dividend_is_read_by_id_and_unknown_id_is_none(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        june = uow.dividends.add(
            Dividend(None, security.id, date(2025, 6, 15), Decimal("8.50"), "Halbjahr")
        )
        assert june.id is not None

        assert uow.dividends.get(june.id) == june
        assert uow.dividends.get(99) is None


def test_updated_and_deleted_dividends_survive_reopening(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        june = uow.dividends.add(
            Dividend(None, security.id, date(2025, 6, 15), Decimal("8.50"), "Halbjahr")
        )
        december = uow.dividends.add(
            Dividend(None, security.id, date(2025, 12, 15), Decimal("2.10"), None)
        )
        assert june.id is not None
        corrected = Dividend(december.id, security.id, date(2025, 12, 16), Decimal("3.105"), "x")
        uow.dividends.update(corrected)
        uow.dividends.delete(june.id)
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        read = uow.dividends.for_security(security.id)
        gone = uow.dividends.get(june.id)
    conn.close()

    assert read == [corrected]
    assert str(read[0].amount) == "3.105"
    assert gone is None


def test_fetched_prices_survive_reopening_exactly(tmp_path: Path) -> None:
    path = tmp_path / "orderbuch.db"
    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        later = FetchedPrice(security.id, date(2026, 12, 14), Decimal("98.760"))
        earlier = FetchedPrice(security.id, date(2026, 12, 11), Decimal("97.5"))
        uow.prices.upsert_fetched([later, earlier])
    conn.close()

    conn = open_database(path)
    with SqliteUnitOfWork(conn) as uow:
        fetched = uow.prices.fetched_for_security(security.id)
        assert uow.prices.fetched_for_security(99) == []
    conn.close()

    assert fetched == [earlier, later]
    assert str(fetched[1].price) == "98.760"


def test_second_fetched_price_of_a_day_replaces_the_first(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        uow.prices.upsert_fetched([FetchedPrice(security.id, date(2026, 12, 14), Decimal(98))])
    with SqliteUnitOfWork(connection) as uow:
        uow.prices.upsert_fetched([FetchedPrice(security.id, date(2026, 12, 14), Decimal("98.76"))])
        fetched = uow.prices.fetched_for_security(security.id)

    assert fetched == [FetchedPrice(security.id, date(2026, 12, 14), Decimal("98.76"))]
    assert connection.execute("SELECT COUNT(*) FROM price").fetchone() == (1,)


def test_manual_and_fetched_price_of_a_day_are_kept_apart(connection: sqlite3.Connection) -> None:
    with SqliteUnitOfWork(connection) as uow:
        security = uow.securities.add(WELT_ETF)
        assert security.id is not None
        manual = ManualPrice(security.id, date(2026, 12, 14), Decimal("99.00"))
        fetched = FetchedPrice(security.id, date(2026, 12, 14), Decimal("98.76"))
        uow.prices.upsert_manual(manual)
        uow.prices.upsert_fetched([fetched])

    with SqliteUnitOfWork(connection) as uow:
        assert uow.prices.for_security(security.id) == [manual]
        assert uow.prices.fetched_for_security(security.id) == [fetched]
    assert connection.execute("SELECT COUNT(*) FROM price").fetchone() == (2,)
