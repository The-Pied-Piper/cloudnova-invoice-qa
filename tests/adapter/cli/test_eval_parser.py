"""The `eval` command's arguments: tools mode unless `--mode full` is given."""

import pytest

from cloudnova.adapter.cli import build_parser
from cloudnova.application.evaluation import Mode


def test_eval_alone_runs_tools_mode() -> None:
    args = build_parser().parse_args(["eval"])

    assert args.command == "eval"
    assert args.mode == Mode.TOOLS
    assert args.mode == "tools"


def test_mode_full_selects_full_mode() -> None:
    args = build_parser().parse_args(["eval", "--mode", "full"])

    assert args.command == "eval"
    assert args.mode == Mode.FULL


def test_mode_tools_can_be_named() -> None:
    assert build_parser().parse_args(["eval", "--mode", "tools"]).mode == Mode.TOOLS


def test_an_unknown_mode_is_refused_with_the_valid_choices(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as raised:
        build_parser().parse_args(["eval", "--mode", "judge"])

    assert raised.value.code == 2
    error = capsys.readouterr().err
    assert "tools" in error
    assert "full" in error


def test_help_for_eval_names_both_modes(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        build_parser().parse_args(["eval", "--help"])

    assert raised.value.code == 0
    out = capsys.readouterr().out
    assert "--mode" in out
    assert "tools" in out
    assert "full" in out
