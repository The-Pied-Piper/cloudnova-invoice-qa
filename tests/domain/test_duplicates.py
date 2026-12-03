"""Exact copies, versions that clean alike, status conflicts and the accounting."""

from typing import Protocol

import pytest

from cloudnova.domain.cleaning import CleaningResult, Conflict, clean_rows
from cloudnova.domain.invoice import RawRow


class RowFactory(Protocol):
    """Builds a raw row: row 1 of the export with the named columns replaced."""

    def __call__(self, row_number: int = 1, **overrides: str) -> RawRow: ...


def balances(result: CleaningResult) -> int:
    """The rows accounted for: each row ends in exactly one of these places."""
    return (
        len(result.invoices)
        + len(result.rejections)
        + result.exact_copies_dropped
        + result.identical_after_cleaning_dropped
        + len(result.conflicts)
    )


def test_an_empty_input_gives_an_empty_result() -> None:
    result = clean_rows([])

    assert result.invoices == ()
    assert result.rejections == ()
    assert result.conflicts == ()
    assert result.rows_read == 0
    assert result.exact_copies_dropped == 0
    assert result.identical_after_cleaning_dropped == 0


def test_distinct_invoices_are_all_kept(raw_row: RowFactory) -> None:
    rows = [raw_row(row_number=n, invoice_id=f"INV-{n}") for n in (1, 2, 3)]

    result = clean_rows(rows)

    assert [invoice.invoice_id for invoice in result.invoices] == [
        "INV-1",
        "INV-2",
        "INV-3",
    ]
    assert result.rows_read == 3
    assert balances(result) == 3


def test_two_identical_rows_give_one_invoice(raw_row: RowFactory) -> None:
    result = clean_rows([raw_row(row_number=1), raw_row(row_number=2)])

    assert len(result.invoices) == 1
    assert result.invoices[0].row_number == 1
    assert result.exact_copies_dropped == 1
    assert result.identical_after_cleaning_dropped == 0
    assert result.conflicts == ()
    assert result.rejections == ()
    assert result.rows_read == 2


def test_paid_and_completed_clean_to_the_same_invoice(raw_row: RowFactory) -> None:
    rows = [
        raw_row(row_number=1, status="completed"),
        raw_row(row_number=2, status="Paid"),
    ]

    result = clean_rows(rows)

    assert len(result.invoices) == 1
    assert result.invoices[0].status == "paid"
    assert result.exact_copies_dropped == 0
    assert result.identical_after_cleaning_dropped == 1
    assert result.conflicts == ()
    assert result.rows_read == 2


def test_the_earliest_surviving_row_represents_the_invoice(
    raw_row: RowFactory,
) -> None:
    rows = [
        raw_row(row_number=5, status="completed"),
        raw_row(row_number=9, status="Paid"),
    ]

    invoice = clean_rows(rows).invoices[0]

    assert invoice.row_number == 5
    assert invoice.raw_values["status"] == "completed"


@pytest.mark.parametrize("paid_first", [True, False])
def test_complete_and_void_keep_the_void_version_and_report_a_conflict(
    raw_row: RowFactory, paid_first: bool
) -> None:
    paid = raw_row(row_number=1 if paid_first else 2, status="Complete")
    void = raw_row(row_number=2 if paid_first else 1, status="void")

    result = clean_rows([paid, void] if paid_first else [void, paid])

    assert len(result.invoices) == 1
    assert result.invoices[0].status == "void"
    assert result.invoices[0].row_number == void.row_number
    assert result.invoices[0].raw_values["status"] == "void"
    assert str(result.invoices[0].recognised_usd) == "0.00"
    assert result.conflicts == (
        Conflict(invoice_id="INV-104380", kept_status="void", dropped_status="paid"),
    )
    assert result.exact_copies_dropped == 0
    assert result.identical_after_cleaning_dropped == 0
    assert result.rejections == ()
    assert result.rows_read == 2
    assert balances(result) == 2


@pytest.mark.parametrize("kept", ["pending", "failed", "void"])
def test_a_paid_against_any_non_paid_status_keeps_the_non_paid_version(
    raw_row: RowFactory, kept: str
) -> None:
    result = clean_rows(
        [raw_row(row_number=1, status="paid"), raw_row(row_number=2, status=kept)]
    )

    assert result.invoices[0].status == kept
    assert result.conflicts[0].kept_status == kept
    assert result.conflicts[0].dropped_status == "paid"


def test_paid_against_refunded_keeps_the_refunded_version_with_no_rejects(
    raw_row: RowFactory,
) -> None:
    # As INV-102076 in the export: both versions carry the same negative amount.
    negative = {"currency": "USD", "amount": "-1960.00", "invoice_id": "INV-102076"}
    rows = [
        raw_row(row_number=1, status="completed", **negative),
        raw_row(row_number=2, status="Refunded", **negative),
    ]

    result = clean_rows(rows)

    assert result.rejections == ()
    assert len(result.invoices) == 1
    assert result.invoices[0].status == "refunded"
    assert result.invoices[0].row_number == 2
    assert str(result.invoices[0].recognised_usd) == "-1960.00"
    assert result.conflicts == (
        Conflict(
            invoice_id="INV-102076", kept_status="refunded", dropped_status="paid"
        ),
    )


