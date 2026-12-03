"""Rules about the source tree that lint backs up: where the environment is read."""

import ast
from pathlib import Path

import pytest

ENV_NAMES = {"environ", "getenv", "putenv"}
COMPOSITION_ROOT = "__main__.py"


@pytest.fixture(scope="module")
def package(repo_root: Path) -> Path:
    path = repo_root / "src" / "cloudnova"
    assert path.is_dir(), "src/cloudnova does not exist"
    return path


def modules(package: Path) -> list[Path]:
    found = sorted(package.rglob("*.py"))
    assert found, "no modules under src/cloudnova"
    return found


def reads_environment(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and node.attr in ENV_NAMES
            and isinstance(node.value, ast.Name)
            and node.value.id == "os"
        ):
            return True
        if (
            isinstance(node, ast.ImportFrom)
            and node.module == "os"
            and any(alias.name in ENV_NAMES for alias in node.names)
        ):
            return True
    return False


def test_the_package_layout_exists(package: Path) -> None:
    for name in (
        "__main__.py",
        "settings.py",
        "wiring.py",
        "domain/__init__.py",
        "application/__init__.py",
        "adapter/__init__.py",
        "adapter/cli/__init__.py",
    ):
        assert (package / name).is_file(), name


def test_only_the_composition_root_reads_the_environment(package: Path) -> None:
    readers = [
        path.relative_to(package).as_posix()
        for path in modules(package)
        if reads_environment(ast.parse(path.read_text(encoding="utf-8")))
    ]

    assert readers == [COMPOSITION_ROOT]
