"""Cleaning: one function per field of the data contract, and duplicate handling."""

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, fields
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from cloudnova.domain.invoice import (
    COLUMNS,
    BillingCycle,
    Currency,
    Invoice,
    PaymentMethod,
    Plan,
    Problem,
    RawRow,
    Region,
    Rejection,
    Status,
)
from cloudnova.domain.reference_data import FX_RATES, LIST_PRICES

CENT = Decimal("0.01")

_PLANS = {
    "starter": Plan.STARTER,
    "start": Plan.STARTER,
    "tier 1": Plan.STARTER,
    "pro": Plan.PRO,
    "professional": Plan.PRO,
    "tier 2": Plan.PRO,
    "enterprise": Plan.ENTERPRISE,
    "ent": Plan.ENTERPRISE,
    "tier 3": Plan.ENTERPRISE,
}
_BILLING_CYCLES = {
    "monthly": BillingCycle.MONTHLY,
    "annual": BillingCycle.ANNUAL,
    "annually": BillingCycle.ANNUAL,
    "yearly": BillingCycle.ANNUAL,
}
_STATUSES = {
    "paid": Status.PAID,
    "complete": Status.PAID,
    "completed": Status.PAID,
    "success": Status.PAID,
    "pending": Status.PENDING,
    "in_review": Status.PENDING,
    "awaiting": Status.PENDING,
    "failed": Status.FAILED,
    "declined": Status.FAILED,
    "error": Status.FAILED,
    "refunded": Status.REFUNDED,
    "refund": Status.REFUNDED,
    "charged_back": Status.REFUNDED,
    "void": Status.VOID,
    "cancelled": Status.VOID,
    "canceled": Status.VOID,
}
_PAYMENT_METHODS = {
    "credit_card": PaymentMethod.CREDIT_CARD,
    "credit card": PaymentMethod.CREDIT_CARD,
    "ach": PaymentMethod.ACH,
    "wire": PaymentMethod.WIRE,
    "wire transfer": PaymentMethod.WIRE,
    "invoice": PaymentMethod.INVOICE,
}
_CHURNED = {
    "true": True,
    "TRUE": True,
    "Yes": True,
    "1": True,
    "Y": True,
    "false": False,
    "FALSE": False,
    "No": False,
    "0": False,
    "N": False,
}
_CURRENCY_SYMBOLS = {"$": Currency.USD, "€": Currency.EUR, "£": Currency.GBP}
_MONTH_NAMES = (
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
)
_MONTHS = {name: number for number, name in enumerate(_MONTH_NAMES, start=1)}

_AMOUNT = re.compile(
    r"(?P<symbol>[$€£])?(?P<sign>-)?"
    r"(?P<whole>[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?P<cents>\.[0-9]{2})?"
    r"(?: (?P<code>USD|EUR|GBP))?",
    re.ASCII,
)
_WHOLE_NUMBER = re.compile(r"[0-9]+", re.ASCII)
_PERCENT = re.compile(r"[0-9]+(?:\.[0-9]+)?", re.ASCII)
_YEAR_FIRST = re.compile(r"([0-9]{4})([-/])([0-9]{2})\2([0-9]{2})", re.ASCII)
_MONTH_NAME = re.compile(r"([A-Za-z]{3}) ([0-9]{1,2}) ([0-9]{4})", re.ASCII)
_MONTH_FIRST = re.compile(r"([0-9]{2})/([0-9]{2})/([0-9]{4})", re.ASCII)
_DAY_FIRST = re.compile(r"([0-9]{2})-([0-9]{2})-([0-9]{4})", re.ASCII)


class InvalidValue(ValueError):  # noqa: N818 (the name is the domain's API)
    """A raw value breaks its field's rule; `expected` says what is allowed."""

    def __init__(self, expected: str) -> None:
        super().__init__(expected)
        self.expected = expected


def _required(raw: str, what: str) -> str:
    text = raw.strip()
    if text == "":
        raise InvalidValue(f"a non-blank {what}")
    return text


def _lookup[T](raw: str, table: Mapping[str, T], allowed: str) -> T:
    try:
        return table[raw.strip().lower()]
    except KeyError:
        raise InvalidValue(allowed) from None


def clean_invoice_id(raw: str) -> str:
    """Keep the invoice ID as given, apart from surrounding spaces."""
    return _required(raw, "invoice ID")


def clean_account_id(raw: str) -> str:
    """Keep the account ID as given, apart from surrounding spaces."""
    return _required(raw, "account ID")


def clean_account_name(raw: str) -> str:
    """Trim the account name, which identifies the account."""
    return _required(raw, "account name")


