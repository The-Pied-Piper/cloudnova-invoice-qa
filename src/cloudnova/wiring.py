"""Composition root helper: builds the adapters and starts the command line."""

import sys
from collections.abc import Sequence

from cloudnova.adapter.cli import build_parser
from cloudnova.settings import Settings


def run(settings: Settings, argv: Sequence[str]) -> int:
    """Run the command line and return the exit code.

    The settings are the input the adapters are built from; no adapter takes
    them yet.
    """
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_usage(sys.stderr)
    return 2
