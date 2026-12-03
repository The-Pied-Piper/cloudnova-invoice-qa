---
name: ticket-board
description: Rebuild the project's ticket board, a claude.ai page with one coloured box per GitHub issue (grey to do, yellow in progress, teal waiting to merge, green done), each linking to its ticket. Use whenever the user asks to refresh, update, rebuild or show the ticket board or status board, or wants an at-a-glance view of which tickets are done, in progress or waiting to merge.
---

# Refresh the ticket board

The board shows every GitHub issue in this repository as one box, coloured by status, linking to the issue. Statuses are read from GitHub each time the skill runs. Nobody sets them by hand, so the board cannot drift from what is actually open, in review or merged.

This skill only reads from GitHub. It never changes an issue or a pull request.

## Steps

1. **Build the page.** From the repository root, run:

   ```bash
   python3 .claude/skills/ticket-board/scripts/build_board.py \
     --out <temp dir>/index.html --title "CloudNova ticket board"
   ```

   Put `<temp dir>` outside the repository (the session's scratchpad or the system temp directory), because the project rules forbid leaving stray files in the checkout. The script needs the `gh` CLI, logged in. It prints one line of JSON with the ticket counts.

2. **Publish it over the existing board.** The board is the claude.ai artifact with slug `f3ff0b48-b135-4717-88a3-4e1ff4c7c065`. Read its current version, then publish the file from step 1 as `index.html` to that slug with that version as the base. Leave the title alone so it keeps the one it has. If the publish tool will not take a file from outside the working folder, read the file and publish its content directly.

3. **Report.** Give the counts from the script's output (done, waiting to merge, in progress, to do) in one sentence and the board's link.

## If the board cannot be published

- **The artifact tools are not available in this session:** say so, and give the path of the page from step 1 so the user can open it in a browser.
- **The artifact is not found or not owned by this account:** do not create a new board on your own. Tell the user, and offer to create one and put its slug in this file.

## How status is decided

| Colour | Status | Rule |
|---|---|---|
| Grey | To do | The issue is open, with no branch of its own on GitHub and no pull request |
| Yellow | In progress | The issue is open, has no open non-draft pull request, and either a branch named `<issue number>-...` exists on GitHub or a draft pull request is linked to it |
| Teal | Waiting to merge | The issue is open and an open, non-draft pull request is linked to it |
| Green | Done | The issue is closed |

A pull request counts as linked when GitHub lists the issue among those it closes, or when its title or body says "Closes #n", "Refs #n" or "Part of #n". A draft pull request counts as in progress, not as waiting to merge.

A ticket turns yellow when its branch is pushed, so push a ticket's branch (named `<issue number>-<short name>`) when work on it starts, even before it has a commit of its own. GitHub deletes the branch on merge, so nothing has to be cleared by hand.

## Changing the board

- The look is in `assets/board.html`. It is a complete page with four placeholders: `{{TITLE}}`, `{{SUMMARY}}`, `{{BOARD}}` and `{{STAMP}}`.
- The status rules are in `scripts/build_board.py`. If you change them, change the table above and the page's legend to match.