def clean_contact_email(raw: str) -> str | None:
    """Turn `_at_` into `@`; blank is null."""
    text = raw.strip()
    return text.replace("_at_", "@") if text else None


def clean_region(raw: str) -> Region:
    """Accept the four regions."""
    try:
        return Region(raw.strip())
    except ValueError:
        raise InvalidValue("one of NA, EMEA, APAC, LATAM") from None


def clean_industry(raw: str) -> str | None:
    """Keep the industry; blank is null."""
    text = raw.strip()
    return text or None


def clean_plan(raw: str) -> Plan:
    """Map the plan spellings to starter, pro or enterprise."""
    return _lookup(raw, _PLANS, "a Starter, Pro or Enterprise spelling")


def clean_billing_cycle(raw: str) -> BillingCycle:
    """Map the billing cycle spellings to monthly or annual."""
    return _lookup(raw, _BILLING_CYCLES, "monthly, annual, annually or yearly")


def clean_seats(raw: str) -> int:
    """Accept a whole number above zero."""
    text = raw.strip()
    if _WHOLE_NUMBER.fullmatch(text) and int(text) > 0:
        return int(text)
    raise InvalidValue("a whole number above 0")


def clean_currency(raw: str) -> Currency:
    """Accept USD, EUR or GBP."""
    try:
        return Currency(raw.strip())
    except ValueError:
        raise InvalidValue("one of USD, EUR, GBP") from None


def clean_amount(raw: str, currency: str) -> Decimal:
    """Read the amount in the invoice currency, with two decimal places.

    Currency symbols, currency codes and thousands separators are removed.
    A symbol or code for another currency is rejected.
    """
    allowed = (
        "digits with an optional minus, thousands separators and two decimal "
        f"places, and a {currency} symbol before or code after"
    )
    match = _AMOUNT.fullmatch(raw.strip())
    if match is None:
        raise InvalidValue(allowed)
    symbol, code = match["symbol"], match["code"]
    if symbol and code:
        raise InvalidValue(allowed)
    if symbol and _CURRENCY_SYMBOLS[symbol] != currency:
        raise InvalidValue(allowed)
    if code and code != currency:
        raise InvalidValue(allowed)
    whole = match["whole"].replace(",", "")
    return Decimal(f"{match['sign'] or ''}{whole}{match['cents'] or '.00'}")


def clean_discount_pct(raw: str) -> Decimal:
    """Accept a percentage from 0 to 100."""
    text = raw.strip()
    if _PERCENT.fullmatch(text) and Decimal(text) <= 100:
        return Decimal(text)
    raise InvalidValue("a number from 0 to 100")


def clean_status(raw: str) -> Status:
    """Map the status spellings to the five statuses, ignoring letter case."""
    return _lookup(raw, _STATUSES, "a spelling from the briefing's status table")


def clean_payment_method(raw: str) -> PaymentMethod | None:
    """Map the payment method spellings to four values; blank is null."""
    if raw.strip() == "":
        return None
    return _lookup(raw, _PAYMENT_METHODS, "credit_card, ACH, wire, invoice or blank")


def clean_churned(raw: str) -> bool:
    """Map the true and false spellings to a boolean."""
    try:
        return _CHURNED[raw.strip()]
    except KeyError:
        raise InvalidValue("true, TRUE, Yes, 1, Y, false, FALSE, No, 0 or N") from None


def clean_csat_score(raw: str) -> int | None:
    """Accept a whole number from 1 to 5; blank is null."""
    text = raw.strip()
    if text == "":
        return None
    if _WHOLE_NUMBER.fullmatch(text) and 1 <= int(text) <= 5:
        return int(text)
    raise InvalidValue("a whole number from 1 to 5, or blank")


def clean_support_tickets(raw: str) -> int:
    """Accept a whole number, zero or more."""
    text = raw.strip()
    if _WHOLE_NUMBER.fullmatch(text):
        return int(text)
    raise InvalidValue("a whole number, 0 or more")


def clean_date(raw: str) -> date:
    """Read one of the five date formats as a calendar date.

    `YYYY-MM-DD`, `YYYY/MM/DD` and `Mon D YYYY` are unambiguous; `NN/NN/YYYY` is
    month first and `NN-NN-YYYY` is day first.
    """
    text = raw.strip()
    try:
        if match := _YEAR_FIRST.fullmatch(text):
            return date(int(match[1]), int(match[3]), int(match[4]))
        if match := _MONTH_NAME.fullmatch(text):
            return date(int(match[3]), _MONTHS[match[1].lower()], int(match[2]))
        if match := _MONTH_FIRST.fullmatch(text):
            return date(int(match[3]), int(match[1]), int(match[2]))
        if match := _DAY_FIRST.fullmatch(text):
            return date(int(match[3]), int(match[2]), int(match[1]))
    except KeyError, ValueError:
        pass
    raise InvalidValue(
        "a real date as YYYY-MM-DD, YYYY/MM/DD, Mon D YYYY, MM/DD/YYYY or DD-MM-YYYY"
    )


