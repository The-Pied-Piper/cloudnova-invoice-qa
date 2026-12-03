"""Composition root: reads the environment, builds the settings, starts the CLI."""

import os
import sys

from cloudnova.settings import SettingsError, settings_from_mapping
from cloudnova.wiring import run


def main() -> int:
    """Return the process exit code."""
    try:
        settings = settings_from_mapping(os.environ)
    except SettingsError as error:
        print(error, file=sys.stderr)
        return 2
    return run(settings, sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
