"""The composition root builds; the command-line adapter prints and sets exit codes."""

import ast
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def wiring(repo_root: Path) -> ast.Module:
    path = repo_root / "src" / "cloudnova" / "wiring.py"
    return ast.parse(path.read_text(encoding="utf-8"))


def test_wiring_does_not_print(wiring: ast.Module) -> None:
    prints = [
        node.lineno
        for node in ast.walk(wiring)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
    ]

    assert prints == [], f"wiring.py prints on lines {prints}"


def test_wiring_does_not_import_sys(wiring: ast.Module) -> None:
    imported = [
        node.lineno
        for node in ast.walk(wiring)
        if (isinstance(node, ast.Import) and any(a.name == "sys" for a in node.names))
        or (isinstance(node, ast.ImportFrom) and node.module == "sys")
    ]

    assert imported == [], f"wiring.py imports sys on lines {imported}"


def test_wiring_does_not_turn_errors_into_messages(wiring: ast.Module) -> None:
    handlers = [
        node.lineno for node in ast.walk(wiring) if isinstance(node, ast.ExceptHandler)
    ]

    assert handlers == [], f"wiring.py catches errors on lines {handlers}"
