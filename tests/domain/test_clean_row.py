"""A raw row becomes a cleaned invoice, or a rejection that names every bad field."""

from datetime import date
from decimal import Decimal
from typing import Protocol

import pytest

from cloudnova.domain.cleaning import clean_row
from cloudnova.domain.invoice import Invoice, Problem, RawRow, Rejection


class RowFactory(Protocol):
    """Builds a raw row: row 1 of the export with the named columns replaced."""

    def __call__(self, row_number: int = 1, **overrides: str) -> RawRow: ...


# One bad value for each field whose rule can reject.
BAD_VALUES = [
    ("invoice_id", ""),
    ("account_id", ""),
    ("account_name", "   "),
    ("region", "ANZ"),
    ("plan", "Gold"),
    ("billing_cycle", "weekly"),
    ("seats", "0"),
    ("currency", "JPY"),
    ("amount", "52920.5"),
    ("discount_pct", "101"),
    ("status", "unknown"),
    ("payment_method", "bitcoin"),
    ("signup_date", "02/30/2024"),
    ("invoice_date", "2024-13-01"),
    ("churned", "maybe"),
    ("csat_score", "6"),
    ("support_tickets", "-1"),
]


def rejected(row: RawRow) -> Rejection:
    result = clean_row(row)
    assert isinstance(result, Rejection), f"cleaned: {result}"
    return result


def test_row_one_of_the_export_cleans_to_the_worked_example(
    raw_row: RowFactory,
) -> None:
    result = clean_row(raw_row())

    assert isinstance(result, Invoice)
    assert result.row_number == 1
    assert result.invoice_id == "INV-104380"
    assert result.account_id == "ACC-8389"
    assert result.account_name == "Initech Corp"
    assert result.contact_email == "billing@initech.com"
    assert result.region == "LATAM"
    assert result.industry == "Education"
    assert result.plan == "starter"
    assert result.billing_cycle == "annual"
    assert result.seats == 100
    assert result.currency == "EUR"
    assert str(result.amount) == "52920.00"
    assert result.discount_pct == Decimal(0)
    assert result.status == "pending"
    assert result.payment_method is None
    assert result.signup_date == date(2023, 6, 23)
    assert result.invoice_date == date(2026, 1, 16)
    assert result.churned is False
    assert result.csat_score == 5
    assert result.support_tickets == 0
    assert str(result.amount_usd) == "49000.00"
    assert str(result.mrr_usd) == "4900.00"
    assert str(result.recognised_usd) == "0.00"


def test_the_invoice_keeps_its_row_number_and_raw_values(raw_row: RowFactory) -> None:
    row = raw_row(row_number=77, plan=" Starter ", amount="$4,900.00", currency="USD")

    result = clean_row(row)

    assert isinstance(result, Invoice)
    assert result.row_number == 77
    assert dict(result.raw_values) == dict(row.values)
    assert result.raw_values["plan"] == " Starter "
    assert result.raw_values["amount"] == "$4,900.00"


def test_blank_optional_fields_become_null(raw_row: RowFactory) -> None:
    result = clean_row(
        raw_row(contact_email="", industry="", payment_method="", csat_score="")
    )

    assert isinstance(result, Invoice)
    assert result.contact_email is None
    assert result.industry is None
    assert result.payment_method is None
    assert result.csat_score is None


def test_every_field_is_trimmed_before_its_rule_is_applied(
    raw_row: RowFactory,
) -> None:
    result = clean_row(
        raw_row(
            invoice_id=" INV-1 ",
            account_id=" ACC-1 ",
            account_name=" Initech Corp ",
            contact_email=" billing_at_massive.com ",
            region=" NA ",
            industry=" Retail ",
            plan=" Pro ",
            billing_cycle=" Monthly ",
            seats=" 10 ",
            currency=" USD ",
            amount=" $4,900.00 ",
            discount_pct=" 10 ",
            status=" Paid ",
            payment_method=" ACH ",
            signup_date=" 2024-01-05 ",
            invoice_date=" Jan 5 2024 ",
            churned=" Yes ",
            csat_score=" 4 ",
            support_tickets=" 2 ",
        )
    )

    assert isinstance(result, Invoice)
    assert result.invoice_id == "INV-1"
    assert result.account_id == "ACC-1"
    assert result.account_name == "Initech Corp"
    assert result.contact_email == "billing@massive.com"
    assert result.region == "NA"
    assert result.industry == "Retail"
    assert result.plan == "pro"
    assert result.billing_cycle == "monthly"
    assert result.seats == 10
    assert result.currency == "USD"
    assert str(result.amount) == "4900.00"
    assert result.discount_pct == Decimal(10)
    assert result.status == "paid"
    assert result.payment_method == "ach"
    assert result.signup_date == date(2024, 1, 5)
    assert result.invoice_date == date(2024, 1, 5)
    assert result.churned is True
    assert result.csat_score == 4
    assert result.support_tickets == 2


def test_a_date_in_2027_is_kept(raw_row: RowFactory) -> None:
    result = clean_row(raw_row(invoice_date="2027-03-14"))

    assert isinstance(result, Invoice)
    assert result.invoice_date == date(2027, 3, 14)


def test_the_dates_are_date_values_not_text(raw_row: RowFactory) -> None:
    result = clean_row(raw_row())

    assert isinstance(result, Invoice)
    assert type(result.signup_date) is date
    assert type(result.invoice_date) is date


def test_day_first_dash_date_and_month_first_slash_date_in_a_row(
    raw_row: RowFactory,
) -> None:
    result = clean_row(raw_row(signup_date="01/05/2024", invoice_date="05-01-2024"))

    assert isinstance(result, Invoice)
    assert result.signup_date == date(2024, 1, 5)
    assert result.invoice_date == date(2024, 1, 5)


@pytest.mark.parametrize(("field", "bad"), BAD_VALUES)
def test_a_row_with_a_bad_value_is_rejected_naming_the_field(
    raw_row: RowFactory, field: str, bad: str
) -> None:
    rejection = rejected(raw_row(row_number=9, **{field: bad}))

    assert rejection.row_number == 9
    assert [problem.field for problem in rejection.problems] == [field]
    assert rejection.problems[0].value == bad


def test_a_symbol_that_disagrees_with_the_currency_rejects_the_amount(
    raw_row: RowFactory,
) -> None:
    rejection = rejected(raw_row(currency="EUR", amount="$4,900.00"))

    assert [problem.field for problem in rejection.problems] == ["amount"]
    assert rejection.problems[0].value == "$4,900.00"


def test_a_rejection_keeps_the_raw_values(raw_row: RowFactory) -> None:
    row = raw_row(row_number=4, region="ANZ", plan=" Gold ")

    rejection = rejected(row)

    assert rejection.row_number == 4
    assert dict(rejection.raw_values) == dict(row.values)


def test_every_failing_field_is_recorded_not_only_the_first(
    raw_row: RowFactory,
) -> None:
    rejection = rejected(
        raw_row(region="ANZ", seats="0", status="unknown", invoice_date="2024-13-01")
    )

    by_field = {problem.field: problem for problem in rejection.problems}
    assert set(by_field) == {"region", "seats", "status", "invoice_date"}
    assert len(rejection.problems) == 4
    assert by_field["region"].value == "ANZ"
    assert by_field["seats"].value == "0"
    assert by_field["status"].value == "unknown"
    assert by_field["invoice_date"].value == "2024-13-01"
    for problem in by_field.values():
        assert isinstance(problem, Problem)
        assert problem.expected != ""
