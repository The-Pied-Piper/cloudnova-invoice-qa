"""The port interfaces: everything outside the process, in the core's own types."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Protocol

from cloudnova.application.tool import Tool, ToolCall, ToolResult
from cloudnova.domain.invoice import Invoice, RawRow, Rejection

type Vector = Sequence[float]


@dataclass(frozen=True, slots=True)
class NearestInvoices:
    """The nearest invoices, nearest first, and how many invoices were searched."""

    invoices: tuple[Invoice, ...]
    matched: int


@dataclass(frozen=True, slots=True)
class FinalAnswer:
    """A model step that ends the conversation with an answer."""

    text: str


@dataclass(frozen=True, slots=True)
class ToolCalls:
    """A model step that asks for tools to be run."""

    calls: tuple[ToolCall, ...]


type ModelStep = FinalAnswer | ToolCalls


class InvoiceSource(Protocol):
    """Where raw rows come from."""

    def rows(self) -> Iterator[RawRow]:
        """Yield every raw row, unmodified."""
        ...


class Embedder(Protocol):
    """Turns text into vectors."""

    def vector_size(self) -> int:
        """Return the length of every vector."""
        ...

    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        """Embed document texts, one vector per text, in order."""
        ...

    def embed_query(self, text: str) -> Vector:
        """Embed one query text."""
        ...


class InvoiceStore(Protocol):
    """Holds cleaned invoices and their vectors."""

    def replace_all(
        self,
        invoices: Sequence[Invoice],
        vectors: Sequence[Vector],
        rejections: Sequence[Rejection],
    ) -> None:
        """Replace all contents; the vector at position i belongs to invoice i."""
        ...

    def all_invoices(self) -> list[Invoice]:
        """Return every cleaned invoice."""
        ...

    def nearest(
        self, vector: Vector, limit: int, account_name: str | None = None
    ) -> NearestInvoices:
        """Return up to `limit` invoices nearest by cosine distance.

        With an account name, search only that account's invoices, ignoring case.
        A limit of 0 returns no invoices and still reports how many matched; a
        limit below 0 raises ValueError.
        """
        ...

    def get_invoice(self, invoice_id: str) -> Invoice | None:
        """Return one invoice by ID, or None if there is none."""
        ...


class LanguageModel(Protocol):
    """A conversation with a model that can ask for tools."""

    def start(
        self, instructions: str, question: str, tools: Sequence[Tool]
    ) -> ModelStep:
        """Start a conversation and return its first step."""
        ...

    def send_tool_results(self, results: Sequence[ToolResult]) -> ModelStep:
        """Send results in the order the tools were requested; return the next step."""
        ...
