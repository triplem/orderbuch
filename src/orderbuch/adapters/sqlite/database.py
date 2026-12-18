import sqlite3
from pathlib import Path

SCHEMA_VERSION = 5

_SCHEMA = """
CREATE TABLE IF NOT EXISTS security (
    id INTEGER PRIMARY KEY,
    isin TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('ETF', 'STOCK')),
    wkn TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS trade (
    id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES security(id),
    kind TEXT NOT NULL CHECK (kind IN ('BUY', 'SELL')),
    date TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    price TEXT NOT NULL,
    costs TEXT NOT NULL,
    venue TEXT,
    note TEXT
);
CREATE TABLE IF NOT EXISTS price (
    id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES security(id),
    date TEXT NOT NULL,
    price TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('MANUAL', 'FETCHED')),
    UNIQUE (security_id, date, source)
);
CREATE TABLE IF NOT EXISTS dividend (
    id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES security(id),
    date TEXT NOT NULL,
    amount TEXT NOT NULL,
    note TEXT
);
"""


class OutdatedDataFile(Exception):  # noqa: N818 - the name the spec of ext-0004 gives it
    """The data file has another schema version; there are no migrations yet (ADR-0006)."""

    def __init__(self, path: Path, version: int) -> None:
        super().__init__(f"{path}: Schema-Version {version} statt {SCHEMA_VERSION}")
        self.path = path
        self.version = version


def _prepare(conn: sqlite3.Connection, path: Path) -> None:
    (version,) = conn.execute("PRAGMA user_version").fetchone()
    # A new file has version 0 and gets the schema.
    if version == 0:
        conn.executescript(_SCHEMA)
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.commit()
    elif version != SCHEMA_VERSION:
        raise OutdatedDataFile(path, version)


def open_database(path: Path) -> sqlite3.Connection:
    """Open the data file and create the schema in a new one.

    Raises sqlite3.Error, and OutdatedDataFile for a file of another schema version.
    """
    # The web server runs sync routes in worker threads; SqliteUnitOfWork serialises access.
    conn = sqlite3.connect(path, autocommit=True, check_same_thread=False)
    try:
        # SQLite ignores this pragma inside a transaction, and autocommit=False opens one at once.
        conn.execute("PRAGMA foreign_keys = ON")
        conn.autocommit = False
        _prepare(conn, path)
    except sqlite3.Error, OutdatedDataFile:
        conn.close()
        raise
    return conn
