# How work gets done (generic process)

Placeholders: `<owner>` is the person who decides; `<repo>`; `<checks>` is the project's lint, type check and full test commands. Fill these in once, at the top of the project's own copy.

**Who does what.** The **coordinator** is the main Claude Code session the owner talks to. It leads each ticket: it reads and updates the ticket, spawns the role sub-agents (test writer, implementer, reviewers), applies their findings, runs the checks and opens the PR. Sub-agents only do their role and report back. Merging is done by the `merge-pr` skill (`.claude/skills/merge-pr/SKILL.md`), run on a given PR in a fresh session or sub-agent that did not build it. No long-lived threads: all state lives on the ticket, the PR and the repo.

## Principles

- **The ticket is the only brief.** Every piece of work has a ticket. Decisions, source text, figures, names, acceptance criteria and reviewer findings go on it as comments before anyone acts on them. Nothing lives in side files or in an agent prompt.
- **Follow the source of truth.** Where a spec, standard, form or upstream API settles a behaviour, read it and follow it. Never describe it from memory, never ask the owner what it says, and quote it only once confirmed from the original. Anything unconfirmed is written "to be confirmed". If the source points to another document ("see Guide X"), that document is part of the source: read it before writing "found nothing", and list every file actually read.
- **Input or calculation?** For each element ask: is it computed from earlier results, or given? If computed, build it or reuse the existing capability. If given, take it as an input, the way the source takes it. Never add a temporary stand-in input.
- **One source line = one unit of code.** Mirror the source's own structure step by step; do not fold several of its lines into one step. Use a generic building block if one fits, else add a specific one in the specific module. Figures the source prints (constants, limits, rates) are data taken as printed, never recomputed from other figures.
- **Not retroactive.** Apply the rules to new work and bug fixes. Do not refactor working code for conformance; when a bug surfaces, apply the rules and fix it without asking.
- **Open questions are answered on the ticket, never guessed.** A "decision" written by Claude is not the owner's decision. A "not modelled / out of scope" statement must trace to the owner's own words or be raised as a question. A conditional answer ("yes, assuming the source does it that way") means follow the source, and the condition is listed on the ticket as a check.
- **Ask the owner only what the source cannot settle:** scope, deferrals, trade-offs. One plain sentence each, with a recommendation. Sub-agents never ask the owner; they report questions to the coordinator, who asks.
- **Deferral:** when a sub-part is deferred, file its ticket at once and do not write "Closes #n" on an unfinished ticket.

## Ticket layout

1. Summary (what, which part of the source, who decided, when).
2. Source text (confirmed DATE), only when quoted from the original; otherwise "to be confirmed". Include eligibility/applicability sections, not just the calculation.
3. Decisions already made (the owner's only; Claude's own calls go under Open questions with a recommendation).
4. Open questions (answered before tests are written).
5. Scope: engine/core change first, wiring second.
6. Merge path: self-merge or review track, with the basis.
7. Acceptance criteria: end with a worked example plus an end-to-end test, then the project's checks passing.
8. Related; working-conventions footer.

## One ticket per run

One coordinator session runs every ticket in the project. A run is one ticket's pass through the loop below: the coordinator drives that ticket's PR to the end state (reviewed, checks green, ready for `merge-pr`). Each run gets fresh sub-agents: a new test writer, implementer and reviewers for every ticket, never one reused from another ticket. Keep each PR to one ticket and rebase onto main before merging. Parallelism limits: only one run at a time on files every change touches (shared registries, trace/error modules, manifests); changes to disjoint files run side by side. Each sub-agent works in its own git worktree, never the main checkout.

## The loop (TDD, five roles)

1. **Test writer**: tests and test data only. Every new test fails on current code for the right reason. Reports assumptions the ticket does not settle; the coordinator records them on the ticket before step 2.
2. **Implementer**: production code only; never edits a test (a wrong test is left failing and reported). Finishes when all checks pass.
3. **Coordinator runs the full checks** (lint, format, types, full tests) on the result **before any reviewer starts**, and again before each re-review head. Reviewers' time is not for what a linter catches.
4. **Correctness and architecture reviewers, in parallel** (add other roles the project needs, e.g. security for infra/auth/network code). Reviewers change nothing.
5. **Coordinator records findings on the ticket and applies them** (small ones itself; larger ones by sending the same agents back with "findings are on the ticket"), re-runs the checks, commits, pushes, opens the PR.

