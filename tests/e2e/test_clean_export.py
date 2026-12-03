"""The whole export, read with the standard library and passed through cleaning."""

import csv
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

from cloudnova.domain.cleaning import CleaningResult, Conflict, clean_rows
from cloudnova.domain.invoice import COLUMNS, RawRow

# Section 2 of the ticket, the coordinator's profile of the export (2026-12-03):
# each conflicting invoice ID with the non-paid status that is kept.
KEPT_STATUS = {
    "INV-100630": "void",
    "INV-100829": "void",
    "INV-101010": "void",
    "INV-101109": "pending",
    "INV-101631": "pending",
    "INV-101678": "failed",
    "INV-102076": "refunded",
    "INV-102104": "failed",
    "INV-102470": "pending",
    "INV-102658": "pending",
    "INV-102708": "refunded",
    "INV-103320": "pending",
    "INV-103437": "pending",
    "INV-103655": "pending",
    "INV-104009": "void",
    "INV-104647": "void",
}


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
def result(repo_root: Path) -> CleaningResult:
    rows = read_export(repo_root / "data" / "cloudnova_invoices.csv")
    assert len(rows) == 5125
    return clean_rows(rows)


def test_the_counts_add_up_to_the_rows_read(result: CleaningResult) -> None:
    assert result.rows_read == 5125
    assert (
        len(result.invoices)
        + len(result.rejections)
        + result.exact_copies_dropped
        + result.identical_after_cleaning_dropped
        + len(result.conflicts)
    ) == 5125


def test_five_thousand_distinct_invoices_and_no_rejects(
    result: CleaningResult,
) -> None:
    assert len(result.invoices) == 5000
    assert len({invoice.invoice_id for invoice in result.invoices}) == 5000
    assert result.rejections == ()


def test_duplicates_are_dropped_as_profiled(result: CleaningResult) -> None:
    assert result.exact_copies_dropped == 82
    assert result.identical_after_cleaning_dropped == 27


def test_the_sixteen_conflicts_are_reported_with_their_kept_status(
    result: CleaningResult,
) -> None:
    assert len(result.conflicts) == 16
    assert {c.invoice_id: c.kept_status for c in result.conflicts} == KEPT_STATUS
    assert all(c.dropped_status == "paid" for c in result.conflicts)
    assert all(isinstance(c, Conflict) for c in result.conflicts)


def test_status_counts(result: CleaningResult) -> None:
    counts = Counter(invoice.status for invoice in result.invoices)

    assert counts == {
        "paid": 3417,
        "pending": 505,
        "failed": 398,
        "void": 388,
        "refunded": 292,
    }


def test_every_refund_is_negative_and_every_other_amount_is_positive(
    result: CleaningResult,
) -> None:
    for invoice in result.invoices:
        if invoice.status == "refunded":
            assert invoice.amount < 0
        else:
            assert invoice.amount > 0


def test_no_money_value_is_a_float(result: CleaningResult) -> None:
    for invoice in result.invoices:
        for value in (
            invoice.amount,
            invoice.amount_usd,
            invoice.recognised_usd,
            invoice.mrr_usd,
            invoice.discount_pct,
        ):
            assert isinstance(value, Decimal)


def test_recognised_revenue_for_2024_is_the_sum_of_cent_rounded_invoices(
    result: CleaningResult,
) -> None:
    # Ticket #2, Q1 (coordinator's profile): $27,793,767.36 when each invoice
    # is rounded to the cent first; $27,793,767.37 if exact values were summed.
    total = sum(
        (
            invoice.recognised_usd
            for invoice in result.invoices
            if invoice.invoice_date.year == 2024
        ),
        start=Decimal(0),
    )

    assert total == Decimal("27793767.36")


def test_the_rows_keep_their_position_in_the_file(result: CleaningResult) -> None:
    by_id = {invoice.invoice_id: invoice for invoice in result.invoices}

    assert by_id["INV-104380"].row_number == 1
    assert str(by_id["INV-104380"].amount_usd) == "49000.00"
    assert by_id["INV-102076"].row_number == 1588
    assert by_id["INV-102708"].row_number == 3671
    assert str(by_id["INV-101502"].amount_usd) == "24749.61"
