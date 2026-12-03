"""The eval: cases with expected values, how an answer is checked against them, the
two modes that obtain a result for each case, and the report of the run."""

import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from cloudnova.application.ask import Answer, ConsultedTool, RoundLimitReached
from cloudnova.application.errors import ApplicationError
from cloudnova.application.tool import JsonValue, Tool, ToolResult

SHOWN_INVOICE_IDS = 10
NOTE_INDENT = "    "
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
PLAIN_NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")

type Clock = Callable[[], float]


class Mode(StrEnum):
    """How a result is obtained for each case."""

    TOOLS = "tools"
    FULL = "full"


class ValueKind(StrEnum):
    """How an expected value is matched in text."""

    MONEY = "money"
    PERCENT = "percent"
    COUNT = "count"
    TEXT = "text"


class CsatState(StrEnum):
    """What the answer must say about an account's satisfaction score."""

    LOW = "low"
    NOT_LOW = "not low"
    NO_SCORE = "no score"


class Outcome(StrEnum):
    """How a case's result compares with what was expected of it."""

    PASS = "pass"
    FAIL = "fail"
    EXPECTED_FAIL = "expected-fail"
    UNEXPECTED_PASS = "unexpected-pass"


@dataclass(frozen=True, slots=True)
class ExpectedValue:
    """One value an answer must state, as the literal copied from the derivation."""

    kind: ValueKind
    value: str


@dataclass(frozen=True, slots=True)
class RankedAccount:
    """One account of a ranking, with the CSAT state its line must state."""

    name: str
    csat: CsatState


@dataclass(frozen=True, slots=True)
class ToolRequest:
    """A fixed request to one tool, and the values its result must state."""

    tool: str
    arguments: Mapping[str, JsonValue]
    expect: tuple[ExpectedValue, ...]
    ordered: bool = False


@dataclass(frozen=True, slots=True)
class EvalCase:
    """A question, its fixed tools-mode requests, its full-mode expectations and,
    per mode, the reason it is expected to fail."""

    number: int
    title: str
    question: str
    requests: tuple[ToolRequest, ...]
    full: tuple[ExpectedValue, ...]
    ranking: tuple[RankedAccount, ...]
    expected_failures: Mapping[Mode, str]


@dataclass(frozen=True, slots=True)
class CaseResult:
    """The result of one case: its outcome, the seconds it took and notes to show."""

    number: int
    title: str
    outcome: Outcome
    seconds: float
    notes: tuple[str, ...]


# Reading cases


def parse_cases(document: Mapping[str, object]) -> list[EvalCase]:
    """Build the cases from the plain document of the cases file.

    Raises ValueError, naming the field, for anything that is missing or unknown:
    a mistyped key must stop the run, not leave a case with nothing to check.
    """
    _only_known(document, _FILE_KEYS, "the file")
    cases = [_case(entry) for entry in _tables(document.get("case"), "case")]
    if not cases:
        raise ValueError("the file holds no cases")
    numbers = [case.number for case in cases]
    for number in numbers:
        if numbers.count(number) > 1:
            raise ValueError(f"two cases have the number {number}")
    return cases


_FILE_KEYS = frozenset({"case"})
_CASE_KEYS = frozenset(
    {"number", "title", "question", "request", "full", "ranking", "expected_failure"}
)
_REQUEST_KEYS = frozenset({"tool", "arguments", "expect", "ordered"})
_VALUE_KEYS = frozenset({"kind", "value"})
_RANKING_KEYS = frozenset({"name", "csat"})


def _only_known(entry: Mapping[str, object], known: frozenset[str], what: str) -> None:
    unknown = sorted(set(entry) - known)
    if unknown:
        raise ValueError(
            f"{what} has the unknown key {unknown[0]!r}; "
            f"the known keys are {', '.join(sorted(known))}"
        )


def _case(entry: Mapping[str, object]) -> EvalCase:
    _only_known(entry, _CASE_KEYS, "a case")
    failures = _mapping(entry.get("expected_failure", {}), "expected_failure")
    return EvalCase(
        number=_integer(entry, "number"),
        title=_string(entry, "title"),
        question=_string(entry, "question"),
        requests=tuple(
            _request(item) for item in _tables(entry.get("request", []), "request")
        ),
        full=_values(entry.get("full", [])),
        ranking=tuple(
            _ranked(item) for item in _tables(entry.get("ranking", []), "ranking")
        ),
        expected_failures={
            _mode(name): _text(reason, "expected_failure")
            for name, reason in failures.items()
        },
    )


def _ranked(entry: Mapping[str, object]) -> RankedAccount:
    _only_known(entry, _RANKING_KEYS, "a ranking entry")
    return RankedAccount(
        name=_string(entry, "name"), csat=_csat(_string(entry, "csat"))
    )


