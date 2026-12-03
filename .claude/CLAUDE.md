# CloudNova invoice Q&A

A command-line tool that answers plain-English questions about CloudNova's invoice ledger, citing the invoices each answer came from. Built as a take-home exercise; the readers are a finance stakeholder and a technical reviewer.

## Commands
- Lint: `./dev.sh lint`
- Format check: `./dev.sh format`
- Types: `./dev.sh types`
- Tests: `./dev.sh test`
- All four: `./dev.sh check`
- Each command is one script in `scripts/`, called by `dev.sh`. To change a tool, edit its script; never call the tool directly in docs, CI or agent prompts.
- Dependencies are managed with `uv`.
- Run all four before every commit. Run them again before sending a head to reviewers.

## How we work
Ticket work follows `.claude/process.md`. Sub-agent briefs are in `.claude/agents/`. Read them when you start ticket work, not before.

Standing rules:
- The ticket is the only brief. Decisions, source text, figures and findings go on it as comments first.
- Follow the source of truth (spec, standard, upstream API). Never describe it from memory.
- Never guess an open question. Never write a decision on my behalf.
- Sub-agents each work in their own git worktree, never the main checkout.
- The session log the brief asks for is the coordinator session's log. The owner exports it; no sub-agent writes it.

## Code conventions
- Python 3.14. Every function fully typed; `mypy` in strict mode. No `Any`, no `cast`, no `# type: ignore`.
- Money is `Decimal`, never `float`.
- Dates are `date` values once parsed; raw date strings never leave the cleaning step. Source dates carry no time or zone and are assumed to be UTC calendar dates. Any timestamp the system creates is timezone-aware UTC.
- The core imports no adapter, no SDK and no database driver. Each adapter lives in its own module and is the only place its library is imported. An import linter enforces this as part of lint.
- All configuration comes from environment variables, read in one place (the wiring module) and passed into each adapter through its constructor. Adapters and the core never read the environment themselves.
- Generic code names nothing specific. Specific code lives in its own module.
- No ticket numbers in code comments or design docs.
- Commit format: `<summary> (#ticket)`. Write "Closes #n" only when the ticket is finished.

## Merging
- Every ticket in this project is self-merge. The review track in `process.md` does not apply here: no PR waits for the owner's sign-off.
- With no review track to catch them, every open question is answered on the ticket before work starts. No ticket starts with a question still open.
- A question that comes up mid-ticket, for the test writer or the implementer, is not guessed: finish the part of the ticket's scope that does not depend on it, and file the remainder as a follow-up ticket that carries the question.
- `main` is protected by a ruleset that nobody can bypass: changes arrive only by pull request, merged by squash or rebase, with linear history, every review conversation resolved, and the branch up to date with `main`. It requires a passing check named exactly `check (py3.14)`. The branch is deleted automatically on merge.
- PR bodies follow `.github/pull_request_template.md`. The Track line reads `self-merge`.
- The coordinator never merges a PR. A separate agent that did not build it merges it, using the `merge-pr` skill.
- Each required reviewer posts its own PR comment ending `cleared <full 40-char head>`. Never edit a reviewer's comment.
- Before handoff to the merging agent: branch up to date with main, full checks passing, CI green on that exact head.

## Don't
- Don't leave stray branches, scratch folders or files I didn't ask for.
- Don't commit secrets.
