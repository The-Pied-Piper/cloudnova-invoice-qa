"""The CSV adapter: yields every row of the export exactly as it appears."""

import csv
from collections.abc import Iterator
from pathlib import Path

from cloudnova.application.errors import ApplicationError
from cloudnova.domain.invoice import COLUMNS, RawRow


class InvoiceFileError(ApplicationError):
    """The export cannot be read as 19 columns of text."""


class CsvInvoiceSource:
    """Reads the export at `path`; each call to `rows` reads the file again."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def rows(self) -> Iterator[RawRow]:
        """Yield every data row, numbered from 1, with its 19 values as text."""
        try:
            with self._path.open(newline="", encoding="utf-8") as handle:
                yield from self._read(csv.reader(handle))
        except (OSError, UnicodeDecodeError, csv.Error) as error:
            raise InvoiceFileError(f"cannot read {self._path}: {error}") from error

    def _read(self, reader: Iterator[list[str]]) -> Iterator[RawRow]:
        header = next(reader, None)
        if header is None:
            raise InvoiceFileError(f"{self._path} is empty: it has no header row")
        if tuple(header) != COLUMNS:
            raise InvoiceFileError(
                f"{self._path} has the wrong header: expected the columns "
                f"{', '.join(COLUMNS)}"
            )
        number = 0
        for number, fields in enumerate(reader, 1):
            if len(fields) != len(COLUMNS):
                raise InvoiceFileError(
                    f"{self._path}, row {number}: has {len(fields)} fields, "
                    f"expected {len(COLUMNS)}"
                )
            if any("\x00" in field for field in fields):
                raise InvoiceFileError(
                    f"{self._path}, row {number}: has a NUL character in a field"
                )
            yield RawRow(
                row_number=number, values=dict(zip(COLUMNS, fields, strict=True))
            )
        if number == 0:
            raise InvoiceFileError(f"{self._path} has no data rows")
