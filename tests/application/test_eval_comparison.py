"""How an answer, as plain text, is checked against an expected value."""

import pytest
from eval_builders import count, make_case, money, percent, text

from cloudnova.application.evaluation import (
    CsatState,
    ExpectedValue,
    RankedAccount,
    judge_answer,
    states,
    states_in_order,
)


@pytest.mark.parametrize(
    "answer",
    [
        "6264.83",
        "$6,264.83",
        "USD 6,264.83",
        "6,264.83 USD",
        "£6,264.83",
        "€6264.83",
        "The average is $6,264.83.",
        "LATAM leads with $6,264.83, ahead of NA.",
    ],
)
def test_money_is_stated_to_the_cent_with_or_without_separators_and_signs(
    answer: str,
) -> None:
    assert states(answer, money("6264.83"))


@pytest.mark.parametrize(
    "answer",
    [
        "$6,264",
        "$6,264.82",
        "$6,264.84",
        "$16,264.83",
        "about $6.3 thousand",
        "no figure at all",
    ],
)
def test_money_that_differs_by_a_cent_or_is_part_of_a_longer_number_is_not_stated(
    answer: str,
) -> None:
    assert not states(answer, money("6264.83"))


@pytest.mark.parametrize(
    "answer",
    [
        "-8200645.87",
        "$-8,200,645.87",
        "-$8,200,645.87",
        "$8,200,645.87 was refunded",
    ],
)
def test_money_is_compared_by_its_size_so_a_refund_may_be_stated_without_its_sign(
    answer: str,
) -> None:
    assert states(answer, money("-8200645.87"))


@pytest.mark.parametrize(
    "answer",
    ["Enterprise churned at 20.8%", "20.8 %", "20.8", "a rate of 20.80%"],
)
def test_a_percentage_is_stated_to_one_decimal_place(answer: str) -> None:
    assert states(answer, percent("20.8"))


@pytest.mark.parametrize(
    "answer", ["21%", "20.83%", "120.8%", "20.7%", "about twenty percent"]
)
def test_a_percentage_rounded_differently_is_not_stated(answer: str) -> None:
    assert not states(answer, percent("20.8"))


@pytest.mark.parametrize(
    "answer",
    ["903 invoices", "There are 903.", "5,000 invoices, of which 903 are stuck"],
)
def test_a_count_is_a_whole_number_in_the_answer(answer: str) -> None:
    assert states(answer, count("903"))


@pytest.mark.parametrize("answer", ["1,903 invoices", "9030", "90", "903.5", "none"])
def test_a_count_is_not_part_of_a_longer_number(answer: str) -> None:
    assert not states(answer, count("903"))


@pytest.mark.parametrize("answer", ["LATAM", "latam", "The region is Latam."])
def test_a_name_is_matched_ignoring_case(answer: str) -> None:
    assert states(answer, text("LATAM"))


def test_a_name_that_is_not_in_the_answer_is_not_stated() -> None:
    assert not states("The region is EMEA.", text("LATAM"))


def test_values_in_order_must_follow_one_another() -> None:
    expected = [text("Acme Ltd"), money("100.00"), text("Globex"), money("90.50")]

    assert states_in_order("Acme Ltd: $100.00\nGlobex: $90.50", expected)
    assert not states_in_order("Globex: $90.50\nAcme Ltd: $100.00", expected)


def test_values_in_order_are_each_needed() -> None:
    assert not states_in_order("Acme Ltd: $100.00", [text("Acme Ltd"), text("Globex")])


def test_no_values_are_in_order_trivially() -> None:
    assert states_in_order("anything", [])


def test_a_value_of_a_kind_is_an_expected_value_with_that_kind_and_text() -> None:
    assert money("1.00") == ExpectedValue(kind=money("1.00").kind, value="1.00")
    assert money("1.00") != count("1.00")


CITED = ("INV-100001", "INV-100002")


def test_a_correct_answer_with_citations_passes() -> None:
    case = make_case(full=[money("6264.83"), text("LATAM")])

    assert judge_answer(case, "LATAM, at $6,264.83", CITED)


def test_a_correct_answer_with_no_citations_fails() -> None:
    case = make_case(full=[money("6264.83"), text("LATAM")])

    assert not judge_answer(case, "LATAM, at $6,264.83", ())


def test_an_answer_missing_one_expected_value_fails() -> None:
    case = make_case(full=[money("6264.83"), text("LATAM")])

    assert not judge_answer(case, "LATAM leads.", CITED)
    assert not judge_answer(case, "It is $6,264.83.", CITED)


RANKING = [
    RankedAccount(name="Oscorp Industries", csat=CsatState.NOT_LOW),
    RankedAccount(name="Nakatomi Labs", csat=CsatState.LOW),
    RankedAccount(name="Acme Partners", csat=CsatState.NO_SCORE),
]


def test_a_ranking_passes_when_the_names_are_in_order_each_with_its_csat_state() -> (
    None
):
    case = make_case(ranking=RANKING)
    answer = (
        "1. Oscorp Industries: $1,906,801.25, CSAT not low\n"
        "2. Nakatomi Labs: $1,633,761.90, low CSAT\n"
        "3. Acme Partners: $1,481,443.15, no score\n"
    )

    assert judge_answer(case, answer, CITED)


def test_a_ranking_fails_when_the_order_is_wrong() -> None:
    case = make_case(ranking=RANKING)
    answer = (
        "1. Nakatomi Labs: low CSAT\n"
        "2. Oscorp Industries: not low\n"
        "3. Acme Partners: no score\n"
    )

    assert not judge_answer(case, answer, CITED)


def test_a_ranking_fails_when_a_name_is_missing() -> None:
    case = make_case(ranking=RANKING)
    answer = "1. Oscorp Industries: not low\n2. Nakatomi Labs: low CSAT\n"

    assert not judge_answer(case, answer, CITED)


@pytest.mark.parametrize(
    "line",
    [
        "2. Nakatomi Labs: not low",
        "2. Nakatomi Labs: no score",
        "2. Nakatomi Labs",
    ],
)
def test_a_ranking_fails_when_the_line_states_another_csat_state(line: str) -> None:
    case = make_case(ranking=RANKING)
    answer = f"1. Oscorp Industries: not low\n{line}\n3. Acme Partners: no score\n"

    assert not judge_answer(case, answer, CITED)


def test_a_ranking_with_no_citations_fails() -> None:
    case = make_case(ranking=RANKING)
    answer = (
        "1. Oscorp Industries: not low\n"
        "2. Nakatomi Labs: low CSAT\n"
        "3. Acme Partners: no score\n"
    )

    assert not judge_answer(case, answer, ())
