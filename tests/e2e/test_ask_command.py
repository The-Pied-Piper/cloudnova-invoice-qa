"""The `ask` command's whole path: scripted model, in-memory store, fake embedder and
the real search tool, through the composition root's `run`."""

from collections.abc import Sequence

import pytest
from conftest import RowFactory
from fakes import FakeEmbedder, InMemoryInvoiceStore, ScriptedLanguageModel
from store_contract import vector_at

from cloudnova.application.errors import (
    ApplicationError,
    DatabaseUnreachable,
    ModelRefused,
    ModelUnavailable,
)
from cloudnova.application.instructions import INSTRUCTIONS
from cloudnova.application.ports import (
    FinalAnswer,
    InvoiceStore,
    LanguageModel,
    ModelStep,
    NearestInvoices,
    ToolCalls,
    Vector,
)
from cloudnova.application.tool import Tool, ToolCall, ToolResult
from cloudnova.domain.cleaning import clean_row
from cloudnova.domain.invoice import Invoice, Rejection
from cloudnova.settings import Settings, settings_from_mapping
from cloudnova.wiring import Adapters, run

KEY = "sk-ant-secret-value-1234"
QUESTION = "Was Initech Corp's most recent invoice paid?"
ANSWER = (
    "Yes. Initech Corp's most recent invoice, INV-000012 dated 2026-01-16, is paid."
)
SEARCH = ToolCall(
    name="search",
    arguments={
        "query": "most recent invoice",
        "account_name": "Initech Corp",
        "limit": 12,
    },
)
NO_RECORDS_WARNING = "Warning: no records were consulted for this answer."


class AxisEmbedder(FakeEmbedder):
    """Every query lies on the first axis, so the stored vectors decide the order."""

    def embed_query(self, text: str) -> Vector:
        return vector_at(0.0, self.vector_size())


class UnreachableStore(InvoiceStore):
    """A store whose database does not answer."""

    def __init__(self, message: str) -> None:
        self._message = message

    def replace_all(
        self,
        invoices: Sequence[Invoice],
        vectors: Sequence[Vector],
        rejections: Sequence[Rejection],
    ) -> None:
        raise DatabaseUnreachable(self._message)

    def all_invoices(self) -> list[Invoice]:
        raise DatabaseUnreachable(self._message)

    def nearest(
        self, vector: Vector, limit: int, account_name: str | None = None
    ) -> NearestInvoices:
        raise DatabaseUnreachable(self._message)

    def get_invoice(self, invoice_id: str) -> Invoice | None:
        raise DatabaseUnreachable(self._message)


class RaisingModel(LanguageModel):
    def __init__(self, error: ApplicationError) -> None:
        self._error = error

    def start(
        self, instructions: str, question: str, tools: Sequence[Tool]
    ) -> ModelStep:
        raise self._error

    def send_tool_results(self, results: Sequence[ToolResult]) -> ModelStep:
        raise self._error


def initech_store(raw_row: RowFactory, count: int = 12) -> InMemoryInvoiceStore:
    """`count` paid invoices of Initech Corp, INV-000001 upward, the last dated
    2026-01-16; invoice n is nearer the query than invoice n + 1."""
    invoices: list[Invoice] = []
    for number in range(1, count + 1):
        invoice = clean(raw_row, number, count)
        invoices.append(invoice)
    store = InMemoryInvoiceStore()
    store.replace_all(
        invoices, [vector_at(0.01 * n, 8) for n in range(1, count + 1)], []
    )
    return store


def clean(raw_row: RowFactory, number: int, count: int) -> Invoice:
    invoice = clean_row(
        raw_row(
            row_number=number,
            invoice_id=f"INV-{number:06d}",
            account_name="Initech Corp",
            status="paid",
            invoice_date=f"01/{16 - (count - number):02d}/2026",
        )
    )
    assert isinstance(invoice, Invoice)
    return invoice


def settings(**extra: str) -> Settings:
    return settings_from_mapping({"ANTHROPIC_API_KEY": KEY, **extra})


def adapters(model: LanguageModel, store: InvoiceStore | None = None) -> Adapters:
    return Adapters(
        model=model,
        store=store if store is not None else InMemoryInvoiceStore(),
        embedder=AxisEmbedder(),
    )


def worked_example_model() -> ScriptedLanguageModel:
    return ScriptedLanguageModel([ToolCalls(calls=(SEARCH,)), FinalAnswer(text=ANSWER)])


FIRST_TEN = ", ".join(f"INV-{n:06d}" for n in range(1, 11))
ALL_TWELVE = ", ".join(f"INV-{n:06d}" for n in range(1, 13))
WORKED_EXAMPLE = (
    f"{ANSWER}\n"
    "\n"
    "Sources\n"
    '1. search: query "most recent invoice", account "Initech Corp", 12 results\n'
    f"   12 invoices: {FIRST_TEN}, and 2 more\n"
)
WORKED_EXAMPLE_ALL = (
    f"{ANSWER}\n"
    "\n"
    "Sources\n"
    '1. search: query "most recent invoice", account "Initech Corp", 12 results\n'
    f"   12 invoices: {ALL_TWELVE}\n"
)


