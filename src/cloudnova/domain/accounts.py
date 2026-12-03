"""The account-state rule: an account is its most recent invoice, by date."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cloudnova.domain.invoice import Invoice, Plan, Region

LOW_CSAT_LIMIT = 2


@dataclass(frozen=True, slots=True)
class Account:
    """One account: the state it has on its most recent invoice."""

    account_name: str
    plan: Plan
    region: Region
    churned: bool
    mrr_usd: Decimal
    csat_score: int | None
    latest_invoice_id: str

    @property
    def low_csat(self) -> bool:
        """True when the CSAT is 2 or less; an account with no score is not low."""
        return self.csat_score is not None and self.csat_score <= LOW_CSAT_LIMIT


def derive_accounts(invoices: Iterable[Invoice]) -> list[Account]:
    """Derive one account per account name, sorted by name.

    The account is taken from its most recent invoice by invoice date, whatever
    that invoice's status. When two invoices share the latest date, the one with
    the higher invoice ID is used. If that invoice is flagged churned, the account
    has churned and its MRR is 0; otherwise its MRR is the invoice's. Its CSAT is
    the invoice's, and an older score is never used.
    """
    latest: dict[str, Invoice] = {}
    for invoice in invoices:
        current = latest.get(invoice.account_name)
        if current is None or _recency(invoice) > _recency(current):
            latest[invoice.account_name] = invoice
    return [_account(latest[name]) for name in sorted(latest)]


def _recency(invoice: Invoice) -> tuple[date, str]:
    return (invoice.invoice_date, invoice.invoice_id)


def _account(invoice: Invoice) -> Account:
    return Account(
        account_name=invoice.account_name,
        plan=invoice.plan,
        region=invoice.region,
        churned=invoice.churned,
        mrr_usd=Decimal(0) if invoice.churned else invoice.mrr_usd,
        csat_score=invoice.csat_score,
        latest_invoice_id=invoice.invoice_id,
    )
