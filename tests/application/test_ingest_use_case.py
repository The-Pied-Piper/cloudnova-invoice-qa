"""The ingest use case: read, clean, render, embed, replace, and report the figures."""

from collections.abc import Sequence

import pytest
from conftest import RowFactory
from fakes import FakeEmbedder, FakeInvoiceSource, InMemoryInvoiceStore

from cloudnova.application.ingest import IngestSummary, ingest
from cloudnova.application.ports import Vector
from cloudnova.domain.cleaning import Conflict
from cloudnova.domain.invoice import Invoice, RawRow, Rejection
from cloudnova.domain.sentence import invoice_sentence


class RecordingEmbedder(FakeEmbedder):
    """The fake embedder, remembering each batch of document texts it was given."""

    def __init__(self) -> None:
        super().__init__()
        self.batches: list[list[str]] = []

    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        self.batches.append(list(texts))
        return super().embed_documents(texts)


class RecordingStore(InMemoryInvoiceStore):
    """The in-memory store, remembering what each replacement was given."""

    def __init__(self) -> None:
        super().__init__()
        self.replacements: list[
            tuple[list[Invoice], list[Vector], list[Rejection]]
        ] = []

    def replace_all(
        self,
        invoices: Sequence[Invoice],
        vectors: Sequence[Vector],
        rejections: Sequence[Rejection],
    ) -> None:
        self.replacements.append((list(invoices), list(vectors), list(rejections)))
        super().replace_all(invoices, vectors, rejections)


class BrokenEmbedder(FakeEmbedder):
    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        raise RuntimeError("the model broke")


def valid_rows(raw_row: RowFactory, count: int) -> list[RawRow]:
    return [
        raw_row(row_number=n, invoice_id=f"INV-{200000 + n}")
        for n in range(1, count + 1)
    ]


def stored(store: InMemoryInvoiceStore) -> list[Invoice]:
    return sorted(store.all_invoices(), key=lambda invoice: invoice.row_number)


def test_every_invoice_is_embedded_as_its_sentence_and_stored_with_its_vector(
    raw_row: RowFactory,
) -> None:
    embedder = RecordingEmbedder()
    store = RecordingStore()

    summary = ingest(FakeInvoiceSource(valid_rows(raw_row, 3)), embedder, store)

    ((invoices, vectors, rejections),) = store.replacements
    assert [i.invoice_id for i in invoices] == [
        "INV-200001",
        "INV-200002",
        "INV-200003",
    ]
    sentences = [invoice_sentence(invoice) for invoice in invoices]
    assert [text for batch in embedder.batches for text in batch] == sentences
    assert vectors == FakeEmbedder().embed_documents(sentences)
    assert rejections == []
    assert summary.invoices_stored == 3


def test_the_summary_counts_what_cleaning_did(raw_row: RowFactory) -> None:
    rows = [
        raw_row(row_number=1, invoice_id="INV-A"),
        raw_row(row_number=2, invoice_id="INV-A"),
        raw_row(row_number=3, invoice_id="INV-B", status="paid"),
        raw_row(row_number=4, invoice_id="INV-B", status="pending"),
        raw_row(row_number=5, invoice_id="INV-C", region="ANZ"),
        raw_row(row_number=6, invoice_id="INV-D"),
    ]
    store = InMemoryInvoiceStore()

    summary = ingest(FakeInvoiceSource(rows), FakeEmbedder(), store)

    assert summary.rows_read == 6
    assert summary.exact_copies_dropped == 1
    assert summary.identical_after_cleaning_dropped == 0
    assert summary.duplicates_removed == 1
    assert summary.conflicts == (
        Conflict(invoice_id="INV-B", kept_status="pending", dropped_status="paid"),
    )
    assert [r.row_number for r in summary.rejections] == [5]
    assert summary.invoices_stored == 3
    assert [i.invoice_id for i in stored(store)] == ["INV-A", "INV-B", "INV-D"]


def test_a_row_with_region_anz_is_rejected_and_the_others_are_stored(
    raw_row: RowFactory,
) -> None:
    rows = [
        raw_row(row_number=1, invoice_id="INV-1"),
        raw_row(row_number=2, invoice_id="INV-2", region="ANZ"),
        raw_row(row_number=3, invoice_id="INV-3"),
    ]
    store = InMemoryInvoiceStore()

    summary = ingest(FakeInvoiceSource(rows), FakeEmbedder(), store)

    (rejection,) = store.rejections
    assert rejection == summary.rejections[0]
    assert rejection.row_number == 2
    assert rejection.raw_values == rows[1].values
    assert [problem.field for problem in rejection.problems] == ["region"]
    assert [i.invoice_id for i in stored(store)] == ["INV-1", "INV-3"]
    assert summary.invoices_stored == 2


