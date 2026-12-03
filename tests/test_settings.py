"""The typed settings object, built from a plain mapping of names to text."""

import dataclasses
from pathlib import Path

import pytest

from cloudnova.settings import Settings, SettingsError, settings_from_mapping

SECRET_KEY = "sk-ant-secret-value-1234"
SECRET_PASSWORD = "s3cr3tpw-9876"
CUSTOM_URL = f"postgresql://someone:{SECRET_PASSWORD}@dbhost.example:5433/other"

ALL_SET = {
    "ANTHROPIC_API_KEY": SECRET_KEY,
    "CLAUDE_MODEL": "claude-other-model",
    "DATABASE_URL": CUSTOM_URL,
    "INVOICE_CSV_PATH": "elsewhere/export.csv",
    "EVAL_CASES_PATH": "elsewhere/cases.toml",
    "SEARCH_TOP_K": "50",
    "MAX_TOOL_ROUNDS": "3",
}


def test_defaults_when_nothing_is_set() -> None:
    settings = settings_from_mapping({})

    assert settings.anthropic_api_key is None
    assert settings.claude_model == "claude-sonnet-5-5"
    assert settings.database_url == "postgresql://cloudnova:cloudnova@db:5432/cloudnova"
    assert settings.invoice_csv_path == Path("data/cloudnova_invoices.csv")
    assert settings.eval_cases_path == Path("evals/cases.toml")
    assert settings.search_top_k == 200
    assert settings.max_tool_rounds == 8


def test_each_value_is_used_when_given() -> None:
    settings = settings_from_mapping(ALL_SET)

    assert settings.anthropic_api_key == SECRET_KEY
    assert settings.claude_model == "claude-other-model"
    assert settings.database_url == CUSTOM_URL
    assert settings.invoice_csv_path == Path("elsewhere/export.csv")
    assert settings.eval_cases_path == Path("elsewhere/cases.toml")
    assert settings.search_top_k == 50
    assert settings.max_tool_rounds == 3


def test_empty_values_count_as_not_set() -> None:
    empty = dict.fromkeys(ALL_SET, "")

    assert settings_from_mapping(empty) == settings_from_mapping({})
    assert settings_from_mapping(empty).anthropic_api_key is None


def test_unrelated_names_are_ignored() -> None:
    assert settings_from_mapping({"PATH": "/usr/bin", "HOME": "/root"}) == (
        settings_from_mapping({})
    )


def test_settings_are_frozen() -> None:
    settings = settings_from_mapping({})
    field = "search_top_k"

    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(settings, field, 1)


def test_settings_are_a_dataclass() -> None:
    assert dataclasses.is_dataclass(Settings)


def test_printing_settings_hides_the_key_and_the_password() -> None:
    settings = settings_from_mapping(ALL_SET)

    for shown in (repr(settings), str(settings), f"{settings}"):
        assert SECRET_KEY not in shown
        assert SECRET_PASSWORD not in shown


@pytest.mark.parametrize("name", ["SEARCH_TOP_K", "MAX_TOOL_ROUNDS"])
@pytest.mark.parametrize("bad", ["abc", "0", "-1", "1.5", " "])
def test_invalid_count_names_the_setting_and_what_is_allowed(
    name: str, bad: str
) -> None:
    with pytest.raises(SettingsError) as raised:
        settings_from_mapping({name: bad})

    message = str(raised.value)
    assert name in message
    assert "whole number" in message
    assert "1 or more" in message


@pytest.mark.parametrize("name", ["SEARCH_TOP_K", "MAX_TOOL_ROUNDS"])
def test_one_is_the_smallest_allowed_count(name: str) -> None:
    settings = settings_from_mapping({name: "1"})

    assert 1 in (settings.search_top_k, settings.max_tool_rounds)


def test_an_error_never_shows_the_key_or_the_password() -> None:
    with pytest.raises(SettingsError) as raised:
        settings_from_mapping({**ALL_SET, "SEARCH_TOP_K": "abc"})

    assert SECRET_KEY not in str(raised.value)
    assert SECRET_PASSWORD not in str(raised.value)
