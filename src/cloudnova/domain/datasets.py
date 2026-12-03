"""The two kinds of record the calculation tools work over: invoices and accounts."""

from decimal import Decimal

from cloudnova.domain.accounts import Account
from cloudnova.domain.calculation import Column, Dataset
from cloudnova.domain.invoice import (
    BillingCycle,
    Currency,
    Invoice,
    PaymentMethod,
    Plan,
    Region,
    Status,
)

INVOICES = Dataset[Invoice](
    name="invoices",
    columns={
        "status": Column("status", lambda i: i.status, str, True, tuple(Status)),
        "invoice_year": Column("invoice_year", lambda i: i.invoice_date.year, int),
        "region": Column("region", lambda i: i.region, str, False, tuple(Region)),
        "plan": Column("plan", lambda i: i.plan, str, False, tuple(Plan)),
        "billing_cycle": Column(
            "billing_cycle", lambda i: i.billing_cycle, str, False, tuple(BillingCycle)
        ),
        "currency": Column(
            "currency", lambda i: i.currency, str, False, tuple(Currency)
        ),
        "payment_method": Column(
            "payment_method",
            lambda i: i.payment_method,
            str,
            False,
            tuple(PaymentMethod),
        ),
        "account_name": Column(
            "account_name",
            lambda i: i.account_name,
            str,
            True,
            case_insensitive=True,
        ),
    },
    fields={
        "amount_usd": lambda i: i.amount_usd,
        "recognised_usd": lambda i: i.recognised_usd,
        "mrr_usd": lambda i: i.mrr_usd,
        "seats": lambda i: Decimal(i.seats),
    },
    invoice_id=lambda i: i.invoice_id,
)

ACCOUNTS = Dataset[Account](
    name="accounts",
    columns={
        "account_name": Column(
            "account_name",
            lambda a: a.account_name,
            str,
            True,
            case_insensitive=True,
        ),
        "region": Column("region", lambda a: a.region, str, False, tuple(Region)),
        "plan": Column("plan", lambda a: a.plan, str, False, tuple(Plan)),
        "churned": Column("churned", lambda a: a.churned, bool, False, (True, False)),
        "low_csat": Column(
            "low_csat", lambda a: a.low_csat, bool, False, (True, False)
        ),
    },
    fields={"mrr_usd": lambda a: a.mrr_usd},
    invoice_id=lambda a: a.latest_invoice_id,
)
