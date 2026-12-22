from datetime import date
from decimal import Decimal

import pytest
from conftest import FormFactory, SaleFormFactory

from orderbuch.adapters.web.format import pct
from orderbuch.domain.fifo import Uncovered
from orderbuch.domain.model import Dividend, DividendForm, Security, SecurityType, Trade, TradeKind
from orderbuch.domain.validation import (
    DUPLICATE_ISIN,
    DUPLICATE_WKN,
    Collector,
    CostHint,
    FieldError,
    check_wkn,
    cost_hint,
    is_valid_isin,
    parse_decimal,
    parse_quantity,
    uncovered_error,
    validate_dividend,
    validate_price,
    validate_purchase,
    validate_purchase_edit,
    validate_sale,
    validate_security,
)


def test_isin_with_correct_check_digit_is_valid() -> None:
    assert is_valid_isin("IE00B4L5Y983")
    assert is_valid_isin("DE0005140008")


def test_isin_with_wrong_check_digit_is_invalid() -> None:
    assert not is_valid_isin("IE00B4L5Y984")


@pytest.mark.parametrize(
    "text", ["", "IE00B4L5Y98", "IE00B4L5Y98X", "1E00B4L5Y983", "ie00b4l5y983"]
)
def test_isin_with_wrong_format_is_invalid(text: str) -> None:
    assert not is_valid_isin(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("100", "100"),
        ("100,50", "100.50"),
        ("100.50", "100.50"),
        ("1.234,56", "1234.56"),
        ("1,234.56", "1234.56"),
        (" 0,001 ", "0.001"),
        ("-1,00", "-1.00"),
        ("\N{MINUS SIGN}1,00", "-1.00"),
    ],
)
def test_parse_decimal_reads_comma_point_and_both(text: str, expected: str) -> None:
    result = parse_decimal(text)
    assert result is not None
    assert str(result) == expected


@pytest.mark.parametrize("text", ["", "abc", "1,2,3", "NaN", "Infinity", "1e5", ","])
def test_parse_decimal_rejects_non_numbers(text: str) -> None:
    assert parse_decimal(text) is None


def test_parse_quantity_reads_whole_positive_numbers() -> None:
    assert parse_quantity("10") == 10
    assert parse_quantity(" 5 ") == 5


@pytest.mark.parametrize("text", ["0,5", "0", "-1", "", "zehn", "1.5"])
def test_parse_quantity_rejects_fractions_zero_and_negatives(text: str) -> None:
    assert parse_quantity(text) is None


def test_valid_purchase_of_new_security(purchase_form: FormFactory, today: date) -> None:
    purchase, security, errors = validate_purchase(purchase_form(), today)

    assert errors == []
    assert security == Security(None, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF)
    assert purchase is not None
    assert purchase.date == date(2025, 2, 1)
    assert purchase.quantity == 10
    assert purchase.price == Decimal("100.00")
    assert purchase.costs == Decimal("1.00")
    assert purchase.venue == "Xetra"
    assert purchase.note is None


def test_valid_purchase_of_known_security_ignores_the_new_security_fields(
    purchase_form: FormFactory, today: date
) -> None:
    form = purchase_form(security_id="7", name="", type="", isin="", costs="", venue="")
    purchase, security, errors = validate_purchase(form, today)

    assert errors == []
    assert security is None
    assert purchase == Trade(
        None, 7, TradeKind.BUY, date(2025, 2, 1), 10, Decimal("100.00"), Decimal(0), None, None
    )


def test_german_date_and_lower_case_isin_are_accepted(
    purchase_form: FormFactory, today: date
) -> None:
    form = purchase_form(date="01.02.2025", isin=" ie00b4l5y983 ", type="STOCK")
    purchase, security, errors = validate_purchase(form, today)

    assert errors == []
    assert purchase is not None
    assert purchase.date == date(2025, 2, 1)
    assert security is not None
    assert security.isin == "IE00B4L5Y983"
    assert security.type is SecurityType.STOCK


def test_today_is_not_in_the_future(purchase_form: FormFactory, today: date) -> None:
    _, _, errors = validate_purchase(purchase_form(date=today.isoformat()), today)
    assert errors == []


def _errors(purchase_form: FormFactory, today: date, **changes: str) -> dict[str, str]:
    purchase, security, errors = validate_purchase(purchase_form(**changes), today)
    assert purchase is None
    assert security is None
    return {e.field: e.message for e in errors}


