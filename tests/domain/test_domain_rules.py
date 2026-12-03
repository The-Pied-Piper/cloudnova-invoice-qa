"""Rules about the domain modules that lint and types back up."""

import ast
import sys
from pathlib import Path

import pytest

DOMAIN_MODULES = ["invoice.py", "cleaning.py", "reference_data.py"]


@pytest.fixture(scope="module")
def domain(repo_root: Path) -> Path:
    path = repo_root / "src" / "cloudnova" / "domain"
    for name in DOMAIN_MODULES:
        assert (path / name).is_file(), f"src/cloudnova/domain/{name} does not exist"
    return path


def trees(domain: Path) -> list[tuple[Path, ast.Module]]:
    return [
        (path, ast.parse(path.read_text(encoding="utf-8")))
        for path in sorted(domain.glob("*.py"))
    ]


def test_the_domain_imports_only_the_standard_library_and_itself(
    domain: Path,
) -> None:
    allowed = set(sys.stdlib_module_names) | {"cloudnova", "__future__"}
    for path, tree in trees(domain):
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert name.split(".")[0] in allowed, f"{path.name} imports {name}"


def test_the_domain_imports_no_other_layer(domain: Path) -> None:
    for path, tree in trees(domain):
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(
                    ("cloudnova.adapter", "cloudnova.application")
                ), f"{path.name} imports {node.module}"


def test_no_money_value_is_a_float(domain: Path) -> None:
    for path, tree in trees(domain):
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                assert node.id != "float", f"{path.name} uses float"
            if isinstance(node, ast.Constant):
                assert not isinstance(node.value, float), (
                    f"{path.name} has a float literal"
                )
