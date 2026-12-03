"""Tools mode of `eval` on the real export, through the composition root's `run`: the
cases file, the real cleaning, the in-memory store, the fake embedder and the real
calculation tools. No key, no database, no embedding model and no model: this is how
tools mode runs in CI."""

import re
from pathlib import Path

import pytest
from fakes import FakeEmbedder, InMemoryInvoiceStore, ScriptedLanguageModel
from test_clean_export import read_export

from cloudnova.domain.cleaning import clean_rows
from cloudnova.settings import Settings, settings_from_mapping
from cloudnova.wiring import Adapters, run

LINE = r"(\d)  (\S+)  (.+)  \d+\.\ds"


@pytest.fixture(scope="module")
def store(repo_root: Path) -> InMemoryInvoiceStore:
    result = clean_rows(read_export(repo_root / "data" / "cloudnova_invoices.csv"))
    in_memory = InMemoryInvoiceStore()
    vectors = FakeEmbedder().embed_documents(
        [invoice.invoice_id for invoice in result.invoices]
    )
    in_memory.replace_all(result.invoices, vectors, result.rejections)
    return in_memory


@pytest.fixture(scope="module")
def cases_text(repo_root: Path) -> str:
    return (repo_root / "evals" / "cases.toml").read_text(encoding="utf-8")


def settings_for(cases_path: Path) -> Settings:
    """Settings with no key, reading the cases from `cases_path`."""
    return settings_from_mapping({"EVAL_CASES_PATH": str(cases_path)})


def run_eval(
    cases_path: Path, store: InMemoryInvoiceStore, capsys: pytest.CaptureFixture[str]
) -> tuple[int, list[str]]:
    model = ScriptedLanguageModel([])
    adapters = Adapters(model=model, store=store, embedder=FakeEmbedder())

    code = run(settings_for(cases_path), ["eval"], adapters)

    captured = capsys.readouterr()
    assert captured.err == ""
    assert model.instructions is None, "tools mode must not start the model"
    return code, captured.out.splitlines()


def test_every_case_passes_in_tools_mode_on_the_real_export(
    repo_root: Path,
    store: InMemoryInvoiceStore,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, lines = run_eval(repo_root / "evals" / "cases.toml", store, capsys)

    assert code == 0
    assert len(lines) == 8
    for number, line in enumerate(lines[:7], start=1):
        match = re.fullmatch(LINE, line)
        assert match, line
        assert match[1] == str(number)
        assert match[2] == "pass", line
    assert re.fullmatch(
        r"7 cases: 7 as expected, 0 not as expected, \d+\.\ds", lines[7]
    )


def test_a_case_that_returns_another_value_fails_and_the_exit_code_is_not_zero(
    tmp_path: Path,
    cases_text: str,
    store: InMemoryInvoiceStore,
    capsys: pytest.CaptureFixture[str],
) -> None:
    changed = tmp_path / "cases.toml"
    changed.write_text(cases_text.replace("-8200645.87", "-1.00"), encoding="utf-8")

    code, lines = run_eval(changed, store, capsys)

    assert code != 0
    assert lines[2].startswith("3  fail  ")
    assert [line.split("  ")[1] for line in lines[:7]].count("pass") == 6
    assert "1 not as expected" in lines[-1]


REFUNDS_REQUEST = (
    '[[case.request]]\ntool = "sum"\n'
    'arguments = { records = "invoices", field = "amount_usd", '
    'filters = { status = ["refunded"] } }'
)
PENDING_REQUEST = (
    '[[case.request]]\ntool = "count"\n'
    'arguments = { records = "invoices", filters = { status = ["pending", "failed"] } }'
)


def test_a_case_expected_to_fail_that_fails_is_expected_fail_and_exits_zero(
    tmp_path: Path,
    cases_text: str,
    store: InMemoryInvoiceStore,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert REFUNDS_REQUEST in cases_text
    changed = tmp_path / "cases.toml"
    changed.write_text(
        cases_text.replace("-8200645.87", "-1.00").replace(
            REFUNDS_REQUEST,
            f'[case.expected_failure]\ntools = "a reason"\n\n{REFUNDS_REQUEST}',
        ),
        encoding="utf-8",
    )

    code, lines = run_eval(changed, store, capsys)

    assert code == 0
    assert lines[2].startswith("3  expected-fail  ")
    assert "a reason" in lines[3]
    assert lines[-1].startswith("7 cases: 7 as expected, 0 not as expected")


def test_a_case_expected_to_fail_that_passes_is_an_unexpected_pass_and_exits_nonzero(
    tmp_path: Path,
    cases_text: str,
    store: InMemoryInvoiceStore,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert PENDING_REQUEST in cases_text
    changed = tmp_path / "cases.toml"
    changed.write_text(
        cases_text.replace(
            PENDING_REQUEST,
            f'[case.expected_failure]\ntools = "a reason"\n\n{PENDING_REQUEST}',
        ),
        encoding="utf-8",
    )

    code, lines = run_eval(changed, store, capsys)

    assert code != 0
    assert lines[5].startswith("6  unexpected-pass  ")
    assert "1 not as expected" in lines[-1]
