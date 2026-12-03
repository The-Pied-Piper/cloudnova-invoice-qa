"""The project file: dependencies, import contracts, lint and type-check settings."""

import re
import tomllib
from importlib.metadata import packages_distributions
from pathlib import Path

import pytest

LAYERS = ["cloudnova.adapter", "cloudnova.application", "cloudnova.domain"]
RULE_FAMILIES = {
    "E",
    "W",
    "F",
    "I",
    "B",
    "UP",
    "N",
    "SIM",
    "C4",
    "PTH",
    "ANN",
    "DTZ",
    "RUF",
    "TID251",
}
BANNED_APIS = {"typing.Any", "typing.cast", "os.environ", "os.getenv"}


def table(value: object) -> dict[str, object]:
    assert isinstance(value, dict)
    return {str(key): item for key, item in value.items()}


def strings(value: object) -> list[str]:
    assert isinstance(value, list)
    assert all(isinstance(item, str) for item in value)
    return [item for item in value if isinstance(item, str)]


def entry(root: dict[str, object], *path: str) -> object:
    node: object = root
    for key in path:
        node = table(node)[key]
    return node


@pytest.fixture(scope="module")
def pyproject(repo_root: Path) -> dict[str, object]:
    path = repo_root / "pyproject.toml"
    assert path.is_file(), "pyproject.toml does not exist"
    return table(tomllib.loads(path.read_text(encoding="utf-8")))


@pytest.fixture(scope="module")
def contracts(pyproject: dict[str, object]) -> list[dict[str, object]]:
    found = entry(pyproject, "tool", "importlinter", "contracts")
    assert isinstance(found, list)
    return [table(item) for item in found]


def distribution_name(requirement: str) -> str:
    name = re.split(r"[\s<>=!~\[;(]", requirement.strip(), maxsplit=1)[0]
    return re.sub(r"[-_.]+", "-", name).lower()


def test_python_is_3_14_only(repo_root: Path, pyproject: dict[str, object]) -> None:
    requires = entry(pyproject, "project", "requires-python")
    assert isinstance(requires, str)
    assert "3.14" in requires
    assert "3.13" not in requires
    version_file = repo_root / ".python-version"
    assert version_file.read_text(encoding="utf-8").strip() == "3.14"


def test_the_lock_file_is_committed(repo_root: Path) -> None:
    assert (repo_root / "uv.lock").is_file()


def test_development_dependencies(pyproject: dict[str, object]) -> None:
    names = {
        distribution_name(item)
        for item in strings(entry(pyproject, "dependency-groups", "dev"))
    }
    assert {"ruff", "mypy", "pytest", "import-linter"} <= names


def test_import_linter_roots(pyproject: dict[str, object]) -> None:
    config = table(entry(pyproject, "tool", "importlinter"))
    assert config["root_package"] == "cloudnova"
    assert config["include_external_packages"] is True


def test_layers_contract_orders_adapter_application_domain(
    contracts: list[dict[str, object]],
) -> None:
    layered = [item for item in contracts if item.get("type") == "layers"]
    assert len(layered) == 1
    prefixes = [f"{c}." for c in strings(layered[0].get("containers", []))] or [""]
    layers = [prefixes[0] + layer for layer in strings(layered[0]["layers"])]
    assert layers == LAYERS


def test_adapters_are_independent_of_each_other(
    contracts: list[dict[str, object]],
) -> None:
    independent = [item for item in contracts if item.get("type") == "independence"]
    assert len(independent) == 1
    assert "cloudnova.adapter.cli" in strings(independent[0]["modules"])


COMPOSITION_ROOT = [
    "cloudnova.__main__",
    "cloudnova.settings",
    "cloudnova.wiring",
]


ADAPTERS = [
    "cloudnova.adapter.claude",
    "cloudnova.adapter.cli",
    "cloudnova.adapter.csv_source",
    "cloudnova.adapter.embedder",
    "cloudnova.adapter.postgres",
]
LIBRARY_HOMES = {
    "anthropic": "cloudnova.adapter.claude",
    "httpx2": "cloudnova.adapter.claude",
    "fastembed": "cloudnova.adapter.embedder",
    "psycopg": "cloudnova.adapter.postgres",
    "pgvector": "cloudnova.adapter.postgres",
}


