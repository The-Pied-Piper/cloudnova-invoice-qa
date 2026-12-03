"""The spec breakdown: the ports ticket comes first; 3, 4 and 5 depend on it."""

import re
from pathlib import Path

import pytest

PORTS_TICKET = 16
PARALLEL_TICKETS = (3, 4, 5)


@pytest.fixture(scope="module")
def depends_on(repo_root: Path) -> dict[int, set[int]]:
    """For each ticket in the breakdown table, the ticket numbers it depends on."""
    text = (repo_root / "specs" / "invoice-qa.md").read_text(encoding="utf-8")
    section = text.split("## Breakdown into tickets", 1)[1].split("\n## ", 1)[0]
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section.splitlines()
        if line.startswith("|")
    ]
    header, *body = [row for row in rows if not set("".join(row)) <= set("-")]
    ticket, depends = header.index("Ticket"), header.index("Depends on")
    return {
        int(row[ticket].lstrip("#")): {int(n) for n in re.findall(r"\d+", row[depends])}
        for row in body
    }


def test_the_breakdown_has_a_row_for_the_ports_ticket(
    depends_on: dict[int, set[int]],
) -> None:
    assert PORTS_TICKET in depends_on
    assert len(depends_on) == 9


def test_the_ports_ticket_depends_on_cleaning(depends_on: dict[int, set[int]]) -> None:
    assert 2 in depends_on[PORTS_TICKET]


@pytest.mark.parametrize("ticket", PARALLEL_TICKETS)
def test_ingest_ask_and_calculation_tools_depend_on_ports_not_on_each_other(
    depends_on: dict[int, set[int]], ticket: int
) -> None:
    assert PORTS_TICKET in depends_on[ticket]
    assert not depends_on[ticket] & set(PARALLEL_TICKETS)
