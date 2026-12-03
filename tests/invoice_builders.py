"""Cleaned invoices for the calculation tests, built through the real cleaning."""

from conftest import RowFactory

from cloudnova.domain.cleaning import clean_row
from cloudnova.domain.invoice import Invoice

DEFAULTS = {
    "status": "paid",
    "currency": "USD",
    "amount": "$100.00",
    "plan": "Pro",
    "seats": "10",
    "discount_pct": "0",
    "region": "NA",
    "billing_cycle": "monthly",
    "payment_method": "wire",
    "invoice_date": "01/15/2026",
    "churned": "N",
    "csat_score": "3",
}


def build_invoice(
    raw_row: RowFactory, number: int, account_name: str, **overrides: str
) -> Invoice:
    """Invoice `INV-1000nn` of the named account: a paid $100.00 Pro invoice of 10
    seats in NA on 01/15/2026 by wire, not churned, CSAT 3, with the named raw
    columns replaced."""
    row = raw_row(
        row_number=number,
        invoice_id=f"INV-{100000 + number}",
        account_name=account_name,
        **{**DEFAULTS, **overrides},
    )
    invoice = clean_row(row)
    assert isinstance(invoice, Invoice), f"rejected: {invoice}"
    return invoice
