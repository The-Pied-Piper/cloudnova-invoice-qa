"""The derivation of the expected values stands apart from the project's code."""

import ast
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def script(repo_root: Path) -> Path:
    path = repo_root / "evals" / "derive_expected.py"
    assert path.is_file(), "evals/derive_expected.py does not exist"
    return path


def imported_modules(source: str) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "no relative imports"
            assert node.module is not None
            modules.add(node.module)
    return modules


def test_the_derivation_imports_nothing_from_this_project(script: Path) -> None:
    modules = imported_modules(script.read_text(encoding="utf-8"))

    assert not [m for m in modules if m.split(".")[0] == "cloudnova"]


def test_the_derivation_uses_the_standard_library_only(script: Path) -> None:
    modules = imported_modules(script.read_text(encoding="utf-8"))

    assert modules
    assert {m.split(".")[0] for m in modules} <= set(sys.stdlib_module_names)


def test_the_derivation_records_its_date_and_assumptions(script: Path) -> None:
    docstring = ast.get_docstring(ast.parse(script.read_text(encoding="utf-8")))

    assert docstring is not None
    assert "2026-12-03" in docstring
    assert "Assumptions" in docstring


@pytest.fixture(scope="module")
def printed(script: Path, repo_root: Path) -> str:
    done = subprocess.run(
        [sys.executable, "-I", str(script)],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout


def test_every_expected_figure_in_the_cases_file_is_in_the_derivations_output(
    printed: str, repo_root: Path
) -> None:
    document = tomllib.loads(
        (repo_root / "evals" / "cases.toml").read_text(encoding="utf-8")
    )
    figures: set[str] = set()
    for case in document["case"]:
        entries = list(case.get("full", []))
        for request in case.get("request", []):
            entries.extend(request["expect"])
        figures.update(entry["value"] for entry in entries if entry["kind"] != "text")
        figures.update(account["name"] for account in case.get("ranking", []))

    assert figures
    missing = sorted(f for f in figures if f.lstrip("-") not in printed)
    assert not missing