@pytest.mark.parametrize(
    ("field", "text", "message"),
    [
        ("date", "2026-12-09", "Das Datum darf nicht in der Zukunft liegen."),
        ("date", "01.01.2030", "Das Datum darf nicht in der Zukunft liegen."),
        ("date", "", "Bitte ein gültiges Datum angeben."),
        ("date", "31.02.2025", "Bitte ein gültiges Datum angeben."),
        ("quantity", "0,5", "Nur ganze Stück sind erlaubt."),
        ("quantity", "0", "Die Stückzahl muss größer als 0 sein."),
        ("quantity", "-1", "Die Stückzahl muss größer als 0 sein."),
        ("quantity", "zehn", "Bitte eine ganze Zahl angeben."),
        ("price", "0", "Der Kaufkurs muss größer als 0 sein."),
        ("price", "-5", "Der Kaufkurs muss größer als 0 sein."),
        ("price", "", "Bitte einen Kaufkurs angeben."),
        ("price", "abc", "Bitte einen Betrag angeben, etwa 100,00."),
        ("costs", "-1,00", "Die Kosten dürfen nicht negativ sein."),
        ("costs", "abc", "Bitte einen Betrag angeben, etwa 100,00."),
        ("isin", "IE00B4L5Y98X", "Ungültige ISIN: Prüfziffer stimmt nicht."),
        ("isin", "IE00B4L5Y984", "Ungültige ISIN: Prüfziffer stimmt nicht."),
        ("isin", "IE00B4", "Ungültige ISIN: zwei Buchstaben, neun Zeichen, eine Prüfziffer."),
        ("name", " ", "Bitte einen Namen angeben."),
        ("type", "ANLEIHE", "Bitte ETF oder Aktie wählen."),
        ("security_id", "abc", "Bitte ein Wertpapier wählen."),
    ],
)
def test_invalid_field_is_named_with_its_reason(
    purchase_form: FormFactory, today: date, field: str, text: str, message: str
) -> None:
    assert _errors(purchase_form, today, **{field: text}) == {field: message}


def test_every_invalid_field_is_reported_at_once(purchase_form: FormFactory, today: date) -> None:
    errors = _errors(
        purchase_form,
        today,
        isin="IE00B4L5Y98X",
        date="01.01.2030",
        quantity="0,5",
        price="0",
        costs="-1",
    )
    assert set(errors) == {"isin", "date", "quantity", "price", "costs"}


def test_field_error_carries_field_and_message() -> None:
    error = FieldError("price", "Der Kaufkurs muss größer als 0 sein.")
    assert (error.field, error.message) == ("price", "Der Kaufkurs muss größer als 0 sein.")


def test_valid_price_is_read_with_its_date(today: date) -> None:
    assert validate_price("2026-12-05", "130,00", today) == (date(2026, 12, 5), Decimal("130.00"))


def test_price_of_today_in_german_notation_is_valid(today: date) -> None:
    assert validate_price("08.12.2026", " 1.234,5 ", today) == (today, Decimal("1234.5"))


@pytest.mark.parametrize(
    ("date_text", "price_text", "field", "message"),
    [
        ("2026-12-09", "130,00", "date", "Das Datum darf nicht in der Zukunft liegen."),
        ("", "130,00", "date", "Bitte ein gültiges Datum angeben."),
        ("2026-12-05", "0", "price", "Der Kurs muss größer als 0 sein."),
        ("2026-12-05", "-1,00", "price", "Der Kurs muss größer als 0 sein."),
        ("2026-12-05", "", "price", "Bitte einen Kurs angeben."),
        ("2026-12-05", "abc", "price", "Bitte einen Betrag angeben, etwa 100,00."),
    ],
)
def test_invalid_price_is_named_with_its_reason(
    today: date, date_text: str, price_text: str, field: str, message: str
) -> None:
    assert validate_price(date_text, price_text, today) == [FieldError(field, message)]


def test_invalid_date_and_price_are_reported_at_once(today: date) -> None:
    errors = validate_price("01.01.2030", "0", today)

    assert isinstance(errors, list)
    assert {e.field for e in errors} == {"date", "price"}


# Order 2 of the example in the intent, corrected to 6 shares; the security fields stay as typed.
ORDER_2_EDIT = {
    "security_id": "1",
    "date": "2025-08-01",
    "quantity": "6",
    "price": "120,00",
    "costs": "1,00",
}


