from datetime import date
from decimal import Decimal

from orderbuch.domain.model import FetchedPrice
from orderbuch.domain.splits import adjust, find_jumps

BEFORE = date(2026, 2, 20)
SPLIT_DAY = date(2026, 2, 23)


def _prices(*entries: tuple[date, str]) -> list[FetchedPrice]:
    return [FetchedPrice(1, day, Decimal(price)) for day, price in entries]


# The invented example of AC-1: a split 25:1 between Friday and Monday.
SPLIT_25 = _prices(
    (date(2026, 1, 2), "250.00"),
    (BEFORE, "258.00"),
    (SPLIT_DAY, "10.31"),
    (date(2026, 2, 24), "10.40"),
)


def test_find_jumps_finds_the_split_from_the_last_day_before_to_the_day_of_the_jump() -> None:
    assert find_jumps(SPLIT_25) == [(BEFORE, SPLIT_DAY)]


def test_find_jumps_sorts_the_prices_by_day() -> None:
    assert find_jumps(list(reversed(SPLIT_25))) == [(BEFORE, SPLIT_DAY)]


def test_find_jumps_finds_a_jump_upwards() -> None:
    prices = _prices((BEFORE, "1.00"), (SPLIT_DAY, "10.00"))

    assert find_jumps(prices) == [(BEFORE, SPLIT_DAY)]


def test_find_jumps_ignores_moves_up_to_the_factor_1_8() -> None:
    prices = _prices(
        (date(2026, 1, 2), "100.00"),
        (date(2026, 1, 5), "180.00"),
        (date(2026, 1, 6), "100.00"),
        (date(2026, 1, 7), "60.00"),
    )

    assert find_jumps(prices) == []
    assert find_jumps([]) == []


def test_find_jumps_lists_every_jump_in_order() -> None:
    prices = _prices(
        (date(2026, 1, 2), "100.00"),
        (date(2026, 1, 5), "50.00"),
        (date(2026, 1, 6), "50.00"),
        (date(2026, 1, 7), "500.00"),
    )

    assert find_jumps(prices) == [
        (date(2026, 1, 2), date(2026, 1, 5)),
        (date(2026, 1, 6), date(2026, 1, 7)),
    ]


def test_adjust_divides_the_prices_before_a_split_25_to_1() -> None:
    adjusted, open_jump = adjust(SPLIT_25, [(SPLIT_DAY, Decimal(1) / Decimal(25))])

    assert [(p.date, p.price) for p in adjusted] == [
        (date(2026, 1, 2), Decimal("10.00")),
        (BEFORE, Decimal("10.32")),
    ]
    assert open_jump is None


def test_adjust_multiplies_the_prices_before_a_reverse_split_1_to_10() -> None:
    prices = _prices((date(2026, 2, 19), "1.0400"), (BEFORE, "1.05"), (SPLIT_DAY, "10.60"))

    adjusted, open_jump = adjust(prices, [(SPLIT_DAY, Decimal(10))])

    assert [(p.date, p.price) for p in adjusted] == [
        (date(2026, 2, 19), Decimal("10.40")),
        (BEFORE, Decimal("10.50")),
    ]
    assert open_jump is None


def test_adjust_rounds_half_up_to_four_places() -> None:
    prices = _prices((BEFORE, "100.00"), (SPLIT_DAY, "33.40"), (date(2026, 2, 24), "33.40"))
    third = Decimal(1) / Decimal(3)

    adjusted, _ = adjust(prices, [(SPLIT_DAY, third)])
    assert [p.price for p in adjusted] == [Decimal("33.3333")]

    # Half up gives 50.0001 where Python's half even would give 50.0000 (ADR-0005).
    halves = _prices((BEFORE, "100.0001"), (SPLIT_DAY, "50.00"))
    adjusted, _ = adjust(halves, [(SPLIT_DAY, Decimal("0.5"))])
    assert [str(p.price) for p in adjusted] == ["50.0001"]


def test_adjust_counts_a_split_on_a_day_between_the_two_prices() -> None:
    # A split can take effect on a day without a close, such as a holiday.
    prices = _prices((BEFORE, "258.00"), (date(2026, 2, 24), "10.31"))

    adjusted, open_jump = adjust(prices, [(SPLIT_DAY, Decimal("0.04"))])

    assert [(p.date, p.price) for p in adjusted] == [(BEFORE, Decimal("10.32"))]
    assert open_jump is None


def test_adjust_ignores_splits_without_a_jump() -> None:
    earlier = (date(2025, 6, 2), Decimal("0.5"))
    on_the_last_day_before = (BEFORE, Decimal("0.5"))

    adjusted, open_jump = adjust(
        SPLIT_25, [earlier, on_the_last_day_before, (SPLIT_DAY, Decimal("0.04"))]
    )

    assert [(p.date, p.price) for p in adjusted] == [
        (date(2026, 1, 2), Decimal("10.00")),
        (BEFORE, Decimal("10.32")),
    ]
    assert open_jump is None


def test_adjust_leaves_the_prices_and_names_a_jump_no_split_confirms() -> None:
    adjusted, open_jump = adjust(SPLIT_25, [(date(2025, 6, 2), Decimal("0.5"))])

    assert adjusted == []
    assert open_jump == SPLIT_DAY


def test_adjust_names_the_earliest_unconfirmed_jump() -> None:
    prices = _prices(
        (date(2026, 1, 2), "100.00"),
        (date(2026, 1, 5), "10.00"),
        (BEFORE, "10.00"),
        (SPLIT_DAY, "100.00"),
    )

    adjusted, open_jump = adjust(prices, [(SPLIT_DAY, Decimal(10))])

    assert [(p.date, p.price) for p in adjusted] == [
        (date(2026, 1, 2), Decimal("1000.00")),
        (date(2026, 1, 5), Decimal("100.00")),
        (BEFORE, Decimal("100.00")),
    ]
    assert open_jump == date(2026, 1, 5)
