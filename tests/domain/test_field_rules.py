"""One cleaning function per field of the data contract, row by row.

Each function takes the raw text and returns the clean value, or raises
`InvalidValue` (a `ValueError`) whose `expected` says what is allowed.
"""

from collections.abc import Callable
from datetime import date
from decimal import Decimal

import pytest

from cloudnova.domain.cleaning import (
    InvalidValue,
    clean_account_id,
    clean_account_name,
    clean_amount,
    clean_billing_cycle,
    clean_churned,
    clean_contact_email,
    clean_csat_score,
    clean_currency,
    clean_date,
    clean_discount_pct,
    clean_industry,
    clean_invoice_id,
    clean_payment_method,
    clean_plan,
    clean_region,
    clean_seats,
    clean_status,
    clean_support_tickets,
)

STARTER = ["Starter", "starter", " Starter ", "STARTER", "Start", "Tier 1"]
PRO = ["Pro", "pro", "PRO", "Pro ", "Professional", "Tier 2"]
ENTERPRISE = ["Enterprise", "enterprise", "enterprise ", "Enterprise ", "ENT", "Tier 3"]

STATUS_TABLE = {
    "paid": ["Paid", "PAID", "Complete", "completed", "success"],
    "pending": ["Pending", "PENDING", "in_review", "awaiting"],
    "failed": ["Failed", "declined", "error"],
    "refunded": ["Refunded", "REFUND", "charged_back"],
    "void": ["Void", "cancelled", "canceled"],
}
STATUS_CASES = [
    (raw, canonical) for canonical, raws in STATUS_TABLE.items() for raw in raws
]

PAYMENT_CASES = [
    ("credit_card", "credit_card"),
    ("Credit Card", "credit_card"),
    ("ACH", "ach"),
    ("ach", "ach"),
    ("wire", "wire"),
    ("Wire Transfer", "wire"),
    ("invoice", "invoice"),
]

IdentifierRule = Callable[[str], str]


def test_invalid_value_is_a_value_error_that_says_what_is_allowed() -> None:
    with pytest.raises(InvalidValue) as raised:
        clean_region("ANZ")

    assert isinstance(raised.value, ValueError)
    assert raised.value.expected != ""


def test_invoice_id_is_kept_as_given() -> None:
    assert clean_invoice_id("INV-104380") == "INV-104380"


def test_account_id_is_kept_as_given() -> None:
    assert clean_account_id("ACC-8389") == "ACC-8389"


def test_account_name_is_trimmed() -> None:
    assert clean_account_name("  Initech Corp ") == "Initech Corp"


@pytest.mark.parametrize(
    "rule", [clean_invoice_id, clean_account_id, clean_account_name]
)
@pytest.mark.parametrize("blank", ["", "   "])
def test_a_blank_identifier_is_rejected(rule: IdentifierRule, blank: str) -> None:
    with pytest.raises(InvalidValue):
        rule(blank)


def test_contact_email_keeps_a_normal_address() -> None:
    assert clean_contact_email("billing@initech.com") == "billing@initech.com"


def test_contact_email_turns_at_into_an_at_sign() -> None:
    assert clean_contact_email("billing_at_massive.com") == "billing@massive.com"


def test_contact_email_blank_is_null() -> None:
    assert clean_contact_email("") is None


def test_contact_email_accepts_any_other_text() -> None:
    assert clean_contact_email("not an address") == "not an address"


@pytest.mark.parametrize("region", ["NA", "EMEA", "APAC", "LATAM"])
def test_region_accepts_the_four_regions(region: str) -> None:
    assert clean_region(region) == region


@pytest.mark.parametrize("region", ["ANZ", "", "North America"])
def test_region_outside_the_four_is_rejected(region: str) -> None:
    with pytest.raises(InvalidValue):
        clean_region(region)


def test_industry_keeps_text_and_blank_is_null() -> None:
    assert clean_industry("Retail") == "Retail"
    assert clean_industry("") is None


@pytest.mark.parametrize("raw", STARTER)
def test_plan_starter_forms(raw: str) -> None:
    assert clean_plan(raw) == "starter"


@pytest.mark.parametrize("raw", PRO)
def test_plan_pro_forms(raw: str) -> None:
    assert clean_plan(raw) == "pro"


