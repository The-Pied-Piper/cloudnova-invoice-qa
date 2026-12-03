"""The committed results of the full-mode runs: two runs, their cases, figures and
reasons, as measured on 2026-12-03. The figures are copied from the ticket's run
tables; titles and reasons are read from the cases file so the two cannot drift.

Shape expected of evals/results.md: one Markdown table with a header row, then one row
per case whose cells are, in order, the case ("<number> <title>"), run 1 result,
run 1 seconds, run 2 result, run 2 seconds; then a row whose first cell is "Total".
Bold and code marks around cell text are ignored."""

import re
import tomllib
from pathlib import Path

import pytest

from cloudnova.application.evaluation import EvalCase, Mode, parse_cases
from cloudnova.application.instructions import INSTRUCTIONS

RUN_ONE_HEAD = "a9976f9"
RUN_TWO_HEAD = "dac66c9"
RUN_ONE = ["pass", "pass", "pass", "pass", "fail", "pass", "fail"]
RUN_ONE_SECONDS = [4.6, 2.7, 4.2, 4.2, 4.9, 3.7, 7.7]
RUN_TWO = ["pass", "pass", "pass", "pass", "pass", "pass", "expected-fail"]
RUN_TWO_SECONDS = [5.6, 3.4, 2.8, 4.8, 16.3, 4.3, 7.5]


def plain(text: str) -> str:
    """The text without Markdown emphasis, code marks and quote markers, with every
    run of white space as one space."""
    lines = [re.sub(r"^\s*>\s?", "", line) for line in text.splitlines()]
    cleaned = "\n".join(lines).replace("*", "").replace("`", "")
    return " ".join(cleaned.split())


@pytest.fixture(scope="module")
def raw(repo_root: Path) -> str:
    path = repo_root / "evals" / "results.md"
    assert path.is_file(), "evals/results.md does not exist"
    return path.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def text(raw: str) -> str:
    return plain(raw)


@pytest.fixture(scope="module")
def cases(repo_root: Path) -> list[EvalCase]:
    source = (repo_root / "evals" / "cases.toml").read_text(encoding="utf-8")
    return parse_cases(tomllib.loads(source))


@pytest.fixture(scope="module")
def rows(raw: str) -> list[list[str]]:
    table: list[list[str]] = []
    for line in raw.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [plain(cell) for cell in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            continue
        table.append(cells)
    return table


def case_rows(rows: list[list[str]]) -> list[list[str]]:
    return [row for row in rows if re.match(r"\d+ ", row[0])]


def total_row(rows: list[list[str]]) -> list[str]:
    return next(row for row in rows if row[0].lower() == "total")


def test_it_has_one_row_per_case_in_order_with_the_titles_of_the_cases_file(
    rows: list[list[str]], cases: list[EvalCase]
) -> None:
    assert [row[0] for row in case_rows(rows)] == [
        f"{case.number} {case.title}" for case in cases
    ]


def test_each_case_row_has_the_two_results_and_the_two_times_of_the_runs(
    rows: list[list[str]],
) -> None:
    found = case_rows(rows)

    assert [row[1] for row in found] == RUN_ONE
    assert [float(row[2]) for row in found] == RUN_ONE_SECONDS
    assert [row[3] for row in found] == RUN_TWO
    assert [float(row[4]) for row in found] == RUN_TWO_SECONDS


def test_the_total_row_has_the_counts_and_total_seconds_of_each_run(
    rows: list[list[str]],
) -> None:
    total = total_row(rows)

    assert total[1] == "5 as expected, 2 not"
    assert float(total[2]) == 31.9
    assert total[3] == "7 as expected, 0 not"
    assert float(total[4]) == 44.8


def test_it_gives_the_date_the_model_the_heads_and_the_command_of_the_runs(
    text: str,
) -> None:
    assert text.count("2026-12-03") >= 1
    assert "claude-sonnet-5-5" in text
    assert RUN_ONE_HEAD in text
    assert RUN_TWO_HEAD in text
    assert text.count("eval --mode full") >= 2


def test_the_heads_are_named_with_their_runs_in_the_table_header(
    raw: str,
) -> None:
    header = next(line for line in raw.splitlines() if RUN_ONE_HEAD in line)

    assert RUN_TWO_HEAD in header
    assert header.index(RUN_ONE_HEAD) < header.index(RUN_TWO_HEAD)


def test_the_reason_for_case_seven_is_the_one_in_the_cases_file(
    text: str, cases: list[EvalCase]
) -> None:
    reason = cases[6].expected_failures[Mode.FULL]

    assert plain(reason) in text


def test_the_reason_for_case_five_in_the_first_run_says_what_was_missing(
    text: str,
) -> None:
    assert "CSAT state on each account's line" in text
    assert "Acme Partners has no CSAT score" in text


def test_it_quotes_the_added_sentence_pair_word_for_word(text: str) -> None:
    start = INSTRUCTIONS.index("When you are asked to flag accounts by CSAT")
    end = INSTRUCTIONS.index(" Say in one sentence which rule", start)
    pair = INSTRUCTIONS[start:end]

    assert pair.endswith("before you write its flag.")
    assert plain(pair) in text


def test_it_says_only_one_model_was_run_and_names_no_other(text: str) -> None:
    assert "only claude-sonnet-5-5 was run" in text.lower()
    others = re.findall(r"claude-(?!sonnet-5-5)[a-z0-9.-]+|gpt-\S+|haiku|opus", text)
    assert others == []


def test_it_has_no_ticket_number_and_no_key(raw: str) -> None:
    assert not re.search(r"#\d+", raw)
    assert "sk-ant" not in raw
