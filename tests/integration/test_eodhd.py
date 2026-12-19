import json
import socket
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

from orderbuch.adapters.prices import eodhd
from orderbuch.domain.model import Listing
from orderbuch.domain.ports import PriceSourceError

KEY = "fake-eodhd-key-4711"  # synapse:allow-secret
WELT_ISIN = "IE00B4L5Y983"

# The shapes EODHD answered on 2026-12-15: the search lists every exchange of the ISIN,
# with fields the orderbook does not read; eod lists one object per trading day.
SEARCH_ANSWER = [
    {
        "Code": "EUNL",
        "Exchange": "XETRA",
        "Name": "iShares Core MSCI World UCITS ETF USD (Acc)",
        "Type": "ETF",
        "Country": "Germany",
        "Currency": "EUR",
        "ISIN": WELT_ISIN,
        "previousClose": 98.76,
        "previousCloseDate": "2026-12-14",
    },
    {
        "Code": "SWDA",
        "Exchange": "LSE",
        "Name": "iShares Core MSCI World UCITS ETF USD (Acc)",
        "Type": "ETF",
        "Country": "UK",
        "Currency": "GBP",
        "ISIN": WELT_ISIN,
        "previousClose": 84,
        "previousCloseDate": "2026-12-14",
    },
]
EOD_ANSWER = [
    {
        "date": "2025-12-15",
        "open": 79.5,
        "high": 80.2,
        "low": 79.1,
        "close": 80.0,
        "adjusted_close": 80.0,
        "volume": 120345,
    },
    {
        "date": "2026-12-14",
        "open": 98.1,
        "high": 99.0,
        "low": 97.9,
        "close": 98.76,
        "adjusted_close": 98.76,
        "volume": 98765,
    },
]
# The shape of the split data in the documentation of EODHD: the new shares over the old ones.
SPLITS_ANSWER = [{"date": "2026-02-23", "split": "25.000000/1.000000"}]


@dataclass
class Answer:
    status: int = 200
    body: bytes = b"[]"
    delay: float = 0.0


@dataclass
class FakeEodhd:
    """What the server answers per path, and every request it saw."""

    answers: dict[str, Answer] = field(default_factory=dict)
    requests: list[tuple[str, dict[str, list[str]]]] = field(default_factory=list)


