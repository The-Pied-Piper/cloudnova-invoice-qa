"""The `eval` command's whole path through the composition root's `run`: the start-up
checks, tools mode, and full mode through the real ask use case with a scripted
model, the in-memory store and the fake embedder."""

from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest
from conftest import RowFactory
from fakes import FakeEmbedder, InMemoryInvoiceStore, ScriptedLanguageModel
from store_contract import make_invoice, vector_at

from cloudnova.application.errors import (
    ApplicationError,
    DatabaseUnreachable,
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
from cloudnova.application.tool import Tool, ToolCall
from cloudnova.domain.invoice import Invoice, Rejection
from cloudnova.settings import Settings, settings_from_mapping
from cloudnova.wiring import Adapters, run

KEY = "sk-ant-secret-value-1234"
SEARCH = ToolCall(name="search", arguments={"query": "invoices", "limit": 3})
CITED = "INV-100001, INV-100002, INV-100003"

CASES = """
[[case]]
number = 1
title = "first"
question = "How much is the first?"
full = [{ kind = "money", value = "100.50" }]

[[case.request]]
tool = "count"
arguments = { records = "invoices" }
expect = [{ kind = "count", value = "12" }]

[[case]]
number = 2
title = "second"
question = "Which region is the second?"
full = [{ kind = "text", value = "LATAM" }]

[[case]]
number = 3
title = "third"
question = "How many are the third?"
full = [{ kind = "count", value = "903" }]
"""

FIRST_ONLY = CASES[: CASES.index("[[case]]\nnumber = 2")]
CORRECT_1: list[ModelStep] = [
    ToolCalls(calls=(SEARCH,)),
    FinalAnswer(text="The first is $100.50."),
]
CORRECT_2: list[ModelStep] = [
    ToolCalls(calls=(SEARCH,)),
    FinalAnswer(text="It is LATAM."),
]
CORRECT_3: list[ModelStep] = [
    ToolCalls(calls=(SEARCH,)),
    FinalAnswer(text="There are 903."),
]


class AxisEmbedder(FakeEmbedder):
    """Every query lies on the first axis, so the stored vectors decide the order."""

    def embed_query(self, text: str) -> Vector:
        return vector_at(0.0, self.vector_size())


class RecordingModel(ScriptedLanguageModel):
    """A scripted model that also keeps every question it was started with, and
    raises the given error when started with a given question."""

    def __init__(
        self,
        script: Sequence[ModelStep],
        errors: Mapping[str, ApplicationError] | None = None,
    ) -> None:
        super().__init__(script)
        self.questions: list[str] = []
        self._errors = dict(errors or {})

    def start(
        self, instructions: str, question: str, tools: Sequence[Tool]
    ) -> ModelStep:
        self.questions.append(question)
        if question in self._errors:
            raise self._errors[question]
        return super().start(instructions, question, tools)


class UnreachableStore(InvoiceStore):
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


def twelve_invoices(raw_row: RowFactory) -> InMemoryInvoiceStore:
    """INV-100001 to INV-100012; invoice n is nearer a query than invoice n + 1."""
    invoices = [make_invoice(raw_row, n, "Initech Corp") for n in range(1, 13)]
    store = InMemoryInvoiceStore()
    store.replace_all(invoices, [vector_at(0.01 * n, 8) for n in range(1, 13)], [])
    return store


def cases_file(tmp_path: Path, text: str = CASES) -> Path:
    path = tmp_path / "cases.toml"
    path.write_text(text, encoding="utf-8")
    return path


def settings(
    cases_path: Path, with_key: bool = True, max_rounds: str | None = None
) -> Settings:
    key = {"ANTHROPIC_API_KEY": KEY} if with_key else {}
    rounds = {"MAX_TOOL_ROUNDS": max_rounds} if max_rounds else {}
    return settings_from_mapping({**key, "EVAL_CASES_PATH": str(cases_path), **rounds})


def adapters(model: LanguageModel, store: InvoiceStore) -> Adapters:
    return Adapters(model=model, store=store, embedder=AxisEmbedder())


def case_lines(out: str) -> list[str]:
    """The lines that start a case: a number, two spaces, a result."""
    return [line for line in out.splitlines() if line[:1].isdigit()]


def block(out: str, number: int) -> list[str]:
    """The case's line and the indented lines that follow it."""
    lines = out.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"{number}  "))
    end = start + 1
    while end < len(lines) and lines[end].startswith("    "):
        end += 1
    return lines[start:end]


