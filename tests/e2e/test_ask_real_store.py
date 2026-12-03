"""`ask` end to end against Postgres: real store, scripted model, fake embedder.

The store is the test database of `tests/database.py`, never the `cloudnova` one.
"""

import pytest
from conftest import RowFactory
from database import UNPARSEABLE_URLS, clean_database
from fakes import (
    FakeEmbedder,
    FakeInvoiceSource,
    InMemoryInvoiceStore,
    ScriptedLanguageModel,
)

from cloudnova.adapter.postgres import PostgresInvoiceStore
from cloudnova.application.ingest import ingest
from cloudnova.application.ports import FinalAnswer, ToolCalls
from cloudnova.application.tool import ToolCall
from cloudnova.settings import Settings, settings_from_mapping
from cloudnova.wiring import Adapters, run

KEY = "sk-ant-secret-value-1234"
SECRET = "s3cr3tpw-9876"
QUESTION = "Was Initech Corp's most recent invoice paid?"
ANSWER = "Yes. Initech Corp's most recent invoice, INV-000012, is paid."
SEARCH = ToolCall(
    name="search",
    arguments={
        "query": "most recent invoice",
        "account_name": "Initech Corp",
        "limit": 12,
    },
)
SIZE = FakeEmbedder().vector_size()


@pytest.fixture
def database_url() -> str:
    return clean_database()


def settings_for(database_url: str) -> Settings:
    return settings_from_mapping(
        {"ANTHROPIC_API_KEY": KEY, "DATABASE_URL": database_url}
    )


def scripted() -> ScriptedLanguageModel:
    return ScriptedLanguageModel([ToolCalls(calls=(SEARCH,)), FinalAnswer(text=ANSWER)])


def ingest_initech(database_url: str, raw_row: RowFactory) -> list[str]:
    """Ingest 12 Initech Corp invoices into Postgres with the fake embedder.

    Returns the invoice IDs in the order the fake embedder finds them nearest to
    the scripted query, as an in-memory store holding the same vectors gives them.
    """
    rows = [
        raw_row(
            row_number=n,
            invoice_id=f"INV-{n:06d}",
            account_name="Initech Corp",
            status="paid",
            invoice_date=f"01/{n + 4:02d}/2026",
        )
        for n in range(1, 13)
    ]
    embedder = FakeEmbedder()
    ingest(
        FakeInvoiceSource(rows),
        embedder,
        PostgresInvoiceStore(database_url=database_url, vector_size=SIZE),
    )
    oracle = InMemoryInvoiceStore()
    ingest(FakeInvoiceSource(rows), embedder, oracle)
    found = oracle.nearest(
        embedder.embed_query("most recent invoice"), 12, "Initech Corp"
    )
    return [invoice.invoice_id for invoice in found.invoices]


def test_ask_with_no_store_given_builds_the_real_one_and_prints_its_sources(
    database_url: str, raw_row: RowFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    order = ingest_initech(database_url, raw_row)
    model = scripted()

    code = run(
        settings_for(database_url),
        ["ask", QUESTION],
        adapters=Adapters(model=model, embedder=FakeEmbedder()),
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out == (
        f"{ANSWER}\n"
        "\n"
        "Sources\n"
        '1. search: query "most recent invoice", account "Initech Corp", 12 results\n'
        f"   12 invoices: {', '.join(order[:10])}, and 2 more\n"
    )
    ((result,),) = model.tool_results
    assert result.invoice_ids == tuple(order)
    assert result.text.splitlines()[0] == "Initech Corp has 12 invoices; showing 12"


def test_all_citations_lists_every_id_from_the_real_store(
    database_url: str, raw_row: RowFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    order = ingest_initech(database_url, raw_row)

    code = run(
        settings_for(database_url),
        ["ask", "--all-citations", QUESTION],
        adapters=Adapters(model=scripted(), embedder=FakeEmbedder()),
    )

    assert code == 0
    assert capsys.readouterr().out.splitlines()[-1] == (
        f"   12 invoices: {', '.join(order)}"
    )


def test_ask_on_a_database_that_was_never_ingested_says_to_run_ingest(
    database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    model = scripted()

    code = run(
        settings_for(database_url),
        ["ask", QUESTION],
        adapters=Adapters(model=model, embedder=FakeEmbedder()),
    )

    captured = capsys.readouterr()
    assert code == 1
    assert "ingest" in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""
    assert model.instructions is None


def test_an_unreachable_database_stops_ask_naming_the_setting_and_the_host(
    capsys: pytest.CaptureFixture[str],
) -> None:
    model = scripted()
    settings = settings_for(f"postgresql://someone:{SECRET}@127.0.0.1:1/nowhere")

    code = run(
        settings,
        ["ask", QUESTION],
        adapters=Adapters(model=model, embedder=FakeEmbedder()),
    )

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "DATABASE_URL" in captured.err
    assert "127.0.0.1" in captured.err
    assert SECRET not in captured.err
    assert "Traceback" not in captured.err
    assert model.instructions is None


def test_a_password_with_an_at_sign_never_reaches_the_user_of_ask(
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = settings_for("postgresql://u:s3@cr3t@127.0.0.1:1/db")

    code = run(
        settings,
        ["ask", QUESTION],
        adapters=Adapters(model=scripted(), embedder=FakeEmbedder()),
    )

    err = capsys.readouterr().err
    assert code == 1
    assert "DATABASE_URL" in err
    assert "cr3t" not in err
    assert "s3" not in err


@pytest.mark.parametrize("url", UNPARSEABLE_URLS)
def test_a_connection_string_that_cannot_be_used_gives_ask_one_plain_message(
    url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    model = scripted()

    code = run(
        settings_for(url),
        ["ask", QUESTION],
        adapters=Adapters(model=model, embedder=FakeEmbedder()),
    )

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err == "DATABASE_URL is not a valid connection string\n"
    assert model.instructions is None