def _amount_usd(amount: Decimal, currency: Currency) -> Decimal:
    return (amount / FX_RATES[currency]).quantize(CENT, rounding=ROUND_HALF_UP)


def _mrr_usd(plan: Plan, seats: int, discount_pct: Decimal) -> Decimal:
    mrr = LIST_PRICES[plan] * seats * (100 - discount_pct) / 100
    return mrr.quantize(CENT, rounding=ROUND_HALF_UP)


def _recognised_usd(status: Status, amount_usd: Decimal) -> Decimal:
    if status in (Status.PAID, Status.REFUNDED):
        return amount_usd
    return Decimal("0.00")


_FIELD_RULES: dict[str, Callable[[str], object]] = {
    "invoice_id": clean_invoice_id,
    "account_id": clean_account_id,
    "account_name": clean_account_name,
    "contact_email": clean_contact_email,
    "region": clean_region,
    "industry": clean_industry,
    "plan": clean_plan,
    "billing_cycle": clean_billing_cycle,
    "seats": clean_seats,
    "currency": clean_currency,
    "discount_pct": clean_discount_pct,
    "status": clean_status,
    "payment_method": clean_payment_method,
    "signup_date": clean_date,
    "invoice_date": clean_date,
    "churned": clean_churned,
    "csat_score": clean_csat_score,
    "support_tickets": clean_support_tickets,
}


def _problems(values: Mapping[str, str]) -> tuple[Problem, ...]:
    """Every field of the row whose rule rejects its value, in column order."""
    problems: list[Problem] = []
    for name in COLUMNS:
        raw = values[name]
        try:
            if name == "amount":
                # The amount can only be checked against a currency that is valid.
                if clean_currency_or_none(values["currency"]) is not None:
                    clean_amount(raw, values["currency"].strip())
            else:
                _FIELD_RULES[name](raw)
        except InvalidValue as invalid:
            problems.append(Problem(field=name, value=raw, expected=invalid.expected))
    return tuple(problems)


def clean_currency_or_none(raw: str) -> Currency | None:
    """The currency, or null when the raw value is not one of the three."""
    try:
        return clean_currency(raw)
    except InvalidValue:
        return None


def clean_row(row: RawRow) -> Invoice | Rejection:
    """Clean one row into an invoice, or reject it naming every failing field."""
    problems = _problems(row.values)
    if problems:
        return Rejection(
            row_number=row.row_number, raw_values=row.values, problems=problems
        )
    values = row.values
    plan = clean_plan(values["plan"])
    seats = clean_seats(values["seats"])
    currency = clean_currency(values["currency"])
    amount = clean_amount(values["amount"], currency)
    discount_pct = clean_discount_pct(values["discount_pct"])
    status = clean_status(values["status"])
    amount_usd = _amount_usd(amount, currency)
    return Invoice(
        row_number=row.row_number,
        raw_values=values,
        invoice_id=clean_invoice_id(values["invoice_id"]),
        account_id=clean_account_id(values["account_id"]),
        account_name=clean_account_name(values["account_name"]),
        contact_email=clean_contact_email(values["contact_email"]),
        region=clean_region(values["region"]),
        industry=clean_industry(values["industry"]),
        plan=plan,
        billing_cycle=clean_billing_cycle(values["billing_cycle"]),
        seats=seats,
        currency=currency,
        amount=amount,
        discount_pct=discount_pct,
        status=status,
        payment_method=clean_payment_method(values["payment_method"]),
        signup_date=clean_date(values["signup_date"]),
        invoice_date=clean_date(values["invoice_date"]),
        churned=clean_churned(values["churned"]),
        csat_score=clean_csat_score(values["csat_score"]),
        support_tickets=clean_support_tickets(values["support_tickets"]),
        amount_usd=amount_usd,
        mrr_usd=_mrr_usd(plan, seats, discount_pct),
        recognised_usd=_recognised_usd(status, amount_usd),
    )


@dataclass(frozen=True, slots=True)
class Conflict:
    """Two versions of an invoice that disagree on status; the non-paid one is kept."""

    invoice_id: str
    kept_status: str
    dropped_status: str


@dataclass(frozen=True, slots=True)
class CleaningResult:
    """What cleaning the export produced, and the counts the ingest summary needs."""

    invoices: tuple[Invoice, ...]
    rejections: tuple[Rejection, ...]
    conflicts: tuple[Conflict, ...]
    rows_read: int
    exact_copies_dropped: int
    identical_after_cleaning_dropped: int


