"""The typed settings, built from a plain mapping of names to text."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CLAUDE_MODEL = "claude-sonnet-5-5"
DEFAULT_DATABASE_URL = "postgresql://cloudnova:cloudnova@db:5432/cloudnova"
DEFAULT_INVOICE_CSV_PATH = "data/cloudnova_invoices.csv"
DEFAULT_EVAL_CASES_PATH = "evals/cases.toml"
DEFAULT_SEARCH_TOP_K = 200
DEFAULT_MAX_TOOL_ROUNDS = 8


class SettingsError(ValueError):
    """A setting has a value that is not allowed."""


@dataclass(frozen=True)
class Settings:
    """Every setting; the two secrets are left out of the printed form."""

    anthropic_api_key: str | None = field(repr=False)
    claude_model: str
    database_url: str = field(repr=False)
    invoice_csv_path: Path
    eval_cases_path: Path
    search_top_k: int
    max_tool_rounds: int


def settings_from_mapping(env: Mapping[str, str]) -> Settings:
    """Build the settings from `env`; an empty value counts as not set."""
    return Settings(
        anthropic_api_key=_text(env, "ANTHROPIC_API_KEY"),
        claude_model=_text(env, "CLAUDE_MODEL") or DEFAULT_CLAUDE_MODEL,
        database_url=_text(env, "DATABASE_URL") or DEFAULT_DATABASE_URL,
        invoice_csv_path=Path(
            _text(env, "INVOICE_CSV_PATH") or DEFAULT_INVOICE_CSV_PATH
        ),
        eval_cases_path=Path(_text(env, "EVAL_CASES_PATH") or DEFAULT_EVAL_CASES_PATH),
        search_top_k=_count(env, "SEARCH_TOP_K", DEFAULT_SEARCH_TOP_K),
        max_tool_rounds=_count(env, "MAX_TOOL_ROUNDS", DEFAULT_MAX_TOOL_ROUNDS),
    )


def _text(env: Mapping[str, str], name: str) -> str | None:
    value = env.get(name, "")
    return value or None


def _count(env: Mapping[str, str], name: str, default: int) -> int:
    value = _text(env, name)
    if value is None:
        return default
    try:
        count = int(value)
    except ValueError:
        count = 0
    if count < 1:
        raise SettingsError(f"{name} must be a whole number of 1 or more")
    return count
