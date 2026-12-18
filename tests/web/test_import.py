import re
from decimal import Decimal
from sqlite3 import Connection

import pytest
from conftest import (
    CSV_PDF_PURCHASE_LINE,
    CSV_PURCHASE_LINE,
    KUPON_LINE,
    ORDER_1_FIELDS,
    PURCHASE,
    PURCHASE_LINES,
    TODAY,
    _orderbook,
    credits_csv,
    settlements_csv,
)
from fastapi.testclient import TestClient
from pdf_writer import write_pdf
from test_position import _rows, _text

from orderbuch.adapters.csv.comdirect import ComdirectCsvReader
from orderbuch.adapters.pdf.comdirect import ComdirectReader
from orderbuch.adapters.sqlite import SqliteUnitOfWork
from orderbuch.adapters.web.app import create_app
from orderbuch.application.orderbook import MAX_FILE_BYTES, MAX_FILES, Orderbook
from orderbuch.domain.ports import ImportReader

HX = {"HX-Request": "true"}
PDF = "application/pdf"
CSV = "text/csv"
PURCHASE_ROW = "Kauf Welt-ETF neues Wertpapier 12.03.2019 20 50,10 € 5,90 € XETRA wird übernommen"

# Invented personal data as a settlement prints it above and beside the order (AC-8).
PERSONAL = [
    "Erika Mustermann",
    "Heidestraße 17",
    "51147 Köln",
    "DE02120300000000202051",
    "Depotnummer 7654321 00",
]


def _files(*names: str) -> list[tuple[str, tuple[str, bytes, str]]]:
    """Files for the fake reader: each one holds its own name."""
    return [("files", (name, name.encode(), PDF)) for name in names]


def _preview(client: TestClient, *names: str, headers: dict[str, str] | None = None) -> str:
    response = client.post(
        "/import/preview", files=_files(*names), headers=HX if headers is None else headers
    )
    assert response.status_code == 200
    return str(response.text)


def _hidden(fragment: str) -> dict[str, list[str]]:
    """The hidden fields of the form Übernehmen, as the browser would send them."""
    fields: dict[str, list[str]] = {}
    for name, value in re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', fragment):
        fields.setdefault(name, []).append(value)
    return fields


def _summary(fragment: str) -> str:
    match = re.search(r"<strong[^>]*>(.*?)</strong>", fragment, re.DOTALL)
    assert match is not None
    return _text(match.group(1))


def _unread(fragment: str) -> list[str]:
    return [_text(item) for item in re.findall(r"<li[^>]*>(.*?)</li>", fragment, re.DOTALL)]


@pytest.mark.parametrize("bought", [False, True])
def test_depot_links_to_the_import(import_client: TestClient, bought: bool) -> None:
    if bought:
        assert import_client.post("/purchases", data=ORDER_1_FIELDS).status_code == 303

    page = import_client.get("/").text

    assert re.search(r'<a[^>]*href="/import"[^>]*>Import</a>', page)


def test_the_empty_import_page_offers_several_pdfs_and_csvs(import_client: TestClient) -> None:
    response = import_client.get("/import")

    assert response.status_code == 200
    page = response.text
    file_input = re.search(r'<input type="file"[^>]*>', page)
    assert file_input is not None
    assert 'name="files"' in file_input.group(0)
    assert "multiple" in file_input.group(0)
    assert 'accept=".pdf,.csv"' in file_input.group(0)
    assert 'hx-post="/import/preview"' in page
    assert 'hx-encoding="multipart/form-data"' in page
    assert 'hx-target="#import-result"' in page
    assert re.search(r"<button[^>]*>Vorschau</button>", page)
    assert 'id="import-result"' in page
    assert not re.search(r"<button[^>]*>Übernehmen</button>", page)
    assert "gespeichert wird erst nach „Übernehmen“" in page


def test_the_preview_shows_the_order_and_stores_nothing(
    import_client: TestClient, import_orderbook: Orderbook
) -> None:
    fragment = _preview(import_client, "kauf.pdf")

    assert PURCHASE_ROW in _rows(fragment)
    assert _summary(fragment) == "Vorschau: 1 wird übernommen, 0 abgewiesen"
    assert "<nav" not in fragment
    assert 'id="import-result"' in fragment
    assert import_orderbook.securities() == []


