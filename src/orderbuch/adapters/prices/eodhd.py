"""Prices from EODHD over urllib; the only outbound connection of the orderbook (ADR-0008)."""

import json
from collections.abc import Callable
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import urlopen

from orderbuch.domain.model import Listing
from orderbuch.domain.ports import PriceSourceError

DEFAULT_BASE_URL = "https://eodhd.com/api"
TIMEOUT_SECONDS: float = 10

KEY_REJECTED = "EODHD lehnt den Schlüssel ab."
LIMIT_REACHED = "EODHD meldet, dass das Tageslimit erreicht ist."
UNREACHABLE = "EODHD ist nicht erreichbar."
UNEXPECTED = "EODHD hat unerwartet geantwortet."

_HTTP_MESSAGES = {401: KEY_REJECTED, 403: KEY_REJECTED, 402: LIMIT_REACHED, 429: LIMIT_REACHED}


class EodhdPriceSource:
    def __init__(self, key: str, base_url: str = DEFAULT_BASE_URL) -> None:
        self._key = key
        self._base_url = base_url.rstrip("/")

    def __repr__(self) -> str:
        return f"EodhdPriceSource(base_url={self._base_url!r})"

    def search(self, isin: str) -> list[Listing]:
        answer = self._get(f"search/{quote(isin, safe='')}", {})
        return _parse(answer, _listing)

    def history(self, code: str, exchange: str, since: date) -> list[tuple[date, Decimal]]:
        ticker = quote(f"{code}.{exchange}", safe="")
        answer = self._get(f"eod/{ticker}", {"from": since.isoformat()})
        return _parse(answer, _close)

    def splits(self, code: str, exchange: str, since: date) -> list[tuple[date, Decimal]]:
        ticker = quote(f"{code}.{exchange}", safe="")
        answer = self._get(f"splits/{ticker}", {"from": since.isoformat()})
        return _parse(answer, _split)

    def _get(self, path: str, params: dict[str, str]) -> object:
        # The URL holds the key, so it lives only in this frame; every error is raised
        # outside the except blocks, so no chained urllib error carries it (ADR-0008).
        query = urlencode({"api_token": self._key, "fmt": "json", **params})
        message = UNEXPECTED
        try:
            with urlopen(f"{self._base_url}/{path}?{query}", timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - the base URL is ours, never input of the person
                body: bytes = response.read()
        except HTTPError as error:
            error.close()
            message = _HTTP_MESSAGES.get(error.code, UNEXPECTED)
        except OSError:
            # URLError, refused connections and timeouts are all OSError.
            message = UNREACHABLE
        else:
            try:
                return json.loads(body)
            except ValueError:
                pass
        raise PriceSourceError(message)


def _parse[T](answer: object, item: Callable[[Any], T]) -> list[T]:
    if isinstance(answer, list):
        try:
            return [item(entry) for entry in answer]
        except KeyError, TypeError, ValueError, InvalidOperation:
            pass
    raise PriceSourceError(UNEXPECTED)


def _listing(entry: Any) -> Listing:
    return Listing(
        code=_text(entry["Code"]),
        exchange=_text(entry["Exchange"]),
        currency=_text(entry["Currency"]),
        # EODHD lists some exchanges of a security without its ISIN.
        isin=_text(entry["ISIN"] or ""),
        close=_decimal(entry["previousClose"]),
        close_date=date.fromisoformat(entry["previousCloseDate"]),
    )


def _close(entry: Any) -> tuple[date, Decimal]:
    return date.fromisoformat(entry["date"]), _decimal(entry["close"])


def _split(entry: Any) -> tuple[date, Decimal]:
    # EODHD gives new shares over old ones; the prices before the split take old over new.
    new, old = (_decimal(part) for part in _text(entry["split"]).split("/"))
    if new <= 0 or old <= 0:
        raise ValueError(entry)
    return date.fromisoformat(entry["date"]), old / new


def _text(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError(value)
    return value


def _decimal(value: object) -> Decimal:
    # Through str, so 98.76 stays 98.76 and does not become the nearest binary float (ADR-0005).
    number = Decimal(str(value))
    if isinstance(value, bool) or not number.is_finite():
        raise ValueError(value)
    return number