def results(out: str) -> list[str]:
    return [line.split("  ")[1] for line in case_lines(out) if "cases:" not in line]


# Start-up


def test_tools_mode_needs_no_key_and_never_starts_the_model(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    model = RecordingModel([])

    code = run(
        settings(cases_file(tmp_path, FIRST_ONLY), with_key=False),
        ["eval", "--mode", "tools"],
        adapters(model, twelve_invoices(raw_row)),
    )

    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert code == 0
    assert model.questions == []
    assert captured.err == ""
    assert lines[0].startswith("1  pass  first  ")
    assert lines[1].startswith("1 cases: 1 as expected, 0 not as expected, ")


def test_full_mode_without_a_key_stops_at_start_up_naming_the_setting(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    model = RecordingModel(CORRECT_1)

    code = run(
        settings(cases_file(tmp_path), with_key=False),
        ["eval", "--mode", "full"],
        adapters(model, twelve_invoices(raw_row)),
    )

    captured = capsys.readouterr()
    assert code != 0
    assert "ANTHROPIC_API_KEY" in captured.err
    assert captured.out == ""
    assert model.questions == []


def test_full_mode_without_a_key_builds_no_adapter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = run(
        settings(cases_file(tmp_path), with_key=False), ["eval", "--mode", "full"]
    )

    captured = capsys.readouterr()
    assert code != 0
    assert "ANTHROPIC_API_KEY" in captured.err
    assert captured.out == ""


def test_the_key_is_checked_before_the_store_is_looked_at_in_full_mode(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = run(
        settings(cases_file(tmp_path), with_key=False),
        ["eval", "--mode", "full"],
        adapters(RecordingModel([]), InMemoryInvoiceStore()),
    )

    err = capsys.readouterr().err
    assert code != 0
    assert "ANTHROPIC_API_KEY" in err
    assert "ingest" not in err


@pytest.mark.parametrize("argv", [["eval"], ["eval", "--mode", "full"]])
def test_an_empty_store_stops_either_mode_with_a_message_to_run_ingest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    model = RecordingModel(CORRECT_1)

    code = run(
        settings(cases_file(tmp_path)), argv, adapters(model, InMemoryInvoiceStore())
    )

    captured = capsys.readouterr()
    assert code != 0
    assert "ingest" in captured.err
    assert captured.out == ""
    assert model.questions == []


@pytest.mark.parametrize("argv", [["eval"], ["eval", "--mode", "full"]])
def test_an_unreachable_database_stops_either_mode_with_the_adapters_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    message = "Cannot reach the database at db.example:5432; check DATABASE_URL."
    model = RecordingModel(CORRECT_1)

    code = run(
        settings(cases_file(tmp_path)), argv, adapters(model, UnreachableStore(message))
    )

    captured = capsys.readouterr()
    assert code != 0
    assert message in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""
    assert model.questions == []


@pytest.mark.parametrize("argv", [["eval"], ["eval", "--mode", "full"]])
def test_a_missing_cases_file_stops_the_command_naming_the_setting(
    raw_row: RowFactory,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    code = run(
        settings(tmp_path / "nowhere.toml"),
        argv,
        adapters(RecordingModel([]), twelve_invoices(raw_row)),
    )

    captured = capsys.readouterr()
    assert code != 0
    assert "EVAL_CASES_PATH" in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""


MISTYPED_CASES = [
    ("[[case.request]]", "[[case.requests]]"),
    ("expect = ", "expected = "),
    ("[[case]]", "[[cases]]"),
]


@pytest.mark.parametrize(("old", "new"), MISTYPED_CASES)
def test_a_mistyped_cases_file_stops_the_command_and_passes_nothing(
    raw_row: RowFactory,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    old: str,
    new: str,
) -> None:
    assert old in CASES
    code = run(
        settings(cases_file(tmp_path, CASES.replace(old, new))),
        ["eval"],
        adapters(RecordingModel([]), twelve_invoices(raw_row)),
    )

    captured = capsys.readouterr()
    assert code != 0
    assert "EVAL_CASES_PATH" in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""


UNREADABLE_CASES = [
    CASES.replace('value = "12"', 'value = "1e999999999999"'),
    CASES.replace(
        'arguments = { records = "invoices" }',
        "arguments = { records = " + "[" * 500 + "]" * 500 + " }",
    ),
    CASES.replace(
        '{ kind = "text", value = "LATAM" }', '{ kind = "text", value = "" }'
    ),
    "case = " + "[" * 5_000 + "]" * 5_000,
    "this is not TOML",
]


@pytest.mark.parametrize("text", UNREADABLE_CASES)
@pytest.mark.parametrize("argv", [["eval"], ["eval", "--mode", "full"]])
def test_a_cases_file_that_cannot_be_used_stops_the_command_with_a_plain_message(
    raw_row: RowFactory,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    text: str,
    argv: list[str],
) -> None:
    assert text != CASES
    model = RecordingModel([])
    code = run(
        settings(cases_file(tmp_path, text)),
        argv,
        adapters(model, twelve_invoices(raw_row)),
    )

    captured = capsys.readouterr()
    assert code != 0
    assert "EVAL_CASES_PATH" in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""
    assert model.questions == []


def test_the_default_mode_is_tools_and_mode_full_starts_the_model(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = cases_file(tmp_path, FIRST_ONLY)
    store = twelve_invoices(raw_row)
    tools_model = RecordingModel(CORRECT_1)
    full_model = RecordingModel(CORRECT_1)

    run(settings(path), ["eval"], adapters(tools_model, store))
    capsys.readouterr()
    run(settings(path), ["eval", "--mode", "full"], adapters(full_model, store))

    assert tools_model.questions == []
    assert full_model.questions == ["How much is the first?"]


# Full mode


def run_full(
    raw_row: RowFactory,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    model: RecordingModel,
    text: str = CASES,
    max_rounds: str | None = None,
) -> tuple[int, str, str]:
    code = run(
        settings(cases_file(tmp_path, text), max_rounds=max_rounds),
        ["eval", "--mode", "full"],
        adapters(model, twelve_invoices(raw_row)),
    )
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_full_mode_passes_every_case_answered_correctly_with_its_citations(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    model = RecordingModel(CORRECT_1 + CORRECT_2 + CORRECT_3)

    code, out, err = run_full(raw_row, tmp_path, capsys, model)

    assert code == 0
    assert err == ""
    assert results(out) == ["pass", "pass", "pass"]
    assert [line.split("  ")[2] for line in case_lines(out)[:3]] == [
        "first",
        "second",
        "third",
    ]
    assert case_lines(out)[3].startswith("3 cases: 3 as expected, 0 not as expected")


def test_each_case_starts_a_fresh_conversation_with_the_instructions_and_tools(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    model = RecordingModel(CORRECT_1 + CORRECT_2 + CORRECT_3)

    run_full(raw_row, tmp_path, capsys, model)

    assert model.questions == [
        "How much is the first?",
        "Which region is the second?",
        "How many are the third?",
    ]
    assert model.instructions == INSTRUCTIONS
    assert "search" in [tool.name for tool in model.tools]
    assert len(model.tool_results) == 3
    assert all(len(batch) == 1 for batch in model.tool_results)


def test_a_wrong_figure_fails_the_case_and_the_answer_and_sources_follow_its_line(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    wrong: list[ModelStep] = [
        ToolCalls(calls=(SEARCH,)),
        FinalAnswer(text="The first is $99.00."),
    ]
    model = RecordingModel(wrong + CORRECT_2 + CORRECT_3)

    code, out, _ = run_full(raw_row, tmp_path, capsys, model)

    assert code != 0
    assert results(out) == ["fail", "pass", "pass"]
    shown = block(out, 1)
    assert shown[0].startswith("1  fail  first  ")
    assert len(shown) > 1
    assert all(line.startswith("    ") for line in shown[1:])
    joined = "\n".join(shown)
    assert "The first is $99.00." in joined
    assert "search" in joined
    assert "INV-100001" in joined
    assert "1 not as expected" in case_lines(out)[3]


def test_a_correct_answer_with_no_tool_call_fails_the_case(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    uncited: list[ModelStep] = [FinalAnswer(text="The first is $100.50.")]
    model = RecordingModel(uncited + CORRECT_2 + CORRECT_3)

    code, out, _ = run_full(raw_row, tmp_path, capsys, model)

    assert code != 0
    assert results(out) == ["fail", "pass", "pass"]
    assert "The first is $100.50." in "\n".join(block(out, 1))


def test_a_failed_tool_call_is_not_a_citation_so_the_case_fails(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = ToolCall(name="nosuch", arguments={})
    failed: list[ModelStep] = [
        ToolCalls(calls=(broken,)),
        FinalAnswer(text="The first is $100.50."),
    ]
    model = RecordingModel(failed + CORRECT_2 + CORRECT_3)

    code, out, _ = run_full(raw_row, tmp_path, capsys, model)

    assert code != 0
    assert results(out) == ["fail", "pass", "pass"]


EXPECTED_FAIL_FULL = CASES.replace(
    'full = [{ kind = "money", value = "100.50" }]\n',
    'full = [{ kind = "money", value = "100.50" }]\n\n'
    '[case.expected_failure]\nfull = "the model adds up by hand"\n',
)


def test_a_case_expected_to_fail_in_full_mode_that_fails_is_expected_fail_with_reason(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    wrong: list[ModelStep] = [
        ToolCalls(calls=(SEARCH,)),
        FinalAnswer(text="The first is $99.00."),
    ]
    model = RecordingModel(wrong + CORRECT_2 + CORRECT_3)

    code, out, _ = run_full(raw_row, tmp_path, capsys, model, EXPECTED_FAIL_FULL)

    assert code == 0
    assert results(out) == ["expected-fail", "pass", "pass"]
    assert "the model adds up by hand" in "\n".join(block(out, 1))
    assert case_lines(out)[3].startswith("3 cases: 3 as expected, 0 not as expected")


def test_a_case_expected_to_fail_in_full_mode_that_passes_is_an_unexpected_pass(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    model = RecordingModel(CORRECT_1 + CORRECT_2 + CORRECT_3)

    code, out, _ = run_full(raw_row, tmp_path, capsys, model, EXPECTED_FAIL_FULL)

    assert code != 0
    assert results(out) == ["unexpected-pass", "pass", "pass"]
    assert "the model adds up by hand" in "\n".join(block(out, 1))
    assert "1 not as expected" in case_lines(out)[3]


def test_an_expectation_for_tools_mode_does_not_change_a_full_mode_result(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = EXPECTED_FAIL_FULL.replace('full = "the model', 'tools = "the model')
    model = RecordingModel(CORRECT_1 + CORRECT_2 + CORRECT_3)

    code, out, _ = run_full(raw_row, tmp_path, capsys, model, text)

    assert code == 0
    assert results(out) == ["pass", "pass", "pass"]


def test_a_case_that_hits_the_round_limit_fails_with_the_reason_and_the_run_goes_on(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    looping: list[ModelStep] = [ToolCalls(calls=(SEARCH,)), ToolCalls(calls=(SEARCH,))]
    model = RecordingModel(looping + CORRECT_2 + CORRECT_3)

    code, out, _ = run_full(raw_row, tmp_path, capsys, model, max_rounds="1")

    assert code != 0
    assert results(out) == ["fail", "pass", "pass"]
    shown = "\n".join(block(out, 1))
    assert "Could not finish" in shown
    assert "MAX_TOOL_ROUNDS" in shown
    assert "search" in shown
    assert model.questions[1:] == [
        "Which region is the second?",
        "How many are the third?",
    ]


def test_a_model_error_fails_that_case_with_its_message_and_the_run_goes_on(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    message = "The model could not be reached. Try again later."
    model = RecordingModel(
        CORRECT_1 + CORRECT_3,
        errors={"Which region is the second?": ModelUnavailable(message)},
    )

    code, out, err = run_full(raw_row, tmp_path, capsys, model)

    assert code != 0
    assert results(out) == ["pass", "fail", "pass"]
    assert message in "\n".join(block(out, 2))
    assert "Traceback" not in out + err
    assert len(model.questions) == 3


def test_the_key_never_appears_in_the_output(
    raw_row: RowFactory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    model = RecordingModel(CORRECT_1 + CORRECT_2 + CORRECT_3)

    _, out, err = run_full(raw_row, tmp_path, capsys, model)

    assert KEY not in out + err