def test_corrected_order_2_is_accepted_with_its_id(purchase_form: FormFactory, today: date) -> None:
    result = validate_purchase_edit(purchase_form(**ORDER_2_EDIT), 2, today)

    assert result == Trade(
        2, 1, TradeKind.BUY, date(2025, 8, 1), 6, Decimal("120.00"), Decimal("1.00"), "Xetra", None
    )


@pytest.mark.parametrize("text", ["", " ", "abc"])
def test_edit_requires_a_known_security(purchase_form: FormFactory, today: date, text: str) -> None:
    result = validate_purchase_edit(purchase_form(**ORDER_2_EDIT | {"security_id": text}), 2, today)

    assert result == [FieldError("security_id", "Bitte ein Wertpapier wählen.")]


def test_edit_ignores_invalid_new_security_fields(purchase_form: FormFactory, today: date) -> None:
    form = purchase_form(**ORDER_2_EDIT, name="", type="", isin="IE00B4L5Y98X")

    assert isinstance(validate_purchase_edit(form, 2, today), Trade)


@pytest.mark.parametrize(
    ("field", "text", "message"),
    [
        ("date", "01.01.2030", "Das Datum darf nicht in der Zukunft liegen."),
        ("quantity", "0,5", "Nur ganze Stück sind erlaubt."),
        ("quantity", "0", "Die Stückzahl muss größer als 0 sein."),
        ("price", "0", "Der Kaufkurs muss größer als 0 sein."),
        ("costs", "-1,00", "Die Kosten dürfen nicht negativ sein."),
    ],
)
def test_invalid_edit_names_the_field_and_reason(
    purchase_form: FormFactory, today: date, field: str, text: str, message: str
) -> None:
    form = purchase_form(**ORDER_2_EDIT | {field: text})

    assert validate_purchase_edit(form, 2, today) == [FieldError(field, message)]


def test_every_invalid_edit_field_is_reported_at_once(
    purchase_form: FormFactory, today: date
) -> None:
    changes = {"date": "01.01.2030", "quantity": "0,5", "price": "0", "costs": "-1,00"}
    result = validate_purchase_edit(purchase_form(**ORDER_2_EDIT | changes), 2, today)

    assert isinstance(result, list)
    assert {e.field for e in result} == set(changes)


def test_valid_security_keeps_its_id_and_reads_the_isin_in_capitals() -> None:
    assert validate_security(" Welt-ETF ", "ETF", " ie00b4l5y983 ", 3) == Security(
        3, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF
    )


def test_valid_new_security_has_no_id() -> None:
    assert validate_security("Bank", "STOCK", "DE0005140008", None) == Security(
        None, "DE0005140008", "Bank", SecurityType.STOCK
    )


SECURITY_ERRORS = [
    ("name", " ", "Bitte einen Namen angeben."),
    ("type", "ANLEIHE", "Bitte ETF oder Aktie wählen."),
    ("isin", "IE00B4", "Ungültige ISIN: zwei Buchstaben, neun Zeichen, eine Prüfziffer."),
    ("isin", "IE00B4L5Y98X", "Ungültige ISIN: Prüfziffer stimmt nicht."),
    ("isin", "IE00B4L5Y984", "Ungültige ISIN: Prüfziffer stimmt nicht."),
]


@pytest.mark.parametrize(("field", "text", "message"), SECURITY_ERRORS)
def test_invalid_security_field_is_named_with_its_reason(
    field: str, text: str, message: str
) -> None:
    fields = {"name": "Welt-ETF", "type": "ETF", "isin": "IE00B4L5Y983"} | {field: text}

    result = validate_security(fields["name"], fields["type"], fields["isin"], 1)

    assert result == [FieldError(field, message)]


@pytest.mark.parametrize(("field", "text", "message"), SECURITY_ERRORS)
def test_purchase_form_reports_the_security_errors_unchanged(
    purchase_form: FormFactory, today: date, field: str, text: str, message: str
) -> None:
    assert _errors(purchase_form, today, **{field: text}) == {field: message}


def test_every_invalid_security_field_is_reported_at_once() -> None:
    assert validate_security("", "", "", 1) == [
        FieldError("name", "Bitte einen Namen angeben."),
        FieldError("type", "Bitte ETF oder Aktie wählen."),
        FieldError("isin", "Ungültige ISIN: zwei Buchstaben, neun Zeichen, eine Prüfziffer."),
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [("", None), ("  ", None), ("A0RPWH", "A0RPWH"), (" a0rpwh ", "A0RPWH"), ("716460", "716460")],
)
def test_check_wkn_takes_empty_and_six_letters_or_digits(text: str, expected: str | None) -> None:
    out = Collector()

    assert check_wkn(text, out) == expected
    assert out.errors == []


