"""The real export, cleaned, embedded with the fake and searched in memory."""

import csv
from pathlib import Path

import pytest
from fakes import FakeEmbedder, InMemoryInvoiceStore

from cloudnova.application.ports import Embedder, InvoiceStore
from cloudnova.domain.cleaning import clean_rows
from cloudnova.domain.invoice import COLUMNS, Invoice, RawRow

ACCOUNT = "Initech Corp"


def read_export(path: Path) -> list[RawRow]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        assert tuple(header) == COLUMNS
        return [
            RawRow(row_number=number, values=dict(zip(header, fields, strict=True)))
            for number, fields in enumerate(reader, start=1)
        ]


def sentence(invoice: Invoice) -> str:
    return f"{invoice.invoice_id} {invoice.account_name} {invoice.status}"


@pytest.fixture(scope="module")
def invoices(repo_root: Path) -> list[Invoice]:
    result = clean_rows(read_export(repo_root / "data" / "cloudnova_invoices.csv"))
    initech = [i for i in result.invoices if i.account_name == ACCOUNT]
    others = [i for i in result.invoices if i.account_name != ACCOUNT][:30]
    assert len(initech) == 21
    assert len(others) == 30
    return initech + others


def test_nearest_five_of_one_account_in_another_case_reports_its_21_invoices(
    invoices: list[Invoice],
) -> None:
    embedder: Embedder = FakeEmbedder()
    store: InvoiceStore = InMemoryInvoiceStore()
    store.replace_all(
        invoices, embedder.embed_documents([sentence(i) for i in invoices]), []
    )

    found = store.nearest(
        embedder.embed_query("refunds to Initech"), 5, account_name="initech corp"
    )

    assert len(found.invoices) == 5
    assert {i.account_name for i in found.invoices} == {ACCOUNT}
    assert found.matched == 21


def test_without_an_account_all_51_invoices_match(invoices: list[Invoice]) -> None:
    embedder: Embedder = FakeEmbedder()
    store: InvoiceStore = InMemoryInvoiceStore()
    store.replace_all(
        invoices, embedder.embed_documents([sentence(i) for i in invoices]), []
    )

    found = store.nearest(embedder.embed_query("refunds"), 5)

    assert len(found.invoices) == 5
    assert found.matched == 51