def test_the_scripted_worked_example_prints_the_answer_then_the_sources(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    model = worked_example_model()

    code = run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row)))

    captured = capsys.readouterr()
    assert captured.out == WORKED_EXAMPLE
    assert captured.err == ""
    assert code == 0


@pytest.mark.parametrize(
    "argv",
    [
        ["ask", "--all-citations", QUESTION],
        ["ask", QUESTION, "--all-citations"],
    ],
)
def test_all_citations_prints_every_invoice_id(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    code = run(
        settings(), argv, adapters(worked_example_model(), initech_store(raw_row))
    )

    captured = capsys.readouterr()
    assert captured.out == WORKED_EXAMPLE_ALL
    assert code == 0


def test_the_model_gets_the_question_the_instructions_and_the_search_tool(
    raw_row: RowFactory,
) -> None:
    model = worked_example_model()

    run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row)))

    assert model.question == QUESTION
    assert model.instructions == INSTRUCTIONS
    assert "search" in [tool.name for tool in model.tools]


def test_the_search_result_sent_back_carries_all_the_ids_and_a_count_line(
    raw_row: RowFactory,
) -> None:
    model = worked_example_model()

    run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row)))

    ((result,),) = model.tool_results
    assert result.invoice_ids == tuple(f"INV-{n:06d}" for n in range(1, 13))
    assert result.text.splitlines()[0] == "Initech Corp has 12 invoices; showing 12"


@pytest.mark.parametrize(
    ("count", "listed"),
    [
        (10, ", ".join(f"INV-{n:06d}" for n in range(1, 11))),
        (11, f"{FIRST_TEN}, and 1 more"),
    ],
)
def test_only_the_first_ten_ids_are_listed_with_a_note_of_how_many_more(
    raw_row: RowFactory,
    capsys: pytest.CaptureFixture[str],
    count: int,
    listed: str,
) -> None:
    search = ToolCall(name="search", arguments={"query": "invoices", "limit": count})
    model = ScriptedLanguageModel(
        [ToolCalls(calls=(search,)), FinalAnswer(text="Found them.")]
    )

    run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row, count)))

    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == f"   {count} invoices: {listed}"


def test_an_answer_with_no_tool_call_is_printed_with_a_warning_and_exits_zero(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    model = ScriptedLanguageModel([FinalAnswer(text="It is fine.")])

    code = run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row)))

    assert capsys.readouterr().out == f"It is fine.\n\n{NO_RECORDS_WARNING}\n"
    assert code == 0


def test_a_failed_tool_call_is_listed_with_its_error_and_the_command_carries_on(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    nosuch = ToolCall(name="nosuch", arguments={})
    model = ScriptedLanguageModel(
        [ToolCalls(calls=(nosuch,)), FinalAnswer(text="I could not look that up.")]
    )

    code = run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row)))

    out = capsys.readouterr().out
    ((error,),) = model.tool_results
    assert error.is_error
    assert out.startswith("I could not look that up.\n")
    assert "Sources\n1. nosuch" in out
    assert error.text in out
    assert NO_RECORDS_WARNING not in out
    assert code == 0