def _request(entry: Mapping[str, object]) -> ToolRequest:
    _only_known(entry, _REQUEST_KEYS, "a request")
    expect = _values(entry.get("expect", []))
    if not expect:
        raise ValueError("a request must expect at least one value (expect)")
    ordered = entry.get("ordered", False)
    if not isinstance(ordered, bool):
        raise ValueError("ordered must be true or false")
    return ToolRequest(
        tool=_string(entry, "tool"),
        arguments=_json_object(entry.get("arguments", {}), "arguments"),
        expect=expect,
        ordered=ordered,
    )


def _values(raw: object) -> tuple[ExpectedValue, ...]:
    return tuple(_value(item) for item in _tables(raw, "expected values"))


def _value(entry: Mapping[str, object]) -> ExpectedValue:
    _only_known(entry, _VALUE_KEYS, "an expected value")
    kind = _kind(_string(entry, "kind"))
    value = _string(entry, "value")
    if kind is not ValueKind.TEXT and PLAIN_NUMBER.fullmatch(value) is None:
        raise ValueError(
            f"the expected {kind.value} value {value!r} is not a plain number "
            "such as 1234.56 or -12"
        )
    return ExpectedValue(kind=kind, value=value)


def _kind(name: str) -> ValueKind:
    try:
        return ValueKind(name)
    except ValueError:
        raise ValueError(f"unknown kind {name!r} of expected value") from None


def _csat(name: str) -> CsatState:
    try:
        return CsatState(name)
    except ValueError:
        raise ValueError(f"unknown csat state {name!r}") from None


def _mode(name: str) -> Mode:
    try:
        return Mode(name)
    except ValueError:
        raise ValueError(f"unknown mode {name!r} in expected_failure") from None


def _mapping(raw: object, what: str) -> Mapping[str, object]:
    if not isinstance(raw, Mapping):
        raise ValueError(f"{what} must be a table")
    return {str(key): value for key, value in raw.items()}


