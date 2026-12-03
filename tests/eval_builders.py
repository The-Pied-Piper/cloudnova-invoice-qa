"""Small builders for eval cases, so each test states only what it is about."""

from collections.abc import Mapping, Sequence

from cloudnova.application.evaluation import (
    CaseResult,
    EvalCase,
    ExpectedValue,
    Mode,
    Outcome,
    RankedAccount,
    ToolRequest,
    ValueKind,
)
from cloudnova.application.tool import JsonValue


def money(value: str) -> ExpectedValue:
    return ExpectedValue(kind=ValueKind.MONEY, value=value)


def percent(value: str) -> ExpectedValue:
    return ExpectedValue(kind=ValueKind.PERCENT, value=value)


def count(value: str) -> ExpectedValue:
    return ExpectedValue(kind=ValueKind.COUNT, value=value)


def text(value: str) -> ExpectedValue:
    return ExpectedValue(kind=ValueKind.TEXT, value=value)


def request(
    tool: str,
    arguments: Mapping[str, JsonValue],
    expect: Sequence[ExpectedValue],
    ordered: bool = False,
) -> ToolRequest:
    return ToolRequest(
        tool=tool, arguments=arguments, expect=tuple(expect), ordered=ordered
    )


def make_case(
    number: int = 1,
    title: str = "a case",
    question: str = "A question?",
    requests: Sequence[ToolRequest] = (),
    full: Sequence[ExpectedValue] = (),
    ranking: Sequence[RankedAccount] = (),
    expected_failures: Mapping[Mode, str] | None = None,
) -> EvalCase:
    return EvalCase(
        number=number,
        title=title,
        question=question,
        requests=tuple(requests),
        full=tuple(full),
        ranking=tuple(ranking),
        expected_failures=dict(expected_failures or {}),
    )


def make_result(
    number: int = 1,
    title: str = "a case",
    outcome: Outcome = Outcome.PASS,
    seconds: float = 0.0,
    notes: Sequence[str] = (),
) -> CaseResult:
    return CaseResult(
        number=number,
        title=title,
        outcome=outcome,
        seconds=seconds,
        notes=tuple(notes),
    )