def test_an_exact_copy_is_dropped_before_a_conflict_is_decided(
    raw_row: RowFactory,
) -> None:
    rows = [
        raw_row(row_number=1, status="paid"),
        raw_row(row_number=2, status="paid"),
        raw_row(row_number=3, status="pending"),
    ]

    result = clean_rows(rows)

    assert result.exact_copies_dropped == 1
    assert result.identical_after_cleaning_dropped == 0
    assert len(result.conflicts) == 1
    assert [invoice.row_number for invoice in result.invoices] == [3]
    assert result.rows_read == 3
    assert balances(result) == 3


def test_two_different_non_paid_statuses_reject_every_version(
    raw_row: RowFactory,
) -> None:
    rows = [
        raw_row(row_number=1, status="pending"),
        raw_row(row_number=2, status="void"),
    ]

    result = clean_rows(rows)

    assert result.invoices == ()
    assert result.conflicts == ()
    assert [rejection.row_number for rejection in result.rejections] == [1, 2]
    for rejection in result.rejections:
        assert [problem.field for problem in rejection.problems] == ["invoice_id"]
        assert rejection.problems[0].value == "INV-104380"
        assert rejection.problems[0].expected != ""
    assert balances(result) == 2


def test_three_versions_that_do_not_resolve_reject_every_version(
    raw_row: RowFactory,
) -> None:
    rows = [
        raw_row(row_number=1, status="paid"),
        raw_row(row_number=2, status="pending"),
        raw_row(row_number=3, status="void"),
    ]

    result = clean_rows(rows)

    assert result.invoices == ()
    assert result.conflicts == ()
    assert [rejection.row_number for rejection in result.rejections] == [1, 2, 3]
    assert balances(result) == 3


def test_versions_that_differ_in_another_column_reject_every_version(
    raw_row: RowFactory,
) -> None:
    rows = [
        raw_row(row_number=1, status="paid", seats="100"),
        raw_row(row_number=2, status="void", seats="50"),
    ]

    result = clean_rows(rows)

    assert result.invoices == ()
    assert result.conflicts == ()
    assert [rejection.row_number for rejection in result.rejections] == [1, 2]
    assert [rejection.problems[0].field for rejection in result.rejections] == [
        "invoice_id",
        "invoice_id",
    ]


def test_the_version_that_cleans_is_kept_and_the_other_is_rejected(
    raw_row: RowFactory,
) -> None:
    rows = [
        raw_row(row_number=1, region="ANZ"),
        raw_row(row_number=2, region="LATAM"),
    ]

    result = clean_rows(rows)

    assert [invoice.row_number for invoice in result.invoices] == [2]
    assert [rejection.row_number for rejection in result.rejections] == [1]
    assert [p.field for p in result.rejections[0].problems] == ["region"]
    assert result.conflicts == ()
    assert balances(result) == 2


def test_a_lone_positive_refund_is_rejected(raw_row: RowFactory) -> None:
    result = clean_rows([raw_row(status="refunded", amount="52920.00")])

    assert result.invoices == ()
    assert [p.field for p in result.rejections[0].problems] == ["amount"]
    assert result.rejections[0].problems[0].value == "52920.00"


def test_a_refund_of_zero_is_rejected(raw_row: RowFactory) -> None:
    result = clean_rows([raw_row(status="refunded", amount="0.00")])

    assert result.invoices == ()
    assert [p.field for p in result.rejections[0].problems] == ["amount"]


@pytest.mark.parametrize("status", ["paid", "pending", "failed", "void"])
def test_a_negative_amount_on_a_non_refund_is_rejected(
    raw_row: RowFactory, status: str
) -> None:
    result = clean_rows([raw_row(status=status, amount="-52920.00")])

    assert result.invoices == ()
    assert [p.field for p in result.rejections[0].problems] == ["amount"]
    assert result.rejections[0].problems[0].value == "-52920.00"


def test_a_negative_refund_is_kept(raw_row: RowFactory) -> None:
    result = clean_rows([raw_row(status="refunded", amount="-52920.00")])

    assert len(result.invoices) == 1
    assert result.rejections == ()


def test_every_row_ends_in_exactly_one_place(raw_row: RowFactory) -> None:
    rows = [
        raw_row(row_number=1, invoice_id="INV-A"),
        raw_row(row_number=2, invoice_id="INV-A"),
        raw_row(row_number=3, invoice_id="INV-B", status="paid"),
        raw_row(row_number=4, invoice_id="INV-B", status="completed"),
        raw_row(row_number=5, invoice_id="INV-C", status="paid"),
        raw_row(row_number=6, invoice_id="INV-C", status="void"),
        raw_row(row_number=7, invoice_id="INV-D", region="ANZ"),
        raw_row(row_number=8, invoice_id="INV-E"),
    ]

    result = clean_rows(rows)

    assert result.rows_read == 8
    assert result.exact_copies_dropped == 1
    assert result.identical_after_cleaning_dropped == 1
    assert len(result.conflicts) == 1
    assert len(result.rejections) == 1
    assert {invoice.invoice_id for invoice in result.invoices} == {
        "INV-A",
        "INV-B",
        "INV-C",
        "INV-E",
    }
    assert balances(result) == result.rows_read


def test_the_surviving_invoice_ids_are_distinct(raw_row: RowFactory) -> None:
    rows = [
        raw_row(row_number=n, invoice_id=f"INV-{n % 3}", status="paid")
        for n in range(1, 10)
    ]

    result = clean_rows(rows)

    ids = [invoice.invoice_id for invoice in result.invoices]
    assert len(ids) == len(set(ids)) == 3