def test_the_preview_names_the_files_it_cannot_read(import_client: TestClient) -> None:
    fragment = _preview(
        import_client,
        "Ertragsgutschrift_2020.pdf",
        "Kauf_USA.pdf",
        "kauf.pdf",
        "sparplan.pdf",
        "scan.pdf",
    )

    assert _unread(fragment) == [
        "Ertragsgutschrift_2020.pdf: keine Wertpapierabrechnung",
        "Kauf_USA.pdf: Kurs nicht in EUR",
        "sparplan.pdf: Bruchstücke werden nicht unterstützt",
        "scan.pdf: keine lesbare PDF",
    ]
    assert PURCHASE_ROW in _rows(fragment)
    assert _summary(fragment) == (
        "Vorschau: 1 wird übernommen, 0 abgewiesen, 4 Dateien nicht gelesen"
    )


def test_the_preview_marks_rejected_orders(import_client: TestClient) -> None:
    fragment = _preview(import_client, "kauf.pdf", "kauf.pdf", "verkauf_30.pdf")

    rows = _rows(fragment)
    assert rows[1:] == [
        PURCHASE_ROW,
        "Kauf Welt-ETF neues Wertpapier 12.03.2019 20 50,10 € 5,90 € XETRA doppelt in der Auswahl",
        "Verkauf Welt-ETF neues Wertpapier 28.10.2020 30 55,20 € 6,40 € GETTEX"
        " nicht gedeckt: 20 St. vorhanden, 30 St. verkauft",
    ]
    assert _summary(fragment) == "Vorschau: 1 wird übernommen, 2 abgewiesen"


def test_hidden_fields_carry_only_the_orders_to_take(import_client: TestClient) -> None:
    fragment = _preview(import_client, "kauf.pdf", "kauf.pdf", "verkauf_30.pdf", "scan.pdf")

    assert _hidden(fragment) == {
        "kind": ["BUY"],
        "isin": ["IE00B4L5Y983"],
        "name": ["Welt-ETF"],
        "date": ["2019-03-12"],
        "quantity": ["20"],
        "price": ["50.10"],
        "costs": ["5.90"],
        "venue": ["XETRA"],
        "order_number": ["000123456789-001"],
        "wkn": ["A0RPWH"],
        "amount": [""],
        "rejected": ["2"],
    }
    assert 'hx-post="/import"' in fragment
    assert re.search(r"<button[^>]*>Übernehmen</button>", fragment)


def test_without_an_order_to_take_the_button_is_disabled(import_client: TestClient) -> None:
    fragment = _preview(import_client, "scan.pdf")

    assert _summary(fragment) == "Vorschau: nichts wird übernommen, 1 Datei nicht gelesen"
    assert re.search(r"<button[^>]*disabled[^>]*>Übernehmen</button>", fragment)


def test_take_stores_the_orders_and_reports_the_count(
    import_client: TestClient, connection: Connection
) -> None:
    fields = _hidden(_preview(import_client, "verkauf.pdf", "kauf.pdf", "verkauf_30.pdf"))

    response = import_client.post("/import", data=fields, headers=HX)

    assert response.status_code == 200
    assert _summary(response.text) == "2 übernommen, 1 abgewiesen."
    assert re.search(r'<a[^>]*href="/"[^>]*>Zur Depotübersicht</a>', response.text)
    assert re.search(r'<a[^>]*href="/import"[^>]*>Weitere Dateien einlesen</a>', response.text)
    assert "<nav" not in response.text
    with SqliteUnitOfWork(connection) as uow:
        [security] = uow.securities.all()
        assert security.id is not None
        trades = uow.trades.for_security(security.id)
    assert [t.note for t in sorted(trades, key=lambda t: t.id or 0)] == [
        "Ordernummer 000123456789-001",
        "Ordernummer 000223456789-001",
    ]


def test_an_order_stored_in_between_counts_as_rejected(import_client: TestClient) -> None:
    fields = _hidden(_preview(import_client, "kauf.pdf"))
    assert _summary(import_client.post("/import", data=fields).text) == (
        "1 übernommen, 0 abgewiesen."
    )

    again = import_client.post("/import", data=fields, headers=HX)

    assert _summary(again.text) == "0 übernommen, 1 abgewiesen."


def test_take_with_a_wrong_field_stores_nothing(
    import_client: TestClient, import_orderbook: Orderbook
) -> None:
    fields = _hidden(_preview(import_client, "kauf.pdf")) | {"quantity": ["0"]}

    response = import_client.post("/import", data=fields, headers=HX)

    assert response.status_code == 422
    assert "Zeile 1: Die Stückzahl muss größer als 0 sein." in response.text
    assert import_orderbook.securities() == []


