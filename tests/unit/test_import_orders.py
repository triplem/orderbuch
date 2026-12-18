from dataclasses import replace
from datetime import date
from decimal import Decimal
from sqlite3 import Connection

from conftest import (
    KUPON,
    NOT_A_SETTLEMENT,
    NOT_IN_EUR,
    PURCHASE,
    SALE,
    SALE_30,
    SETTLEMENT_FILES,
    TODAY,
    UNREADABLE,
    FakeImportReader,
    FormFactory,
    ReadFile,
    _orderbook,
    upload,
)

from orderbuch.adapters.sqlite import SqliteUnitOfWork
from orderbuch.application.orderbook import MAX_FILE_BYTES, Orderbook
from orderbuch.domain.model import (
    Dividend,
    DividendCredit,
    ImportPreview,
    ImportResult,
    ImportRow,
    ImportStatus,
    SecurityType,
    Settlement,
    Trade,
    TradeKind,
    Unread,
)
from orderbuch.domain.validation import FieldError


def fields(s: Settlement) -> dict[str, str]:
    """The hidden fields of a row of the preview."""
    return {
        "kind": s.kind.value,
        "isin": s.isin,
        "name": s.name,
        "date": s.date.isoformat(),
        "quantity": str(s.quantity),
        "price": f"{s.price:f}",
        "costs": f"{s.costs:f}",
        "venue": s.venue,
        "order_number": s.order_number,
        "wkn": s.wkn,
        "amount": "",
    }


def credit_fields(d: DividendCredit, isin: str = PURCHASE.isin) -> dict[str, str]:
    """The hidden fields of a row of a dividend in the preview; those of an order stay empty."""
    empty = dict.fromkeys(("name", "quantity", "price", "costs", "venue"), "")
    return empty | {
        "kind": "DIVIDEND",
        "isin": isin,
        "date": d.date.isoformat(),
        "order_number": d.reference,
        "wkn": d.wkn,
        "amount": f"{d.amount:f}",
    }


def _stored_trades(connection: Connection) -> list[Trade]:
    with SqliteUnitOfWork(connection) as uow:
        return [t for s in uow.securities.all() if s.id for t in uow.trades.for_security(s.id)]


def test_without_reader_the_orderbook_cannot_import(orderbook: Orderbook) -> None:
    assert not orderbook.can_import()


def test_with_reader_the_orderbook_can_import(import_orderbook: Orderbook) -> None:
    assert import_orderbook.can_import()


def test_preview_classifies_the_files_and_stores_nothing(
    import_orderbook: Orderbook, connection: Connection
) -> None:
    preview = import_orderbook.preview_import(
        upload("kauf.pdf", "Ertragsgutschrift_2020.pdf", "verkauf_30.pdf", "scan.pdf")
    )

    assert preview == ImportPreview(
        rows=[
            ImportRow(
                PURCHASE,
                ImportStatus.TAKEN,
                new_security=True,
                detail=None,
                security_name="Welt-ETF",
                isin=PURCHASE.isin,
            ),
            ImportRow(
                SALE_30,
                ImportStatus.UNCOVERED,
                new_security=True,
                detail="20 St. vorhanden, 30 St. verkauft",
                security_name="Welt-ETF",
                isin=SALE_30.isin,
            ),
        ],
        unread=[
            Unread("Ertragsgutschrift_2020.pdf", NOT_A_SETTLEMENT),
            Unread("scan.pdf", UNREADABLE),
        ],
    )
    assert import_orderbook.securities() == []
    assert _stored_trades(connection) == []


def test_preview_does_not_read_a_file_over_the_limit(
    import_orderbook: Orderbook, import_reader: FakeImportReader
) -> None:
    preview = import_orderbook.preview_import([("gross.pdf", b"x" * (MAX_FILE_BYTES + 1))])

    assert preview == ImportPreview(rows=[], unread=[Unread("gross.pdf", "Datei zu groß")])
    assert import_reader.reads == 0