_NOT_A_VERSION_FIELD = frozenset(
    {"row_number", "raw_values", "status", "recognised_usd"}
)


def _version(invoice: Invoice) -> tuple[object, ...]:
    """The cleaned values of an invoice other than its status and where it came from."""
    return tuple(
        getattr(invoice, field.name)
        for field in fields(invoice)
        if field.name not in _NOT_A_VERSION_FIELD
    )


def _sign_problem(invoice: Invoice) -> Problem | None:
    """A refund must be negative, and any other invoice must not be."""
    if invoice.status is Status.REFUNDED:
        if invoice.amount >= 0:
            return Problem(
                field="amount",
                value=invoice.raw_values["amount"],
                expected="a negative amount, because the status is refunded",
            )
    elif invoice.amount < 0:
        return Problem(
            field="amount",
            value=invoice.raw_values["amount"],
            expected="an amount of 0 or more, because the status is not refunded",
        )
    return None


@dataclass(slots=True)
class _Tally:
    """Everything the duplicate handling produces, before the final sort."""

    invoices: list[Invoice]
    rejections: list[Rejection]
    conflicts: list[Conflict]
    identical_dropped: int = 0


def _reject_versions(versions: list[Invoice], tally: _Tally) -> None:
    for invoice in versions:
        problem = Problem(
            field="invoice_id",
            value=invoice.invoice_id,
            expected=(
                "one version, or two versions that differ only in status, one "
                "of them paid"
            ),
        )
        tally.rejections.append(
            Rejection(
                row_number=invoice.row_number,
                raw_values=invoice.raw_values,
                problems=(problem,),
            )
        )


def _resolve(versions: list[Invoice], tally: _Tally) -> None:
    """Decide which of the cleaned rows sharing one invoice ID represents it."""
    by_status: dict[Status, list[Invoice]] = {}
    for invoice in versions:
        by_status.setdefault(invoice.status, []).append(invoice)
    if len({_version(invoice) for invoice in versions}) > 1 or len(by_status) > 2:
        _reject_versions(versions, tally)
        return
    if len(by_status) == 1:
        tally.invoices.append(versions[0])
        tally.identical_dropped += len(versions) - 1
        return
    paid = by_status.pop(Status.PAID, None)
    if paid is None:
        _reject_versions(versions, tally)
        return
    (kept,) = by_status.values()
    tally.invoices.append(kept[0])
    tally.conflicts.append(
        Conflict(
            invoice_id=kept[0].invoice_id,
            kept_status=kept[0].status,
            dropped_status=Status.PAID,
        )
    )
    tally.identical_dropped += len(kept) - 1 + len(paid) - 1


def clean_rows(rows: Iterable[RawRow]) -> CleaningResult:
    """Clean every row, then drop duplicates and resolve status conflicts.

    Exact copies (all 19 raw values equal) are dropped first. Rows that clean to the
    same invoice are dropped but one. Two versions that differ only in status, one of
    them paid, resolve to the non-paid version; any other disagreement rejects every
    version. The sign of each surviving invoice's amount is checked last.
    """
    rows_read = 0
    seen: set[tuple[str, ...]] = set()
    exact_copies = 0
    tally = _Tally(invoices=[], rejections=[], conflicts=[])
    by_invoice_id: dict[str, list[Invoice]] = {}
    for row in rows:
        rows_read += 1
        key = tuple(row.values[name] for name in COLUMNS)
        if key in seen:
            exact_copies += 1
            continue
        seen.add(key)
        cleaned = clean_row(row)
        if isinstance(cleaned, Rejection):
            tally.rejections.append(cleaned)
        else:
            by_invoice_id.setdefault(cleaned.invoice_id, []).append(cleaned)
    for versions in by_invoice_id.values():
        _resolve(versions, tally)
    invoices: list[Invoice] = []
    for invoice in tally.invoices:
        problem = _sign_problem(invoice)
        if problem is None:
            invoices.append(invoice)
        else:
            tally.rejections.append(
                Rejection(
                    row_number=invoice.row_number,
                    raw_values=invoice.raw_values,
                    problems=(problem,),
                )
            )
    return CleaningResult(
        invoices=tuple(sorted(invoices, key=lambda invoice: invoice.row_number)),
        rejections=tuple(sorted(tally.rejections, key=lambda r: r.row_number)),
        conflicts=tuple(tally.conflicts),
        rows_read=rows_read,
        exact_copies_dropped=exact_copies,
        identical_after_cleaning_dropped=tally.identical_dropped,
    )
