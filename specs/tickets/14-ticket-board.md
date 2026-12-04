# #14 Ticket board: show tickets in progress in yellow

- **State:** closed (completed)
- **Opened:** 2026-12-03 20:41 UTC by The-Pied-Piper
- **Closed:** 2026-12-03 20:47 UTC
- **Comments:** 2
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/14

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Add a fourth status, "In progress", to the ticket board, shown in yellow, and update the `ticket-board` skill to match. Asked for by the owner on 2026-12-03. This changes the skill under `.claude/skills/ticket-board/` only; no product code.

## 2. Source text (confirmed 2026-12-03)

The skill's own rule, `.claude/skills/ticket-board/SKILL.md`: "Statuses are read from GitHub each time the skill runs. Nobody sets them by hand, so the board cannot drift from what is actually open, in review or merged." And under "Changing the board": "The status rules are in `scripts/build_board.py`. If you change them, change the table above and the page's legend to match."

## 3. Decisions already made

The owner's message in the coordinator session, 2026-12-03, verbatim:

> please update the board. mark tickets that are in progress as yellow. (update the skill)

## 4. Open questions

None blocking. One choice the owner's message leaves to the builder, recorded here so it can be corrected: **how "in progress" is read from GitHub.** Built as: the ticket is open, has no open non-draft pull request, and either a branch named `<ticket number>-...` exists on GitHub or a draft pull request is linked to it. This keeps the skill's rule that nothing is set by hand: the coordinator pushes a ticket's branch when work on it starts, and GitHub deletes the branch on merge. *Alternative:* an "in progress" label on the issue, which someone would have to set and clear.

## 5. Scope

- `scripts/build_board.py`: the new status and its rule; the counts in the summary line and in the script's JSON output.
- `assets/board.html`: the yellow box and legend entry, in the light and dark themes.
- `SKILL.md`: the description, the status table, and the sentence about draft pull requests.

Not in scope: any change to how the board is published, or to `process.md`.

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge". The change is made by the coordinator directly, on the owner's request: the skill has no tests and `.claude/` is outside the four checks, so there is nothing for a test writer to write first. Both reviewers still review it.

## 7. Acceptance criteria

- [ ] Given an open ticket with a branch `<n>-...` on GitHub and no pull request, then its box is yellow and reads "In progress".
- [ ] Given an open ticket with a draft pull request linked, then its box is yellow.
- [ ] Given an open ticket with an open non-draft pull request, then it is teal, "Waiting to merge", whether or not its branch exists. Given a closed ticket, then it is green. Given an open ticket with neither branch nor pull request, then it is grey.
- [ ] The summary line and the script's JSON output count the four statuses, and the counts add up to the number of tickets.
- [ ] The legend and the skill's status table list the four statuses with the same rules as the script.
- [ ] **Worked example:** the board rebuilt from this branch, with the counts it printed, posted here with the link.
- [ ] **End-to-end check:** the script is run against this repository and the page is published over the existing board; the result is opened and the four colours are checked against GitHub's state at that moment.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- The board: https://claude.ai/artifact/X8XJrg3wMxmSujDEfYFa3n

---
Working conventions: `.claude/process.md` and `.claude/CLAUDE.md`.

---

**Comment 1 of 2 · The-Pied-Piper · 2026-12-03 20:43 UTC**

## Built, with the worked example (2026-12-03)

Head: `5a326f5ba404218c25516bb3da1d4d46c72b400d` on branch `14-board-in-progress`. Changed by the coordinator directly, as section 6 says: `scripts/build_board.py`, `assets/board.html` and `SKILL.md` under `.claude/skills/ticket-board/`.

**The rule as built.** A ticket is "In progress" when it is open, has no open non-draft pull request, and either a branch named `<ticket number>-...` exists on GitHub or a draft pull request is linked to it. The script reads the branch list through the GitHub API (one page of 100; merged branches are deleted, so that is enough here). The skill text now says to push a ticket's branch when work on it starts.

**Worked example and end-to-end check.** The script, run from this branch against this repository, printed:

```
{"tickets": 11, "todo": 6, "progress": 2, "merge": 1, "done": 2}
```

and the page shows: #1 done, #2 waiting to merge, #3 in progress, #4 to #8 to do, #10 done, #11 to do, #14 in progress. Against GitHub at that moment: #1 and #10 are closed; #2 has open pull request #13; `3-ingest` and `14-board-in-progress` are the only other ticket branches; no other ticket has a branch or pull request. The page is published over the existing board: https://claude.ai/artifact/X8XJrg3wMxmSujDEfYFa3n

`./dev.sh check` passes on this head (the skill is outside the four checks, so this shows only that nothing else changed).

---

**Comment 2 of 2 · The-Pied-Piper · 2026-12-03 20:45 UTC**

## Review results on head `ee74317de499c4604f519cb6c5b0888b30ff7b9c` (2026-12-03)

That head is the commit recorded above plus a clean merge of `main`. Both reviewers (Sonnet 5.5) cleared it; their reports are on pull request #15 in full. Neither found anything above low.

**Low findings and nits, none applied; each is for the owner to pick up if wanted:**
1. The branch rule accepts any branch whose name starts with digits and a dash, so a branch such as `2024-12-backup` would mark a ticket numbered 2024, and `07-z` would mark #7. No such branch exists here.
2. The branch list reads one page of 100 branches; beyond that, started tickets would show grey without warning.
3. A branch left behind after a pull request is closed without merging keeps its ticket yellow until the branch is deleted; the skill says only that merged branches clear themselves.
4. The legend says "open pull request" for waiting to merge, where the script and the table say open non-draft pull request.
5. The habit the board now relies on, pushing a ticket's branch when work starts, is written in the skill and not in `process.md`.

**Questions for the owner from the architecture reviewer, not blocking:** whether `process.md` should say that the coordinator pushes `<n>-<short name>` when a ticket starts; and whether a pushed branch with no commit of its own should count as in progress, which is how it is built.