# The purchase of the PDF as the CSV "Abrechnungen" lists it: no venue, another order number.
CSV_PURCHASE = replace(PURCHASE, venue="", order_number="0000123456789")
CSV_FILES: dict[str, ReadFile] = {
    "abrechnungen.csv": [CSV_PURCHASE, f"Zeile 3: {NOT_IN_EUR}", SALE],
    "fremd.csv": "keine bekannte CSV der comdirect",
}


def test_with_two_readers_the_preview_takes_the_first_that_reads_a_file(
    connection: Connection,
) -> None:
    pdf = FakeImportReader({"kauf.pdf": PURCHASE})
    csv = FakeImportReader(CSV_FILES)
    orderbook = _orderbook(connection, TODAY, import_readers=[pdf, csv])

    preview = orderbook.preview_import(upload("abrechnungen.csv", "kauf.pdf", "fremd.csv"))

    assert [r.item for r in preview.rows] == [CSV_PURCHASE, SALE, PURCHASE]
    assert preview.unread == [
        Unread("abrechnungen.csv", f"Zeile 3: {NOT_IN_EUR}"),
        Unread("fremd.csv", "keine bekannte CSV der comdirect"),
    ]
    assert (pdf.reads, csv.reads) == (3, 2)


def test_a_reader_after_the_one_that_reads_a_file_does_not_see_it(
    connection: Connection,
) -> None:
    first = FakeImportReader({"kauf.pdf": PURCHASE})
    second = FakeImportReader({"kauf.pdf": SALE})
    orderbook = _orderbook(connection, TODAY, import_readers=[first, second])

    preview = orderbook.preview_import(upload("kauf.pdf"))

    assert [r.item for r in preview.rows] == [PURCHASE]
    assert second.reads == 0


def test_a_file_no_reader_reads_is_not_read(connection: Connection) -> None:
    orderbook = _orderbook(connection, TODAY, import_readers=[FakeImportReader({})])

    preview = orderbook.preview_import(upload("bild.png"))

    assert preview == ImportPreview(rows=[], unread=[Unread("bild.png", "keine bekannte Dateiart")])


def test_an_order_from_a_pdf_and_the_same_from_a_csv_are_twice_in_the_selection(
    connection: Connection,
) -> None:
    readers = [FakeImportReader(SETTLEMENT_FILES), FakeImportReader(CSV_FILES)]
    orderbook = _orderbook(connection, TODAY, import_readers=readers)

    preview = orderbook.preview_import(upload("kauf.pdf", "abrechnungen.csv"))

    assert [(r.item, r.status) for r in preview.rows] == [
        (PURCHASE, ImportStatus.TAKEN),
        (CSV_PURCHASE, ImportStatus.TWICE),
        (SALE, ImportStatus.TAKEN),
    ]