@pytest.mark.parametrize("text", ["A0RPW", "A0RPWHX", "A0-RPW", "A0RPWÄ", "A0 RPW"])
def test_check_wkn_rejects_anything_else(text: str) -> None:
    out = Collector()

    assert check_wkn(text, out) is None
    assert out.errors == [FieldError("wkn", "Ungültige WKN: sechs Buchstaben oder Ziffern.")]


def test_valid_security_reads_the_wkn_in_capitals() -> None:
    assert validate_security("Welt-ETF", "ETF", "IE00B4L5Y983", 3, "a0rpwh") == Security(
        3, "IE00B4L5Y983", "Welt-ETF", SecurityType.ETF, "A0RPWH"
    )


def test_invalid_wkn_is_reported_with_the_other_security_fields() -> None:
    assert validate_security("", "ETF", "IE00B4L5Y983", 3, "A0RPW") == [
        FieldError("name", "Bitte einen Namen angeben."),
        FieldError("wkn", "Ungültige WKN: sechs Buchstaben oder Ziffern."),
    ]


def test_duplicate_wkn_message_names_the_other_security() -> None:
    assert DUPLICATE_WKN.format(name="Beispiel-Aktie") == (
        "Diese WKN gehört schon zu „Beispiel-Aktie“."
    )


def test_duplicate_isin_message_names_the_other_security() -> None:
    assert DUPLICATE_ISIN.format(name="Beispiel-Aktie") == (
        "Diese ISIN gehört schon zu „Beispiel-Aktie“."
    )


def test_valid_sale_is_a_sell_of_the_security(sale_form: SaleFormFactory, today: date) -> None:
    assert validate_sale(sale_form(), 7, today) == Trade(
        None,
        7,
        TradeKind.SELL,
        date(2025, 10, 1),
        12,
        Decimal("140.00"),
        Decimal("2.00"),
        "Xetra",
        "Teilverkauf",
    )


def test_sale_without_costs_venue_and_note_is_valid(
    sale_form: SaleFormFactory, today: date
) -> None:
    sale = validate_sale(sale_form(date="01.10.2025", costs="", venue=" ", note=""), 7, today)

    assert isinstance(sale, Trade)
    assert sale.date == date(2025, 10, 1)
    assert (sale.costs, sale.venue, sale.note) == (Decimal(0), None, None)


@pytest.mark.parametrize(
    ("field", "text", "message"),
    [
        ("date", "2026-12-09", "Das Datum darf nicht in der Zukunft liegen."),
        ("date", "", "Bitte ein gültiges Datum angeben."),
        ("quantity", "1,5", "Nur ganze Stück sind erlaubt."),
        ("quantity", "0", "Die Stückzahl muss größer als 0 sein."),
        ("quantity", "-3", "Die Stückzahl muss größer als 0 sein."),
        ("price", "0", "Der Verkaufskurs muss größer als 0 sein."),
        ("price", "-140", "Der Verkaufskurs muss größer als 0 sein."),
        ("price", "", "Bitte einen Verkaufskurs angeben."),
        ("price", "abc", "Bitte einen Betrag angeben, etwa 100,00."),
        ("costs", "\N{MINUS SIGN}1,00", "Die Kosten dürfen nicht negativ sein."),
    ],
)
def test_invalid_sale_field_is_named_with_its_reason(
    sale_form: SaleFormFactory, today: date, field: str, text: str, message: str
) -> None:
    assert validate_sale(sale_form(**{field: text}), 7, today) == [FieldError(field, message)]


def test_every_invalid_sale_field_is_reported_at_once(
    sale_form: SaleFormFactory, today: date
) -> None:
    errors = validate_sale(
        sale_form(date="01.01.2030", quantity="0", price="0", costs="-1"), 7, today
    )

    assert isinstance(errors, list)
    assert {e.field for e in errors} == {"date", "quantity", "price", "costs"}


def _sale(day: date, quantity: int, id_: int | None) -> Trade:
    return Trade(id_, 1, TradeKind.SELL, day, quantity, Decimal(140), Decimal(0), None, None)


def test_uncovered_new_sale_names_the_stock_on_its_date() -> None:
    new_sale = _sale(date(2025, 3, 1), 12, None)

    assert uncovered_error(Uncovered(new_sale, 10), new_sale) == FieldError(
        "quantity", "Am 01.03.2025 sind nur 10 Stück im Bestand."
    )