def test_take_with_fields_of_unequal_length_stores_nothing(
    import_client: TestClient, import_orderbook: Orderbook
) -> None:
    fields = _hidden(_preview(import_client, "kauf.pdf")) | {"isin": []}

    response = import_client.post("/import", data=fields, headers=HX)

    assert response.status_code == 422
    assert import_orderbook.securities() == []


def test_more_than_50_files_are_refused(import_client: TestClient) -> None:
    fragment = _preview(import_client, *["kauf.pdf"] * (MAX_FILES + 1))

    assert f"Höchstens {MAX_FILES} Dateien auf einmal." in fragment
    assert "<table" not in fragment
    assert MAX_FILES == 50


def test_a_file_over_5_mb_is_not_read(import_client: TestClient) -> None:
    big = ("files", ("gross.pdf", b"x" * (MAX_FILE_BYTES + 1), PDF))

    response = import_client.post("/import/preview", files=[big, *_files("kauf.pdf")], headers=HX)

    assert _unread(response.text) == ["gross.pdf: Datei zu groß"]
    assert PURCHASE_ROW in _rows(response.text)
    assert MAX_FILE_BYTES == 5 * 1024 * 1024


def test_a_preview_without_files_takes_nothing(import_client: TestClient) -> None:
    # A browser sends one part with an empty file name when no file is chosen; httpx would
    # leave the file name out, so the body is written here.
    body = (
        b"--b\r\n"
        b'Content-Disposition: form-data; name="files"; filename=""\r\n'
        b"Content-Type: application/octet-stream\r\n\r\n\r\n"
        b"--b--\r\n"
    )
    headers = HX | {"Content-Type": "multipart/form-data; boundary=b"}

    response = import_client.post("/import/preview", content=body, headers=headers)

    assert response.status_code == 200
    assert _summary(response.text) == "Vorschau: nichts wird übernommen"


def test_without_htmx_each_route_gives_the_whole_page(import_client: TestClient) -> None:
    page = _preview(import_client, "kauf.pdf", headers={})

    assert "<nav" in page
    assert re.search(r'<input type="file"', page)
    assert PURCHASE_ROW in _rows(page)

    response = import_client.post("/import", data=_hidden(page))

    assert response.status_code == 200
    assert "<nav" in response.text
    assert _summary(response.text) == "1 übernommen, 0 abgewiesen."


def test_without_a_reader_the_routes_answer_409(client: TestClient) -> None:
    assert client.get("/import").status_code == 409
    assert client.post("/import/preview", files=_files("kauf.pdf")).status_code == 409
    assert client.post("/import", data={}).status_code == 409


@pytest.fixture
def pdf_client(connection: Connection) -> TestClient:
    readers: list[ImportReader] = [ComdirectReader(), ComdirectCsvReader()]
    orderbook = _orderbook(connection, TODAY, import_readers=readers)
    return TestClient(create_app(orderbook), follow_redirects=False)


def test_a_pdf_goes_from_the_preview_to_the_stored_order(
    pdf_client: TestClient, connection: Connection
) -> None:
    lines = [*PERSONAL[:3], *PURCHASE_LINES[:3], f"IBAN {PERSONAL[3]}  {PERSONAL[4]}"]
    pdf = write_pdf([*lines, *PURCHASE_LINES[3:]])
    preview = pdf_client.post(
        "/import/preview", files=[("files", ("Abrechnung.pdf", pdf, PDF))], headers=HX
    ).text
    assert PURCHASE_ROW in _rows(preview)

    result = pdf_client.post("/import", data=_hidden(preview), headers=HX).text

    assert _summary(result) == "1 übernommen, 0 abgewiesen."
    with SqliteUnitOfWork(connection) as uow:
        [security] = uow.securities.all()
        assert security.id is not None
        [trade] = uow.trades.for_security(security.id)
    assert trade.note == "Ordernummer 000123456789-001"
    assert security.wkn == "A0RPWH"
    position = pdf_client.get(f"/positions/{security.id}").text
    assert "Welt-ETF" in position
    leaks = [p for p in PERSONAL if p in preview + result + position]
    assert leaks == []


