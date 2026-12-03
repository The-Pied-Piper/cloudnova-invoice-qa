"""The fake invoice source yields the raw rows it was given, unmodified."""

from conftest import RowFactory
from fakes import FakeInvoiceSource

from cloudnova.application.ports import InvoiceSource


def test_it_yields_the_rows_in_order(raw_row: RowFactory) -> None:
    rows = [raw_row(row_number=n) for n in (1, 2, 3)]
    source: InvoiceSource = FakeInvoiceSource(rows)

    assert list(source.rows()) == rows


def test_it_can_be_read_more_than_once(raw_row: RowFactory) -> None:
    rows = [raw_row(row_number=1), raw_row(row_number=2, status="void")]
    source: InvoiceSource = FakeInvoiceSource(rows)

    assert list(source.rows()) == list(source.rows()) == rows


def test_an_empty_source_yields_nothing() -> None:
    source: InvoiceSource = FakeInvoiceSource([])

    assert list(source.rows()) == []
