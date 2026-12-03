"""Derives the expected value of every eval case from the raw export.

Date: 2026-12-03.

This script uses the standard library only and imports nothing from the
`cloudnova` package, so its figures do not depend on the code they check. It
reads `data/cloudnova_invoices.csv`, applies the rules of `specs/invoice-qa.md`
("Rules and edge cases", "Data contract") in its own code, and prints each
expected value. The values in `evals/cases.toml` are copied from its output.

Run it from the repository root: `uv run python evals/derive_expected.py`.

Assumptions:
- Cleaning follows the data contract: text trimmed, categories mapped as
  grouped, the five date formats read as the spec's table says (`NN/NN/YYYY`
  month first, `NN-NN-YYYY` day first), amounts stripped of currency symbols,
  codes and thousands separators. A row that breaks a rule stops the script
  with an error, because the profile found none; nothing is dropped silently.
- Duplicates: an exact copy of another row is dropped. Of two versions of an
  invoice ID, identical after cleaning, one is kept. Of two that differ, the
  version that is not `paid` wins; any other difference stops the script.
- `amount_usd` is the amount divided by the currency's rate (USD 1, EUR 1.08,
  GBP 1.27), rounded to the cent, half-up, for each invoice. Totals are sums of
  those rounded values.
- Recognised revenue is `amount_usd` of `paid` and `refunded` invoices
  (refunded amounts are negative); an invoice belongs to the calendar year of
  its `invoice_date`.
- MRR is list price (Starter 49, Pro 99, Enterprise 299) times seats times
  (1 - discount_pct / 100), in USD. It needs no rounding: the discounts are
  whole numbers, so the product has at most two decimal places.
- An account is an `account_name`. Its state is its most recent invoice by
  `invoice_date`, whatever its status; a tie goes to the higher invoice ID (the
  profile found none). If that invoice is flagged churned the account has
  churned and its MRR is 0. Region, plan and CSAT are those of that invoice;
  CSAT 2 or less is low; a missing score is not low.
- Averages are a total divided by a count, rounded to the cent, half-up.
- Case 7 counts, for each region, the distinct account names that have any
  invoice with that region on it, whatever the status.
- Case 5 ranks accounts by recognised revenue, largest first, ties by account
  name; an account with a negative total sorts after one with a positive total.
- Percentages are rounded to one decimal place, half-up.
"""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

EXPORT = Path(__file__).resolve().parent.parent / "data" / "cloudnova_invoices.csv"

CENT = Decimal("0.01")
TENTH = Decimal("0.1")

RATES = {"USD": Decimal(1), "EUR": Decimal("1.08"), "GBP": Decimal("1.27")}
LIST_PRICE = {"starter": Decimal(49), "pro": Decimal(99), "enterprise": Decimal(299)}
REGIONS = ("NA", "EMEA", "APAC", "LATAM")

PLANS = {
    "starter": "starter",
    "start": "starter",
    "tier 1": "starter",
    "pro": "pro",
    "professional": "pro",
    "tier 2": "pro",
    "enterprise": "enterprise",
    "ent": "enterprise",
    "tier 3": "enterprise",
}
STATUSES = {
    "paid": "paid",
    "complete": "paid",
    "completed": "paid",
    "success": "paid",
    "pending": "pending",
    "in_review": "pending",
    "awaiting": "pending",
    "failed": "failed",
    "declined": "failed",
    "error": "failed",
    "refunded": "refunded",
    "refund": "refunded",
    "charged_back": "refunded",
    "void": "void",
    "cancelled": "void",
    "canceled": "void",
}
TRUE_FLAGS = {"true", "yes", "1", "y"}
FALSE_FLAGS = {"false", "no", "0", "n"}
MONTH_NAMES = (
    *("jan", "feb", "mar", "apr", "may", "jun"),
    *("jul", "aug", "sep", "oct", "nov", "dec"),
)
MONTHS = {name: number for number, name in enumerate(MONTH_NAMES, start=1)}