def test_uncovered_later_sale_is_named_with_date_and_quantity() -> None:
    new_sale = _sale(date(2025, 9, 1), 5, None)
    later = _sale(date(2025, 10, 1), 12, 3)

    assert uncovered_error(Uncovered(later, 10), new_sale) == FieldError(
        "quantity", "Danach wäre der Verkauf vom 01.10.2025 über 12 Stück nicht mehr gedeckt."
    )


def test_uncovered_sale_without_a_new_sale_names_the_sale() -> None:
    later = _sale(date(2025, 10, 1), 12, 3)

    error = uncovered_error(Uncovered(later, 3), None)

    assert (
        error.message == "Danach wäre der Verkauf vom 01.10.2025 über 12 Stück nicht mehr gedeckt."
    )


@pytest.mark.parametrize(
    ("form", "expected"),
    [
        (
            DividendForm("2025-06-15", "8,50", " Halbjahr "),
            Dividend(None, 7, date(2025, 6, 15), Decimal("8.50"), "Halbjahr"),
        ),
        (
            DividendForm("15.12.2025", "2.10", ""),
            Dividend(None, 7, date(2025, 12, 15), Decimal("2.10"), None),
        ),
    ],
)
def test_valid_dividend_is_read_with_its_security(
    today: date, form: DividendForm, expected: Dividend
) -> None:
    assert validate_dividend(form, 7, None, today) == expected


def test_corrected_dividend_keeps_its_id(today: date) -> None:
    result = validate_dividend(DividendForm("2025-12-15", "3,10", ""), 7, 2, today)

    assert isinstance(result, Dividend)
    assert result.id == 2


def test_dividend_on_a_day_without_stock_is_valid(today: date) -> None:
    # The stock is not checked: ex-date and pay date lie apart (AC-7).
    result = validate_dividend(DividendForm("1999-01-04", "1,00", ""), 7, None, today)

    assert isinstance(result, Dividend)


@pytest.mark.parametrize(
    ("field", "text", "message"),
    [
        ("date", "01.01.2030", "Das Datum darf nicht in der Zukunft liegen."),
        ("date", "", "Bitte ein gültiges Datum angeben."),
        ("amount", "0", "Der Betrag muss größer als 0 sein."),
        ("amount", "\N{MINUS SIGN}1,00", "Der Betrag muss größer als 0 sein."),
        ("amount", "abc", "Bitte einen Betrag angeben, etwa 100,00."),
        ("amount", "", "Bitte einen Betrag angeben."),
    ],
)
def test_invalid_dividend_field_is_named_with_its_reason(
    today: date, field: str, text: str, message: str
) -> None:
    form = DividendForm(**({"date": "2025-06-15", "amount": "8,50", "note": ""} | {field: text}))

    assert validate_dividend(form, 7, None, today) == [FieldError(field, message)]


def test_every_invalid_dividend_field_is_reported_at_once(today: date) -> None:
    errors = validate_dividend(DividendForm("01.01.2030", "0", ""), 7, None, today)

    assert errors == [
        FieldError("date", "Das Datum darf nicht in der Zukunft liegen."),
        FieldError("amount", "Der Betrag muss größer als 0 sein."),
    ]


def test_cost_hint_names_share_and_volume_of_an_expensive_order() -> None:
    hint = cost_hint("1", "16,40", "12,40")

    assert hint is not None
    assert hint.volume == Decimal("16.40")
    assert hint.share == Decimal("12.40") / Decimal("16.40")
    assert pct(hint.share) == "75,61"


def test_cost_hint_is_none_below_two_percent() -> None:
    assert cost_hint("100", "18,00", "12,40") is None


def test_cost_hint_starts_at_exactly_two_percent() -> None:
    assert cost_hint("10", "62,00", "12,40") == CostHint(Decimal("0.02"), Decimal("620.00"))


@pytest.mark.parametrize(
    ("quantity", "price", "costs"),
    [
        ("", "16,40", "12,40"),
        ("1", "", "12,40"),
        ("1", "16,40", ""),
        ("abc", "16,40", "12,40"),
        ("1", "0", "12,40"),
        ("1", "16,40", "-1"),
    ],
)
def test_cost_hint_is_none_for_an_empty_or_invalid_field(
    quantity: str, price: str, costs: str
) -> None:
    assert cost_hint(quantity, price, costs) is None


def test_cost_hint_reads_the_price_as_the_form_does() -> None:
    hint = cost_hint("1", "1.000,50", "25")

    assert hint is not None
    assert hint.volume == Decimal("1000.50")
