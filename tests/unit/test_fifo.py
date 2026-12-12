from datetime import date
from decimal import Decimal

import pytest

from orderbuch.domain.fifo import Allocation, Match, OpenLot, Uncovered, allocate_fifo
from orderbuch.domain.model import Trade, TradeKind


def _trade(
    id_: int | None,
    kind: TradeKind,
    day: date,
    quantity: int,
    price: str,
    costs: str = "0",
) -> Trade:
    return Trade(id_, 1, kind, day, quantity, Decimal(price), Decimal(costs), None, None)


ORDER_1 = _trade(1, TradeKind.BUY, date(2025, 2, 1), 10, "100.00", "1.00")
ORDER_2 = _trade(2, TradeKind.BUY, date(2025, 8, 1), 5, "120.00", "1.00")
SALE = _trade(3, TradeKind.SELL, date(2025, 10, 1), 12, "140.00", "2.00")


def _allocation(trades: list[Trade]) -> Allocation:
    result = allocate_fifo(trades)
    assert isinstance(result, Allocation)
    return result


def test_sale_of_the_example_is_valued_by_fifo() -> None:
    [sale] = _allocation([ORDER_1, ORDER_2, SALE]).sales

    assert sale.sale == SALE
    assert sale.matches == [
        Match(1, 10, Decimal("1001.00")),
        Match(2, 2, Decimal("240.40")),
    ]
    assert sale.proceeds == Decimal("1678.00")
    assert sale.cost == Decimal("1241.40")
    assert sale.gain == Decimal("436.60")
    assert sale.gain_pct == Decimal("436.60") / Decimal("1241.40")
    assert round(sale.gain_pct * 100, 2) == Decimal("35.17")


def test_lots_of_the_example_keep_the_open_shares_and_their_cost() -> None:
    lots = _allocation([ORDER_1, ORDER_2, SALE]).lots

    assert lots == [
        OpenLot(ORDER_1, 10, 0, Decimal(0)),
        OpenLot(ORDER_2, 2, 3, Decimal("360.60")),
    ]


def test_purchases_without_sales_are_open_at_their_full_cost() -> None:
    allocation = _allocation([ORDER_1, ORDER_2])

    assert allocation.sales == []
    assert allocation.lots == [
        OpenLot(ORDER_1, 0, 10, Decimal("1001.00")),
        OpenLot(ORDER_2, 0, 5, Decimal("601.00")),
    ]


def test_trades_are_played_in_date_order_whatever_order_they_come_in() -> None:
    assert _allocation([SALE, ORDER_2, ORDER_1]) == _allocation([ORDER_1, ORDER_2, SALE])


def _three_part_sales() -> list[Trade]:
    return [_trade(10 + n, TradeKind.SELL, date(2025, 3, n), 1, "12.00") for n in range(1, 4)]


def test_parts_of_a_purchase_carry_costs_that_sum_exactly() -> None:
    buy = _trade(1, TradeKind.BUY, date(2025, 2, 1), 3, "10.00", "1.00")

    allocation = _allocation([buy, *_three_part_sales()])

    costs = [m.cost for s in allocation.sales for m in s.matches]
    assert costs[0] == costs[1]
    assert round(costs[0], 2) == Decimal("10.33")
    assert costs[2] != costs[0]
    assert sum(costs, Decimal(0)) == Decimal("31.00")
    assert allocation.lots == [OpenLot(buy, 3, 0, Decimal(0))]


def test_open_part_of_a_purchase_keeps_the_rest_of_its_costs() -> None:
    buy = _trade(1, TradeKind.BUY, date(2025, 2, 1), 3, "10.00", "1.00")

    allocation = _allocation([buy, *_three_part_sales()[:2]])

    [lot] = allocation.lots
    sold = sum((s.cost for s in allocation.sales), Decimal(0))
    assert (lot.sold, lot.open) == (2, 1)
    assert sold + lot.open_cost == Decimal("31.00")


def test_trades_of_the_same_day_follow_the_order_they_were_recorded() -> None:
    day = date(2025, 2, 1)
    first = _trade(1, TradeKind.BUY, day, 1, "100.00")
    second = _trade(2, TradeKind.BUY, day, 1, "110.00")
    sale = _trade(3, TradeKind.SELL, day, 1, "120.00")

    [realized] = _allocation([sale, second, first]).sales

    assert realized.matches == [Match(1, 1, Decimal("100.00"))]


def test_sale_recorded_before_a_purchase_of_the_same_day_is_not_covered_by_it() -> None:
    day = date(2025, 2, 1)
    sale = _trade(2, TradeKind.SELL, day, 2, "120.00")
    trades = [
        _trade(1, TradeKind.BUY, day, 1, "100.00"),
        sale,
        _trade(3, TradeKind.BUY, day, 1, "110.00"),
    ]

    assert allocate_fifo(trades) == Uncovered(sale, 1)


def test_new_sale_without_id_counts_last_on_its_day() -> None:
    day = date(2025, 2, 1)
    new_sale = _trade(None, TradeKind.SELL, day, 2, "120.00")
    trades = [new_sale, _trade(1, TradeKind.BUY, day, 1, "100.00")]
    trades.append(_trade(2, TradeKind.BUY, day, 1, "110.00"))

    [realized] = _allocation(trades).sales

    assert realized.sale == new_sale
    assert [m.purchase_id for m in realized.matches] == [1, 2]


def test_sale_of_more_than_the_stock_is_uncovered() -> None:
    sale = _trade(None, TradeKind.SELL, date(2025, 10, 1), 16, "140.00")

    assert allocate_fifo([ORDER_1, ORDER_2, sale]) == Uncovered(sale, 15)


def test_sale_before_the_second_purchase_is_covered_only_by_the_first() -> None:
    sale = _trade(None, TradeKind.SELL, date(2025, 3, 1), 12, "140.00")

    assert allocate_fifo([ORDER_1, ORDER_2, sale]) == Uncovered(sale, 10)


def test_sale_that_leaves_a_later_sale_uncovered_names_the_later_sale() -> None:
    earlier = _trade(None, TradeKind.SELL, date(2025, 9, 1), 5, "130.00")

    assert allocate_fifo([ORDER_1, ORDER_2, SALE, earlier]) == Uncovered(SALE, 10)


def test_purchase_without_id_cannot_be_allocated() -> None:
    with pytest.raises(ValueError, match="Kauf"):
        allocate_fifo([_trade(None, TradeKind.BUY, date(2025, 2, 1), 1, "100.00")])
