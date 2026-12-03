"""Eval cases are read from the plain document of the cases file into typed objects."""

import tomllib

import pytest

from cloudnova.application.evaluation import (
    CsatState,
    EvalCase,
    ExpectedValue,
    Mode,
    RankedAccount,
    ToolRequest,
    ValueKind,
    parse_cases,
)

DOCUMENT = """
[[case]]
number = 1
title = "a total"
question = "What is the total?"
full = [{ kind = "money", value = "10.50" }, { kind = "text", value = "LATAM" }]

[[case.request]]
tool = "sum"
arguments = { records = "invoices", field = "amount_usd", filters = { region = "NA" } }
expect = [{ kind = "money", value = "10.50" }]

[[case.request]]
tool = "count"
arguments = { records = "accounts" }
ordered = true
expect = [{ kind = "count", value = "3" }, { kind = "percent", value = "20.8" }]

[[case]]
number = 2
title = "a ranking"
question = "Who is on top?"

[[case.ranking]]
name = "Acme Ltd"
csat = "not low"

[[case.ranking]]
name = "Globex"
csat = "no score"

[case.expected_failure]
full = "the model adds up by hand"
"""


def cases() -> list[EvalCase]:
    return parse_cases(tomllib.loads(DOCUMENT))


def test_each_case_becomes_an_eval_case_in_file_order() -> None:
    assert [case.number for case in cases()] == [1, 2]
    assert [case.title for case in cases()] == ["a total", "a ranking"]
    assert cases()[0].question == "What is the total?"


def test_a_case_holds_its_fixed_requests_and_their_expected_values() -> None:
    first, second = cases()[0].requests

    assert first == ToolRequest(
        tool="sum",
        arguments={
            "records": "invoices",
            "field": "amount_usd",
            "filters": {"region": "NA"},
        },
        expect=(ExpectedValue(kind=ValueKind.MONEY, value="10.50"),),
        ordered=False,
    )
    assert second.tool == "count"
    assert second.ordered is True
    assert second.expect == (
        ExpectedValue(kind=ValueKind.COUNT, value="3"),
        ExpectedValue(kind=ValueKind.PERCENT, value="20.8"),
    )


def test_a_case_holds_its_full_mode_expected_values() -> None:
    assert cases()[0].full == (
        ExpectedValue(kind=ValueKind.MONEY, value="10.50"),
        ExpectedValue(kind=ValueKind.TEXT, value="LATAM"),
    )


def test_a_case_holds_its_ranking_with_each_accounts_csat_state() -> None:
    assert cases()[1].ranking == (
        RankedAccount(name="Acme Ltd", csat=CsatState.NOT_LOW),
        RankedAccount(name="Globex", csat=CsatState.NO_SCORE),
    )


def test_a_case_with_no_expectation_recorded_is_not_yet_measured() -> None:
    first, second = cases()

    assert first.expected_failures == {}
    assert first.requests != ()
    assert first.ranking == ()
    assert second.requests == ()
    assert second.full == ()


def test_an_expected_failure_is_kept_per_mode_with_its_reason() -> None:
    assert cases()[1].expected_failures == {Mode.FULL: "the model adds up by hand"}


def test_the_modes_and_kinds_are_named_by_their_file_spellings() -> None:
    assert [mode.value for mode in Mode] == ["tools", "full"]
    assert {kind.value for kind in ValueKind} == {"money", "percent", "count", "text"}
    assert {state.value for state in CsatState} == {"low", "not low", "no score"}


def test_an_unknown_value_kind_is_refused_naming_it() -> None:
    bad = DOCUMENT.replace('kind = "percent"', 'kind = "ratio"')

    with pytest.raises(ValueError, match="ratio"):
        parse_cases(tomllib.loads(bad))


def test_an_unknown_mode_in_an_expected_failure_is_refused_naming_it() -> None:
    bad = DOCUMENT.replace('full = "the model', 'chat = "the model')

    with pytest.raises(ValueError, match="chat"):
        parse_cases(tomllib.loads(bad))


def test_a_case_without_a_question_is_refused_naming_the_field() -> None:
    bad = DOCUMENT.replace('question = "Who is on top?"\n', "")

    with pytest.raises(ValueError, match="question"):
        parse_cases(tomllib.loads(bad))