def test_preview_knows_stored_orders(
    import_orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    form = purchase_form(date="2019-03-12", quantity="20", price="50,10", costs="5,90")
    assert isinstance(import_orderbook.record_purchase(form), int)

    preview = import_orderbook.preview_import(upload("kauf.pdf", "verkauf.pdf"))

    assert [(r.status, r.new_security) for r in preview.rows] == [
        (ImportStatus.STORED, False),
        (ImportStatus.TAKEN, False),
    ]


def test_import_creates_the_security_as_etf_and_stores_by_day(
    import_orderbook: Orderbook, connection: Connection
) -> None:
    result = import_orderbook.import_orders([fields(SALE), fields(PURCHASE)])

    assert result == ImportResult(taken=2, rejected=0)
    [security] = import_orderbook.securities()
    assert (security.isin, security.name, security.type) == (
        PURCHASE.isin,
        "Welt-ETF",
        SecurityType.ETF,
    )
    buy, sale = sorted(_stored_trades(connection), key=lambda t: t.id or 0)
    assert (buy.kind, buy.date, buy.quantity, buy.price, buy.costs, buy.venue, buy.note) == (
        TradeKind.BUY,
        date(2019, 3, 12),
        20,
        Decimal("50.10"),
        Decimal("5.90"),
        "XETRA",
        "Ordernummer 000123456789-001",
    )
    assert (sale.kind, sale.costs, sale.note) == (
        TradeKind.SELL,
        Decimal("6.40"),
        "Ordernummer 000223456789-001",
    )
    assert security.id is not None
    position = import_orderbook.position(security.id)
    assert position is not None
    assert position.quantity == 5
    [realized] = position.sales
    assert realized.sale == sale


def test_import_adds_to_a_known_security_and_keeps_its_type(
    import_orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = import_orderbook.record_purchase(purchase_form(type="STOCK", name="Mein Name"))
    assert isinstance(security_id, int)

    assert import_orderbook.import_orders([fields(PURCHASE)]) == ImportResult(1, 0)

    [security] = import_orderbook.securities()
    assert (security.id, security.name, security.type) == (
        security_id,
        "Mein Name",
        SecurityType.STOCK,
    )


def test_import_classifies_again_against_the_stored_orders(
    import_orderbook: Orderbook, connection: Connection
) -> None:
    assert import_orderbook.import_orders([fields(PURCHASE)]) == ImportResult(1, 0)

    again = [fields(PURCHASE), fields(PURCHASE), fields(SALE_30), fields(SALE)]

    assert import_orderbook.import_orders(again) == ImportResult(taken=1, rejected=3)
    assert len(_stored_trades(connection)) == 2


def test_import_with_a_wrong_field_stores_nothing(
    import_orderbook: Orderbook, connection: Connection
) -> None:
    wrong = fields(replace(PURCHASE, order_number="000999999999-001")) | {"quantity": "0"}

    result = import_orderbook.import_orders([fields(SALE), wrong])

    assert isinstance(result, list)
    assert [e.field for e in result] == ["quantity"]
    assert all(isinstance(e, FieldError) for e in result)
    assert "Zeile 2" in result[0].message
    assert import_orderbook.securities() == []
    assert _stored_trades(connection) == []


def test_import_without_rows_stores_nothing(import_orderbook: Orderbook) -> None:
    assert import_orderbook.import_orders([]) == ImportResult(0, 0)


def _wkns(orderbook: Orderbook) -> dict[str, str | None]:
    return {s.isin: s.wkn for s in orderbook.securities()}


def test_import_creates_the_security_with_its_wkn(import_orderbook: Orderbook) -> None:
    assert import_orderbook.import_orders([fields(PURCHASE)]) == ImportResult(1, 0)

    assert _wkns(import_orderbook) == {PURCHASE.isin: "A0RPWH"}


def test_import_adds_the_wkn_to_a_known_security_without_one(
    import_orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    assert isinstance(import_orderbook.record_purchase(purchase_form()), int)

    assert import_orderbook.import_orders([fields(PURCHASE)]) == ImportResult(1, 0)

    assert _wkns(import_orderbook) == {PURCHASE.isin: "A0RPWH"}


def test_import_keeps_another_wkn_of_a_known_security(
    import_orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = import_orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)
    corrected = import_orderbook.correct_security(
        security_id, "Welt-ETF", "ETF", PURCHASE.isin, "A1JA1R"
    )
    assert corrected == []

    assert import_orderbook.import_orders([fields(PURCHASE)]) == ImportResult(1, 0)

    assert _wkns(import_orderbook) == {PURCHASE.isin: "A1JA1R"}


def test_import_adds_no_wkn_that_belongs_to_another_security(
    import_orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    other_id = import_orderbook.record_purchase(
        purchase_form(name="Bank", type="STOCK", isin="DE0005140008")
    )
    assert isinstance(other_id, int)
    assert (
        import_orderbook.correct_security(other_id, "Bank", "STOCK", "DE0005140008", "A0RPWH") == []
    )
    assert isinstance(import_orderbook.record_purchase(purchase_form()), int)
    stock = replace(SALE, isin="US0378331005", name="Beispiel-Aktie", kind=TradeKind.BUY)

    result = import_orderbook.import_orders([fields(PURCHASE), fields(stock)])

    assert result == ImportResult(2, 0)
    assert _wkns(import_orderbook) == {
        "DE0005140008": "A0RPWH",
        PURCHASE.isin: None,
        "US0378331005": None,
    }


def _stored_dividends(connection: Connection) -> list[Dividend]:
    with SqliteUnitOfWork(connection) as uow:
        return [d for s in uow.securities.all() if s.id for d in uow.dividends.for_security(s.id)]


def test_preview_finds_the_security_of_a_dividend_by_the_wkn(
    import_orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = import_orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)
    assert (
        import_orderbook.correct_security(security_id, "Mein ETF", "ETF", PURCHASE.isin, "A0RPWH")
        == []
    )

    [row] = import_orderbook.preview_import(upload("umsaetze.csv")).rows

    assert (row.item, row.status, row.security_name, row.isin) == (
        KUPON,
        ImportStatus.TAKEN,
        "Mein ETF",
        PURCHASE.isin,
    )


def test_preview_knows_stored_dividends(
    import_orderbook: Orderbook, connection: Connection
) -> None:
    assert import_orderbook.import_orders([fields(PURCHASE), credit_fields(KUPON)]) == (
        ImportResult(2, 0)
    )

    rows = import_orderbook.preview_import(upload("umsaetze.csv", "kauf.pdf")).rows

    assert [r.status for r in rows] == [ImportStatus.STORED, ImportStatus.STORED]
    assert len(_stored_dividends(connection)) == 1


def test_import_stores_the_dividend_with_the_reference_of_the_bank(
    import_orderbook: Orderbook, connection: Connection
) -> None:
    result = import_orderbook.import_orders([credit_fields(KUPON), fields(PURCHASE)])

    assert result == ImportResult(taken=2, rejected=0)
    [security] = import_orderbook.securities()
    [dividend] = _stored_dividends(connection)
    assert dividend == Dividend(
        dividend.id, security.id or 0, KUPON.date, Decimal("1.75"), "Kupon Ref. 7Q2X41AB9K0LMN3P/4"
    )
    assert security.id is not None
    position = import_orderbook.position(security.id)
    assert position is not None
    assert position.dividends == Decimal("1.75")


def test_import_stores_a_dividend_without_reference_without_note(
    import_orderbook: Orderbook, connection: Connection
) -> None:
    unreferenced = credit_fields(KUPON) | {"order_number": ""}

    assert import_orderbook.import_orders([fields(PURCHASE), unreferenced]) == ImportResult(2, 0)

    [dividend] = _stored_dividends(connection)
    assert dividend.note is None


def test_import_classifies_dividends_again(
    import_orderbook: Orderbook, connection: Connection
) -> None:
    assert import_orderbook.import_orders([fields(PURCHASE), credit_fields(KUPON)]) == (
        ImportResult(2, 0)
    )
    unknown = replace(KUPON, wkn="A0HGV0", date=date(2026, 11, 4))
    again = [
        credit_fields(KUPON),
        credit_fields(unknown),
        credit_fields(replace(KUPON, date=date(2026, 11, 4))),
    ]

    assert import_orderbook.import_orders(again) == ImportResult(taken=1, rejected=2)
    assert sorted(d.date for d in _stored_dividends(connection)) == [date(2026, 11, 4), KUPON.date]


def test_import_with_a_wrong_dividend_stores_nothing(
    import_orderbook: Orderbook, connection: Connection
) -> None:
    wrong = credit_fields(KUPON) | {"amount": "0"}

    result = import_orderbook.import_orders([fields(PURCHASE), wrong])

    assert isinstance(result, list)
    assert [(e.field, e.message) for e in result] == [
        ("amount", "Zeile 2: Der Betrag muss größer als 0 sein.")
    ]
    assert import_orderbook.securities() == []
    assert _stored_dividends(connection) == []
