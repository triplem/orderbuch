from decimal import Decimal

from conftest import FormFactory

from orderbuch.application.orderbook import Orderbook
from orderbuch.domain.validation import FieldError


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
        type="AKTIE",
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
