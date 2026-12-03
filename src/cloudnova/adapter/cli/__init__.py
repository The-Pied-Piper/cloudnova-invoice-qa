"""The command-line adapter: the argument parser and the words the commands print."""

import argparse
from collections import Counter
from dataclasses import dataclass

from cloudnova.application.evaluation import Mode
from cloudnova.application.ingest import IngestSummary

SHOWN_REJECTIONS = 10
ASK_COMMAND = "ask"
EVAL_COMMAND = "eval"


@dataclass(frozen=True, slots=True)
class AskArguments:
    """The plain values of an `ask` command line."""

    question: str
    all_citations: bool


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(prog="cloudnova")
    commands = parser.add_subparsers(dest="command", metavar="command")
    commands.add_parser(
        "ingest", help="read the export and replace the stored invoices"
    )
    ask = commands.add_parser(
        ASK_COMMAND, help="answer a question about the invoices, citing them"
    )
    ask.add_argument("question", help="the question, in plain English")
    ask.add_argument(
        "--all-citations",
        action="store_true",
        help="list every invoice ID each tool used, not only the first 10",
    )
    evaluate = commands.add_parser(
        EVAL_COMMAND, help="run the eval cases and report each result"
    )
    evaluate.add_argument(
        "--mode",
        choices=[mode.value for mode in Mode],
        default=Mode.TOOLS.value,
        help="tools: call the calculation tools directly, no key needed (default); "
        "full: ask each question through the model, which needs a key and costs money",
    )
    return parser


def ask_arguments(namespace: argparse.Namespace) -> AskArguments | None:
    """The `ask` arguments of a parsed command line, or None for another command."""
    question = getattr(namespace, "question", None)
    if namespace.command != ASK_COMMAND or not isinstance(question, str):
        return None
    return AskArguments(
        question=question,
        all_citations=bool(getattr(namespace, "all_citations", False)),
    )


def eval_mode(namespace: argparse.Namespace) -> Mode | None:
    """The mode of a parsed `eval` command line, or None for another command."""
    if namespace.command != EVAL_COMMAND:
        return None
    return Mode(namespace.mode)


def format_progress(done: int, total: int) -> str:
    """The line shown while embedding."""
    return f"Embedded {done:,} of {total:,}"


def format_summary(summary: IngestSummary) -> str:
    """The summary `ingest` prints, in the order of the spec."""
    lines = [
        f"Rows read:           {summary.rows_read:,}",
        f"Duplicates removed:  {summary.duplicates_removed:,} "
        f"({summary.exact_copies_dropped:,} exact copies, "
        f"{summary.identical_after_cleaning_dropped:,} identical after cleaning)",
        f"Conflicts resolved:  {len(summary.conflicts):,}",
    ]
    for conflict in sorted(summary.conflicts, key=lambda c: c.invoice_id):
        lines.append(
            f"  {conflict.invoice_id}  kept {conflict.kept_status}, "
            f"dropped {conflict.dropped_status}"
        )
    lines.append(f"Rows rejected:       {len(summary.rejections):,}")
    reasons = Counter(
        (problem.field, problem.expected)
        for rejection in summary.rejections
        for problem in rejection.problems
    )
    for (field, expected), count in reasons.most_common():
        lines.append(f"  {field}, expected {expected}: {count:,}")
    for rejection in summary.rejections[:SHOWN_REJECTIONS]:
        what = "; ".join(
            f"{problem.field} {problem.value!r}" for problem in rejection.problems
        )
        lines.append(f"  Row {rejection.row_number}: {what}")
    lines.append(f"Invoices stored:     {summary.invoices_stored:,}")
    return "\n".join(lines)
