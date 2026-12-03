"""The command-line adapter's argument parser, which has no commands yet."""

import pytest

from cloudnova.adapter.cli import build_parser


def test_the_program_is_called_cloudnova() -> None:
    assert build_parser().prog == "cloudnova"


def test_help_prints_usage_to_standard_output_and_exits_zero(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as raised:
        build_parser().parse_args(["--help"])

    assert raised.value.code == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("usage: cloudnova")
    assert captured.err == ""


def test_the_ingest_command_is_parsed() -> None:
    assert build_parser().parse_args(["ingest"]).command == "ingest"


def test_help_lists_the_ingest_command(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--help"])

    assert "ingest" in capsys.readouterr().out