def _handler(fake: FakeEodhd) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            fake.requests.append((url.path, query))
            answer = fake.answers.get(url.path, Answer(404, b'{"error":"not found"}'))
            if query.get("api_token") != [KEY]:
                # EODHD answered a wrong key with 401 and a plain text on 2026-12-15.
                answer = Answer(401, b"Unauthenticated")
            time.sleep(answer.delay)
            self.send_response(answer.status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(answer.body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    return Handler


@pytest.fixture
def fake() -> FakeEodhd:
    return FakeEodhd(
        {
            f"/api/search/{WELT_ISIN}": Answer(body=json.dumps(SEARCH_ANSWER).encode()),
            "/api/eod/EUNL.XETRA": Answer(body=json.dumps(EOD_ANSWER).encode()),
            "/api/splits/SPYI.XETRA": Answer(body=json.dumps(SPLITS_ANSWER).encode()),
        }
    )


@pytest.fixture
def base_url(fake: FakeEodhd) -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(fake))
    thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/api"
    server.shutdown()
    server.server_close()


@pytest.fixture
def source(base_url: str) -> eodhd.EodhdPriceSource:
    return eodhd.EodhdPriceSource(KEY, base_url)


def test_search_gives_every_listing_with_its_last_close(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd
) -> None:
    listings = source.search(WELT_ISIN)

    assert listings == [
        Listing("EUNL", "XETRA", "EUR", WELT_ISIN, Decimal("98.76"), date(2026, 12, 14)),
        Listing("SWDA", "LSE", "GBP", WELT_ISIN, Decimal("84"), date(2026, 12, 14)),
    ]
    assert fake.requests == [
        (f"/api/search/{WELT_ISIN}", {"api_token": [KEY], "fmt": ["json"]}),
    ]


def test_search_without_a_hit_gives_no_listing(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd
) -> None:
    fake.answers["/api/search/DE0000000000"] = Answer(body=b"[]")

    assert source.search("DE0000000000") == []


def test_search_reads_a_listing_without_isin_as_an_empty_isin(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd
) -> None:
    entry = {**SEARCH_ANSWER[0], "ISIN": None}
    fake.answers["/api/search/EUNL"] = Answer(body=json.dumps([entry]).encode())

    assert [listing.isin for listing in source.search("EUNL")] == [""]


def test_history_gives_the_closes_since_the_day(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd
) -> None:
    closes = source.history("EUNL", "XETRA", date(2025, 12, 15))

    assert closes == [
        (date(2025, 12, 15), Decimal("80.0")),
        (date(2026, 12, 14), Decimal("98.76")),
    ]
    assert fake.requests == [
        (
            "/api/eod/EUNL.XETRA",
            {"api_token": [KEY], "fmt": ["json"], "from": ["2025-12-15"]},
        ),
    ]


def test_splits_give_the_factor_of_the_prices_before_each_split(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd
) -> None:
    splits = source.splits("SPYI", "XETRA", date(2026, 2, 20))

    assert splits == [(date(2026, 2, 23), Decimal(1) / Decimal(25))]
    assert fake.requests == [
        (
            "/api/splits/SPYI.XETRA",
            {"api_token": [KEY], "fmt": ["json"], "from": ["2026-02-20"]},
        ),
    ]


def test_a_reverse_split_multiplies_the_prices_before_it(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd
) -> None:
    fake.answers["/api/splits/SPYI.XETRA"] = Answer(
        body=b'[{"date": "2026-02-23", "split": "1.000000/10.000000"}]'
    )

    assert source.splits("SPYI", "XETRA", date(2026, 2, 20)) == [(date(2026, 2, 23), Decimal(10))]


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (402, "EODHD meldet, dass das Tageslimit erreicht ist."),
        (429, "EODHD meldet, dass das Tageslimit erreicht ist."),
        (403, "EODHD lehnt den Schlüssel ab."),
    ],
)
def test_errors_of_the_split_data_give_the_known_messages_without_the_key(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd, status: int, message: str
) -> None:
    fake.answers["/api/splits/SPYI.XETRA"] = Answer(status, KEY.encode())

    with pytest.raises(PriceSourceError) as error:
        source.splits("SPYI", "XETRA", date(2026, 2, 20))

    assert str(error.value) == message
    assert KEY not in str(error.getrepr(chain=True))


@pytest.mark.parametrize(
    "body",
    [
        b'{"date": "2026-02-23", "split": "25.000000/1.000000"}',
        b'[{"date": "2026-02-23"}]',
        b'[{"split": "25.000000/1.000000"}]',
        b'[{"date": "2026-02-23", "split": 25}]',
        b'[{"date": "2026-02-23", "split": "25.000000"}]',
        b'[{"date": "2026-02-23", "split": "25/1/1"}]',
        b'[{"date": "2026-02-23", "split": "n/a"}]',
        b'[{"date": "2026-02-23", "split": "25.000000/0.000000"}]',
        b'[{"date": "2026-02-23", "split": "0.000000/1.000000"}]',
        b'[{"date": "2026-02-23", "split": "-25/1"}]',
        b'[{"date": "2026-02-23", "split": "Infinity/1"}]',
    ],
)
def test_split_data_of_another_shape_are_unexpected(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd, body: bytes
) -> None:
    fake.answers["/api/splits/SPYI.XETRA"] = Answer(body=body)

    with pytest.raises(PriceSourceError, match=r"^EODHD hat unerwartet geantwortet\.$"):
        source.splits("SPYI", "XETRA", date(2026, 2, 20))


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (401, "EODHD lehnt den Schlüssel ab."),
        (403, "EODHD lehnt den Schlüssel ab."),
        (402, "EODHD meldet, dass das Tageslimit erreicht ist."),
        (429, "EODHD meldet, dass das Tageslimit erreicht ist."),
        (500, "EODHD hat unerwartet geantwortet."),
    ],
)
def test_http_errors_become_price_source_errors(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd, status: int, message: str
) -> None:
    fake.answers[f"/api/search/{WELT_ISIN}"] = Answer(status, b'{"error":"x"}')

    with pytest.raises(PriceSourceError) as error:
        source.search(WELT_ISIN)

    assert str(error.value) == message


def test_a_wrong_key_is_rejected(base_url: str) -> None:
    with pytest.raises(PriceSourceError, match=r"^EODHD lehnt den Schlüssel ab\.$"):
        eodhd.EodhdPriceSource("wrong-key", base_url).history("EUNL", "XETRA", date(2025, 12, 15))


