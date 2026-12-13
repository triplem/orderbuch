from datetime import date
from decimal import Decimal

from orderbuch.domain.xirr import xirr

# The payments of the Welt-ETF in the intent of ext-0006, without its market value.
WELT_ETF_PAYMENTS = [
    (date(2025, 2, 1), Decimal("-1001.00")),
    (date(2025, 6, 15), Decimal("8.50")),
    (date(2025, 8, 1), Decimal("-601.00")),
    (date(2025, 10, 1), Decimal("1678.00")),
    (date(2025, 12, 15), Decimal("2.10")),
]
VALUATION_DAY = date(2026, 3, 1)


def test_welt_etf_with_its_market_value_yields_59_11_percent() -> None:
    flows = [*WELT_ETF_PAYMENTS, (VALUATION_DAY, Decimal("390.00"))]

    assert xirr(flows) == Decimal("0.5911")


def test_welt_etf_sold_completely_yields_60_72_percent() -> None:
    flows = [*WELT_ETF_PAYMENTS, (VALUATION_DAY, Decimal("404.00"))]

    assert xirr(flows) == Decimal("0.6072")


def test_all_payments_of_both_positions_yield_22_57_percent() -> None:
    flows = [
        *WELT_ETF_PAYMENTS,
        (VALUATION_DAY, Decimal("390.00")),
        (date(2025, 4, 1), Decimal("-1000.00")),
        (VALUATION_DAY, Decimal("900.00")),
    ]

    assert xirr(flows) == Decimal("0.2257")


def test_doubling_in_exactly_365_days_is_100_percent() -> None:
    flows = [(date(2025, 1, 1), Decimal(-100)), (date(2026, 1, 1), Decimal(200))]

    assert xirr(flows) == Decimal("1.0000")


def test_result_is_rounded_to_a_hundredth_of_a_percent() -> None:
    flows = [*WELT_ETF_PAYMENTS, (VALUATION_DAY, Decimal("390.00"))]

    result = xirr(flows)

    assert result is not None
    assert result.as_tuple().exponent == -4


def test_order_of_the_payments_does_not_matter() -> None:
    flows = [(VALUATION_DAY, Decimal("390.00")), *reversed(WELT_ETF_PAYMENTS)]

    assert xirr(flows) == Decimal("0.5911")


def test_fewer_than_365_days_between_first_and_last_payment_have_no_result() -> None:
    flows = [(date(2025, 1, 2), Decimal(-100)), (date(2026, 1, 1), Decimal(200))]

    assert xirr(flows) is None


def test_sale_on_15_january_2026_is_less_than_a_year_after_the_first_purchase() -> None:
    flows = [*WELT_ETF_PAYMENTS, (date(2026, 1, 15), Decimal("404.00"))]

    assert xirr(flows) is None


def test_only_negative_payments_have_no_result() -> None:
    flows = [(date(2025, 1, 1), Decimal(-100)), (date(2026, 6, 1), Decimal(-50))]

    assert xirr(flows) is None


def test_no_payments_have_no_result() -> None:
    assert xirr([]) is None


def test_return_above_10000_percent_has_no_result() -> None:
    flows = [(date(2025, 1, 1), Decimal(-1)), (date(2026, 1, 1), Decimal(1_000_000))]

    assert xirr(flows) is None


def test_loss_yields_a_negative_return() -> None:
    flows = [(date(2025, 1, 1), Decimal(-100)), (date(2026, 1, 1), Decimal(80))]

    assert xirr(flows) == Decimal("-0.2000")
