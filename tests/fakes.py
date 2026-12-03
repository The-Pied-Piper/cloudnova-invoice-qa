"""The test fakes, one per port: what the spec's port table lists as the test fake."""

import hashlib
import math
from collections.abc import Iterator, Sequence

from cloudnova.application.ports import (
    Embedder,
    InvoiceSource,
    InvoiceStore,
    LanguageModel,
    ModelStep,
    NearestInvoices,
    Vector,
)
from cloudnova.application.tool import Tool, ToolResult
from cloudnova.domain.invoice import Invoice, RawRow, Rejection

DEFAULT_VECTOR_SIZE = 8


class FakeInvoiceSource(InvoiceSource):
    """An in-memory list of raw rows."""

    def __init__(self, rows: Sequence[RawRow]) -> None:
        self._rows = tuple(rows)

    def rows(self) -> Iterator[RawRow]:
        yield from self._rows


class FakeEmbedder(Embedder):
    """Vectors derived from the text with a hash, so they are the same on every run.

    The query form of a text is hashed with a different prefix from the document
    form, so the two differ.
    """

    def __init__(self, size: int = DEFAULT_VECTOR_SIZE) -> None:
        self._size = size

    def vector_size(self) -> int:
        return self._size

    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        return [self._vector("passage: " + text) for text in texts]

    def embed_query(self, text: str) -> Vector:
        return self._vector("query: " + text)

    def _vector(self, text: str) -> Vector:
        vector: list[float] = []
        counter = 0
        while len(vector) < self._size:
            digest = hashlib.sha256(f"{counter}|{text}".encode()).digest()
            vector.extend(byte / 127.5 - 1.0 for byte in digest)
            counter += 1
        return vector[: self._size]


def cosine_distance(left: Vector, right: Vector) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norms = math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
    return 1.0 - dot / norms


class InMemoryInvoiceStore(InvoiceStore):
    """Keeps the invoices, their vectors and the rejects in lists."""

    def __init__(self) -> None:
        self._invoices: list[Invoice] = []
        self._vectors: list[Vector] = []
        self.rejections: tuple[Rejection, ...] = ()

    def replace_all(
        self,
        invoices: Sequence[Invoice],
        vectors: Sequence[Vector],
        rejections: Sequence[Rejection],
    ) -> None:
        assert len(invoices) == len(vectors), "one vector for each invoice"
        self._invoices = list(invoices)
        self._vectors = list(vectors)
        self.rejections = tuple(rejections)

    def all_invoices(self) -> list[Invoice]:
        return list(self._invoices)

    def nearest(
        self, vector: Vector, limit: int, account_name: str | None = None
    ) -> NearestInvoices:
        if limit < 0:
            raise ValueError("limit must be 0 or more")
        candidates = [
            (cosine_distance(vector, stored), invoice)
            for invoice, stored in zip(self._invoices, self._vectors, strict=True)
            if account_name is None
            or invoice.account_name.casefold() == account_name.casefold()
        ]
        candidates.sort(key=lambda pair: pair[0])
        return NearestInvoices(
            invoices=tuple(invoice for _, invoice in candidates[:limit]),
            matched=len(candidates),
        )

    def get_invoice(self, invoice_id: str) -> Invoice | None:
        for invoice in self._invoices:
            if invoice.invoice_id == invoice_id:
                return invoice
        return None


class ScriptExhausted(AssertionError):  # noqa: N818 (a test failure, not an error)
    """The code under test asked the scripted model for more steps than it holds."""


class ScriptedLanguageModel(LanguageModel):
    """Returns the scripted steps in order and records what it was sent."""

    def __init__(self, script: Sequence[ModelStep]) -> None:
        self._script = list(script)
        self._next = 0
        self.instructions: str | None = None
        self.question: str | None = None
        self.tools: tuple[Tool, ...] = ()
        self.tool_results: list[tuple[ToolResult, ...]] = []

    def start(
        self, instructions: str, question: str, tools: Sequence[Tool]
    ) -> ModelStep:
        self.instructions = instructions
        self.question = question
        self.tools = tuple(tools)
        return self._step()

    def send_tool_results(self, results: Sequence[ToolResult]) -> ModelStep:
        self.tool_results.append(tuple(results))
        return self._step()

    def _step(self) -> ModelStep:
        if self._next >= len(self._script):
            raise ScriptExhausted(
                f"the script holds {len(self._script)} steps and step "
                f"{self._next + 1} was asked for"
            )
        step = self._script[self._next]
        self._next += 1
        return step
