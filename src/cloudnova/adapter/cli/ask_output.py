"""What the `ask` command prints: the answer, then the sources each tool used."""

from collections.abc import Sequence
from typing import TextIO

from cloudnova.application.ask import Answer, ConsultedTool, RoundLimitReached

SHOWN_IDS = 10
NO_RECORDS_WARNING = "Warning: no records were consulted for this answer."


def print_answer(answer: Answer, all_citations: bool, out: TextIO) -> None:
    """Print the answer, then its sources or the warning that it has none."""
    print(answer.text, file=out)
    print(file=out)
    if answer.sources:
        _print_sources(answer.sources, all_citations, out)
    else:
        print(NO_RECORDS_WARNING, file=out)


def print_round_limit(
    error: RoundLimitReached, all_citations: bool, err: TextIO
) -> None:
    """Print that the loop could not finish, then the sources consulted so far."""
    print(error, file=err)
    if error.sources:
        print(file=err)
        _print_sources(error.sources, all_citations, err)


def _print_sources(
    sources: Sequence[ConsultedTool], all_citations: bool, out: TextIO
) -> None:
    print("Sources", file=out)
    for number, source in enumerate(sources, 1):
        result = source.result
        print(f"{number}. {source.tool_name}: {result.request_line}", file=out)
        if result.is_error:
            print(f"   error: {result.text}", file=out)
        else:
            print(f"   {_citation(result.invoice_ids, all_citations)}", file=out)


def _citation(invoice_ids: Sequence[str], all_citations: bool) -> str:
    count = len(invoice_ids)
    heading = f"{count} invoice" + ("" if count == 1 else "s")
    if count == 0:
        return heading
    shown = invoice_ids if all_citations else invoice_ids[:SHOWN_IDS]
    listed = ", ".join(shown)
    if len(shown) < count:
        listed += f", and {count - len(shown)} more"
    return f"{heading}: {listed}"