def test_running_twice_leaves_the_same_contents(raw_row: RowFactory) -> None:
    source = FakeInvoiceSource(
        [*valid_rows(raw_row, 3), raw_row(row_number=4, region="ANZ")]
    )
    store = InMemoryInvoiceStore()

    first = ingest(source, FakeEmbedder(), store)
    after_one = (stored(store), store.rejections)
    second = ingest(source, FakeEmbedder(), store)

    assert (stored(store), store.rejections) == after_one
    assert second == first


def test_none_of_the_data_the_store_held_before_remains(raw_row: RowFactory) -> None:
    store = InMemoryInvoiceStore()
    old = valid_rows(raw_row, 4)
    ingest(FakeInvoiceSource(old), FakeEmbedder(), store)

    ingest(
        FakeInvoiceSource([raw_row(row_number=1, invoice_id="INV-NEW")]),
        FakeEmbedder(),
        store,
    )

    assert [i.invoice_id for i in stored(store)] == ["INV-NEW"]
    assert store.rejections == ()


def test_an_empty_source_empties_the_store(raw_row: RowFactory) -> None:
    store = InMemoryInvoiceStore()
    ingest(FakeInvoiceSource(valid_rows(raw_row, 2)), FakeEmbedder(), store)

    summary = ingest(FakeInvoiceSource([]), FakeEmbedder(), store)

    assert store.all_invoices() == []
    assert summary.rows_read == 0
    assert summary.invoices_stored == 0


def test_an_embedder_that_raises_leaves_the_store_as_it_was(
    raw_row: RowFactory,
) -> None:
    store = InMemoryInvoiceStore()
    ingest(
        FakeInvoiceSource(
            [*valid_rows(raw_row, 2), raw_row(row_number=3, region="ANZ")]
        ),
        FakeEmbedder(),
        store,
    )
    before = (stored(store), store.rejections)

    with pytest.raises(RuntimeError, match="the model broke"):
        ingest(FakeInvoiceSource(valid_rows(raw_row, 5)), BrokenEmbedder(), store)

    assert (stored(store), store.rejections) == before


def test_the_store_is_replaced_once_with_everything(raw_row: RowFactory) -> None:
    store = RecordingStore()

    ingest(FakeInvoiceSource(valid_rows(raw_row, 600)), FakeEmbedder(), store)

    assert len(store.replacements) == 1
    assert len(store.replacements[0][0]) == len(store.replacements[0][1]) == 600


def test_texts_are_embedded_in_batches_of_256(raw_row: RowFactory) -> None:
    embedder = RecordingEmbedder()

    ingest(
        FakeInvoiceSource(valid_rows(raw_row, 600)), embedder, InMemoryInvoiceStore()
    )

    assert [len(batch) for batch in embedder.batches] == [256, 256, 88]


def test_each_finished_batch_is_reported_as_done_of_total(
    raw_row: RowFactory,
) -> None:
    reported: list[tuple[int, int]] = []

    ingest(
        FakeInvoiceSource(valid_rows(raw_row, 600)),
        FakeEmbedder(),
        InMemoryInvoiceStore(),
        on_progress=lambda done, total: reported.append((done, total)),
    )

    assert reported == [(256, 600), (512, 600), (600, 600)]


def test_the_total_counts_invoices_not_rows_read(raw_row: RowFactory) -> None:
    rows = [*valid_rows(raw_row, 2), raw_row(row_number=3, region="ANZ")]
    reported: list[tuple[int, int]] = []

    ingest(
        FakeInvoiceSource(rows),
        FakeEmbedder(),
        InMemoryInvoiceStore(),
        on_progress=lambda done, total: reported.append((done, total)),
    )

    assert reported == [(2, 2)]


def test_the_summary_is_a_value_with_the_six_figures(raw_row: RowFactory) -> None:
    summary = ingest(
        FakeInvoiceSource(valid_rows(raw_row, 1)),
        FakeEmbedder(),
        InMemoryInvoiceStore(),
    )

    assert summary == IngestSummary(
        rows_read=1,
        exact_copies_dropped=0,
        identical_after_cleaning_dropped=0,
        conflicts=(),
        rejections=(),
        invoices_stored=1,
    )
