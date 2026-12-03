"""The CSV adapter yields every row of the export exactly as it appears."""

import csv
from pathlib import Path

import pytest
from conftest import ROW_1_VALUES

from cloudnova.adapter.csv_source import CsvInvoiceSource, InvoiceFileError
from cloudnova.application.errors import ApplicationError
from cloudnova.application.ports import InvoiceSource
from cloudnova.domain.invoice import COLUMNS, RawRow

HEADER = ",".join(COLUMNS)


def write_csv(path: Path, rows: list[list[str]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    return path


def fields(**overrides: str) -> list[str]:
    values = {**ROW_1_VALUES, **overrides}
    return [values[name] for name in COLUMNS]


def read(path: Path) -> list[RawRow]:
    source: InvoiceSource = CsvInvoiceSource(path)
    return list(source.rows())


def test_the_rows_come_back_numbered_from_one_with_the_19_columns(
    tmp_path: Path,
) -> None:
    path = write_csv(tmp_path / "x.csv", [fields(), fields(invoice_id="INV-2")])

    rows = read(path)

    assert [row.row_number for row in rows] == [1, 2]
    assert list(rows[0].values) == list(COLUMNS)
    assert rows[0].values == ROW_1_VALUES
    assert rows[1].values["invoice_id"] == "INV-2"


def test_values_are_unmodified_text(tmp_path: Path) -> None:
    awkward = fields(
        account_name='  Müller, Söhne "GmbH"  ',
        amount="$4,900.00",
        industry="",
        contact_email="Line one\nline two",
        seats="007",
    )
    path = write_csv(tmp_path / "x.csv", [awkward])

    (row,) = read(path)

    assert row.values["account_name"] == '  Müller, Söhne "GmbH"  '
    assert row.values["amount"] == "$4,900.00"
    assert row.values["industry"] == ""
    assert row.values["contact_email"] == "Line one\nline two"
    assert row.values["seats"] == "007"
    assert all(type(value) is str for value in row.values.values())


def test_windows_line_endings_leave_no_carriage_return_in_the_values(
    tmp_path: Path,
) -> None:
    path = tmp_path / "x.csv"
    line = ",".join(fields())
    path.write_bytes(f"{HEADER}\r\n{line}\r\n{line}\r\n".encode())

    rows = read(path)

    assert len(rows) == 2
    assert rows[1].values["support_tickets"] == "0"


def test_a_file_with_a_header_and_no_data_rows_is_a_file_problem(
    tmp_path: Path,
) -> None:
    path = write_csv(tmp_path / "x.csv", [])

    with pytest.raises(InvoiceFileError) as raised:
        read(path)

    assert str(path) in str(raised.value)
    assert "has no data rows" in str(raised.value)


@pytest.mark.parametrize("column", ["account_name", "support_tickets"])
def test_a_nul_character_in_any_field_names_the_row(
    tmp_path: Path, column: str
) -> None:
    path = write_csv(
        tmp_path / "x.csv", [fields(), fields(**{column: "a\x00b"}), fields()]
    )

    with pytest.raises(InvoiceFileError) as raised:
        read(path)

    assert str(path) in str(raised.value)
    assert "row 2" in str(raised.value)


def test_it_can_be_read_more_than_once(tmp_path: Path) -> None:
    source = CsvInvoiceSource(write_csv(tmp_path / "x.csv", [fields(), fields()]))

    assert list(source.rows()) == list(source.rows())


def test_the_real_export_has_5125_rows_and_row_1_is_as_in_the_file(
    repo_root: Path,
) -> None:
    rows = read(repo_root / "data" / "cloudnova_invoices.csv")

    assert len(rows) == 5125
    assert rows[0] == RawRow(row_number=1, values=ROW_1_VALUES)
    assert rows[-1].row_number == 5125


def test_an_invoice_file_error_is_an_application_error() -> None:
    assert issubclass(InvoiceFileError, ApplicationError)


def test_a_missing_file_names_the_path(tmp_path: Path) -> None:
    path = tmp_path / "missing.csv"

    with pytest.raises(InvoiceFileError) as raised:
        read(path)

    assert str(path) in str(raised.value)


def test_a_folder_instead_of_a_file_names_the_path(tmp_path: Path) -> None:
    with pytest.raises(InvoiceFileError) as raised:
        read(tmp_path)

    assert str(tmp_path) in str(raised.value)


def test_a_file_that_is_not_utf8_names_the_path(tmp_path: Path) -> None:
    path = tmp_path / "x.csv"
    path.write_bytes(HEADER.encode() + b"\n" + b"\xff\xfe,not utf-8\n")

    with pytest.raises(InvoiceFileError) as raised:
        read(path)

    assert str(path) in str(raised.value)


def test_a_header_with_another_column_name_names_the_path(tmp_path: Path) -> None:
    path = tmp_path / "x.csv"
    path.write_text(
        HEADER.replace("account_name", "customer") + "\n" + ",".join(fields()) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(InvoiceFileError) as raised:
        read(path)

    assert str(path) in str(raised.value)


def test_a_header_with_a_missing_column_names_the_path(tmp_path: Path) -> None:
    path = tmp_path / "x.csv"
    path.write_text(",".join(COLUMNS[:-1]) + "\n", encoding="utf-8")

    with pytest.raises(InvoiceFileError) as raised:
        read(path)

    assert str(path) in str(raised.value)


def test_an_empty_file_names_the_path(tmp_path: Path) -> None:
    path = tmp_path / "x.csv"
    path.write_text("", encoding="utf-8")

    with pytest.raises(InvoiceFileError) as raised:
        read(path)

    assert str(path) in str(raised.value)


@pytest.mark.parametrize("count", [18, 20])
def test_a_row_with_the_wrong_number_of_fields_names_the_path_and_the_row(
    tmp_path: Path, count: int
) -> None:
    short = [*fields(), "extra"][:count]
    path = write_csv(tmp_path / "x.csv", [fields(), fields(), short])

    with pytest.raises(InvoiceFileError) as raised:
        read(path)

    assert str(path) in str(raised.value)
    assert "row 3" in str(raised.value)
