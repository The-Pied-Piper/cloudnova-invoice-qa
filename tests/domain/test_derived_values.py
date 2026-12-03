"""`amount_usd`, `mrr_usd` and `recognised_usd` on a cleaned invoice."""

from decimal import Decimal
from typing import Protocol

import pytest

from cloudnova.domain.cleaning import clean_row
from cloudnova.domain.invoice import Invoice, RawRow


class RowFactory(Protocol):
    """Builds a raw row: row 1 of the export with the named columns replaced."""

    def __call__(self, row_number: int = 1, **overrides: str) -> RawRow: ...


def cleaned(row: RawRow) -> Invoice:
    result = clean_row(row)
    assert isinstance(result, Invoice), f"rejected: {result}"
    return result


def test_eur_amount_is_divided_by_the_rate(raw_row: RowFactory) -> None:
    invoice = cleaned(raw_row(currency="EUR", amount="52920.00"))

    assert invoice.amount_usd == Decimal("49000.00")
    assert str(invoice.amount_usd) == "49000.00"


def test_usd_amount_is_divided_by_one(raw_row: RowFactory) -> None:
    invoice = cleaned(raw_row(currency="USD", amount="$4,900.00"))

    assert str(invoice.amount_usd) == "4900.00"


def test_gbp_amount_is_divided_by_the_rate(raw_row: RowFactory) -> None:
    invoice = cleaned(raw_row(currency="GBP", amount="1270.00"))

    assert str(invoice.amount_usd) == "1000.00"


def test_amount_usd_is_rounded_to_the_cent_when_derived(raw_row: RowFactory) -> None:
    # INV-101502: 31432 GBP / 1.27 = 24,749.6063...
    invoice = cleaned(raw_row(currency="GBP", amount="31432"))

    assert str(invoice.amount_usd) == "24749.61"


def test_amount_usd_keeps_the_sign_of_a_refund(raw_row: RowFactory) -> None:
    invoice = cleaned(raw_row(currency="USD", amount="$-4,900.00", status="refunded"))

    assert str(invoice.amount_usd) == "-4900.00"


def test_the_amount_is_kept_in_the_invoice_currency(raw_row: RowFactory) -> None:
    invoice = cleaned(raw_row(currency="EUR", amount="€529.20"))

    assert str(invoice.amount) == "529.20"
    assert invoice.currency == "EUR"


@pytest.mark.parametrize(
    ("plan", "seats", "discount", "expected"),
    [
        ("Starter", "100", "0", "4900.00"),
        ("Pro", "10", "0", "990.00"),
        ("Enterprise", "10", "0", "2990.00"),
        ("Pro", "10", "20", "792.00"),
        ("Enterprise", "5", "25", "1121.25"),
    ],
)
def test_mrr_is_list_price_times_seats_times_one_minus_discount(
    raw_row: RowFactory, plan: str, seats: str, discount: str, expected: str
) -> None:
    invoice = cleaned(raw_row(plan=plan, seats=seats, discount_pct=discount))

    assert str(invoice.mrr_usd) == expected


@pytest.mark.parametrize("currency", ["USD", "EUR", "GBP"])
@pytest.mark.parametrize("cycle", ["monthly", "annual"])
@pytest.mark.parametrize("amount", ["1.00", "123456.00"])
def test_mrr_ignores_the_amount_the_currency_and_the_cycle(
    raw_row: RowFactory, currency: str, cycle: str, amount: str
) -> None:
    invoice = cleaned(
        raw_row(
            plan="Starter",
            seats="100",
            discount_pct="0",
            currency=currency,
            billing_cycle=cycle,
            amount=amount,
        )
    )

    assert str(invoice.mrr_usd) == "4900.00"


def test_mrr_rounds_half_up_when_a_discount_gives_more_than_two_places(
    raw_row: RowFactory,
) -> None:
    # 99 x 1 x (1 - 12.5/100) = 86.625; half-up gives 86.63, half-even 86.62.
    invoice = cleaned(
        raw_row(plan="Pro", seats="1", discount_pct="12.5", status="paid")
    )

    assert str(invoice.mrr_usd) == "86.63"


@pytest.mark.parametrize("status", ["paid", "Complete", "refunded", "REFUND"])
def test_recognised_equals_amount_usd_for_paid_and_refunded(
    raw_row: RowFactory, status: str
) -> None:
    sign = "-" if status.lower().startswith("ref") else ""
    invoice = cleaned(raw_row(currency="GBP", amount=f"{sign}31432", status=status))

    assert invoice.recognised_usd == invoice.amount_usd
    assert invoice.recognised_usd != 0


@pytest.mark.parametrize("status", ["pending", "awaiting", "failed", "void"])
def test_recognised_is_zero_for_every_other_status(
    raw_row: RowFactory, status: str
) -> None:
    invoice = cleaned(raw_row(status=status))

    assert str(invoice.recognised_usd) == "0.00"


def test_a_refund_nets_against_revenue(raw_row: RowFactory) -> None:
    paid = cleaned(raw_row(status="paid", amount="$4,900.00", currency="USD"))
    refund = cleaned(
        raw_row(
            row_number=2,
            invoice_id="INV-2",
            status="refunded",
            amount="$-4,900.00",
            currency="USD",
        )
    )

    assert paid.recognised_usd + refund.recognised_usd == 0


def test_no_derived_value_is_a_float(raw_row: RowFactory) -> None:
    invoice = cleaned(raw_row())

    for value in (
        invoice.amount,
        invoice.amount_usd,
        invoice.recognised_usd,
        invoice.mrr_usd,
        invoice.discount_pct,
    ):
        assert isinstance(value, Decimal)