@dataclass(frozen=True)
class Clean:
    """One cleaned invoice, with only the fields the cases need."""

    invoice_id: str
    account_name: str
    region: str
    plan: str
    seats: int
    currency: str
    amount_usd: Decimal
    discount_pct: Decimal
    status: str
    invoice_date: date
    churned: bool
    csat_score: int | None

    @property
    def recognised_usd(self) -> Decimal:
        return self.amount_usd if self.status in ("paid", "refunded") else Decimal(0)

    @property
    def mrr_usd(self) -> Decimal:
        return LIST_PRICE[self.plan] * self.seats * (1 - self.discount_pct / 100)


@dataclass(frozen=True)
class Account:
    """An account's current state, taken from its most recent invoice."""

    name: str
    plan: str
    region: str
    churned: bool
    mrr_usd: Decimal
    csat_score: int | None


def parse_date(text: str) -> date:
    """Read one of the five date formats of the data contract."""
    text = text.strip()
    if match := re.fullmatch(r"(\d{4})[-/](\d{2})[-/](\d{2})", text):
        year, month, day = (int(part) for part in match.groups())
    elif match := re.fullmatch(r"([A-Za-z]{3}) (\d{1,2}) (\d{4})", text):
        month, day, year = MONTHS[match[1].lower()], int(match[2]), int(match[3])
    elif match := re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", text):
        month, day, year = (int(part) for part in match.groups())
    elif match := re.fullmatch(r"(\d{2})-(\d{2})-(\d{4})", text):
        day, month, year = (int(part) for part in match.groups())
    else:
        raise ValueError(f"unreadable date {text!r}")
    return date(year, month, day)


def parse_amount(text: str, currency: str) -> Decimal:
    """The amount in its own currency; a symbol or code for another one is an error."""
    symbols = {"$": "USD", "€": "EUR", "£": "GBP"}
    cleaned = text.strip()
    for symbol, code in symbols.items():
        if symbol in cleaned:
            if code != currency:
                raise ValueError(f"{text!r} disagrees with {currency}")
            cleaned = cleaned.replace(symbol, "")
    for code in RATES:
        if code in cleaned:
            if code != currency:
                raise ValueError(f"{text!r} disagrees with {currency}")
            cleaned = cleaned.replace(code, "")
    return Decimal(cleaned.replace(",", "").strip()).quantize(CENT)


def parse_flag(text: str) -> bool:
    lowered = text.strip().lower()
    if lowered in TRUE_FLAGS:
        return True
    if lowered in FALSE_FLAGS:
        return False
    raise ValueError(f"unreadable flag {text!r}")


def clean(row: dict[str, str]) -> Clean:
    """Apply the data contract to one raw row."""
    currency = row["currency"].strip().upper()
    if currency not in RATES:
        raise ValueError(f"unknown currency {currency!r}")
    region = row["region"].strip().upper()
    if region not in REGIONS:
        raise ValueError(f"unknown region {region!r}")
    amount = parse_amount(row["amount"], currency)
    discount = Decimal(row["discount_pct"].strip())
    if not 0 <= discount <= 100:
        raise ValueError(f"discount {discount} out of range")
    seats = int(row["seats"])
    if seats < 1:
        raise ValueError(f"seats {seats} below 1")
    score = row["csat_score"].strip()
    return Clean(
        invoice_id=row["invoice_id"].strip(),
        account_name=row["account_name"].strip(),
        region=region,
        plan=PLANS[row["plan"].strip().lower()],
        seats=seats,
        currency=currency,
        amount_usd=(amount / RATES[currency]).quantize(CENT, ROUND_HALF_UP),
        discount_pct=discount,
        status=STATUSES[row["status"].strip().lower()],
        invoice_date=parse_date(row["invoice_date"]),
        churned=parse_flag(row["churned"]),
        csat_score=int(score) if score else None,
    )


def read_invoices(path: Path) -> list[Clean]:
    """Clean every row, drop exact copies, and settle the duplicated IDs."""
    with path.open(newline="", encoding="utf-8") as handle:
        raw_rows = list(csv.DictReader(handle))
    distinct = list({tuple(row.items()): row for row in raw_rows}.values())
    versions: dict[str, list[Clean]] = defaultdict(list)
    for row in distinct:
        cleaned = clean(row)
        if cleaned not in versions[cleaned.invoice_id]:
            versions[cleaned.invoice_id].append(cleaned)
    kept: list[Clean] = []
    for invoice_id, found in versions.items():
        if len(found) == 1:
            kept.append(found[0])
            continue
        non_paid = [version for version in found if version.status != "paid"]
        paid_only_differs = {
            (v.account_name, v.amount_usd, v.invoice_date) for v in found
        }
        if len(found) != 2 or len(non_paid) != 1 or len(paid_only_differs) != 1:
            raise ValueError(f"{invoice_id}: duplicates the rule does not settle")
        kept.append(non_paid[0])
    return kept


