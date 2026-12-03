"""The account-state rule: an account is its most recent invoice, by date."""

import dataclasses
from decimal import Decimal

import pytest
from conftest import RowFactory
from invoice_builders import build_invoice

from cloudnova.domain.accounts import Account, derive_accounts
from cloudnova.domain.invoice import Plan, Region


def test_there_is_one_account_for_each_account_name(raw_row: RowFactory) -> None:
    invoices = [
        build_invoice(raw_row, 1, "Globex"),
        build_invoice(raw_row, 2, "Acme Ltd"),
        build_invoice(raw_row, 3, "Globex", invoice_date="02/01/2026"),
    ]

    accounts = derive_accounts(invoices)

    assert [a.account_name for a in accounts] == ["Acme Ltd", "Globex"]


def test_no_invoices_give_no_accounts() -> None:
    assert derive_accounts([]) == []


def test_the_account_is_taken_from_the_most_recent_invoice_by_date(
    raw_row: RowFactory,
) -> None:
    # The newest invoice is listed first and has the lowest number.
    newest = build_invoice(
        raw_row, 1, "Acme Ltd", invoice_date="06/01/2026", plan="Enterprise", seats="5"
    )
    older = build_invoice(raw_row, 2, "Acme Ltd", invoice_date="03/01/2026")
    oldest = build_invoice(raw_row, 3, "Acme Ltd", invoice_date="03/01/2025")

    (account,) = derive_accounts([newest, older, oldest])

    assert account.latest_invoice_id == "INV-100001"
    assert account.plan == Plan.ENTERPRISE
    assert account.mrr_usd == Decimal("1495.00")


def test_an_account_whose_most_recent_invoice_is_churned_has_churned_with_no_mrr(
    raw_row: RowFactory,
) -> None:
    invoices = [
        build_invoice(raw_row, 1, "Acme Ltd", invoice_date="01/01/2026"),
        build_invoice(raw_row, 2, "Acme Ltd", invoice_date="02/01/2026", churned="Y"),
    ]

    (account,) = derive_accounts(invoices)

    assert account.churned is True
    assert account.mrr_usd == Decimal("0")
    assert account.latest_invoice_id == "INV-100002"


def test_an_older_churned_invoice_does_not_make_the_account_churned(
    raw_row: RowFactory,
) -> None:
    invoices = [
        build_invoice(raw_row, 1, "Acme Ltd", invoice_date="01/01/2026", churned="Y"),
        build_invoice(raw_row, 2, "Acme Ltd", invoice_date="02/01/2026"),
    ]

    (account,) = derive_accounts(invoices)

    assert account.churned is False
    assert account.mrr_usd == Decimal("990.00")


@pytest.mark.parametrize("status", ["paid", "pending", "failed", "refunded", "void"])
def test_plan_region_and_mrr_are_the_latest_invoices_whatever_its_status(
    raw_row: RowFactory, status: str
) -> None:
    amount = "$-50.00" if status == "refunded" else "$50.00"
    invoices = [
        build_invoice(raw_row, 1, "Acme Ltd", invoice_date="01/01/2026"),
        build_invoice(
            raw_row,
            2,
            "Acme Ltd",
            invoice_date="02/01/2026",
            status=status,
            amount=amount,
            plan="Starter",
            seats="20",
            region="APAC",
        ),
    ]

    (account,) = derive_accounts(invoices)

    assert account.plan == Plan.STARTER
    assert account.region == Region.APAC
    assert account.mrr_usd == Decimal("980.00")


def test_a_latest_invoice_with_no_csat_means_no_csat_and_not_low(
    raw_row: RowFactory,
) -> None:
    invoices = [
        build_invoice(
            raw_row, 1, "Acme Ltd", invoice_date="01/01/2026", csat_score="1"
        ),
        build_invoice(raw_row, 2, "Acme Ltd", invoice_date="02/01/2026", csat_score=""),
    ]

    (account,) = derive_accounts(invoices)

    assert account.csat_score is None
    assert account.low_csat is False


@pytest.mark.parametrize(
    ("score", "low"), [("1", True), ("2", True), ("3", False), ("5", False)]
)
def test_a_csat_of_2_or_less_is_low(raw_row: RowFactory, score: str, low: bool) -> None:
    (account,) = derive_accounts(
        [build_invoice(raw_row, 1, "Acme Ltd", csat_score=score)]
    )

    assert account.csat_score == int(score)
    assert account.low_csat is low


def test_two_invoices_on_the_latest_date_are_broken_by_the_higher_invoice_id(
    raw_row: RowFactory,
) -> None:
    invoices = [
        build_invoice(raw_row, 7, "Acme Ltd", plan="Starter"),
        build_invoice(raw_row, 9, "Acme Ltd", plan="Enterprise"),
        build_invoice(raw_row, 8, "Acme Ltd", plan="Pro"),
    ]

    (account,) = derive_accounts(invoices)

    assert account.latest_invoice_id == "INV-100009"
    assert account.plan == Plan.ENTERPRISE


def test_an_account_has_the_fields_of_the_accounts_table(raw_row: RowFactory) -> None:
    invoice = build_invoice(raw_row, 1, "Acme Ltd", csat_score="4")

    (account,) = derive_accounts([invoice])

    assert account == Account(
        account_name="Acme Ltd",
        plan=Plan.PRO,
        region=Region.NA,
        churned=False,
        mrr_usd=Decimal("990.00"),
        csat_score=4,
        latest_invoice_id="INV-100001",
    )
    assert [f.name for f in dataclasses.fields(Account)] == [
        "account_name",
        "plan",
        "region",
        "churned",
        "mrr_usd",
        "csat_score",
        "latest_invoice_id",
    ]
