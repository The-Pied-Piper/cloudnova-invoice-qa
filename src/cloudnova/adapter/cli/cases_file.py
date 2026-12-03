"""Reads the eval cases file."""

import tomllib
from pathlib import Path

from cloudnova.application.errors import ApplicationError
from cloudnova.application.evaluation import EvalCase, parse_cases


class CasesFileError(ApplicationError):
    """The eval cases file cannot be read as cases."""


def read_cases(path: Path) -> list[EvalCase]:
    """Read the cases in the TOML file at `path`."""
    try:
        with path.open("rb") as file:
            document = tomllib.load(file)
        return parse_cases(document)
    except OSError as error:
        raise CasesFileError(f"cannot read {path}: {error.strerror}") from error
    except ValueError as error:
        raise CasesFileError(f"{path} is not a valid cases file: {error}") from error
    except RecursionError as error:
        raise CasesFileError(
            f"{path} is not a valid cases file: it is nested too deeply"
        ) from error