def _tables(raw: object, what: str) -> list[Mapping[str, object]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(f"{what} must be a list of tables")
    return [_mapping(item, what) for item in raw]


def _string(entry: Mapping[str, object], field: str) -> str:
    return _text(entry.get(field), field)


def _text(raw: object, field: str) -> str:
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be given as text")
    if not raw.strip():
        raise ValueError(f"{field} must not be blank")
    return raw


def _integer(entry: Mapping[str, object], field: str) -> int:
    raw = entry.get(field)
    if not isinstance(raw, int) or isinstance(raw, bool):
        raise ValueError(f"{field} must be given as a whole number")
    return raw


def _json_object(raw: object, what: str) -> dict[str, JsonValue]:
    return {key: _json(value, what) for key, value in _mapping(raw, what).items()}


def _json(raw: object, what: str) -> JsonValue:
    if raw is None or isinstance(raw, str | int | float | bool):
        return raw
    if isinstance(raw, list):
        return [_json(item, what) for item in raw]
    if isinstance(raw, Mapping):
        return _json_object(raw, what)
    raise ValueError(f"{what} holds a value that is not plain data")


# Comparing text with expected values


def states(answer: str, expected: ExpectedValue) -> bool:
    """Whether `answer` states `expected`.

    Money, percentages and counts are compared by size, ignoring separators,
    currency signs and the minus sign, and must not be part of a longer number.
    Text is matched ignoring case.
    """
    return _find(answer, expected, 0) is not None


def states_in_order(answer: str, expected: Sequence[ExpectedValue]) -> bool:
    """Whether `answer` states each value, each after the one before it."""
    position = 0
    for value in expected:
        end = _find(answer, value, position)
        if end is None:
            return False
        position = end
    return True


def _find(answer: str, expected: ExpectedValue, start: int) -> int | None:
    """Where the first statement of `expected` at or after `start` ends."""
    if expected.kind is ValueKind.TEXT:
        index = answer.lower().find(expected.value.lower(), start)
        return None if index < 0 else index + len(expected.value)
    wanted = abs(Decimal(expected.value))
    for match in NUMBER.finditer(answer, start):
        if Decimal(match.group().replace(",", "")) == wanted:
            return match.end()
    return None


def judge_answer(case: EvalCase, answer: str, citations: Sequence[str]) -> bool:
    """Whether a full-mode answer passes: it states every expected value, names the
    ranked accounts in order each with its CSAT state, and cites invoices."""
    return (
        bool(citations)
        and all(states(answer, value) for value in case.full)
        and _ranks(answer, case.ranking)
    )


CSAT_MARKERS: Mapping[CsatState, re.Pattern[str]] = {
    CsatState.LOW: re.compile(r"(?<!not )low csat"),
    CsatState.NOT_LOW: re.compile(r"not low"),
    CsatState.NO_SCORE: re.compile(r"no score"),
}


def _ranks(answer: str, ranking: Sequence[RankedAccount]) -> bool:
    lowered = answer.lower()
    position = 0
    for account in ranking:
        index = lowered.find(account.name.lower(), position)
        if index < 0:
            return False
        start = lowered.rfind("\n", 0, index) + 1
        end = lowered.find("\n", index)
        end = len(lowered) if end < 0 else end
        line = lowered[start:end]
        stated = {
            state for state, marker in CSAT_MARKERS.items() if marker.search(line)
        }
        if stated != {account.csat}:
            return False
        position = end
    return True


# Obtaining a result for each case


def run_tools_mode(
    cases: Sequence[EvalCase],
    tools: Sequence[Tool],
    clock: Clock = time.perf_counter,
) -> list[CaseResult]:
    """Run each case's fixed requests directly against `tools`.

    A case passes when every request returns a result that is not an error and
    states its expected values.
    """
    results: list[CaseResult] = []
    for case in cases:
        started = clock()
        passed = _requests_pass(case, tools)
        seconds = clock() - started
        results.append(_result(case, Mode.TOOLS, passed, [], seconds))
    return results


def _requests_pass(case: EvalCase, tools: Sequence[Tool]) -> bool:
    for request in case.requests:
        tool = next((tool for tool in tools if tool.name == request.tool), None)
        if tool is None:
            return False
        result = tool.function(request.arguments)
        if result.is_error or not _states_all(result.text, request):
            return False
    return True


def _states_all(text: str, request: ToolRequest) -> bool:
    if request.ordered:
        return states_in_order(text, request.expect)
    return all(states(text, value) for value in request.expect)


def run_full_mode(
    cases: Sequence[EvalCase],
    ask: Callable[[str], Answer],
    clock: Clock = time.perf_counter,
) -> list[CaseResult]:
    """Ask each question through `ask` and judge the answer.

    A case whose question cannot be answered, because the round limit was reached
    or the model failed, is a failed case that shows why; the run goes on.
    """
    results: list[CaseResult] = []
    for case in cases:
        started = clock()
        passed, notes = _ask_case(case, ask)
        results.append(_result(case, Mode.FULL, passed, notes, clock() - started))
    return results


def _ask_case(case: EvalCase, ask: Callable[[str], Answer]) -> tuple[bool, list[str]]:
    try:
        answer = ask(case.question)
    except RoundLimitReached as error:
        return False, [str(error), *_sources_notes(error.sources)]
    except ApplicationError as error:
        return False, [str(error)]
    citations = [
        invoice_id
        for source in answer.sources
        if not source.result.is_error
        for invoice_id in source.result.invoice_ids
    ]
    if judge_answer(case, answer.text, citations):
        return True, []
    return False, [
        "answer:",
        *(f"  {line}" for line in answer.text.splitlines()),
        *_sources_notes(answer.sources),
    ]


def _sources_notes(sources: Sequence[ConsultedTool]) -> list[str]:
    if not sources:
        return ["sources: none"]
    notes = ["sources:"]
    for source in sources:
        notes.append(f"  {source.tool_name}: {source.result.request_line}")
        notes.append(f"    {_invoice_ids(source.result)}")
    return notes


def _invoice_ids(result: ToolResult) -> str:
    ids = result.invoice_ids
    shown = ", ".join(ids[:SHOWN_INVOICE_IDS]) or "no invoices"
    if len(ids) > SHOWN_INVOICE_IDS:
        shown += f" and {len(ids) - SHOWN_INVOICE_IDS} more"
    return shown


def _result(
    case: EvalCase, mode: Mode, passed: bool, notes: Sequence[str], seconds: float
) -> CaseResult:
    reason = case.expected_failures.get(mode)
    if reason is None:
        outcome = Outcome.PASS if passed else Outcome.FAIL
        shown = list(notes)
    else:
        outcome = Outcome.UNEXPECTED_PASS if passed else Outcome.EXPECTED_FAIL
        shown = [f"expected to fail: {reason}", *notes]
    return CaseResult(
        number=case.number,
        title=case.title,
        outcome=outcome,
        seconds=seconds,
        notes=tuple(shown),
    )


# The report


def format_report(results: Sequence[CaseResult]) -> str:
    """One line per case, its notes indented under it, then the total line."""
    lines: list[str] = []
    for result in results:
        lines.append(
            f"{result.number}  {result.outcome.value}  {result.title}  "
            f"{result.seconds:.1f}s"
        )
        for note in result.notes:
            lines.extend(f"{NOTE_INDENT}{line}" for line in note.splitlines())
    as_expected = sum(1 for result in results if _as_expected(result))
    total = sum(result.seconds for result in results)
    lines.append(
        f"{len(results)} cases: {as_expected} as expected, "
        f"{len(results) - as_expected} not as expected, {total:.1f}s"
    )
    return "\n".join(lines)


def exit_code(results: Sequence[CaseResult]) -> int:
    """0 when every case is as expected, 1 when any differs from its expectation."""
    return 0 if all(_as_expected(result) for result in results) else 1


def _as_expected(result: CaseResult) -> bool:
    return result.outcome in (Outcome.PASS, Outcome.EXPECTED_FAIL)