def test_the_preview_marks_an_order_after_today_without_hidden_fields(
    import_client: TestClient,
) -> None:
    fragment = _preview(import_client, "zukunft.pdf", "kauf.pdf")

    assert _rows(fragment)[1:] == [
        "Kauf Welt-ETF 09.12.2026 20 50,10 € 5,90 € XETRA"
        " nicht übernehmbar: Das Datum darf nicht in der Zukunft liegen.",
        PURCHASE_ROW,
    ]
    assert _summary(fragment) == "Vorschau: 1 wird übernommen, 1 abgewiesen"
    hidden = _hidden(fragment)
    assert hidden["date"] == ["2019-03-12"]
    assert hidden["rejected"] == ["1"]


def test_take_stores_the_others_and_counts_the_order_after_today_as_rejected(
    import_client: TestClient, connection: Connection
) -> None:
    fields = _hidden(_preview(import_client, "zukunft.pdf", "kauf.pdf"))

    response = import_client.post("/import", data=fields, headers=HX)

    assert response.status_code == 200
    assert _summary(response.text) == "1 übernommen, 1 abgewiesen."
    with SqliteUnitOfWork(connection) as uow:
        [security] = uow.securities.all()
        assert security.id is not None
        [trade] = uow.trades.for_security(security.id)
    assert trade.date == PURCHASE.date


# The row of AC-1 of ext-0015: the CSV names no venue.
CSV_PURCHASE_ROW = "Kauf Welt-ETF neues Wertpapier 09.06.2021 87 112,42 € 43,49 € wird übernommen"


def _csv(name: str, text: str) -> tuple[str, tuple[str, bytes, str]]:
    return ("files", (name, text.encode(), CSV))


def test_a_csv_goes_from_the_preview_to_the_stored_order(
    pdf_client: TestClient, connection: Connection
) -> None:
    files = [_csv("Abrechnungen.csv", settlements_csv(CSV_PURCHASE_LINE))]
    preview = pdf_client.post("/import/preview", files=files, headers=HX).text
    assert _rows(preview)[1:] == [CSV_PURCHASE_ROW]
    assert re.search(r'<td>43,49 €</td><td></td><td class="pos">wird übernommen', preview)

    result = pdf_client.post("/import", data=_hidden(preview), headers=HX).text

    assert _summary(result) == "1 übernommen, 0 abgewiesen."
    with SqliteUnitOfWork(connection) as uow:
        [security] = uow.securities.all()
        assert security.id is not None
        [trade] = uow.trades.for_security(security.id)
    assert (security.name, security.isin, security.wkn, security.type.value) == (
        "Welt-ETF",
        "IE00B4L5Y983",
        "A0RPWH",
        "ETF",
    )
    assert (trade.quantity, trade.venue, trade.note) == (87, None, "Ordernummer 0000226782881")


def test_an_order_from_a_pdf_and_from_a_csv_is_twice_in_the_selection(
    pdf_client: TestClient,
) -> None:
    files = [
        ("files", ("Abrechnung.pdf", write_pdf(PURCHASE_LINES), PDF)),
        _csv("Abrechnungen.csv", settlements_csv(CSV_PDF_PURCHASE_LINE)),
    ]
    preview = pdf_client.post("/import/preview", files=files, headers=HX).text

    assert _rows(preview)[1:] == [
        PURCHASE_ROW,
        "Kauf Welt-ETF neues Wertpapier 12.03.2019 20 50,10 € 5,90 € doppelt in der Auswahl",
    ]


def test_a_csv_of_another_kind_is_not_read(pdf_client: TestClient) -> None:
    files = [_csv("Kontoauszug.csv", "Datum;Betrag\n01.12.2026;1,00\n")]
    preview = pdf_client.post("/import/preview", files=files, headers=HX).text

    assert _unread(preview) == ["Kontoauszug.csv: keine bekannte CSV der comdirect"]


DIVIDEND_ROW = "Dividende Welt-ETF 04.12.2026 1,75 € wird übernommen"


def test_the_preview_shows_orders_and_dividends_as_the_wireframe(
    import_client: TestClient,
) -> None:
    fragment = _preview(import_client, "kauf.pdf", "umsaetze.csv", "umsaetze.csv")

    assert _rows(fragment) == [
        "Art Wertpapier Datum Stück Kurs Kosten / Betrag Börse Ergebnis",
        PURCHASE_ROW,
        DIVIDEND_ROW,
        "Dividende Welt-ETF 04.12.2026 1,75 € doppelt in der Auswahl",
    ]
    assert re.search(
        r"<td>Dividende</td><td>Welt-ETF</td><td>04.12.2026</td><td></td><td></td>"
        r'<td>1,75 €</td><td></td><td class="pos">wird übernommen</td>',
        fragment,
    )
    assert _summary(fragment) == "Vorschau: 2 werden übernommen, 1 abgewiesen"


