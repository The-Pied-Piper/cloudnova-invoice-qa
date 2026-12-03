"""Composition root helper: builds the adapters and starts the command line."""

import sys
from collections.abc import Sequence

from cloudnova.adapter.cli import build_parser, format_progress, format_summary
from cloudnova.adapter.csv_source import CsvInvoiceSource, InvoiceFileError
from cloudnova.adapter.postgres import PostgresInvoiceStore
from cloudnova.application.errors import (
    ApplicationError,
    DatabaseUnreachable,
    InvalidConnectionString,
)
from cloudnova.application.ingest import ingest
from cloudnova.application.ports import Embedder
from cloudnova.settings import Settings


def run(
    settings: Settings, argv: Sequence[str], *, embedder: Embedder | None = None
) -> int:
    """Run the command line and return the exit code.

    The settings are the input the adapters are built from. With no embedder
    given, `ingest` builds the real one.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "ingest":
        return _ingest(settings, embedder)
    parser.print_usage(sys.stderr)
    return 2


def _ingest(settings: Settings, embedder: Embedder | None) -> int:
    try:
        chosen = _real_embedder() if embedder is None else embedder
        summary = ingest(
            CsvInvoiceSource(settings.invoice_csv_path),
            chosen,
            PostgresInvoiceStore(settings.database_url, chosen.vector_size()),
            on_progress=lambda done, total: print(
                format_progress(done, total), file=sys.stderr
            ),
        )
    except InvoiceFileError as error:
        print(f"INVOICE_CSV_PATH: {error}", file=sys.stderr)
        return 1
    except InvalidConnectionString:
        print("DATABASE_URL is not a valid connection string", file=sys.stderr)
        return 1
    except DatabaseUnreachable as error:
        print(f"DATABASE_URL: {error}", file=sys.stderr)
        return 1
    except ApplicationError as error:
        print(error, file=sys.stderr)
        return 1
    print(format_summary(summary))
    return 0


def _real_embedder() -> Embedder:
    """Build the real embedder.

    Its library is imported here, when an embedder is needed, because loading it
    takes time and can print hardware warnings that no other command should show.
    """
    from cloudnova.adapter.embedder import FastembedEmbedder

    return FastembedEmbedder()