Rules:
- A finding on the ticket's own scope, or a wrong ticket, is fixed in the same PR with a ticket comment updating the spec; reviewers re-run on the new head. Only work the ticket never named gets a new ticket, and ticketed gaps never block a merge.
- "All reviewers cleared" means cleared the FINAL head. Any later edit is re-reviewed (pure count-only merge-conflict fixes are the one exception).
- Model choice: set per role in the project's copy. Default: all roles on the same mid-tier model; use the strongest model only for security and design-level (review-track) architecture review.

Agent prompt contents: role brief path, ticket file path, worktree path and branch, scratchpad path, "do not commit", how to report. Never retype the ticket, tests or conventions into a prompt; if an agent needs something, put it on the ticket first. Tell every agent: locate with ripgrep first, then read only matching line ranges; do not read whole modules.

Reviewers get the ticket as a **file** dumped once by the coordinator (title, body, all comments), never a paste or a live lookup. If the file is missing they say so.

## Self-merge vs review track

**Self-merge** (after all reviewers clear and all findings are applied):
- Wiring: data/config, registrations, selections, example inputs, their tests.
- New components that follow an existing pattern (mirror an existing class, same test layout) once the owner has decided their shape on the ticket.
- Test-support changes.

**Review track** (PR says "for the owner's review"; the owner's go/lgtm is the sign-off `merge-pr` needs):
- Shared mechanisms (base classes, composition/builder, config format, registration, error mapping, shared parsers).
- A component with no existing class to mirror, or a reshaping of an existing one.
- Design-document edits (edited in place, describing the current design, no ticket numbers).
- Anything with an open question.

A reshape routes by what it touches: reshaping something the owner never reviewed stays self-merge if it still mirrors a class on main; reshaping something he reviewed goes to him. A PR moves from review to self-merge only on the owner's word about that PR; never on an inferred reading of his words. Printed/required inputs of the source are ordinary lines, not review track; an input the source is silent on goes to the owner only when it changes a result and the source cannot settle it.

"Pattern" means construction: file locations, base classes and inheritance, constructor/compute structure, shared helpers reused, test location and layout. Not wording, and not whether an input or output type is new.

## Verdicts

Each reviewer's verdict is a separate PR comment, posted verbatim and unedited by the coordinator (sub-agents do not post): role header, the model, findings, and a last line `cleared <full 40-char head>` or `not cleared <head>: <n> issues`. "Clean" is not a verdict. Nobody edits a posted verdict, even to add the closing line; ask the reviewer to re-run and post a fresh one. Labels are not a gate; the comment on the exact head is.

## Pre-merge gate

Immediately before a PR is handed to `merge-pr`: (1) fetch and bring the branch up to current main (rebase or merge, whichever is faster); (2) run the FULL checks on that head, no subsets; (3) push and wait for CI green on that exact head; (4) confirm every required role's clearance names that exact head (if the rebase changed anything beyond a clean replay, re-run all roles; a combined re-check by one agent does not count); (5) run `merge-pr` on it. If main CI is red, do not hand over; tell the owner. When you change a required input or declared output, grep every worked example in the same PR; check numbering of new examples against main at rebase time.

The builder (the coordinator that built the PR) never merges its own PR; `merge-pr` squash-merges it. The squash commit/PR body carries `Closes #n` (or `Refs #n` if the ticket stays open).

## Branches and stacks

Cut the worktree from the branch its PR will target, never a sibling, and verify with `git merge-base --is-ancestor <target> <branch>`. Before a base merges, record the old heads of stacked branches; after, `git rebase --onto <new base> <old base head>` each in order, re-run checks, push `--force-with-lease`, retarget the PR. A PR whose base branch was deleted is closed by the host; reopen or recreate it.

## Code conventions (set per project; defaults)

Exact types for money/measurements (no floats where exactness matters); no casts or `Any`; generic code names nothing specific, specific code lives in its own module (rule of three: generalise only when at least two others will share it); no ticket numbers in code comments; behaviour wording pinned by tests; commit format `<summary> (#ticket)`. A computation handles one case; values the user would choose or elect are inputs, not optimisations the system makes.
