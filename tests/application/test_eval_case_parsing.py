"""Eval cases are read from the plain document of the cases file into typed objects."""

import tomllib
from decimal import Decimal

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


# What a mistyped file must not do: turn a case green with nothing checked.

UNKNOWN_KEYS = [
    ("[[case.request]]", "[[case.requests]]", "requests"),
    ('expect = [{ kind = "money"', 'expected = [{ kind = "money"', "expected"),
    ('value = "3" }', 'valu = "3" }', "valu"),
    ('csat = "no score"', 'csat = "no score"\nscore = 3', "score"),
    ('full = "the model adds up by hand"', 'full = "x"\n\n[note]\na = 1', "note"),
    ("[[case]]\nnumber = 2", "[[cases]]\nnumber = 2", "cases"),
    ('tool = "count"', 'tool = "count"\ntools = "count"', "tools"),
]


@pytest.mark.parametrize(
    ("old", "new", "key"), UNKNOWN_KEYS, ids=[key for _, _, key in UNKNOWN_KEYS]
)
def test_a_key_that_is_not_known_is_refused_naming_it(
    old: str, new: str, key: str
) -> None:
    assert DOCUMENT.count(old) >= 1
    bad = DOCUMENT.replace(old, new)

    with pytest.raises(ValueError, match=rf"\b{key}\b"):
        parse_cases(tomllib.loads(bad))


def test_a_request_with_no_expected_value_is_refused() -> None:
    bad = DOCUMENT.replace('expect = [{ kind = "money", value = "10.50" }]\n', "")
    emptied = DOCUMENT.replace(
        'expect = [{ kind = "money", value = "10.50" }]', "expect = []"
    )

    for document in (bad, emptied):
        with pytest.raises(ValueError, match="expect"):
            parse_cases(tomllib.loads(document))


@pytest.mark.parametrize("document", ["", "case = []", 'title = "no cases"'])
def test_a_file_with_no_cases_is_refused(document: str) -> None:
    with pytest.raises(ValueError):
        parse_cases(tomllib.loads(document))


@pytest.mark.parametrize(
    ("old", "new", "shown"),
    [
        (
            'kind = "money", value = "10.50" }]\n\n',
            'kind = "money", value = "abc" }]\n\n',
            "abc",
        ),
        ('kind = "count", value = "3"', 'kind = "count", value = "three"', "three"),
        ('kind = "percent", value = "20.8"', 'kind = "percent", value = ""', "blank"),
        ('kind = "count", value = "3"', 'kind = "count", value = "NaN"', "NaN"),
        (
            'kind = "count", value = "3"',
            'kind = "count", value = "Infinity"',
            "Infinity",
        ),
    ],
)
def test_a_numeric_expected_value_that_is_not_a_number_is_refused(
    old: str, new: str, shown: str
) -> None:
    assert DOCUMENT.count(old) == 1
    bad = DOCUMENT.replace(old, new)

    with pytest.raises(ValueError, match=shown):
        parse_cases(tomllib.loads(bad))


def test_ordered_must_be_true_or_false() -> None:
    bad = DOCUMENT.replace("ordered = true", 'ordered = "yes"')

    with pytest.raises(ValueError, match="ordered"):
        parse_cases(tomllib.loads(bad))


def test_a_text_expected_value_is_taken_as_written() -> None:
    assert cases()[0].full[1] == ExpectedValue(ValueKind.TEXT, "LATAM")


@pytest.mark.parametrize(
    "value",
    [
        "1e5",
        "1e999999999999",
        "1_000",
        " 12 ",
        "+3",
        "0x10",
        "1.",
        ".5",
        "١٢",
        "1,000",
        "--1",
    ],
)
def test_a_numeric_expected_value_must_be_a_plain_decimal_number(value: str) -> None:
    bad = DOCUMENT.replace(
        'kind = "count", value = "3"', f'kind = "count", value = "{value}"'
    )

    with pytest.raises(ValueError, match="number"):
        parse_cases(tomllib.loads(bad))


@pytest.mark.parametrize("value", ["3", "-3", "0", "-0.50", "27793767.36", "9" * 60])
def test_a_plain_decimal_number_is_accepted_and_can_be_compared(value: str) -> None:
    good = DOCUMENT.replace(
        'kind = "count", value = "3"', f'kind = "count", value = "{value}"'
    )

    parsed = parse_cases(tomllib.loads(good))[0].requests[1].expect[0]

    assert parsed == ExpectedValue(ValueKind.COUNT, value)
    assert abs(Decimal(parsed.value)) >= 0


BLANKS = [
    ('title = "a total"', 'title = ""', "title"),
    ('question = "What is the total?"', 'question = "  "', "question"),
    ('tool = "sum"', 'tool = ""', "tool"),
    ('{ kind = "text", value = "LATAM" }', '{ kind = "text", value = "" }', "value"),
    ('{ kind = "text", value = "LATAM" }', '{ kind = "text", value = " " }', "value"),
    ('name = "Globex"', 'name = ""', "name"),
    ('full = "the model adds up by hand"', 'full = ""', "expected_failure"),
]


@pytest.mark.parametrize(("old", "new", "field"), BLANKS)
def test_a_blank_text_is_refused_naming_the_field(
    old: str, new: str, field: str
) -> None:
    assert DOCUMENT.count(old) == 1
    bad = DOCUMENT.replace(old, new)

    with pytest.raises(ValueError, match=field):
        parse_cases(tomllib.loads(bad))


def test_two_cases_with_the_same_number_are_refused_naming_it() -> None:
    bad = DOCUMENT.replace("number = 2", "number = 1")

    with pytest.raises(ValueError, match="1"):
        parse_cases(tomllib.loads(bad))