@pytest.mark.parametrize(
    "body",
    [
        b"<html>Wartung</html>",
        b'{"Code": "EUNL"}',
        b'[{"Code": "EUNL"}]',
        b'[{"Code": "EUNL", "Exchange": "XETRA", "Currency": "EUR", "ISIN": "IE00B4L5Y983",'
        b' "previousClose": "n/a", "previousCloseDate": "2026-12-14"}]',
        b'[{"Code": "EUNL", "Exchange": "XETRA", "Currency": "EUR", "ISIN": "IE00B4L5Y983",'
        b' "previousClose": 98.76, "previousCloseDate": "gestern"}]',
        b"[42]",
        *(
            b'[{"Code": "EUNL", "Exchange": "XETRA", "Currency": "EUR", "ISIN": "IE00B4L5Y983",'
            b' "previousClose": %s, "previousCloseDate": "2026-12-14"}]' % close
            for close in (b"NaN", b"Infinity", b"true", b"null")
        ),
        b'[{"Code": 4711, "Exchange": "XETRA", "Currency": "EUR", "ISIN": "IE00B4L5Y983",'
        b' "previousClose": 98.76, "previousCloseDate": "2026-12-14"}]',
    ],
)
def test_a_search_answer_of_another_shape_is_unexpected(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd, body: bytes
) -> None:
    fake.answers[f"/api/search/{WELT_ISIN}"] = Answer(body=body)

    with pytest.raises(PriceSourceError, match=r"^EODHD hat unerwartet geantwortet\.$"):
        source.search(WELT_ISIN)


@pytest.mark.parametrize(
    "body",
    [b"", b'{"date": "2026-12-14"}', b'[{"date": "2026-12-14"}]', b'[{"close": 98.76}]'],
)
def test_an_eod_answer_of_another_shape_is_unexpected(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd, body: bytes
) -> None:
    fake.answers["/api/eod/EUNL.XETRA"] = Answer(body=body)

    with pytest.raises(PriceSourceError, match=r"^EODHD hat unerwartet geantwortet\.$"):
        source.history("EUNL", "XETRA", date(2025, 12, 15))


def _closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
    return port


def test_an_unreachable_server_is_reported() -> None:
    source = eodhd.EodhdPriceSource(KEY, f"http://127.0.0.1:{_closed_port()}/api")

    with pytest.raises(PriceSourceError, match=r"^EODHD ist nicht erreichbar\.$"):
        source.search(WELT_ISIN)


def test_a_server_slower_than_the_timeout_is_unreachable(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert eodhd.TIMEOUT_SECONDS == 10
    monkeypatch.setattr(eodhd, "TIMEOUT_SECONDS", 0.2)
    fake.answers[f"/api/search/{WELT_ISIN}"] = Answer(body=b"[]", delay=1.0)

    with pytest.raises(PriceSourceError, match=r"^EODHD ist nicht erreichbar\.$"):
        source.search(WELT_ISIN)


def _chain(error: BaseException) -> Iterator[BaseException]:
    current: BaseException | None = error
    while current is not None:
        yield current
        current = current.__cause__ or current.__context__


@pytest.mark.parametrize("status", [401, 402, 429, 500])
def test_no_error_holds_the_key(
    source: eodhd.EodhdPriceSource, fake: FakeEodhd, status: int
) -> None:
    fake.answers[f"/api/search/{WELT_ISIN}"] = Answer(status, KEY.encode())

    with pytest.raises(PriceSourceError) as error:
        source.search(WELT_ISIN)

    for raised in _chain(error.value):
        assert KEY not in str(raised)
        assert KEY not in repr(raised)
        assert KEY not in repr(vars(raised))
    assert KEY not in str(error.getrepr(chain=True))


def test_an_unreachable_error_does_not_hold_the_key() -> None:
    source = eodhd.EodhdPriceSource(KEY, f"http://127.0.0.1:{_closed_port()}/api")

    with pytest.raises(PriceSourceError) as error:
        source.history("EUNL", "XETRA", date(2025, 12, 15))

    assert KEY not in str(error.getrepr(chain=True))


def test_repr_does_not_show_the_key(source: eodhd.EodhdPriceSource) -> None:
    assert KEY not in repr(source)
    assert KEY not in str(source)