def test_the_preview_names_the_wkn_of_a_dividend_without_security(
    import_client: TestClient,
) -> None:
    fragment = _preview(import_client, "umsaetze.csv")

    assert _rows(fragment)[1:] == [
        "Dividende WKN A0RPWH 04.12.2026 1,75 € Wertpapier mit WKN A0RPWH unbekannt"
    ]
    assert _summary(fragment) == "Vorschau: nichts wird übernommen, 1 abgewiesen"
    assert "kind" not in _hidden(fragment)


def test_hidden_fields_of_a_dividend_carry_wkn_and_amount(import_client: TestClient) -> None:
    fields = _hidden(_preview(import_client, "kauf.pdf", "umsaetze.csv"))

    assert fields == {
        "kind": ["BUY", "DIVIDEND"],
        "isin": ["IE00B4L5Y983", "IE00B4L5Y983"],
        "name": ["Welt-ETF", ""],
        "date": ["2019-03-12", "2026-12-04"],
        "quantity": ["20", ""],
        "price": ["50.10", ""],
        "costs": ["5.90", ""],
        "venue": ["XETRA", ""],
        "order_number": ["000123456789-001", "7Q2X41AB9K0LMN3P/4"],
        "wkn": ["A0RPWH", "A0RPWH"],
        "amount": ["", "1.75"],
        "rejected": ["0"],
    }


def test_take_stores_orders_and_dividends_and_reports_both(
    import_client: TestClient, connection: Connection
) -> None:
    fields = _hidden(_preview(import_client, "umsaetze.csv", "kauf.pdf", "verkauf_30.pdf"))

    response = import_client.post("/import", data=fields, headers=HX)

    assert _summary(response.text) == "2 übernommen, 1 abgewiesen."
    with SqliteUnitOfWork(connection) as uow:
        [security] = uow.securities.all()
        assert security.id is not None
        [dividend] = uow.dividends.for_security(security.id)
    assert dividend.note == "Kupon Ref. 7Q2X41AB9K0LMN3P/4"


# The coupon of the spec, credited before TODAY, beside a transfer with invented personal data.
CREDITED_LINE = KUPON_LINE.replace("VOM 11.12.26", "VOM 01.12.26")
TRANSFER_LINE = (
    f'"02.12.2026";"02.12.2026";"Übertrag / Überweisung";" Auftraggeber: {PERSONAL[0]} '
    f'Buchungstext: Sparrate Ref. 5K3M88ZZ1A0B2C3D/1 IBAN {PERSONAL[3]}";"250,00";'
)


def test_an_export_umsaetze_goes_from_the_preview_to_the_stored_dividend(
    pdf_client: TestClient, connection: Connection
) -> None:
    umsaetze = credits_csv(TRANSFER_LINE, CREDITED_LINE).encode("latin-1")
    files = [
        ("files", ("Umsaetze.csv", umsaetze, CSV)),
        ("files", ("Abrechnung.pdf", write_pdf(PURCHASE_LINES), PDF)),
    ]
    preview = pdf_client.post("/import/preview", files=files, headers=HX).text
    assert _rows(preview)[1:] == [
        "Dividende Welt-ETF 01.12.2026 1,75 € wird übernommen",
        PURCHASE_ROW,
    ]

    result = pdf_client.post("/import", data=_hidden(preview), headers=HX).text

    assert _summary(result) == "2 übernommen, 0 abgewiesen."
    with SqliteUnitOfWork(connection) as uow:
        [security] = uow.securities.all()
        assert security.id is not None
        [dividend] = uow.dividends.for_security(security.id)
    assert (dividend.amount, dividend.note) == (
        Decimal("1.75"),
        "Kupon Ref. 7Q2X41AB9K0LMN3P/4",
    )
    position = pdf_client.get(f"/positions/{security.id}").text
    shown = preview + result + position
    leaks = [p for p in (PERSONAL[0], PERSONAL[3], "Sparrate", "65,97", "250,00") if p in shown]
    assert leaks == []
