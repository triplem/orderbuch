from datetime import date
from decimal import Decimal
from sqlite3 import Connection

from conftest import FormFactory, SaleFormFactory

from orderbuch.adapters.sqlite import SqliteUnitOfWork
from orderbuch.application.orderbook import DeleteResult, Orderbook
from orderbuch.domain.model import (
    DepotColumn,
    Dividend,
    DividendForm,
    FetchedPrice,
    PriceOrigin,
    Security,
    SecurityType,
    Trade,
    TradeKind,
)
from orderbuch.domain.validation import DIVIDENDS_FIRST, FieldError


def test_record_purchase_of_new_security_returns_its_id(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = orderbook.record_purchase(purchase_form())

    assert isinstance(security_id, int)
    [security] = orderbook.securities()
    assert security.id == security_id
    position = orderbook.position(security_id)
    assert position is not None
    assert position.security == security
    [order] = position.orders
    assert order.purchase.security_id == security_id
    assert order.cost == Decimal("1001.00")


def test_second_purchase_of_known_security_adds_an_order(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)
    second = purchase_form(
        security_id=str(security_id), date="2025-08-01", quantity="5", price="120,00"
    )

    assert orderbook.record_purchase(second) == security_id
    position = orderbook.position(security_id)
    assert position is not None
    assert [o.cost for o in position.orders] == [Decimal("601.00"), Decimal("1001.00")]


def test_new_security_with_known_isin_reuses_the_security(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = orderbook.record_purchase(purchase_form())

    assert orderbook.record_purchase(purchase_form(name="Anderer Name")) == security_id
    assert len(orderbook.securities()) == 1


def test_unknown_security_id_is_rejected(orderbook: Orderbook, purchase_form: FormFactory) -> None:
    result = orderbook.record_purchase(purchase_form(security_id="99"))

    assert result == [FieldError("security_id", "Bitte ein Wertpapier wählen.")]
    assert orderbook.securities() == []


def test_invalid_purchase_saves_nothing(orderbook: Orderbook, purchase_form: FormFactory) -> None:
    result = orderbook.record_purchase(purchase_form(quantity="0,5"))

    assert result == [FieldError("quantity", "Nur ganze Stück sind erlaubt.")]
    assert orderbook.securities() == []


def test_position_of_unknown_security_is_none(orderbook: Orderbook) -> None:
    assert orderbook.position(1) is None


def test_record_price_values_the_position_at_that_price(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)

    assert orderbook.record_price(security_id, "2026-12-05", "130,00") == []
    position = orderbook.position(security_id)
    assert position is not None
    assert position.price.price == Decimal("130.00")
    assert position.market == Decimal("1300.00")


def test_invalid_price_is_rejected(orderbook: Orderbook, purchase_form: FormFactory) -> None:
    security_id = orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)

    result = orderbook.record_price(security_id, "2026-12-05", "0")

    assert result == [FieldError("price", "Der Kurs muss größer als 0 sein.")]
    position = orderbook.position(security_id)
    assert position is not None
    assert position.price.price == Decimal("100.00")


def test_price_of_unknown_security_is_rejected(orderbook: Orderbook) -> None:
    assert orderbook.record_price(1, "2026-12-05", "130,00") == [
        FieldError("security_id", "Bitte ein Wertpapier wählen.")
    ]


def test_depot_without_purchases_is_empty(orderbook: Orderbook) -> None:
    depot = orderbook.depot()

    assert depot.positions == []
    assert depot.cost == 0


def test_depot_values_every_security_with_its_prices(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    etf_id = orderbook.record_purchase(purchase_form())
    aktie = purchase_form(
        name="Beispiel-Aktie",
        type="STOCK",
        isin="DE0007164600",
        quantity="20",
        price="45,00",
        costs="100,00",
    )
    assert isinstance(orderbook.record_purchase(aktie), int)
    assert isinstance(etf_id, int)
    assert orderbook.record_price(etf_id, "2026-12-05", "130,00") == []

    depot = orderbook.depot()

    assert [p.security.name for p in depot.positions] == ["Beispiel-Aktie", "Welt-ETF"]
    assert depot.cost == Decimal("2001.00")
    assert depot.market == Decimal("2200.00")


def _depot_with_a_closed_position(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    """The depot of the wireframe: Welt-ETF after the sale, Beispiel-Aktie and Alt-Aktie closed."""
    etf_id = _both_orders(orderbook, purchase_form)
    assert orderbook.record_price(etf_id, "2026-12-05", "130,00") == []
    assert orderbook.record_sale(etf_id, sale_form()) == []
    stock = purchase_form(
        name="Beispiel-Aktie",
        type="STOCK",
        isin="DE0007164600",
        date="2025-03-01",
        quantity="20",
        price="45,00",
        costs="100,00",
    )
    assert isinstance(orderbook.record_purchase(stock), int)
    old = purchase_form(
        name="Alt-Aktie",
        type="STOCK",
        isin="US0378331005",
        date="2025-01-02",
        price="50,00",
        costs="0",
    )
    old_id = orderbook.record_purchase(old)
    assert isinstance(old_id, int)
    sold = sale_form(date="2025-05-02", quantity="10", price="55,00", costs="0")
    assert orderbook.record_sale(old_id, sold) == []


def test_depot_hides_closed_positions_but_counts_their_realized_gain(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    _depot_with_a_closed_position(orderbook, purchase_form, sale_form)

    depot = orderbook.depot()

    assert [p.security.name for p in depot.positions] == ["Beispiel-Aktie", "Welt-ETF"]
    assert (depot.cost, depot.market, depot.gain) == (
        Decimal("1360.60"),
        Decimal("1290.00"),
        Decimal("-70.60"),
    )
    assert depot.realized == Decimal("486.60")


def test_depot_sorts_its_positions_and_keeps_its_sums(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    _depot_with_a_closed_position(orderbook, purchase_form, sale_form)
    by_name = orderbook.depot(include_closed=True)

    by_gain = orderbook.depot(include_closed=True, sort=DepotColumn.GAIN_PCT, descending=True)

    assert [p.security.name for p in by_gain.positions] == [
        "Welt-ETF",
        "Beispiel-Aktie",
        "Alt-Aktie",
    ]
    assert (by_gain.cost, by_gain.gain_pct, by_gain.total_gain, by_gain.xirr) == (
        by_name.cost,
        by_name.gain_pct,
        by_name.total_gain,
        by_name.xirr,
    )


def test_depot_sorted_without_closed_positions_lists_only_the_open_ones(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    _depot_with_a_closed_position(orderbook, purchase_form, sale_form)

    depot = orderbook.depot(sort=DepotColumn.REALIZED)

    assert [p.security.name for p in depot.positions] == ["Beispiel-Aktie", "Welt-ETF"]


def test_depot_with_closed_positions_shows_them_with_the_same_sums(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    _depot_with_a_closed_position(orderbook, purchase_form, sale_form)
    hidden = orderbook.depot()

    shown = orderbook.depot(include_closed=True)

    assert [(p.security.name, p.closed) for p in shown.positions] == [
        ("Alt-Aktie", True),
        ("Beispiel-Aktie", False),
        ("Welt-ETF", False),
    ]
    assert (shown.cost, shown.market, shown.gain, shown.gain_pct, shown.realized) == (
        hidden.cost,
        hidden.market,
        hidden.gain,
        hidden.gain_pct,
        hidden.realized,
    )


def test_depot_return_per_year_counts_hidden_closed_positions(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    _depot_with_a_closed_position(orderbook, purchase_form, sale_form)

    hidden = orderbook.depot()
    shown = orderbook.depot(include_closed=True)

    # 13,85 % without the payments of the Alt-Aktie, all valued on the day of the clock.
    assert hidden.xirr == shown.xirr == Decimal("0.1501")


def _both_orders(orderbook: Orderbook, purchase_form: FormFactory) -> int:
    """Record orders 1 and 2 of the example in the intent and return the id of their security."""
    security_id = orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)
    order_2 = purchase_form(
        security_id=str(security_id), date="2025-08-01", quantity="5", price="120,00"
    )
    assert orderbook.record_purchase(order_2) == security_id
    return security_id


def test_purchase_reads_a_stored_order(orderbook: Orderbook, purchase_form: FormFactory) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    assert orderbook.purchase(2) == Trade(
        2,
        security_id,
        TradeKind.BUY,
        date(2025, 8, 1),
        5,
        Decimal("120.00"),
        Decimal("1.00"),
        "Xetra",
        None,
    )
    assert orderbook.purchase(99) is None


def test_correct_purchase_changes_order_2_and_returns_its_security(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)
    corrected = purchase_form(
        security_id=str(security_id), date="2025-08-01", quantity="6", price="120,00"
    )

    assert orderbook.correct_purchase(2, corrected) == security_id
    order = orderbook.purchase(2)
    assert order is not None
    assert order.quantity == 6
    position = orderbook.position(security_id)
    assert position is not None
    assert position.quantity == 16
    assert position.cost == Decimal("1722.00")
    assert [o.cost for o in position.orders] == [Decimal("721.00"), Decimal("1001.00")]


def test_correct_purchase_with_another_security_moves_the_order(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    first_id = _both_orders(orderbook, purchase_form)
    second_id = orderbook.record_purchase(
        purchase_form(name="Beispiel-Aktie", type="STOCK", isin="DE0007164600", price="45,00")
    )
    assert isinstance(second_id, int)
    moved = purchase_form(security_id=str(second_id), date="2025-08-01", quantity="5", price="120")

    assert orderbook.correct_purchase(2, moved) == second_id
    first = orderbook.position(first_id)
    second = orderbook.position(second_id)
    assert first is not None
    assert second is not None
    assert [o.purchase.id for o in first.orders] == [1]
    assert [o.purchase.id for o in second.orders] == [2, 3]
    assert orderbook.depot().cost == Decimal("2053.00")


def test_correct_unknown_purchase_is_none(orderbook: Orderbook, purchase_form: FormFactory) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    assert orderbook.correct_purchase(99, purchase_form(security_id=str(security_id))) is None


def test_correct_purchase_to_unknown_security_leaves_the_order(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    _both_orders(orderbook, purchase_form)
    before = orderbook.purchase(2)

    result = orderbook.correct_purchase(2, purchase_form(security_id="99"))

    assert result == [FieldError("security_id", "Bitte ein Wertpapier wählen.")]
    assert orderbook.purchase(2) == before


def test_rejected_correction_leaves_the_order_unchanged(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)
    before = orderbook.purchase(2)

    result = orderbook.correct_purchase(
        2, purchase_form(security_id=str(security_id), quantity="0,5", costs="-1,00")
    )

    assert result == [
        FieldError("quantity", "Nur ganze Stück sind erlaubt."),
        FieldError("costs", "Die Kosten dürfen nicht negativ sein."),
    ]
    assert orderbook.purchase(2) == before


def _two_securities(orderbook: Orderbook, purchase_form: FormFactory) -> tuple[int, int]:
    """Welt-ETF with orders 1 and 2, and Beispiel-Aktie with one order."""
    first_id = _both_orders(orderbook, purchase_form)
    second_id = orderbook.record_purchase(
        purchase_form(name="Beispiel-Aktie", type="STOCK", isin="US0378331005", price="45,00")
    )
    assert isinstance(second_id, int)
    return first_id, second_id


def test_security_reads_a_stored_security(orderbook: Orderbook, purchase_form: FormFactory) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    assert orderbook.security(security_id) == Security(
        security_id, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF
    )
    assert orderbook.security(99) is None


def test_correct_security_stores_name_type_and_isin(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    assert orderbook.correct_security(security_id, "Bank", "STOCK", "de0005140008") == []

    corrected = Security(security_id, "DE0005140008", "Bank", SecurityType.STOCK)
    assert orderbook.security(security_id) == corrected
    position = orderbook.position(security_id)
    assert position is not None
    assert position.security == corrected
    assert [o.purchase.id for o in position.orders] == [2, 1]


def test_isin_of_another_security_names_that_security(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    first_id, _ = _two_securities(orderbook, purchase_form)
    before = orderbook.security(first_id)

    result = orderbook.correct_security(first_id, "Welt-ETF", "ETF", "us0378331005")

    assert result == [FieldError("isin", "Diese ISIN gehört schon zu „Beispiel-Aktie“.")]
    assert orderbook.security(first_id) == before


def test_duplicate_isin_is_reported_with_the_other_errors(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    first_id, _ = _two_securities(orderbook, purchase_form)

    result = orderbook.correct_security(first_id, " ", "ETF", "US0378331005")

    assert result == [
        FieldError("name", "Bitte einen Namen angeben."),
        FieldError("isin", "Diese ISIN gehört schon zu „Beispiel-Aktie“."),
    ]


def test_keeping_its_own_isin_is_no_error(orderbook: Orderbook, purchase_form: FormFactory) -> None:
    first_id, _ = _two_securities(orderbook, purchase_form)

    assert orderbook.correct_security(first_id, "Welt-ETF neu", "ETF", "IE00B4L5Y983") == []
    security = orderbook.security(first_id)
    assert security is not None
    assert security.name == "Welt-ETF neu"


def test_invalid_security_correction_saves_nothing(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)
    before = orderbook.security(security_id)

    result = orderbook.correct_security(security_id, "", "ETF", "IE00B4L5Y984")

    assert result == [
        FieldError("name", "Bitte einen Namen angeben."),
        FieldError("isin", "Ungültige ISIN: Prüfziffer stimmt nicht."),
    ]
    assert orderbook.security(security_id) == before


def test_correct_unknown_security_is_none(orderbook: Orderbook) -> None:
    assert orderbook.correct_security(99, "Bank", "STOCK", "DE0005140008") is None
    assert orderbook.correct_security(99, "", "", "") is None


def test_delete_purchase_removes_order_2_and_counts_the_rest(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    assert orderbook.delete_purchase(2) == DeleteResult(security_id, remaining=1)
    assert orderbook.purchase(2) is None
    position = orderbook.position(security_id)
    assert position is not None
    assert [o.purchase.id for o in position.orders] == [1]
    assert position.cost == Decimal("1001.00")


def test_deleting_the_only_order_leaves_none(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)

    assert orderbook.delete_purchase(1) == DeleteResult(security_id, remaining=0)


def test_delete_unknown_purchase_is_none(orderbook: Orderbook, purchase_form: FormFactory) -> None:
    _both_orders(orderbook, purchase_form)

    assert orderbook.delete_purchase(99) is None
    assert orderbook.purchase(1) is not None
    assert orderbook.purchase(2) is not None


def test_security_without_purchases_is_left_out_but_kept(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    etf_id = orderbook.record_purchase(purchase_form())
    aktie_id = orderbook.record_purchase(
        purchase_form(name="Beispiel-Aktie", type="STOCK", isin="DE0007164600", price="45,00")
    )
    assert isinstance(etf_id, int)
    assert isinstance(aktie_id, int)
    assert orderbook.record_price(aktie_id, "2026-12-05", "50,00") == []

    assert orderbook.delete_purchase(2) == DeleteResult(aktie_id, remaining=0)

    assert [p.security.id for p in orderbook.depot().positions] == [etf_id]
    assert orderbook.position(aktie_id) is None
    assert orderbook.security(aktie_id) is not None
    assert [s.id for s in orderbook.securities()] == [aktie_id, etf_id]


def test_record_sale_stores_the_sale_and_values_the_position_by_fifo(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    assert orderbook.record_sale(security_id, sale_form()) == []
    position = orderbook.position(security_id)
    assert position is not None
    assert position.quantity == 3
    assert position.cost == Decimal("360.60")
    assert position.realized == Decimal("436.60")
    [sale] = position.sales
    assert sale.sale == Trade(
        3,
        security_id,
        TradeKind.SELL,
        date(2025, 10, 1),
        12,
        Decimal("140.00"),
        Decimal("2.00"),
        "Xetra",
        "Teilverkauf",
    )


def _sales(orderbook: Orderbook, security_id: int) -> list[Trade]:
    position = orderbook.position(security_id)
    assert position is not None
    return [s.sale for s in position.sales]


def test_record_sale_of_more_than_the_stock_saves_nothing(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    result = orderbook.record_sale(security_id, sale_form(quantity="16"))

    assert result == [FieldError("quantity", "Am 01.10.2025 sind nur 15 Stück im Bestand.")]
    assert _sales(orderbook, security_id) == []


def test_record_sale_before_the_second_purchase_saves_nothing(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    result = orderbook.record_sale(security_id, sale_form(date="01.03.2025"))

    assert result == [FieldError("quantity", "Am 01.03.2025 sind nur 10 Stück im Bestand.")]
    assert _sales(orderbook, security_id) == []


def test_record_sale_that_uncovers_a_later_sale_saves_nothing(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)
    assert orderbook.record_sale(security_id, sale_form()) == []

    result = orderbook.record_sale(security_id, sale_form(date="2025-09-01", quantity="5"))

    assert result == [
        FieldError(
            "quantity", "Danach wäre der Verkauf vom 01.10.2025 über 12 Stück nicht mehr gedeckt."
        )
    ]
    assert [s.quantity for s in _sales(orderbook, security_id)] == [12]


def test_record_invalid_sale_saves_nothing(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    result = orderbook.record_sale(security_id, sale_form(price="0"))

    assert result == [FieldError("price", "Der Verkaufskurs muss größer als 0 sein.")]
    assert _sales(orderbook, security_id) == []


def test_record_sale_of_unknown_security_is_none(
    orderbook: Orderbook, sale_form: SaleFormFactory
) -> None:
    assert orderbook.record_sale(99, sale_form()) is None
    assert orderbook.record_sale(99, sale_form(price="0")) is None


UNCOVERS_THE_SALE = [
    FieldError(
        "quantity", "Danach wäre der Verkauf vom 01.10.2025 über 12 Stück nicht mehr gedeckt."
    )
]


def _orders_and_sale(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> int:
    """Record orders 1 and 2 and the sale of 12 shares of the intent (AC-5)."""
    security_id = _both_orders(orderbook, purchase_form)
    assert orderbook.record_sale(security_id, sale_form()) == []
    return security_id


def _assert_unchanged(orderbook: Orderbook, security_id: int, order_2: Trade | None) -> None:
    assert orderbook.purchase(2) == order_2
    position = orderbook.position(security_id)
    assert position is not None
    assert position.quantity == 3
    assert [s.sale.quantity for s in position.sales] == [12]


def test_delete_purchase_that_uncovers_the_sale_deletes_nothing(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _orders_and_sale(orderbook, purchase_form, sale_form)
    before = orderbook.purchase(2)

    assert orderbook.delete_purchase(2) == UNCOVERS_THE_SALE
    _assert_unchanged(orderbook, security_id, before)


def test_correct_purchase_that_uncovers_the_sale_changes_nothing(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _orders_and_sale(orderbook, purchase_form, sale_form)
    before = orderbook.purchase(2)
    corrected = purchase_form(
        security_id=str(security_id), date="2025-08-01", quantity="1", price="120,00"
    )

    assert orderbook.correct_purchase(2, corrected) == UNCOVERS_THE_SALE
    _assert_unchanged(orderbook, security_id, before)


def test_moving_a_purchase_that_uncovers_the_sale_changes_nothing(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _orders_and_sale(orderbook, purchase_form, sale_form)
    other_id = orderbook.record_purchase(
        purchase_form(name="Beispiel-Aktie", type="STOCK", isin="DE0007164600", price="45,00")
    )
    assert isinstance(other_id, int)
    before = orderbook.purchase(2)
    moved = purchase_form(
        security_id=str(other_id), date="2025-08-01", quantity="5", price="120,00"
    )

    assert orderbook.correct_purchase(2, moved) == UNCOVERS_THE_SALE
    _assert_unchanged(orderbook, security_id, before)
    other = orderbook.position(other_id)
    assert other is not None
    assert [o.purchase.id for o in other.orders] == [4]


def test_correcting_the_date_past_the_sale_changes_nothing(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _orders_and_sale(orderbook, purchase_form, sale_form)
    before = orderbook.purchase(1)

    later = purchase_form(security_id=str(security_id), date="2025-11-01")

    assert orderbook.correct_purchase(1, later) == UNCOVERS_THE_SALE
    assert orderbook.purchase(1) == before


def test_correction_that_keeps_the_sale_covered_is_stored(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _orders_and_sale(orderbook, purchase_form, sale_form)
    corrected = purchase_form(
        security_id=str(security_id), date="2025-08-01", quantity="2", price="120,00"
    )

    assert orderbook.correct_purchase(2, corrected) == security_id
    position = orderbook.position(security_id)
    assert position is not None
    assert position.quantity == 0
    assert [o.sold for o in position.orders] == [2, 10]


def test_delete_that_keeps_the_sales_covered_deletes(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)
    assert orderbook.record_sale(security_id, sale_form(quantity="10")) == []

    assert orderbook.delete_purchase(2) == DeleteResult(security_id, remaining=2)
    position = orderbook.position(security_id)
    assert position is not None
    assert position.quantity == 0
    assert position.realized == Decimal("397.00")


def test_a_sale_can_be_neither_corrected_nor_deleted(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _orders_and_sale(orderbook, purchase_form, sale_form)

    assert orderbook.purchase(3) is None
    assert orderbook.correct_purchase(3, purchase_form(security_id=str(security_id))) is None
    assert orderbook.delete_purchase(3) is None
    _assert_unchanged(orderbook, security_id, orderbook.purchase(2))


JUNE = DividendForm("15.06.2025", "8,50", "Halbjahr")
DECEMBER = DividendForm("2025-12-15", "2,10", "")


def _dividends(orderbook: Orderbook, security_id: int) -> list[Dividend]:
    position = orderbook.position(security_id)
    assert position is not None
    return position.dividend_list


def test_record_dividend_stores_both_dividends_and_values_the_total_gain(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _orders_and_sale(orderbook, purchase_form, sale_form)
    assert orderbook.record_price(security_id, "2026-12-05", "130,00") == []

    assert orderbook.record_dividend(security_id, JUNE) == []
    assert orderbook.record_dividend(security_id, DECEMBER) == []

    position = orderbook.position(security_id)
    assert position is not None
    assert position.dividend_list == [
        Dividend(2, security_id, date(2025, 12, 15), Decimal("2.10"), None),
        Dividend(1, security_id, date(2025, 6, 15), Decimal("8.50"), "Halbjahr"),
    ]
    assert (position.dividends, position.total_cost, position.total_gain) == (
        Decimal("10.60"),
        Decimal("1602.00"),
        Decimal("476.60"),
    )
    assert round(position.total_pct * 100, 2) == Decimal("29.75")


def test_record_dividend_before_the_first_purchase_is_stored(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    assert orderbook.record_dividend(security_id, DividendForm("2024-01-02", "1", "")) == []
    assert [d.date for d in _dividends(orderbook, security_id)] == [date(2024, 1, 2)]


def test_record_invalid_dividend_saves_nothing(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)

    result = orderbook.record_dividend(security_id, DividendForm("01.01.2030", "0", ""))

    assert result == [
        FieldError("date", "Das Datum darf nicht in der Zukunft liegen."),
        FieldError("amount", "Der Betrag muss größer als 0 sein."),
    ]
    assert _dividends(orderbook, security_id) == []


def test_record_dividend_of_unknown_security_is_none(orderbook: Orderbook) -> None:
    assert orderbook.record_dividend(99, JUNE) is None
    assert orderbook.record_dividend(99, DividendForm("", "abc", "")) is None


def test_record_dividend_of_security_without_orders_is_none(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)
    assert orderbook.delete_purchase(1) == DeleteResult(security_id, remaining=0)

    assert orderbook.record_dividend(security_id, JUNE) is None


DIVIDENDS_FIRST_ERROR = [FieldError("security_id", DIVIDENDS_FIRST)]


def _only_order_with_a_dividend(orderbook: Orderbook, purchase_form: FormFactory) -> int:
    security_id = orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)
    assert orderbook.record_dividend(security_id, JUNE) == []
    return security_id


def test_dividends_first_message() -> None:
    assert DIVIDENDS_FIRST == "Zuerst die Dividenden dieses Wertpapiers löschen."


def test_deleting_the_only_order_of_a_security_with_dividends_deletes_nothing(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _only_order_with_a_dividend(orderbook, purchase_form)
    before = orderbook.purchase(1)

    assert orderbook.delete_purchase(1) == DIVIDENDS_FIRST_ERROR
    assert orderbook.purchase(1) == before
    assert len(_dividends(orderbook, security_id)) == 1


def test_moving_the_only_order_of_a_security_with_dividends_changes_nothing(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _only_order_with_a_dividend(orderbook, purchase_form)
    other_id = orderbook.record_purchase(
        purchase_form(name="Beispiel-Aktie", type="STOCK", isin="DE0007164600", price="45,00")
    )
    assert isinstance(other_id, int)
    before = orderbook.purchase(1)

    moved = purchase_form(security_id=str(other_id))
    assert orderbook.correct_purchase(1, moved) == DIVIDENDS_FIRST_ERROR
    assert orderbook.purchase(1) == before
    assert len(_dividends(orderbook, security_id)) == 1
    other = orderbook.position(other_id)
    assert other is not None
    assert [o.purchase.id for o in other.orders] == [2]


def test_correcting_the_only_order_without_moving_it_is_stored(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _only_order_with_a_dividend(orderbook, purchase_form)

    corrected = purchase_form(security_id=str(security_id), quantity="11")
    assert orderbook.correct_purchase(1, corrected) == security_id
    order = orderbook.purchase(1)
    assert order is not None
    assert order.quantity == 11


def test_deleting_one_of_two_orders_of_a_security_with_dividends_deletes(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _both_orders(orderbook, purchase_form)
    assert orderbook.record_dividend(security_id, JUNE) == []

    assert orderbook.delete_purchase(2) == DeleteResult(security_id, remaining=1)


def test_purchase_with_a_sale_left_is_not_the_last_order(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)
    assert orderbook.record_sale(security_id, sale_form(quantity="4")) == []
    assert orderbook.record_dividend(security_id, JUNE) == []
    # The sale is an order too, so the security keeps an order and the stock decides.
    assert orderbook.delete_purchase(1) == [
        FieldError(
            "quantity", "Danach wäre der Verkauf vom 01.10.2025 über 4 Stück nicht mehr gedeckt."
        )
    ]


def _both_dividends(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> int:
    """The position at the end of ext-0004 with the June dividend as id 1, December as id 2."""
    security_id = _orders_and_sale(orderbook, purchase_form, sale_form)
    assert orderbook.record_price(security_id, "2026-12-05", "130,00") == []
    assert orderbook.record_dividend(security_id, JUNE) == []
    assert orderbook.record_dividend(security_id, DECEMBER) == []
    return security_id


def _totals(orderbook: Orderbook, security_id: int) -> tuple[Decimal, Decimal, Decimal]:
    position = orderbook.position(security_id)
    assert position is not None
    return position.dividends, position.total_gain, round(position.total_pct * 100, 2)


def test_dividend_reads_a_stored_dividend(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_dividends(orderbook, purchase_form, sale_form)

    assert orderbook.dividend(1) == Dividend(
        1, security_id, date(2025, 6, 15), Decimal("8.50"), "Halbjahr"
    )
    assert orderbook.dividend(99) is None


def test_correct_dividend_of_december_to_3_10_revalues_the_position(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_dividends(orderbook, purchase_form, sale_form)

    assert orderbook.correct_dividend(2, DividendForm("2025-12-15", "3,10", "")) == security_id

    assert orderbook.dividend(2) == Dividend(
        2, security_id, date(2025, 12, 15), Decimal("3.10"), None
    )
    assert _totals(orderbook, security_id) == (
        Decimal("11.60"),
        Decimal("477.60"),
        Decimal("29.81"),
    )


def test_rejected_dividend_correction_changes_nothing(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_dividends(orderbook, purchase_form, sale_form)
    before = _dividends(orderbook, security_id)

    result = orderbook.correct_dividend(2, DividendForm("01.01.2030", "abc", ""))

    assert result == [
        FieldError("date", "Das Datum darf nicht in der Zukunft liegen."),
        FieldError("amount", "Bitte einen Betrag angeben, etwa 100,00."),
    ]
    assert _dividends(orderbook, security_id) == before


def test_delete_dividend_of_june_revalues_the_position(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_dividends(orderbook, purchase_form, sale_form)

    assert orderbook.delete_dividend(1) == security_id

    assert orderbook.dividend(1) is None
    assert [d.id for d in _dividends(orderbook, security_id)] == [2]
    assert _totals(orderbook, security_id) == (
        Decimal("2.10"),
        Decimal("468.10"),
        Decimal("29.22"),
    )


def test_unknown_dividend_is_neither_corrected_nor_deleted(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    security_id = _both_dividends(orderbook, purchase_form, sale_form)
    before = _dividends(orderbook, security_id)

    assert orderbook.correct_dividend(99, DividendForm("2025-12-15", "3,10", "")) is None
    assert orderbook.correct_dividend(99, DividendForm("", "abc", "")) is None
    assert orderbook.delete_dividend(99) is None
    assert _dividends(orderbook, security_id) == before


def test_deleting_the_dividends_frees_the_only_order(
    orderbook: Orderbook, purchase_form: FormFactory
) -> None:
    security_id = _only_order_with_a_dividend(orderbook, purchase_form)

    assert orderbook.delete_dividend(1) == security_id

    assert orderbook.delete_purchase(1) == DeleteResult(security_id, remaining=0)


def test_depot_and_analysis_value_at_the_fetched_price(
    orderbook: Orderbook, purchase_form: FormFactory, connection: Connection
) -> None:
    security_id = orderbook.record_purchase(purchase_form())
    assert isinstance(security_id, int)
    with SqliteUnitOfWork(connection) as uow:
        uow.prices.upsert_fetched([FetchedPrice(security_id, date(2026, 12, 7), Decimal("131.20"))])

    [position] = orderbook.depot().positions
    analysis = orderbook.analysis()

    assert position.price.origin is PriceOrigin.FETCHED
    assert position.market == Decimal("1312.00")
    assert analysis is not None
    assert analysis.history[-1].market_value == Decimal("1312.00")


def test_analysis_has_the_performance_of_the_open_positions_by_name(
    orderbook: Orderbook, purchase_form: FormFactory, sale_form: SaleFormFactory
) -> None:
    welt = orderbook.record_purchase(purchase_form())
    stock = orderbook.record_purchase(purchase_form(name="Beispiel-Aktie", isin="DE0007164600"))
    sold = orderbook.record_purchase(purchase_form(name="Alt-Aktie", isin="US0378331005"))
    assert isinstance(welt, int)
    assert isinstance(stock, int)
    assert isinstance(sold, int)
    assert orderbook.record_sale(sold, sale_form(quantity="10")) == []

    analysis = orderbook.analysis()

    assert analysis is not None
    assert [p.position.security.name for p in analysis.performance] == [
        "Beispiel-Aktie",
        "Welt-ETF",
    ]
    assert analysis.performance[1].prices == [(date(2025, 2, 1), Decimal("100.00"))]