def test_the_round_limit_reports_that_it_could_not_finish_and_exits_non_zero(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    search = ToolCall(name="search", arguments={"query": "invoices", "limit": 3})
    model = ScriptedLanguageModel([ToolCalls(calls=(search,))] * 3)

    code = run(
        settings(MAX_TOOL_ROUNDS="2"),
        ["ask", QUESTION],
        adapters(model, initech_store(raw_row)),
    )

    captured = capsys.readouterr()
    assert code != 0
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert lines[0] == (
        "Could not finish: the model was still calling tools after 2 rounds "
        "(MAX_TOOL_ROUNDS)."
    )
    assert "Sources" in lines
    assert any(line.startswith("1. search: ") for line in lines)
    assert any(line.startswith("2. search: ") for line in lines)
    assert not any(line.startswith("3. ") for line in lines)
    assert len(model.tool_results) == 2


def test_a_missing_key_stops_the_command_before_anything_is_sent(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    model = worked_example_model()

    code = run(
        settings_from_mapping({}),
        ["ask", QUESTION],
        adapters(model, initech_store(raw_row)),
    )

    captured = capsys.readouterr()
    assert code != 0
    assert "ANTHROPIC_API_KEY" in captured.err
    assert captured.out == ""
    assert model.instructions is None


def test_a_missing_key_stops_the_command_at_start_up_with_no_adapters_built(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = run(settings_from_mapping({}), ["ask", QUESTION])

    captured = capsys.readouterr()
    assert code != 0
    assert "ANTHROPIC_API_KEY" in captured.err
    assert captured.out == ""


def test_the_key_is_checked_before_the_store_is_looked_at(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = run(
        settings_from_mapping({}),
        ["ask", QUESTION],
        adapters(worked_example_model(), InMemoryInvoiceStore()),
    )

    err = capsys.readouterr().err
    assert code != 0
    assert "ANTHROPIC_API_KEY" in err
    assert "ingest" not in err


def test_an_empty_store_stops_the_command_with_a_message_to_run_ingest(
    capsys: pytest.CaptureFixture[str],
) -> None:
    model = worked_example_model()

    code = run(settings(), ["ask", QUESTION], adapters(model, InMemoryInvoiceStore()))

    captured = capsys.readouterr()
    assert code != 0
    assert "ingest" in captured.err
    assert captured.out == ""
    assert model.instructions is None


def test_an_unreachable_database_stops_the_command_with_the_adapters_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    message = "Cannot reach the database at db.example:5432; check DATABASE_URL."
    model = worked_example_model()

    code = run(
        settings(), ["ask", QUESTION], adapters(model, UnreachableStore(message))
    )

    captured = capsys.readouterr()
    assert code != 0
    assert message in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""
    assert model.instructions is None


@pytest.mark.parametrize(
    "error",
    [
        ModelUnavailable("The model could not be reached. Try again later."),
        ModelRefused("The model declined to answer this question."),
    ],
)
def test_a_model_error_prints_a_plain_message_and_exits_non_zero(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str], error: ApplicationError
) -> None:
    code = run(
        settings(),
        ["ask", QUESTION],
        adapters(RaisingModel(error), initech_store(raw_row)),
    )

    captured = capsys.readouterr()
    assert code != 0
    assert str(error) in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""


@pytest.mark.parametrize("question", ["", "   "])
def test_a_blank_question_is_a_usage_error(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str], question: str
) -> None:
    model = worked_example_model()

    code = run(settings(), ["ask", question], adapters(model, initech_store(raw_row)))

    captured = capsys.readouterr()
    assert code == 2
    assert captured.err.strip()
    assert captured.out == ""
    assert model.instructions is None


def test_the_key_never_appears_in_the_output(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    store = initech_store(raw_row)
    run(settings(), ["ask", QUESTION], adapters(worked_example_model(), store))
    first = capsys.readouterr()
    search = ToolCall(name="search", arguments={"query": "invoices", "limit": 3})
    looping = ScriptedLanguageModel([ToolCalls(calls=(search,))] * 2)
    run(
        settings(MAX_TOOL_ROUNDS="1"),
        ["ask", QUESTION],
        adapters(looping, store),
    )
    second = capsys.readouterr()

    assert KEY not in first.out + first.err + second.out + second.err


@pytest.mark.parametrize("text", ["", "  \n "])
def test_an_empty_final_answer_is_a_plain_error_and_prints_nothing_on_stdout(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    model = ScriptedLanguageModel([FinalAnswer(text=text)])

    code = run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row)))

    captured = capsys.readouterr()
    assert code != 0
    assert captured.out == ""
    assert captured.err.strip()
    assert "Traceback" not in captured.err


COUNT = ToolCall(
    name="count",
    arguments={"records": "invoices", "filters": {"status": ["paid"]}},
)
COUNT_ANSWER = "All 12 of Initech Corp's invoices are paid."
COUNT_SOURCES = (
    f"{COUNT_ANSWER}\n"
    "\n"
    "Sources\n"
    '1. count: {"records": "invoices", "filters": {"status": ["paid"]}}\n'
    f"   12 invoices: {FIRST_TEN}, and 2 more\n"
)


def test_the_model_gets_search_sum_count_and_average_in_that_order(
    raw_row: RowFactory,
) -> None:
    model = worked_example_model()

    run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row)))

    assert [tool.name for tool in model.tools] == ["search", "sum", "count", "average"]


def test_a_scripted_count_call_prints_its_source_like_a_search_source(
    raw_row: RowFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    model = ScriptedLanguageModel(
        [ToolCalls(calls=(COUNT,)), FinalAnswer(text=COUNT_ANSWER)]
    )

    code = run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row)))

    captured = capsys.readouterr()
    assert captured.out == COUNT_SOURCES
    assert captured.err == ""
    assert code == 0


def test_the_count_result_sent_back_carries_all_the_ids_and_the_share_line(
    raw_row: RowFactory,
) -> None:
    model = ScriptedLanguageModel(
        [ToolCalls(calls=(COUNT,)), FinalAnswer(text=COUNT_ANSWER)]
    )

    run(settings(), ["ask", QUESTION], adapters(model, initech_store(raw_row)))

    ((result,),) = model.tool_results
    assert not result.is_error
    assert result.invoice_ids == tuple(f"INV-{n:06d}" for n in range(1, 13))
    assert "12 of 12 (100.0%) of all invoices matched the filters" in (
        result.text.splitlines()
    )
