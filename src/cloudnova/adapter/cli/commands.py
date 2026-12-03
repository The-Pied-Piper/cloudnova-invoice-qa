"""The command handlers: they run a command, print its result and set the exit code."""

import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from cloudnova.adapter.cli import (
    AskArguments,
    ask_arguments,
    build_parser,
    eval_mode,
    format_progress,
    format_summary,
)
from cloudnova.adapter.cli.ask_output import print_answer, print_round_limit
from cloudnova.application.ask import AskUseCase, RoundLimitReached
from cloudnova.application.errors import (
    ApplicationError,
    DatabaseUnreachable,
    InvalidConnectionString,
)
from cloudnova.application.evaluation import CaseResult, Mode, exit_code, format_report
from cloudnova.application.ingest import IngestSummary

type ProgressReporter = Callable[[int, int], None]
type SettingNames = Mapping[type[ApplicationError], str]


@dataclass(frozen=True, slots=True)
class Commands:
    """What each command runs, built by the composition root.

    Each member builds what its command needs when called, so a failure while
    building is reported like any other.
    """

    ingest: Callable[[ProgressReporter], IngestSummary]
    ask: Callable[[], AskUseCase]
    evaluate: Callable[[Mode], list[CaseResult]]


def run_command_line(
    argv: Sequence[str], commands: Commands, setting_names: SettingNames
) -> int:
    """Run the command named in `argv` and return the exit code.

    `setting_names` maps an error class to the setting it concerns, for the
    errors of adapters this one may not import; its message is printed after the
    setting's name.
    """
    parser = build_parser()
    namespace = parser.parse_args(argv)
    if namespace.command == "ingest":
        return _ingest(commands, setting_names)
    mode = eval_mode(namespace)
    if mode is not None:
        return _evaluate(commands, mode, setting_names)
    ask = ask_arguments(namespace)
    if ask is not None:
        return _ask(commands, ask, setting_names)
    parser.print_usage(sys.stderr)
    return 2


def _ingest(commands: Commands, setting_names: SettingNames) -> int:
    try:
        summary = commands.ingest(
            lambda done, total: print(format_progress(done, total), file=sys.stderr)
        )
    except ApplicationError as error:
        return _report(error, setting_names)
    print(format_summary(summary))
    return 0


def _ask(
    commands: Commands, arguments: AskArguments, setting_names: SettingNames
) -> int:
    if not arguments.question.strip():
        print("The question must not be blank.", file=sys.stderr)
        return 2
    try:
        answer = commands.ask().ask(arguments.question)
    except RoundLimitReached as error:
        print_round_limit(error, arguments.all_citations, sys.stderr)
        return 1
    except ApplicationError as error:
        return _report(error, setting_names)
    print_answer(answer, arguments.all_citations, sys.stdout)
    return 0


def _evaluate(commands: Commands, mode: Mode, setting_names: SettingNames) -> int:
    try:
        results = commands.evaluate(mode)
    except ApplicationError as error:
        return _report(error, setting_names)
    print(format_report(results))
    return exit_code(results)


def _report(error: ApplicationError, setting_names: SettingNames) -> int:
    """Print an application error, naming the setting it concerns, and fail."""
    for error_type, name in setting_names.items():
        if isinstance(error, error_type):
            print(f"{name}: {error}", file=sys.stderr)
            return 1
    if isinstance(error, InvalidConnectionString):
        print("DATABASE_URL is not a valid connection string", file=sys.stderr)
    elif isinstance(error, DatabaseUnreachable):
        print(f"DATABASE_URL: {error}", file=sys.stderr)
    else:
        print(error, file=sys.stderr)
    return 1
