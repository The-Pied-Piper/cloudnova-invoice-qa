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
    "EVAL_CASES_PATH",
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


def test_env_example_lists_exactly_the_seven_settings(repo_root: Path) -> None:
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
    assert re.search(r"^COPY evals \./evals$", text, re.M)
    assert re.search(r'^ENTRYPOINT \["python", "-m", "cloudnova"\]$', text, re.M)


def test_dockerfile_downloads_the_model_into_a_fixed_folder_and_then_goes_offline(
    repo_root: Path,
) -> None:
    text = read(repo_root, "Dockerfile")
    cache = re.search(r"FASTEMBED_CACHE_PATH[= ]\s*(/\S+)", text)
    assert cache is not None, "FASTEMBED_CACHE_PATH is not set to a folder"
    assert not cache.group(1).startswith("/tmp")
    download = text.find("BAAI/bge-small-en-v1.5")
    assert download != -1, "the build does not download the model"
    offline = text.find("HF_HUB_OFFLINE=1")
    assert offline > download, "HF_HUB_OFFLINE=1 is not set after the download"
    assert text.find("FASTEMBED_CACHE_PATH") < download


def test_dockerfile_makes_the_model_folder_readable_by_the_app_user(
    repo_root: Path,
) -> None:
    text = read(repo_root, "Dockerfile")
    cache = re.search(r"FASTEMBED_CACHE_PATH[= ]\s*(/\S+)", text)
    assert cache is not None
    download = text.find("BAAI/bge-small-en-v1.5")
    app_user = text.find("USER app")
    permission_change = re.search(
        rf"^RUN\b.*\b(chmod\s+-R\s+\S*[ao]\+r\S*|chown\s+-R\s+app\S*)\s+"
        rf"{re.escape(cache.group(1))}",
        text[download:],
        re.M,
    )
    downloaded_as_app = 0 <= app_user < download
    assert permission_change is not None or downloaded_as_app


def test_compose_env_file_is_optional_for_the_app_service(repo_root: Path) -> None:
    text = read(repo_root, "compose.yaml")
    assert re.search(r"^\s*-\s*path:\s*\.env\s*$", text, re.M)
    assert re.search(r"^\s*required:\s*false\s*$", text, re.M)


def test_dockerfile_does_not_copy_the_data_folder(repo_root: Path) -> None:
    assert not re.search(
        r"^COPY\s+(\S+\s+)*\.?/?data\b", read(repo_root, "Dockerfile"), re.M
    )


def test_workflow_runs_a_pgvector_database_for_the_postgres_tests(
    repo_root: Path,
) -> None:
    text = read(repo_root, WORKFLOW)
    assert re.search(r"^\s*services:\s*$", text, re.M)
    assert "image: pgvector/pgvector:0.8.7-pg19-trixie" in text
    assert re.search(r"^\s*POSTGRES_DB:\s*cloudnova_test\s*$", text, re.M)
    assert re.search(r"^\s*POSTGRES_USER:\s*cloudnova\s*$", text, re.M)
    assert re.search(r"^\s*POSTGRES_PASSWORD:\s*cloudnova\s*$", text, re.M)
    assert re.search(r"""-\s*["']?(127\.0\.0\.1:)?5432:5432["']?\s*$""", text, re.M)
    assert "--health-cmd" in text
    assert "pg_isready" in text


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
