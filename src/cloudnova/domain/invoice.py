"""The invoice types: a raw export row, a cleaned invoice and a rejected row."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

COLUMNS = (
    "invoice_id",
    "account_id",
    "account_name",
    "contact_email",
    "region",
    "industry",
    "plan",
    "billing_cycle",
    "seats",
    "currency",
    "amount",
    "discount_pct",
    "status",
    "payment_method",
    "signup_date",
    "invoice_date",
    "churned",
    "csat_score",
    "support_tickets",
)


class Region(StrEnum):
    """A sales region."""

    NA = "NA"
    EMEA = "EMEA"
    APAC = "APAC"
    LATAM = "LATAM"


class Plan(StrEnum):
    """A subscription plan."""

    STARTER = "starter"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class BillingCycle(StrEnum):
    """How often an invoice is billed."""

    MONTHLY = "monthly"
    ANNUAL = "annual"


class Currency(StrEnum):
    """The currency an invoice is billed in."""

    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"


class Status(StrEnum):
    """Where an invoice stands."""

    PAID = "paid"
    PENDING = "pending"
    FAILED = "failed"
    REFUNDED = "refunded"
    VOID = "void"


class PaymentMethod(StrEnum):
    """How an invoice is paid."""

    CREDIT_CARD = "credit_card"
    ACH = "ach"
    WIRE = "wire"
    INVOICE = "invoice"


@dataclass(frozen=True, slots=True)
class RawRow:
    """One data row of the export: its number and its 19 values as text."""

    row_number: int
    values: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class Invoice:
    """A cleaned invoice, with the row it came from and its derived values."""

    row_number: int
    raw_values: Mapping[str, str]
    invoice_id: str
    account_id: str
    account_name: str
    contact_email: str | None
    region: Region
    industry: str | None
    plan: Plan
    billing_cycle: BillingCycle
    seats: int
    currency: Currency
    amount: Decimal
    discount_pct: Decimal
    status: Status
    payment_method: PaymentMethod | None
    signup_date: date
    invoice_date: date
    churned: bool
    csat_score: int | None
    support_tickets: int
    amount_usd: Decimal
    mrr_usd: Decimal
    recognised_usd: Decimal


@dataclass(frozen=True, slots=True)
class Problem:
    """One field of a rejected row: its raw value and what is allowed."""

    field: str
    value: str
    expected: str


@dataclass(frozen=True, slots=True)
class Rejection:
    """A row that could not be cleaned, with every reason."""

    row_number: int
    raw_values: Mapping[str, str]
    problems: tuple[Problem, ...]
