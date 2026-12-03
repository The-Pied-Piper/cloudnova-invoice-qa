"""The ingest use case: read, clean, render, embed and replace the store's contents."""

from collections.abc import Callable
from dataclasses import dataclass

from cloudnova.application.ports import Embedder, InvoiceSource, InvoiceStore, Vector
from cloudnova.domain.cleaning import Conflict, clean_rows
from cloudnova.domain.invoice import Rejection
from cloudnova.domain.sentence import invoice_sentence

EMBEDDING_BATCH_SIZE = 256


@dataclass(frozen=True, slots=True)
class IngestSummary:
    """The figures of one ingest."""

    rows_read: int
    exact_copies_dropped: int
    identical_after_cleaning_dropped: int
    conflicts: tuple[Conflict, ...]
    rejections: tuple[Rejection, ...]
    invoices_stored: int

    @property
    def duplicates_removed(self) -> int:
        """Every row dropped as a copy of another."""
        return self.exact_copies_dropped + self.identical_after_cleaning_dropped


def ingest(
    source: InvoiceSource,
    embedder: Embedder,
    store: InvoiceStore,
    on_progress: Callable[[int, int], None] | None = None,
) -> IngestSummary:
    """Replace the store's contents with the cleaned export; return the figures.

    Texts are embedded in batches; `on_progress` is called with the number of
    invoices embedded so far and the total after each batch. The store is touched
    once, after everything is embedded.
    """
    cleaned = clean_rows(source.rows())
    texts = [invoice_sentence(invoice) for invoice in cleaned.invoices]
    vectors: list[Vector] = []
    for start in range(0, len(texts), EMBEDDING_BATCH_SIZE):
        batch = texts[start : start + EMBEDDING_BATCH_SIZE]
        vectors.extend(embedder.embed_documents(batch))
        if on_progress is not None:
            on_progress(len(vectors), len(texts))
    store.replace_all(cleaned.invoices, vectors, cleaned.rejections)
    return IngestSummary(
        rows_read=cleaned.rows_read,
        exact_copies_dropped=cleaned.exact_copies_dropped,
        identical_after_cleaning_dropped=cleaned.identical_after_cleaning_dropped,
        conflicts=cleaned.conflicts,
        rejections=cleaned.rejections,
        invoices_stored=len(cleaned.invoices),
    )
