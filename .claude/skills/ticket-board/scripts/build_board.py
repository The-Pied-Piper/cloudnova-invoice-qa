#!/usr/bin/env python3
"""Build the ticket board page from the repository's GitHub issues and pull requests.

Reads issues and open pull requests with the `gh` CLI, works out each ticket's
status, and writes one self-contained HTML page. Prints a JSON summary.

Status rules:
  done      the issue is closed
  merge     the issue is open and an open, non-draft pull request is linked to it
  progress  the issue is open, has no such pull request, and either a branch
            named "<issue number>-..." exists on GitHub or a draft pull request
            is linked to it
  todo      anything else

A pull request is linked to an issue when GitHub lists the issue among the ones
the pull request closes, or when its title or body says "Closes #n", "Refs #n"
or "Part of #n".
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

LABELS = {
    "todo": "To do",
    "progress": "In progress",
    "merge": "Waiting to merge",
    "done": "Done",
}
BRANCH_FOR_ISSUE = re.compile(r"^(\d+)-")
LINK_WORDS = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|part of)\s*:?\s+#(\d+)",
    re.IGNORECASE,
)
TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "board.html"


def gh(*args: str) -> object:
    done = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if done.returncode != 0:
        sys.exit(f"gh {' '.join(args)} failed: {done.stderr.strip()}")
    return json.loads(done.stdout)


def linked_issues(pull: dict) -> set[int]:
    numbers = {ref["number"] for ref in pull.get("closingIssuesReferences") or []}
    text = f"{pull.get('title') or ''}\n{pull.get('body') or ''}"
    numbers.update(int(n) for n in LINK_WORDS.findall(text))
    return numbers


def collect() -> tuple[dict, list[dict]]:
    repo = gh("repo", "view", "--json", "nameWithOwner,url")
    issues = gh("issue", "list", "--state", "all", "--limit", "500",
                "--json", "number,title,state,url")
    pulls = gh("pr", "list", "--state", "open", "--limit", "200",
               "--json", "number,title,body,isDraft,url,closingIssuesReferences")

    # One page of 100 branches is enough here: merged branches are deleted.
    branches = gh("api", f"repos/{repo['nameWithOwner']}/branches?per_page=100")

    open_pull_for: dict[int, int] = {}
    started: set[int] = set()
    for pull in pulls:
        if pull["isDraft"]:
            started.update(linked_issues(pull))
            continue
        for number in linked_issues(pull):
            open_pull_for.setdefault(number, pull["number"])
    for branch in branches:
        match = BRANCH_FOR_ISSUE.match(branch["name"])
        if match:
            started.add(int(match.group(1)))

    tickets = []
    for issue in sorted(issues, key=lambda item: item["number"]):
        if issue["state"] == "CLOSED":
            status = "done"
        elif issue["number"] in open_pull_for:
            status = "merge"
        elif issue["number"] in started:
            status = "progress"
        else:
            status = "todo"
        tickets.append({
            "number": issue["number"],
            "title": issue["title"],
            "url": issue["url"],
            "status": status,
            "pull": open_pull_for.get(issue["number"]) if status == "merge" else None,
        })
    return repo, tickets


def render(repo: dict, tickets: list[dict], title: str) -> str:
    counts = {key: sum(t["status"] == key for t in tickets) for key in LABELS}
    if tickets:
        summary = (f"{counts['done']} of {len(tickets)} done · "
                   f"{counts['merge']} waiting to merge · "
                   f"{counts['progress']} in progress · {counts['todo']} to do")
        boxes = []
        for ticket in tickets:
            label = LABELS[ticket["status"]]
            if ticket["pull"]:
                label += f" · PR #{ticket['pull']}"
            boxes.append(
                f'<a class="ticket {ticket["status"]}" href="{html.escape(ticket["url"], quote=True)}" rel="noopener">'
                f'<span class="num">#{ticket["number"]}</span>'
                f'<span class="name">{html.escape(ticket["title"])}</span>'
                f'<span class="status">{html.escape(label)}</span></a>'
            )
        board = '<div class="board" aria-label="Tickets">\n    ' + "\n    ".join(boxes) + "\n  </div>"
    else:
        summary = "No tickets yet."
        board = '<p class="empty">No issues have been filed in this repository yet. Run the skill again once they exist.</p>'

    stamp = (f"{html.escape(repo['nameWithOwner'])} · updated "
             f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC")
    page = TEMPLATE.read_text(encoding="utf-8")
    for key, value in {"{{TITLE}}": html.escape(title), "{{SUMMARY}}": html.escape(summary),
                       "{{BOARD}}": board, "{{STAMP}}": stamp}.items():
        page = page.replace(key, value)
    return page


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, type=Path, help="where to write the HTML page")
    parser.add_argument("--title", default="Ticket board", help="the page's title")
    args = parser.parse_args()

    repo, tickets = collect()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(repo, tickets, args.title), encoding="utf-8")
    print(json.dumps({
        "out": str(args.out),
        "repo": repo["nameWithOwner"],
        "tickets": len(tickets),
        "todo": sum(t["status"] == "todo" for t in tickets),
        "progress": sum(t["status"] == "progress" for t in tickets),
        "merge": sum(t["status"] == "merge" for t in tickets),
        "done": sum(t["status"] == "done" for t in tickets),
    }))


if __name__ == "__main__":
    main()
