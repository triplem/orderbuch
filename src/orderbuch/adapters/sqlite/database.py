import sqlite3
from pathlib import Path

SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS security (
    id INTEGER PRIMARY KEY,
    isin TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('ETF', 'AKTIE'))
);
CREATE TABLE IF NOT EXISTS trade (
    id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES security(id),
    kind TEXT NOT NULL CHECK (kind IN ('KAUF')),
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
    source TEXT NOT NULL CHECK (source IN ('MANUELL')),
    UNIQUE (security_id, date, source)
);
"""


def open_database(path: Path) -> sqlite3.Connection:
    """Open the data file and create the schema if it is missing; raises sqlite3.Error."""
    # The web server runs sync routes in worker threads; SqliteUnitOfWork serialises access.
    conn = sqlite3.connect(path, autocommit=False, check_same_thread=False)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(_SCHEMA)
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.commit()
    except sqlite3.Error:
        conn.close()
        raise
    return conn
