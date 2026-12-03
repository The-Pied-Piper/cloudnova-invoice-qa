"""The lines `eval` prints, the total line and the exit code."""

import pytest
from eval_builders import make_result

from cloudnova.application.evaluation import Outcome, exit_code, format_report


def test_an_outcome_is_printed_by_its_spelling() -> None:
    assert [outcome.value for outcome in Outcome] == [
        "pass",
        "fail",
        "expected-fail",
        "unexpected-pass",
    ]


def test_a_line_shows_the_case_number_the_result_the_title_and_the_seconds() -> None:
    report = format_report(
        [make_result(number=3, title="refunds", outcome=Outcome.PASS, seconds=0.42)]
    )

    assert report.splitlines()[0] == "3  pass  refunds  0.4s"


def test_seconds_are_shown_to_one_decimal_place() -> None:
    lines = format_report(
        [
            make_result(number=1, seconds=12.0),
            make_result(number=2, seconds=0.06),
            make_result(number=3, seconds=1.25),
        ]
    ).splitlines()

    assert lines[0].endswith("  12.0s")
    assert lines[1].endswith("  0.1s")
    assert lines[2].endswith("  1.2s") or lines[2].endswith("  1.3s")


@pytest.mark.parametrize("outcome", list(Outcome))
def test_every_outcome_is_printed_on_its_line(outcome: Outcome) -> None:
    report = format_report([make_result(number=7, title="x", outcome=outcome)])

    assert report.splitlines()[0].startswith(f"7  {outcome.value}  x  ")


def test_one_line_per_case_in_the_order_given_then_the_total() -> None:
    report = format_report(
        [
            make_result(number=1, title="first", seconds=1.0),
            make_result(number=2, title="second", outcome=Outcome.FAIL, seconds=2.0),
            make_result(
                number=3, title="third", outcome=Outcome.EXPECTED_FAIL, seconds=0.5
            ),
        ]
    )

    assert report.splitlines() == [
        "1  pass  first  1.0s",
        "2  fail  second  2.0s",
        "3  expected-fail  third  0.5s",
        "3 cases: 2 as expected, 1 not as expected, 3.5s",
    ]


def test_pass_and_expected_fail_are_as_expected_and_the_others_are_not() -> None:
    results = [
        make_result(number=1, outcome=Outcome.PASS),
        make_result(number=2, outcome=Outcome.FAIL),
        make_result(number=3, outcome=Outcome.EXPECTED_FAIL),
        make_result(number=4, outcome=Outcome.UNEXPECTED_PASS),
    ]

    assert format_report(results).splitlines()[-1] == (
        "4 cases: 2 as expected, 2 not as expected, 0.0s"
    )


def test_the_notes_of_a_case_follow_its_line_indented_by_four_spaces() -> None:
    report = format_report(
        [
            make_result(
                number=1,
                outcome=Outcome.EXPECTED_FAIL,
                notes=["expected to fail: a reason", "a second note"],
            ),
            make_result(number=2),
        ]
    )

    assert report.splitlines()[:4] == [
        "1  expected-fail  a case  0.0s",
        "    expected to fail: a reason",
        "    a second note",
        "2  pass  a case  0.0s",
    ]


def test_the_exit_code_is_zero_when_every_case_is_as_expected() -> None:
    results = [
        make_result(number=1, outcome=Outcome.PASS),
        make_result(number=2, outcome=Outcome.EXPECTED_FAIL),
    ]

    assert exit_code(results) == 0


@pytest.mark.parametrize("outcome", [Outcome.FAIL, Outcome.UNEXPECTED_PASS])
def test_the_exit_code_is_not_zero_when_a_case_differs_from_its_expectation(
    outcome: Outcome,
) -> None:
    results = [
        make_result(number=1, outcome=Outcome.PASS),
        make_result(2, outcome=outcome),
    ]

    assert exit_code(results) != 0