def derive_accounts(invoices: list[Clean]) -> list[Account]:
    """One account per name, taken from its most recent invoice."""
    latest: dict[str, Clean] = {}
    for invoice in invoices:
        current = latest.get(invoice.account_name)
        key = (invoice.invoice_date, invoice.invoice_id)
        if current is None or key > (current.invoice_date, current.invoice_id):
            latest[invoice.account_name] = invoice
    return [
        Account(
            name=name,
            plan=invoice.plan,
            region=invoice.region,
            churned=invoice.churned,
            mrr_usd=Decimal(0) if invoice.churned else invoice.mrr_usd,
            csat_score=invoice.csat_score,
        )
        for name, invoice in sorted(latest.items())
    ]


def money(value: Decimal) -> str:
    return f"{value.quantize(CENT, ROUND_HALF_UP):.2f}"


def percent(part: int, whole: int) -> str:
    share = Decimal(part) * 100 / Decimal(whole)
    return f"{share.quantize(TENTH, ROUND_HALF_UP)}"


def csat_state(score: int | None) -> str:
    if score is None:
        return "no score"
    return "low" if score <= 2 else "not low"


def main() -> None:
    invoices = read_invoices(EXPORT)
    accounts = derive_accounts(invoices)
    print(f"invoices after cleaning and duplicates: {len(invoices)}")
    print(f"accounts: {len(accounts)}")

    revenue_2024 = sum(
        (i.recognised_usd for i in invoices if i.invoice_date.year == 2024),
        Decimal(0),
    )
    print(f"case 1: recognised revenue 2024 = {money(revenue_2024)}")

    mrr_by_region = {
        region: [a.mrr_usd for a in accounts if a.region == region]
        for region in REGIONS
    }
    averages = {
        region: sum(values, Decimal(0)) / len(values)
        for region, values in mrr_by_region.items()
    }
    best = max(sorted(averages), key=lambda region: averages[region])
    print(f"case 2: highest average MRR per account = {best} {money(averages[best])}")
    for region in REGIONS:
        count = len(mrr_by_region[region])
        print(f"case 2: region {region}: {money(averages[region])} over {count}")

    refunds = sum(
        (i.amount_usd for i in invoices if i.status == "refunded"), Decimal(0)
    )
    print(f"case 3: refunds = {money(refunds)}")

    for plan in ("enterprise", "starter"):
        of_plan = [a for a in accounts if a.plan == plan]
        churned = [a for a in of_plan if a.churned]
        rate = percent(len(churned), len(of_plan))
        print(f"case 4: {plan}: {len(churned)} of {len(of_plan)} churned = {rate}%")

    per_account: dict[str, Decimal] = defaultdict(Decimal)
    for invoice in invoices:
        per_account[invoice.account_name] += invoice.recognised_usd
    ranked = sorted(per_account.items(), key=lambda item: (-item[1], item[0]))[:5]
    state = {a.name: a for a in accounts}
    for position, (name, total) in enumerate(ranked, start=1):
        shown = csat_state(state[name].csat_score)
        print(f"case 5: {position}. {name}: {money(total)}, CSAT {shown}")
    low = sum(1 for name, _ in ranked if csat_state(state[name].csat_score) == "low")
    print(f"case 5: low CSAT among the five = {low}")

    stuck = [i for i in invoices if i.status in ("pending", "failed")]
    exposed = sum((i.amount_usd for i in stuck), Decimal(0))
    print(f"case 6: pending or failed = {len(stuck)} invoices, {money(exposed)}")

    for region in REGIONS:
        in_region = [i for i in invoices if i.region == region]
        total = sum((i.recognised_usd for i in in_region), Decimal(0))
        names = {i.account_name for i in in_region}
        average = total / len(names)
        print(
            f"case 7: region {region}: recognised {money(total)}, "
            f"{len(names)} accounts, average {money(average)}"
        )


if __name__ == "__main__":
    main()
