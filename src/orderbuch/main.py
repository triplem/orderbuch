import argparse
import os
import sqlite3
import sys
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path

import uvicorn

from orderbuch.adapters.csv.comdirect import ComdirectCsvReader
from orderbuch.adapters.pdf.comdirect import ComdirectReader
from orderbuch.adapters.prices.eodhd import EodhdPriceSource
from orderbuch.adapters.sqlite import OutdatedDataFile, SqliteUnitOfWork, open_database
from orderbuch.adapters.web.app import create_app
from orderbuch.application.orderbook import Orderbook
from orderbuch.domain.ports import PriceSource

DEFAULT_PORT = 8000


class LocalClock:
    def today(self) -> date:
        return datetime.now().astimezone().date()


def default_data_path(env: Mapping[str, str]) -> Path:
    # XDG Base Directory: an empty XDG_DATA_HOME counts as unset.
    data_home = env.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(data_home) / "orderbuch" / "orderbuch.db"


def default_key_path(env: Mapping[str, str]) -> Path:
    # XDG Base Directory: an empty XDG_CONFIG_HOME counts as unset.
    config_home = env.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(config_home) / "orderbuch" / "eodhd.key"


def _price_source(key_path: Path) -> PriceSource | None:
    # Without a readable key the orderbook runs as before and only locks the fetch (ADR-0008).
    try:
        key = key_path.read_text(encoding="utf-8").strip()
    except OSError, UnicodeDecodeError:
        return None
    return EodhdPriceSource(key) if key else None


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="orderbuch", description="Persönliches Orderbuch")
    parser.add_argument("--data", type=Path, default=None, help="Pfad der Datendatei")
    parser.add_argument(
        "--eodhd-key", type=Path, default=None, help="Pfad der Datei mit dem Schlüssel für EODHD"
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port auf 127.0.0.1")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = _parse_args(argv)
    path: Path = args.data or default_data_path(os.environ)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = open_database(path)
    except OutdatedDataFile as error:
        print(
            f"orderbuch: Datendatei {path} hat ein älteres Format; bitte neu anlegen.",
            file=sys.stderr,
        )
        raise SystemExit(2) from error
    except (OSError, sqlite3.Error) as error:
        print(f"orderbuch: Datendatei {path} lässt sich nicht öffnen: {error}", file=sys.stderr)
        raise SystemExit(2) from error
    key_path: Path = args.eodhd_key or default_key_path(os.environ)
    orderbook = Orderbook(
        lambda: SqliteUnitOfWork(conn),
        LocalClock(),
        _price_source(key_path),
        [ComdirectReader(), ComdirectCsvReader()],
    )
    try:
        uvicorn.run(create_app(orderbook, key_path), host="127.0.0.1", port=args.port)
    finally:
        conn.close()
