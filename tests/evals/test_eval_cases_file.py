"""The committed cases file: its seven cases, their questions and expected values."""

import tomllib
from pathlib import Path

import pytest

from cloudnova.application.evaluation import (
    CsatState,
    EvalCase,
    ExpectedValue,
    Mode,
    ValueKind,
    parse_cases,
)


@pytest.fixture(scope="module")
def cases(repo_root: Path) -> list[EvalCase]:
    text = (repo_root / "evals" / "cases.toml").read_text(encoding="utf-8")
    return parse_cases(tomllib.loads(text))


def by_number(cases: list[EvalCase], number: int) -> EvalCase:
    return next(case for case in cases if case.number == number)


def test_there_are_seven_cases_numbered_one_to_seven_in_order(
    cases: list[EvalCase],
) -> None:
    assert [case.number for case in cases] == [1, 2, 3, 4, 5, 6, 7]
    assert all(case.title for case in cases)


def plain(text: str) -> str:
    return text.replace("**", "")


def test_cases_one_to_six_ask_the_questions_of_the_briefing_word_for_word(
    cases: list[EvalCase], repo_root: Path
) -> None:
    briefing = plain((repo_root / "docs" / "context.md").read_text(encoding="utf-8"))

    for case in cases[:6]:
        assert f'"{case.question}"' in briefing, case.number


def test_case_seven_asks_the_specs_two_step_question_word_for_word(
    cases: list[EvalCase], repo_root: Path
) -> None:
    spec = plain((repo_root / "specs" / "invoice-qa.md").read_text(encoding="utf-8"))

    assert f'"{by_number(cases, 7).question}"' in spec
    assert by_number(cases, 7).question == (
        "What is the average recognised revenue per account in each region?"
    )


def test_only_case_seven_is_expected_to_fail_and_only_in_full_mode(
    cases: list[EvalCase],
) -> None:
    assert [c.number for c in cases if c.expected_failures] == [7]
    assert list(by_number(cases, 7).expected_failures) == [Mode.FULL]
    assert all(Mode.TOOLS not in case.expected_failures for case in cases)


def test_case_seven_s_reason_names_both_sets_of_account_counts(
    cases: list[EvalCase],
) -> None:
    # From the ticket's table, "Reason found" for case 7: the model divided by the
    # accounts whose current region it is (49, 48, 47, 56); the expected value
    # divides by the accounts invoiced in the region (200, 200, 199, 199), as the
    # spec's Evaluation table derives it.
    reason = by_number(cases, 7).expected_failures[Mode.FULL]

    assert "49, 48, 47, 56" in reason
    assert "200, 200, 199, 199" in reason
    assert "current region" in reason
    assert "invoiced" in reason


def test_every_case_has_fixed_requests_with_expected_values(
    cases: list[EvalCase],
) -> None:
    assert [len(case.requests) for case in cases] == [1, 1, 1, 4, 2, 2, 8]
    for case in cases:
        assert all(request.expect for request in case.requests), case.number
        assert all(
            request.tool in {"sum", "count", "average"} for request in case.requests
        )


def test_case_one_sums_recognised_revenue_over_invoices_of_2024(
    cases: list[EvalCase],
) -> None:
    (request,) = by_number(cases, 1).requests

    assert request.tool == "sum"
    assert request.arguments == {
        "records": "invoices",
        "field": "recognised_usd",
        "filters": {"invoice_year": 2024},
    }
    assert request.expect == (ExpectedValue(kind=ValueKind.MONEY, value="27793767.36"),)


def test_case_two_asks_for_the_top_region_by_average_mrr_over_accounts(
    cases: list[EvalCase],
) -> None:
    (request,) = by_number(cases, 2).requests

    assert request.tool == "average"
    assert request.arguments == {
        "records": "accounts",
        "field": "mrr_usd",
        "group_by": "region",
        "top_n": 1,
    }
    assert ExpectedValue(kind=ValueKind.MONEY, value="6264.83") in request.expect
    assert ExpectedValue(kind=ValueKind.TEXT, value="LATAM") in request.expect


def test_case_three_sums_the_amounts_of_refunded_invoices(
    cases: list[EvalCase],
) -> None:
    (request,) = by_number(cases, 3).requests

    assert request.arguments == {
        "records": "invoices",
        "field": "amount_usd",
        "filters": {"status": ["refunded"]},
    }
    assert request.expect == (ExpectedValue(kind=ValueKind.MONEY, value="-8200645.87"),)


