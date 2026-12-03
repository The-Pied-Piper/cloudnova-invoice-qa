"""The sentence each invoice becomes for embedding: one fixed template."""

from datetime import date

from cloudnova.domain.invoice import Currency, Invoice

MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def _day(value: date) -> str:
    return f"{value.day} {MONTH_NAMES[value.month - 1]} {value.year}"


def invoice_sentence(invoice: Invoice) -> str:
    """Render the invoice as one sentence; parts with no value are left out.

    The contact email, account ID, signup date, churn flag, CSAT score, support
    tickets, MRR and recognised amount are left out: they are numbers and flags
    that add little meaning to a text search.
    """
    place = invoice.region.value
    if invoice.industry is not None:
        place = f"{place}, {invoice.industry}"
    parts = [
        f"{invoice.plan.value.capitalize()} plan",
        f"{invoice.billing_cycle.value} billing",
        f"{invoice.seats} seats",
    ]
    if invoice.discount_pct != 0:
        parts.append(f"{invoice.discount_pct.normalize():f}% discount")
    amount = f"{invoice.currency.value} {invoice.amount:,.2f}"
    if invoice.currency is not Currency.USD:
        amount = f"{amount} (USD {invoice.amount_usd:,.2f})"
    parts.append(amount)
    parts.append(f"status {invoice.status.value}")
    parts.append(f"dated {_day(invoice.invoice_date)}")
    if invoice.payment_method is not None:
        method = invoice.payment_method.value.replace("_", " ")
        parts.append(f"payment method {method}")
    return (
        f"Invoice {invoice.invoice_id} for {invoice.account_name} ({place}): "
        f"{', '.join(parts)}."
    )