@pytest.mark.parametrize("raw", ENTERPRISE)
def test_plan_enterprise_forms(raw: str) -> None:
    assert clean_plan(raw) == "enterprise"


@pytest.mark.parametrize("raw", ["Gold", "Tier 4", "", "Premium"])
def test_plan_outside_the_groups_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_plan(raw)


@pytest.mark.parametrize("raw", ["monthly", "Monthly"])
def test_billing_cycle_monthly_forms(raw: str) -> None:
    assert clean_billing_cycle(raw) == "monthly"


@pytest.mark.parametrize("raw", ["annual", "Annual", "annually", "yearly"])
def test_billing_cycle_annual_forms(raw: str) -> None:
    assert clean_billing_cycle(raw) == "annual"


@pytest.mark.parametrize("raw", ["weekly", "", "quarterly"])
def test_billing_cycle_unknown_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_billing_cycle(raw)


@pytest.mark.parametrize(("raw", "expected"), [("100", 100), ("1", 1), ("25", 25)])
def test_seats_whole_number(raw: str, expected: int) -> None:
    assert clean_seats(raw) == expected


@pytest.mark.parametrize("raw", ["0", "-5", "10.5", "abc", ""])
def test_seats_not_a_positive_whole_number_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_seats(raw)


@pytest.mark.parametrize("currency", ["USD", "EUR", "GBP"])
def test_currency_accepts_the_three(currency: str) -> None:
    assert clean_currency(currency) == currency


@pytest.mark.parametrize("currency", ["JPY", "", "$"])
def test_currency_outside_the_three_is_rejected(currency: str) -> None:
    with pytest.raises(InvalidValue):
        clean_currency(currency)


@pytest.mark.parametrize(
    ("raw", "currency", "expected"),
    [
        ("52920.00", "EUR", "52920.00"),
        ("$4,900.00", "USD", "4900.00"),
        ("31432", "GBP", "31432.00"),
        ("4,165.00 USD", "USD", "4165.00"),
        ("1,200.00 EUR", "EUR", "1200.00"),
        ("€529.20", "EUR", "529.20"),
        ("£1,200.00", "GBP", "1200.00"),
        ("$-4,900.00", "USD", "-4900.00"),
        ("-29900", "USD", "-29900.00"),
        ("-1960.00", "USD", "-1960.00"),
    ],
)
def test_amount_forms_become_a_two_place_decimal(
    raw: str, currency: str, expected: str
) -> None:
    cleaned = clean_amount(raw, currency)

    assert isinstance(cleaned, Decimal)
    assert str(cleaned) == expected


@pytest.mark.parametrize(
    ("raw", "currency"),
    [
        ("$4,900.00", "EUR"),
        ("$4,900.00", "GBP"),
        ("€529.20", "USD"),
        ("£529.20", "EUR"),
        ("4,165.00 USD", "GBP"),
        ("4,165.00 EUR", "USD"),
        ("4,165.00 GBP", "EUR"),
    ],
)
def test_amount_symbol_or_code_that_disagrees_with_the_currency_is_rejected(
    raw: str, currency: str
) -> None:
    with pytest.raises(InvalidValue):
        clean_amount(raw, currency)


@pytest.mark.parametrize(
    "raw",
    [
        "52920.5",
        "1.234",
        "($4,900.00)",
        "-$4,900.00",
        "$4,900.00 USD",
        "abc",
        "",
        "$",
    ],
)
def test_amount_in_a_form_not_in_the_export_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_amount(raw, "USD")


@pytest.mark.parametrize("raw", ["0", "10", "15", "20", "25", "100"])
def test_discount_in_range(raw: str) -> None:
    cleaned = clean_discount_pct(raw)

    assert isinstance(cleaned, Decimal)
    assert cleaned == Decimal(raw)


@pytest.mark.parametrize("raw", ["-1", "101", "abc", ""])
def test_discount_outside_zero_to_one_hundred_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_discount_pct(raw)


@pytest.mark.parametrize(("raw", "expected"), STATUS_CASES)
def test_status_maps_by_the_briefing_table(raw: str, expected: str) -> None:
    assert clean_status(raw) == expected


@pytest.mark.parametrize(("raw", "expected"), STATUS_CASES)
def test_status_ignores_letter_case(raw: str, expected: str) -> None:
    assert clean_status(raw.upper()) == expected
    assert clean_status(raw.lower()) == expected


