"""The real export, cleaned, loaded into the in-memory store and calculated over."""

import csv
import re
from pathlib import Path

import pytest
from fakes import InMemoryInvoiceStore

from cloudnova.application.calculation_tools import build_calculation_tools
from cloudnova.application.tool import JsonValue, Tool, ToolResult
from cloudnova.domain.accounts import derive_accounts
from cloudnova.domain.cleaning import clean_rows
from cloudnova.domain.invoice import COLUMNS, RawRow

# Every figure below is from section 2 of the ticket ("Coordinator's profile of
# data/cloudnova_invoices.csv, 2026-12-03" and the acceptance criterion "Worked
# example, on the real export"), which the coordinator computed with a throwaway
# script that applies the account-state rule independently.


def read_export(path: Path) -> list[RawRow]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        assert tuple(header) == COLUMNS
        return [
            RawRow(row_number=number, values=dict(zip(header, fields, strict=True)))
            for number, fields in enumerate(reader, start=1)
        ]


@pytest.fixture(scope="module")
def tools(repo_root: Path) -> list[Tool]:
    result = clean_rows(read_export(repo_root / "data" / "cloudnova_invoices.csv"))
    assert len(result.invoices) == 5000
    store = InMemoryInvoiceStore()
    store.replace_all(
        result.invoices, [[0.0] * 8 for _ in result.invoices], result.rejections
    )
    return build_calculation_tools(store)


def run(tools: list[Tool], name: str, **arguments: JsonValue) -> ToolResult:
    (tool,) = [t for t in tools if t.name == name]
    result = tool.function(arguments)
    assert not result.is_error, result.text
    return result


def plain(result: ToolResult) -> str:
    return result.text.replace(",", "")


def test_200_accounts_are_derived_from_the_cleaned_invoices(repo_root: Path) -> None:
    cleaned = clean_rows(read_export(repo_root / "data" / "cloudnova_invoices.csv"))

    accounts = derive_accounts(cleaned.invoices)

    assert len(accounts) == 200
    assert sum(a.churned for a in accounts) == 40
    assert sum(a.csat_score is None for a in accounts) == 23
    assert sum(a.low_csat for a in accounts) == 33


def test_average_mrr_per_account_by_region_top_1_is_latam(tools: list[Tool]) -> None:
    result = run(
        tools,
        "average",
        records="accounts",
        field="mrr_usd",
        group_by="region",
        top_n=1,
    )

    assert re.search(r"\bLATAM\b\D*6264\.83", plain(result))
    assert "4 groups" in result.text
    assert len(result.invoice_ids) == 56
    assert result.invoice_ids == tuple(sorted(result.invoice_ids))


def test_average_mrr_per_account_for_every_region(tools: list[Tool]) -> None:
    result = run(
        tools, "average", records="accounts", field="mrr_usd", group_by="region"
    )

    for region, average in [
        ("LATAM", "6264.83"),
        ("NA", "4098.92"),
        ("APAC", "3338.19"),
        ("EMEA", "2868.27"),
    ]:
        assert re.search(rf"\b{region}\b\D*{re.escape(average)}", plain(result)), region
    assert len(result.invoice_ids) == 200


def test_accounts_by_region_of_their_most_recent_invoice(tools: list[Tool]) -> None:
    result = run(tools, "count", records="accounts", group_by="region")

    for region, count in [("NA", 49), ("EMEA", 47), ("APAC", 48), ("LATAM", 56)]:
        assert re.search(rf"\b{region}\b\D*\b{count}\b", result.text), region
    assert "4 groups" in result.text


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"plan": "enterprise", "churned": True}, "10 of 200 (5.0%)"),
        ({"plan": "enterprise"}, "48 of 200 (24.0%)"),
        ({"plan": "starter", "churned": True}, "19 of 200 (9.5%)"),
        ({"plan": "starter"}, "92 of 200 (46.0%)"),
        ({"plan": "pro", "churned": True}, "11 of 200 (5.5%)"),
        ({"plan": "pro"}, "60 of 200 (30.0%)"),
        ({"churned": True}, "40 of 200 (20.0%)"),
        ({"low_csat": True}, "33 of 200 (16.5%)"),
    ],
)
def test_account_counts_and_their_share_of_all_200_accounts(
    tools: list[Tool], filters: dict[str, JsonValue], expected: str
) -> None:
    result = run(tools, "count", records="accounts", filters=filters)

    assert expected in result.text
    assert len(result.invoice_ids) == int(expected.split()[0])


def test_903_of_5000_invoices_are_pending_or_failed(tools: list[Tool]) -> None:
    result = run(
        tools, "count", records="invoices", filters={"status": ["pending", "failed"]}
    )

    assert "903 of 5,000 (18.1%)" in result.text
    assert "903 of 5,000 (18.1%) of all invoices matched the filters" in result.text
    assert len(result.invoice_ids) == 903


@pytest.mark.parametrize(
    ("status", "expected"),
    [("pending", "505 of 5,000 (10.1%)"), ("failed", "398 of 5,000 (8.0%)")],
)
def test_pending_and_failed_invoices_counted_separately(
    tools: list[Tool], status: str, expected: str
) -> None:
    result = run(tools, "count", records="invoices", filters={"status": [status]})

    assert expected in result.text


def test_recognised_usd_sums_to_the_amount_of_the_paid_and_refunded_invoices(
    tools: list[Tool],
) -> None:
    recognised = run(tools, "sum", records="invoices", field="recognised_usd")
    amounts = run(
        tools,
        "sum",
        records="invoices",
        field="amount_usd",
        filters={"status": ["paid", "refunded"]},
    )

    figure = re.compile(r"-?\d+\.\d{2}")
    assert figure.findall(plain(recognised))
    assert figure.findall(plain(recognised)) == figure.findall(plain(amounts))
