"""The import contracts that keep the Anthropic SDK inside the Claude adapter."""

import tomllib
from pathlib import Path

import pytest

OUTSIDE_THE_ADAPTER = [
    "cloudnova.__main__",
    "cloudnova.adapter.cli",
    "cloudnova.settings",
    "cloudnova.wiring",
]


def table(value: object) -> dict[str, object]:
    assert isinstance(value, dict)
    return {str(key): item for key, item in value.items()}


def strings(value: object) -> list[str]:
    assert isinstance(value, list)
    assert all(isinstance(item, str) for item in value)
    return [item for item in value if isinstance(item, str)]


@pytest.fixture(scope="module")
def contracts(repo_root: Path) -> list[dict[str, object]]:
    path = repo_root / "pyproject.toml"
    pyproject = table(tomllib.loads(path.read_text(encoding="utf-8")))
    found = table(table(pyproject["tool"])["importlinter"])["contracts"]
    assert isinstance(found, list)
    return [table(item) for item in found]


def test_nothing_outside_the_claude_adapter_may_import_the_sdk(
    contracts: list[dict[str, object]],
) -> None:
    covered = {
        source
        for item in contracts
        if item.get("type") == "forbidden"
        and "anthropic" in strings(item["forbidden_modules"])
        for source in strings(item["source_modules"])
    }

    for module in OUTSIDE_THE_ADAPTER:
        assert module in covered, f"{module} may import anthropic"
    assert "cloudnova.adapter.claude" not in covered


def test_the_claude_adapter_and_the_command_line_adapter_are_independent(
    contracts: list[dict[str, object]],
) -> None:
    independent = [item for item in contracts if item.get("type") == "independence"]

    assert len(independent) == 1
    modules = strings(independent[0]["modules"])
    assert "cloudnova.adapter.claude" in modules
    assert "cloudnova.adapter.cli" in modules