@pytest.mark.parametrize("raw", ["unknown", "", "paidd"])
def test_status_outside_the_table_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_status(raw)


@pytest.mark.parametrize(("raw", "expected"), PAYMENT_CASES)
def test_payment_method_forms(raw: str, expected: str) -> None:
    assert clean_payment_method(raw) == expected


def test_payment_method_ignores_letter_case() -> None:
    assert clean_payment_method("WIRE") == "wire"
    assert clean_payment_method("Invoice") == "invoice"
    assert clean_payment_method("CREDIT_CARD") == "credit_card"


def test_payment_method_blank_is_null() -> None:
    assert clean_payment_method("") is None


@pytest.mark.parametrize("raw", ["bitcoin", "cash"])
def test_payment_method_unknown_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_payment_method(raw)


@pytest.mark.parametrize("raw", ["true", "TRUE", "Yes", "1", "Y"])
def test_churned_true_forms(raw: str) -> None:
    assert clean_churned(raw) is True


@pytest.mark.parametrize("raw", ["false", "FALSE", "No", "0", "N"])
def test_churned_false_forms(raw: str) -> None:
    assert clean_churned(raw) is False


@pytest.mark.parametrize("raw", ["maybe", "", "2"])
def test_churned_any_other_value_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_churned(raw)


@pytest.mark.parametrize(("raw", "expected"), [("1", 1), ("3", 3), ("5", 5)])
def test_csat_score_whole_number_from_one_to_five(raw: str, expected: int) -> None:
    assert clean_csat_score(raw) == expected


def test_csat_score_blank_is_null() -> None:
    assert clean_csat_score("") is None


@pytest.mark.parametrize("raw", ["0", "6", "3.5", "abc", "-1"])
def test_csat_score_outside_one_to_five_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_csat_score(raw)


@pytest.mark.parametrize(("raw", "expected"), [("0", 0), ("3", 3), ("12", 12)])
def test_support_tickets_whole_number(raw: str, expected: int) -> None:
    assert clean_support_tickets(raw) == expected


@pytest.mark.parametrize("raw", ["-1", "abc", "2.5", ""])
def test_support_tickets_negative_or_not_a_number_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_support_tickets(raw)


@pytest.mark.parametrize(
    "raw",
    ["2024-01-05", "2024/01/05", "Jan 5 2024", "01/05/2024", "05-01-2024"],
)
def test_the_five_date_formats_all_read_as_5_january_2024(raw: str) -> None:
    assert clean_date(raw) == date(2024, 1, 5)


def test_slash_dates_are_month_first_and_dash_dates_are_day_first() -> None:
    assert clean_date("03/04/2024") == date(2024, 3, 4)
    assert clean_date("03-04-2024") == date(2024, 4, 3)


def test_a_slash_date_with_the_day_second_above_twelve_reads_month_first() -> None:
    assert clean_date("06/23/2023") == date(2023, 6, 23)


def test_a_dash_date_with_the_day_first_above_twelve_reads_day_first() -> None:
    assert clean_date("25-07-2025") == date(2025, 7, 25)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Jan 5 2024", date(2024, 1, 5)),
        ("jan 5 2024", date(2024, 1, 5)),
        ("JAN 5 2024", date(2024, 1, 5)),
        ("Jan 05 2024", date(2024, 1, 5)),
        ("Sep 30 2023", date(2023, 9, 30)),
        ("Dec 31 2024", date(2024, 12, 31)),
    ],
)
def test_month_name_dates_use_three_letter_english_months_in_any_case(
    raw: str, expected: date
) -> None:
    assert clean_date(raw) == expected


def test_a_leap_day_is_a_real_date() -> None:
    assert clean_date("2024-02-29") == date(2024, 2, 29)


def test_a_date_in_2027_is_kept() -> None:
    assert clean_date("2027-03-14") == date(2027, 3, 14)


@pytest.mark.parametrize(
    "raw",
    [
        "02/30/2024",
        "2024-13-01",
        "2023-02-29",
        "13/01/2024",
        "05-13-2024",
        "January 5 2024",
        "5 Jan 2024",
        "2024.01.05",
        "20240105",
        "Jan 32 2024",
        "",
        "not a date",
    ],
)
def test_a_date_that_matches_no_format_or_is_not_real_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValue):
        clean_date(raw)