def test_case_four_counts_churned_and_all_accounts_of_each_plan(
    cases: list[EvalCase],
) -> None:
    requests = by_number(cases, 4).requests

    assert [(r.tool, r.arguments) for r in requests] == [
        (
            "count",
            {
                "records": "accounts",
                "filters": {"plan": "enterprise", "churned": True},
            },
        ),
        ("count", {"records": "accounts", "filters": {"plan": "enterprise"}}),
        (
            "count",
            {"records": "accounts", "filters": {"plan": "starter", "churned": True}},
        ),
        ("count", {"records": "accounts", "filters": {"plan": "starter"}}),
    ]
    assert [r.expect[0].value for r in requests] == ["10", "48", "19", "92"]
    assert [
        ExpectedValue(kind=ValueKind.PERCENT, value="20.8"),
        ExpectedValue(kind=ValueKind.PERCENT, value="20.7"),
    ] == list(by_number(cases, 4).full)


def test_case_five_ranks_the_top_five_accounts_and_counts_the_low_csat_among_them(
    cases: list[EvalCase],
) -> None:
    case = by_number(cases, 5)
    ranking, low = case.requests

    assert [(a.name, a.csat) for a in case.ranking] == [
        ("Oscorp Industries", CsatState.NOT_LOW),
        ("Nakatomi Labs", CsatState.NOT_LOW),
        ("Acme Partners", CsatState.NO_SCORE),
        ("Prestige Partners", CsatState.NOT_LOW),
        ("Umbrella Group", CsatState.NOT_LOW),
    ]
    assert ranking.tool == "sum"
    assert ranking.ordered is True
    assert ranking.arguments == {
        "records": "invoices",
        "field": "recognised_usd",
        "group_by": "account_name",
        "top_n": 5,
    }
    assert [e.value for e in ranking.expect if e.kind is ValueKind.TEXT] == [
        a.name for a in case.ranking
    ]
    assert [e.value for e in ranking.expect if e.kind is ValueKind.MONEY] == [
        "1906801.25",
        "1633761.90",
        "1481443.15",
        "1433559.00",
        "1432698.87",
    ]
    assert low.tool == "count"
    assert low.arguments == {
        "records": "accounts",
        "filters": {
            "low_csat": True,
            "account_name": [a.name for a in case.ranking],
        },
    }
    assert low.expect == (ExpectedValue(kind=ValueKind.COUNT, value="0"),)


def test_case_six_counts_and_sums_the_pending_and_failed_invoices(
    cases: list[EvalCase],
) -> None:
    count_request, sum_request = by_number(cases, 6).requests
    filters = {"status": ["pending", "failed"]}

    assert count_request.arguments == {"records": "invoices", "filters": filters}
    assert count_request.expect == (ExpectedValue(kind=ValueKind.COUNT, value="903"),)
    assert sum_request.arguments == {
        "records": "invoices",
        "field": "amount_usd",
        "filters": filters,
    }
    assert sum_request.expect == (
        ExpectedValue(kind=ValueKind.MONEY, value="26611016.44"),
    )


def test_case_seven_has_a_recognised_revenue_sum_and_an_account_count_per_region(
    cases: list[EvalCase],
) -> None:
    case = by_number(cases, 7)
    expected = {
        "NA": ("27952287.74", "200 groups", "139761.44"),
        "EMEA": ("25068258.09", "200 groups", "125341.29"),
        "APAC": ("26788876.66", "199 groups", "134617.47"),
        "LATAM": ("20867890.98", "199 groups", "104863.77"),
    }

    pairs = list(zip(case.requests[0::2], case.requests[1::2], strict=True))
    assert len(pairs) == 4
    for (total, accounts), (region, (revenue, groups, _)) in zip(
        pairs, expected.items(), strict=True
    ):
        filters = {"region": region}
        assert total.tool == "sum"
        assert total.arguments == {
            "records": "invoices",
            "field": "recognised_usd",
            "filters": filters,
        }
        assert total.expect == (ExpectedValue(kind=ValueKind.MONEY, value=revenue),)
        assert accounts.tool == "count"
        assert accounts.arguments == {
            "records": "invoices",
            "filters": filters,
            "group_by": "account_name",
        }
        assert accounts.expect == (ExpectedValue(kind=ValueKind.TEXT, value=groups),)
    assert [e.value for e in case.full] == [v[2] for v in expected.values()]
    assert all(e.kind is ValueKind.MONEY for e in case.full)


def test_full_mode_expects_the_stated_values_for_cases_two_and_six(
    cases: list[EvalCase],
) -> None:
    assert by_number(cases, 2).full == (
        ExpectedValue(kind=ValueKind.TEXT, value="LATAM"),
        ExpectedValue(kind=ValueKind.MONEY, value="6264.83"),
    )
    assert by_number(cases, 6).full == (
        ExpectedValue(kind=ValueKind.COUNT, value="903"),
        ExpectedValue(kind=ValueKind.MONEY, value="26611016.44"),
    )
    assert by_number(cases, 1).full == (
        ExpectedValue(kind=ValueKind.MONEY, value="27793767.36"),
    )
    assert by_number(cases, 3).full == (
        ExpectedValue(kind=ValueKind.MONEY, value="-8200645.87"),
    )
    assert by_number(cases, 5).full == ()
