"""Shared fixtures."""

from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """The repository root, the folder that holds `tests/`."""
    return Path(__file__).resolve().parent.parent
