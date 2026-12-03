"""Files that are not Python: CI, Docker, compose, git and the settings example."""

import re
import subprocess
from pathlib import Path

import pytest

from cloudnova.settings import settings_from_mapping

SETTING_NAMES = {
    "ANTHROPIC_API_KEY",
    "CLAUDE_MODEL",
    "DATABASE_URL",
    "INVOICE_CSV_PATH",
    "SEARCH_TOP_K",
    "MAX_TOOL_ROUNDS",
}


def read(root: Path, name: str) -> str:
    path = root / name
    assert path.is_file(), f"{name} does not exist"
    return path.read_text(encoding="utf-8")


def parse_env_example(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            name, _, value = stripped.partition("=")
            values[name] = value
    return values


def test_env_example_lists_exactly_the_six_settings(repo_root: Path) -> None:
    assert set(parse_env_example(read(repo_root, ".env.example"))) == SETTING_NAMES


def test_env_example_has_no_key(repo_root: Path) -> None:
    values = parse_env_example(read(repo_root, ".env.example"))
    assert values["ANTHROPIC_API_KEY"] == ""


def test_a_copy_of_env_example_behaves_as_the_defaults(repo_root: Path) -> None:
    values = parse_env_example(read(repo_root, ".env.example"))
    assert settings_from_mapping(values) == settings_from_mapping({})


def git_ignores(root: Path, name: str) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", "--no-index", name],
        cwd=root,
        check=False,
    )
    return result.returncode == 0


def test_env_file_is_ignored_by_git_but_the_example_is_not(
    repo_root: Path,
) -> None:
    assert (repo_root / ".gitignore").is_file()
    assert git_ignores(repo_root, ".env")
    assert not git_ignores(repo_root, ".env.example")


def test_dockerignore_keeps_the_secrets_and_the_venv_out_of_the_image(
    repo_root: Path,
) -> None:
    lines = read(repo_root, ".dockerignore").splitlines()
    assert ".env" in lines
    assert ".venv" in lines


WORKFLOW = ".github/workflows/check.yml"


def test_workflow_job_is_named_exactly_check_py3_14(repo_root: Path) -> None:
    text = read(repo_root, WORKFLOW)
    assert re.search(r"""^\s+name:\s*["']?check \(py3\.14\)["']?\s*$""", text, re.M)
    assert "matrix" not in text


def test_workflow_triggers_and_job_settings(repo_root: Path) -> None:
    text = read(repo_root, WORKFLOW)
    assert re.search(r"^\s*pull_request:", text, re.M)
    assert re.search(r"^\s*push:", text, re.M)
    assert re.search(r"^\s*runs-on:\s*ubuntu-latest\s*$", text, re.M)
    assert re.search(r"^\s*timeout-minutes:\s*10\s*$", text, re.M)
    assert re.search(r"^\s*contents:\s*read\s*$", text, re.M)
    assert re.search(r"^\s*cancel-in-progress:\s*true\s*$", text, re.M)
    assert "concurrency:" in text


def test_workflow_steps_use_pinned_actions_and_dev_sh(repo_root: Path) -> None:
    text = read(repo_root, WORKFLOW)
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1" in text
    assert "astral-sh/setup-uv@c771a70e6277c0a99b617c7a806ffedaca235ff9" in text
    assert re.search(r"enable-cache:\s*true", text)
    assert re.search(r"""version:\s*["']0\.13\.12["']""", text)
    assert "uv python install" in text
    assert "uv sync --locked" in text
    assert re.search(r"^\s*run:\s*\./dev\.sh check\s*$", text, re.M)
    for direct in ("ruff ", "mypy ", "pytest ", "lint-imports", "docker "):
        assert direct not in text


def test_dockerfile(repo_root: Path) -> None:
    text = read(repo_root, "Dockerfile")
    assert "FROM python:3.14-slim-trixie" in text
    assert "COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /uvx /bin/" in text
    assert "uv sync --locked" in text
    assert re.search(r"^USER\s+(?!root\b)\S+", text, re.M)
    assert re.search(r'^ENTRYPOINT \["python", "-m", "cloudnova"\]$', text, re.M)


def test_compose_database_service(repo_root: Path) -> None:
    text = read(repo_root, "compose.yaml")
    assert "image: pgvector/pgvector:0.8.7-pg19-trixie" in text
    assert "pg_isready" in text
    assert "127.0.0.1:" in text
    assert re.search(r"^\s*POSTGRES_PASSWORD:\s*cloudnova\s*$", text, re.M)
    assert re.search(r"^\s*POSTGRES_USER:\s*cloudnova\s*$", text, re.M)
    assert re.search(r"^\s*POSTGRES_DB:\s*cloudnova\s*$", text, re.M)


def test_compose_database_volume_is_the_postgres_18_location(
    repo_root: Path,
) -> None:
    text = read(repo_root, "compose.yaml")
    assert re.search(r":/var/lib/postgresql\s*$", text, re.M)
    assert "/var/lib/postgresql/data" not in text


def test_compose_app_service(repo_root: Path) -> None:
    text = read(repo_root, "compose.yaml")
    assert "condition: service_healthy" in text
    assert "env_file" in text
    assert re.search(r"^\s*-\s*\./data:\S+:ro\s*$", text, re.M)


SPEC = "specs/invoice-qa.md"


@pytest.mark.parametrize("number", range(1, 9))
def test_spec_breakdown_names_each_ticket(repo_root: Path, number: int) -> None:
    breakdown = read(repo_root, SPEC).split("## Breakdown into tickets", 1)[1]
    table = breakdown.split("\n## ", 1)[0]
    rows = [line for line in table.splitlines() if line.startswith(f"| {number} |")]
    assert len(rows) == 1
    last_cell = rows[0].rstrip().rstrip("|").rsplit("|", 1)[1]
    assert re.search(rf"#{number}\b", last_cell)
    assert "to be filed" not in last_cell
