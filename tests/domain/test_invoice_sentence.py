"""The sentence each invoice becomes for embedding: one fixed template."""

from conftest import RowFactory

from cloudnova.domain.cleaning import clean_row
from cloudnova.domain.invoice import Invoice, RawRow
from cloudnova.domain.sentence import invoice_sentence


def sentence(raw_row: RowFactory, **overrides: str) -> str:
    invoice = clean_row(RawRow(row_number=1, values={**raw_row().values, **overrides}))
    assert isinstance(invoice, Invoice)
    return invoice_sentence(invoice)


def test_row_1_of_the_export(raw_row: RowFactory) -> None:
    assert sentence(raw_row) == (
        "Invoice INV-104380 for Initech Corp (LATAM, Education): Starter plan, "
        "annual billing, 100 seats, EUR 52,920.00 (USD 49,000.00), status pending, "
        "dated 16 January 2026."
    )


def test_a_usd_invoice_shows_one_amount(raw_row: RowFactory) -> None:
    text = sentence(raw_row, currency="USD", amount="$4,900.00")

    assert "100 seats, USD 4,900.00, status pending" in text
    assert "(USD" not in text


def test_a_discount_is_shown_after_the_seats(raw_row: RowFactory) -> None:
    text = sentence(raw_row, discount_pct="10")

    assert "100 seats, 10% discount, EUR 52,920.00" in text


def test_a_zero_discount_is_left_out(raw_row: RowFactory) -> None:
    assert "discount" not in sentence(raw_row, discount_pct="0")


def test_a_payment_method_ends_the_sentence(raw_row: RowFactory) -> None:
    text = sentence(raw_row, payment_method="wire")

    assert text.endswith("dated 16 January 2026, payment method wire.")


def test_no_payment_method_is_left_out(raw_row: RowFactory) -> None:
    assert "payment method" not in sentence(raw_row, payment_method="")


def test_no_industry_is_left_out_of_the_brackets(raw_row: RowFactory) -> None:
    text = sentence(raw_row, industry="")

    assert text.startswith("Invoice INV-104380 for Initech Corp (LATAM): Starter plan")


def test_every_part_at_once(raw_row: RowFactory) -> None:
    text = sentence(
        raw_row,
        invoice_id="INV-100001",
        account_name="Globex",
        region="EMEA",
        industry="Retail",
        plan="enterprise",
        billing_cycle="monthly",
        seats="5",
        currency="GBP",
        amount="1000.00",
        discount_pct="12.5",
        status="void",
        payment_method="wire",
        invoice_date="12/31/2025",
    )

    assert text.startswith(
        "Invoice INV-100001 for Globex (EMEA, Retail): Enterprise plan, "
        "monthly billing, 5 seats, 12.5% discount, GBP 1,000.00 (USD "
    )
    assert text.endswith("), status void, dated 31 December 2025, payment method wire.")


def test_what_the_ticket_leaves_out_is_left_out(raw_row: RowFactory) -> None:
    text = sentence(raw_row, csat_score="4", support_tickets="3", churned="Y")

    for left_out in ("billing@initech.com", "ACC-8389", "2023", "csat", "ticket"):
        assert left_out not in text
