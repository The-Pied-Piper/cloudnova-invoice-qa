"""The words the `ingest` command prints: the summary and the progress lines."""

from cloudnova.adapter.cli import format_progress, format_summary
from cloudnova.application.ingest import IngestSummary
from cloudnova.domain.cleaning import Conflict
from cloudnova.domain.invoice import Problem, Rejection

# The kept status of each conflicting invoice, as on the ticket's worked example.
CONFLICTS = (
    Conflict(invoice_id="INV-100630", kept_status="void", dropped_status="paid"),
    Conflict(invoice_id="INV-100829", kept_status="void", dropped_status="paid"),
)


def rejected(row_number: int, field: str = "region") -> Rejection:
    return Rejection(
        row_number=row_number,
        raw_values={"invoice_id": f"INV-{row_number}", field: "bad"},
        problems=(Problem(field=field, value="bad", expected="a known value"),),
    )


def summary(rejections: tuple[Rejection, ...] = ()) -> IngestSummary:
    return IngestSummary(
        rows_read=5125,
        exact_copies_dropped=82,
        identical_after_cleaning_dropped=27,
        conflicts=CONFLICTS,
        rejections=rejections,
        invoices_stored=5000,
    )


def test_the_worked_example_without_rejects() -> None:
    assert format_summary(summary()) == (
        "Rows read:           5,125\n"
        "Duplicates removed:  109 (82 exact copies, 27 identical after cleaning)\n"
        "Conflicts resolved:  2\n"
        "  INV-100630  kept void, dropped paid\n"
        "  INV-100829  kept void, dropped paid\n"
        "Rows rejected:       0\n"
        "Invoices stored:     5,000"
    )


def test_conflicts_are_listed_by_invoice_id() -> None:
    swapped = IngestSummary(
        rows_read=3,
        exact_copies_dropped=0,
        identical_after_cleaning_dropped=0,
        conflicts=CONFLICTS[::-1],
        rejections=(),
        invoices_stored=1,
    )

    lines = format_summary(swapped).splitlines()

    assert lines[3:5] == [
        "  INV-100630  kept void, dropped paid",
        "  INV-100829  kept void, dropped paid",
    ]


def test_no_conflicts_list_no_lines() -> None:
    none = IngestSummary(
        rows_read=1,
        exact_copies_dropped=0,
        identical_after_cleaning_dropped=0,
        conflicts=(),
        rejections=(),
        invoices_stored=1,
    )

    assert format_summary(none).splitlines() == [
        "Rows read:           1",
        "Duplicates removed:  0 (0 exact copies, 0 identical after cleaning)",
        "Conflicts resolved:  0",
        "Rows rejected:       0",
        "Invoices stored:     1",
    ]


def test_rejected_rows_give_the_count_the_reasons_with_a_count_and_the_first_ten() -> (
    None
):
    rows = (*(rejected(n) for n in range(1, 13)), rejected(13, "plan"))

    text = format_summary(summary(rows))

    lines = text.splitlines()
    assert "Rows rejected:       13" in lines
    after = lines[lines.index("Rows rejected:       13") + 1 :]
    row_lines = [line for line in after if line.startswith("  Row ")]
    assert [line.split(":")[0] for line in row_lines] == [
        f"  Row {n}" for n in range(1, 11)
    ]
    reason_lines = [
        line
        for line in after
        if not line.startswith("  Row ") and "Invoices" not in line
    ]
    assert any("region" in line and "12" in line for line in reason_lines)
    assert any("plan" in line and "1" in line for line in reason_lines)
    assert "Row 11" not in text
    assert lines[-1] == "Invoices stored:     5,000"


def test_progress_line_has_thousands_separators() -> None:
    assert format_progress(1024, 5000) == "Embedded 1,024 of 5,000"
    assert format_progress(256, 600) == "Embedded 256 of 600"