def test_all_five_adapters_are_independent_of_each_other(
    contracts: list[dict[str, object]],
) -> None:
    independent = [item for item in contracts if item.get("type") == "independence"]
    assert sorted(strings(independent[0]["modules"])) == ADAPTERS


@pytest.mark.parametrize("library", sorted(LIBRARY_HOMES))
def test_each_library_is_forbidden_everywhere_but_its_own_adapter(
    contracts: list[dict[str, object]], library: str
) -> None:
    pairs = forbidden_pairs(contracts)
    others = [a for a in ADAPTERS if a != LIBRARY_HOMES[library]]

    for source in ["cloudnova.domain", "cloudnova.application", *others]:
        assert (source, library) in pairs, f"{source} may import {library}"
    assert (LIBRARY_HOMES[library], library) not in pairs


def test_the_composition_root_is_forbidden_to_be_imported_only_by_the_layers(
    contracts: list[dict[str, object]],
) -> None:
    # It may also be named as a place that is itself barred from importing a library.
    naming = [
        item
        for item in contracts
        if item.get("type") == "forbidden"
        and any(
            module in strings(item["forbidden_modules"]) for module in COMPOSITION_ROOT
        )
    ]
    assert len(naming) == 1
    assert sorted(strings(naming[0]["source_modules"])) == [
        "cloudnova.adapter",
        "cloudnova.application",
        "cloudnova.domain",
    ]
    assert sorted(strings(naming[0]["forbidden_modules"])) == COMPOSITION_ROOT


def forbidden_pairs(contracts: list[dict[str, object]]) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for item in contracts:
        if item.get("type") != "forbidden":
            continue
        for source in strings(item["source_modules"]):
            for banned in strings(item["forbidden_modules"]):
                pairs.add((source, banned))
    return pairs


def test_every_runtime_dependency_is_forbidden_to_domain_and_application(
    pyproject: dict[str, object], contracts: list[dict[str, object]]
) -> None:
    by_distribution: dict[str, set[str]] = {}
    for package, distributions in packages_distributions().items():
        for name in distributions:
            key = re.sub(r"[-_.]+", "-", name).lower()
            by_distribution.setdefault(key, set()).add(package)
    pairs = forbidden_pairs(contracts)
    declared = strings(table(pyproject["project"]).get("dependencies", []))

    for requirement in declared:
        name = distribution_name(requirement)
        importable = by_distribution.get(name, set())
        assert importable, f"{name} is declared but not installed"
        for package in importable:
            for source in ("cloudnova.domain", "cloudnova.application"):
                assert (source, package) in pairs, f"{source} may import {package}"


def test_ruff_settings(pyproject: dict[str, object]) -> None:
    ruff = table(entry(pyproject, "tool", "ruff"))
    assert ruff["line-length"] == 88
    assert ruff["target-version"] == "py314"
    selected = set(strings(entry(ruff, "lint", "select")))
    assert selected >= RULE_FAMILIES


def test_ruff_bans_any_cast_and_the_environment(
    pyproject: dict[str, object],
) -> None:
    banned = table(
        entry(pyproject, "tool", "ruff", "lint", "flake8-tidy-imports", "banned-api")
    )
    assert set(banned) >= BANNED_APIS


def test_only_the_composition_root_may_use_banned_apis(
    pyproject: dict[str, object],
) -> None:
    ignores = table(entry(pyproject, "tool", "ruff", "lint", "per-file-ignores"))
    assert "TID251" in strings(ignores["src/cloudnova/__main__.py"])
    for path, rules in ignores.items():
        if path != "src/cloudnova/__main__.py":
            assert "TID251" not in strings(rules), path


def test_claude_folder_is_excluded_from_ruff_and_mypy(
    pyproject: dict[str, object],
) -> None:
    ruff = table(entry(pyproject, "tool", "ruff"))
    excluded = repr(ruff.get("exclude", [])) + repr(ruff.get("extend-exclude", []))
    assert ".claude" in excluded
    assert ".claude" in repr(entry(pyproject, "tool", "mypy", "exclude"))


def test_mypy_is_strict(pyproject: dict[str, object]) -> None:
    mypy = table(entry(pyproject, "tool", "mypy"))
    assert mypy["strict"] is True
    assert mypy["disallow_any_explicit"] is True
    assert mypy["warn_unreachable"] is True
