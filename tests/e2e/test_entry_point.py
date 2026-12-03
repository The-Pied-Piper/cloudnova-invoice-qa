"""`python -m cloudnova` started as a separate process."""

import subprocess
import sys
from pathlib import Path

SECRET_KEY = "sk-ant-secret-value-1234"
SECRET_PASSWORD = "s3cr3tpw-9876"

EMPTY_ENVIRONMENT: dict[str, str] = {}


def run_program(
    args: list[str], env: dict[str, str], cwd: Path
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "cloudnova", *args],
        env=env,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_help_with_an_empty_environment_prints_usage_and_exits_zero(
    tmp_path: Path,
) -> None:
    result = run_program(["--help"], EMPTY_ENVIRONMENT, tmp_path)

    assert result.returncode == 0
    assert result.stdout.startswith("usage: cloudnova")
    assert result.stderr == ""


def test_no_command_prints_usage_to_standard_error_and_exits_two(
    tmp_path: Path,
) -> None:
    result = run_program([], EMPTY_ENVIRONMENT, tmp_path)

    assert result.returncode == 2
    assert result.stdout == ""
    assert "usage: cloudnova" in result.stderr


def test_an_invalid_setting_stops_start_up_with_exit_two(tmp_path: Path) -> None:
    env = {
        "SEARCH_TOP_K": "abc",
        "ANTHROPIC_API_KEY": SECRET_KEY,
        "DATABASE_URL": f"postgresql://someone:{SECRET_PASSWORD}@dbhost:5432/x",
    }

    result = run_program(["--help"], env, tmp_path)

    assert result.returncode == 2
    assert result.stdout == ""
    assert "SEARCH_TOP_K" in result.stderr
    assert "1 or more" in result.stderr
    for shown in (result.stdout, result.stderr):
        assert SECRET_KEY not in shown
        assert SECRET_PASSWORD not in shown


def test_starting_the_program_does_not_load_the_embedding_library_or_the_sdk(
    tmp_path: Path,
) -> None:
    # The embedding library is slow to load and prints hardware warnings on some
    # machines, and the SDK is only needed by `ask`: only a command that needs one
    # may load it.
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, cloudnova.wiring; "
            "heavy = ('fastembed', 'onnxruntime', 'anthropic'); "
            "print(sorted(m for m in heavy if m in sys.modules))",
        ],
        env=EMPTY_ENVIRONMENT,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0
    assert result.stdout.strip() == "[]"
