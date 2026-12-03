"""Composition root helper: builds the adapters, the tools and the use cases and
hands them to the command-line adapter."""

from collections.abc import Sequence
from dataclasses import dataclass

from cloudnova.adapter.cli.commands import Commands, ProgressReporter, run_command_line
from cloudnova.adapter.csv_source import CsvInvoiceSource, InvoiceFileError
from cloudnova.adapter.postgres import PostgresInvoiceStore
from cloudnova.application.ask import AskUseCase
from cloudnova.application.calculation_tools import build_calculation_tools
from cloudnova.application.errors import MissingSetting, StoreEmpty
from cloudnova.application.ingest import IngestSummary, ingest
from cloudnova.application.instructions import INSTRUCTIONS
from cloudnova.application.ports import Embedder, InvoiceStore, LanguageModel
from cloudnova.application.search_tool import build_search_tool
from cloudnova.application.tool import Tool
from cloudnova.settings import Settings


@dataclass(frozen=True, slots=True)
class Adapters:
    """The driven adapters; any that is not given is built from the settings."""

    model: LanguageModel | None = None
    store: InvoiceStore | None = None
    embedder: Embedder | None = None


def run(
    settings: Settings, argv: Sequence[str], adapters: Adapters | None = None
) -> int:
    """Run the command line and return the exit code.

    `adapters` replaces the adapters that would be built from the settings.
    """
    given = adapters or Adapters()
    commands = Commands(
        ingest=lambda on_progress: _ingest(settings, given, on_progress),
        ask=lambda: _ask(settings, given),
    )
    return run_command_line(argv, commands, {InvoiceFileError: "INVOICE_CSV_PATH"})


def _ingest(
    settings: Settings, given: Adapters, on_progress: ProgressReporter
) -> IngestSummary:
    embedder = _embedder(given)
    return ingest(
        CsvInvoiceSource(settings.invoice_csv_path),
        embedder,
        _store(settings, given, embedder),
        on_progress=on_progress,
    )


def _ask(settings: Settings, given: Adapters) -> AskUseCase:
    if settings.anthropic_api_key is None:
        raise MissingSetting(
            "ANTHROPIC_API_KEY is not set; `ask` needs your Claude key."
        )
    embedder = _embedder(given)
    store = _store(settings, given, embedder)
    if not store.all_invoices():
        raise StoreEmpty("The store is empty; run `ingest` first.")
    return AskUseCase(
        model=_model(settings.anthropic_api_key, settings, given),
        tools=_tools(store, embedder, settings),
        instructions=INSTRUCTIONS,
        max_rounds=settings.max_tool_rounds,
    )


def _tools(store: InvoiceStore, embedder: Embedder, settings: Settings) -> list[Tool]:
    """The tools the model may call."""
    return [
        build_search_tool(store, embedder, settings.search_top_k),
        *build_calculation_tools(store),
    ]


def _embedder(given: Adapters) -> Embedder:
    """The embedder that was given, or the real one.

    The real one's library is imported here, when an embedder is needed, because
    loading it takes time and can print hardware warnings that no other command
    should show.
    """
    if given.embedder is not None:
        return given.embedder
    from cloudnova.adapter.embedder import FastembedEmbedder

    return FastembedEmbedder()


def _store(settings: Settings, given: Adapters, embedder: Embedder) -> InvoiceStore:
    """The store that was given, or the real one for the embedder's vector size."""
    if given.store is not None:
        return given.store
    return PostgresInvoiceStore(settings.database_url, embedder.vector_size())


def _model(api_key: str, settings: Settings, given: Adapters) -> LanguageModel:
    """The model that was given, or the real one; its SDK is imported when needed."""
    if given.model is not None:
        return given.model
    from cloudnova.adapter.claude import ClaudeLanguageModel

    return ClaudeLanguageModel(api_key=api_key, model=settings.claude_model)
