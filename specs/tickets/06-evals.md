# #6 Evals: harness with both modes, cases and expected values, eval command, tools mode in CI

- **State:** closed (completed)
- **Opened:** 2026-12-03 20:08 UTC by The-Pied-Piper
- **Closed:** 2026-12-03 22:50 UTC
- **Comments:** 19
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/6

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Build the eval: a harness with two modes, the seven cases with their expected values, and the `eval` command. Tools mode calls the calculation tools directly, needs no key and runs in CI. Full mode asks each question in English through the model. Then run full mode once and record what happened, case by case.

- Implements row 6 of the spec's "Breakdown into tickets" (`specs/invoice-qa.md`, decided by Umar on 2026-12-03).
- Depends on: #5.

## 2. Source text (confirmed 2026-12-03)

Quoted from `specs/invoice-qa.md` at commit `94213ab`. The spec's quotations of the brief were checked against `docs/Take-Home_ FDE (Data, ML & AI).md.docx` on the same day, and the six stakeholder questions against `docs/context.md`.

**Breakdown into tickets, row 6** ([L299–L300](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L299-L300), [L306](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L306))

> | # | Slice | Ports / adapters touched | Depends on | Ticket |
> |---|---|---|---|---|
> | 6 | Evals: harness with both modes, the cases and their expected values, `eval` command, tools mode run in CI, full-mode run with results recorded | CLI | 5 | to be filed |

**Source requirements 5 and 12** ([L15–L16](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L15-L16), [L21](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L21), [L28](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L28))

> | # | Requirement (quoted) | Source | Met by |
> |---|---|---|---|
> | 5 | "Tell us honestly where pure RAG struggles with the aggregation-style questions." | Brief, Track A | Known limitations; Evaluation case 7, ticket 6; ticket 8 |
> | 12 | "An eval harness (/evals or tests/) — a runnable script with a small set of cases and a way to see pass/fail. Even 5 cases is enough; seed them from the stakeholder questions in BUSINESS_CONTEXT.md. Include one case you expect to fail and say why." | Brief, deliverable 5 | Evaluation; ticket 6 |

**Behaviour: eval** ([L74–L79](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L74-L79))

> ### Eval
> 1. The user runs `eval`.
> 2. For each case the harness obtains a result and compares it with the expected result.
> 3. The system prints one line per case (pass, fail, or expected-fail) and a total, and exits non-zero if any case differs from its expectation.
>
> `eval` has two modes. "Full" mode asks each question in English through the model and needs a key. "Tools" mode calls the calculation tools directly with a fixed request per case and needs no key.

**Rules and edge cases: empty store, missing key** ([L91–L92](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L91-L92))

> - **Empty store.** `ask` and `eval` on an empty store stop with a message telling the user to run `ingest`.
> - **Missing key.** `ask` and full-mode `eval` without a Claude key stop at start-up with a message naming the setting. `ingest` and tools-mode `eval` run without one.

**Evaluation: how cases are derived and labelled** ([L220–L223](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L220-L223))

> ## Evaluation
> Seeded from the briefing's "Questions a stakeholder might actually ask". Expected values are literals in the eval file. Each is derived by a calculation that does not import this project's code, recorded beside the case with its date and assumptions.
>
> No case is labelled pass or fail in advance. The eval is run once the search and calculation tools are in place, and each result is recorded as measured. A case that fails is then kept as an expected failure with the reason found. If every case passes, a harder case is added so that one case is expected to fail.

**Evaluation: the cases and the pass rule** ([L227–L237](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L227-L237))

> | # | Question | Expected result | How derived |
> |---|---|---|---|
> | 1 | "What was our total recognized revenue in USD for **paid** invoices in 2024?" | USD total, exact to the cent | Independent sum over paid and refunded invoices dated 2024 |
> | 2 | "Which **region** has the highest average MRR per account?" | Region name and its average. Profiled 2026-12-03: LATAM, $6,264.83 | Independent calculation by the "Account state" rule, churned accounts counted at 0 |
> | 3 | "How much have we given back in **refunds**?" | USD total, exact to the cent | Independent sum over refunded invoices |
> | 4 | "What's the **churn rate** among Enterprise accounts vs Starter?" | Two percentages. Profiled 2026-12-03: Enterprise 20.8% (10 of 48), Starter 20.7% (19 of 92) | Independent calculation by the "Account state" rule, accounts grouped by current plan |
> | 5 | "List the top 5 accounts by revenue, and flag any with **CSAT ≤ 2**." | Five account names in order, each marked low CSAT, not low, or no score | Independent sum of recognised revenue per `account_name`; CSAT by the "Account state" rule |
> | 6 | "How many invoices are stuck in **pending/failed** and what's the exposed $?" | Count and USD total, exact | Independent count and sum over pending and failed invoices |
> | 7 | "What is the average recognised revenue per account in each region?" | Four USD averages, exact to the cent | Independent calculation: for each region, recognised revenue of its invoices divided by the number of accounts with an invoice there |
>
> A case passes in full mode when the answer states the expected value and the citations are not empty. A case passes in tools mode when the fixed request for that case returns the expected value.

**Run and configuration: CI** ([L204](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L204))

> - **CI.** One GitHub Actions workflow runs `./dev.sh check` on every pull request to `main` and on every push to `main`. Its job must report under the exact name `check (py3.14)`. The `main` ruleset requires a passing check with that name, so a job named anything else means no pull request can merge, the one that adds the workflow included. Later CI steps, such as tools-mode `eval`, are added to the same job so the name does not change.

**Feature-level acceptance: the eval's worked example** ([L317](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L317), [L319](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L319))

> - [ ] Worked example: `eval` in full mode reports cases 1 to 6 as pass; case 7 is reported as measured; and at least one case in the eval is an expected failure with its reason.
> - [ ] End-to-end test covering the worked example passes on main.

## 3. Decisions already made

The owner's only.

**Spec, "Decisions"** ([L274](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L274))

> - 2026-12-03 No eval case is labelled pass or fail in advance. The eval run decides, and a two-step question is included as an unlabelled seventh case. There is no separate search-only baseline run.

From the owner's kickoff message, 2026-12-03: "Ask me before any run that calls the model; the eval and model validation runs cost money." and "Do not run anything that uses every CPU core on this machine. Embedding the full ledger with the real model takes about 2.5 minutes, so keep it out of the test suite and use the fake embedder there."

## 4. Open questions

Each needs the owner's answer before tests are written. Recommendations are the coordinator's and decide nothing.

**Q1. Tools mode for cases that one request cannot answer.** The spec says tools mode uses "a fixed request per case". Cases 4, 5 and 7 need several calls and then a division or a comparison, and no tool does that step.
*Recommendation:* a case holds one or more fixed requests, each with its own expected value; it passes in tools mode when every request returns its value. The harness does no arithmetic of its own, so anything reached only by combining results is checked in full mode alone. Proposed requests:

| Case | Fixed requests in tools mode | Checked in full mode only |
|---|---|---|
| 1 | `sum` of `recognised_usd`, invoices, year 2024 | |
| 2 | `average` of `mrr_usd`, accounts, grouped by region, top 1 | |
| 3 | `sum` of `amount_usd`, invoices, status refunded | |
| 4 | four `count` requests over accounts: Enterprise and churned (10), Enterprise (48), Starter and churned (19), Starter (92) | the two percentages |
| 5 | `sum` of `recognised_usd`, invoices, grouped by account name, top 5; then `count` of accounts among those five with low CSAT | which accounts have no score |
| 6 | `count`, and `sum` of `amount_usd`, invoices, status pending or failed | |
| 7 | per region: `sum` of `recognised_usd`, and `count` of invoices grouped by account name (its number of groups is the number of accounts) | the four averages |

**Q2. How full mode decides that "the answer states the expected value".** The answer is free text.
*Recommendation:* a fixed text check, with no second model as judge. Money: the expected figure appears to the cent once thousands separators and currency signs are removed. Percentages: the expected figure to one decimal place. Names: matched ignoring case. Case 5: the five names appear in the expected order, and the line naming each account also states its CSAT state. The instructions therefore ask the model for exact figures, and for lists with one item per line. *Alternative:* a judge model, which adds cost and a second source of error.

**Q3. Where the derivation of each expected value is recorded.** The spec says it is "recorded beside the case with its date and assumptions" and does not import this project's code.
*Recommendation:* one committed script, `evals/derive_expected.py`, on the standard library only. It reads the export, applies the spec's rules in its own code, and prints every expected value; its docstring carries the date and the assumptions. The eval file holds the literals copied from its output. It depends on the rounding rule answered on #2 (Q1).

**Q4. The default mode.**
*Recommendation:* `eval` alone runs tools mode, which is free and needs no key; `eval --mode full` is the one that spends money. *Alternative:* no default, so the mode must always be given.

**Q5. Expected failures.**
*Recommendation:* an expectation is recorded per case and per mode, with its reason, because a case can pass in tools mode and fail in full mode. A case expected to fail that passes is printed as `unexpected-pass` and makes the exit code non-zero, as the spec's "differs from its expectation" implies.

**Q6. The harder case, if all seven pass.** The spec says one is then added "so that one case is expected to fail". Choosing it mid-ticket would be a guess, so it is asked now.
*Recommendation:* "Which month of 2024 had the highest recognised revenue?" It is a natural finance question, and the tools filter and group by year only, so the model would have to add up hundreds of invoices from search results. It shows the limit the brief asks about.

**Q7. May the instructions be changed after the first full run?** The spec says each result "is recorded as measured" and a failing case "is then kept as an expected failure with the reason found". The feature-level acceptance expects cases 1 to 6 to pass.
*Recommendation:* the first full run is recorded exactly as measured. After it, the instructions and tool descriptions may be reworded for cases 1 to 6 only, at most twice, with each change and each re-run recorded on this ticket and approved for cost first. A case from 1 to 6 that still fails is kept as an expected failure with its reason, and the feature-level line is corrected to match. Nothing is tuned for case 7.

**Q8. How tools mode runs in CI.** The spec says such steps "are added to the same job". Running the `eval` command there would need a filled database, and filling it needs the real embedding model: several minutes on a CI runner for every run.
*Recommendation:* tools mode runs in CI as an end-to-end test inside `./dev.sh check`: the real export, the real cleaning, the in-memory store, the fake embedder (the calculation tools use no embeddings) and the real tools. The job gains no step and keeps its name. *Alternative:* a workflow step that ingests with the real model and then runs `eval`.

**Q9. Where the cases live and how the command finds them.** The spec's layout has a top-level `evals/` folder beside `tests/`, outside the package.
*Recommendation:* `evals/cases.toml`, read by the composition root into typed cases and passed to the evaluate use case; a new setting `EVAL_CASES_PATH` with the default `evals/cases.toml`, in the same way as `INVOICE_CSV_PATH`; the folder copied into the image. This adds a row to the spec's settings table. *Alternative:* the cases as a Python module inside the package, with no new setting.

**Q10. What each line shows, and where results are kept.** #7 needs the time taken, and a failing case needs enough on screen to find its reason.
*Recommendation:* each line shows the case number, the result and the seconds taken; a failing full-mode case is followed by the answer and the sources. The total line gives counts and total seconds. Results of each full run (date, model, per-case result, seconds, and the reason for any failure) are posted on this ticket and committed as `evals/results.md`, which #7 extends and #8 quotes.

**Q11. Paid runs.**
*Recommendation:* one full run of the seven cases on `claude-sonnet-5-5`, after your go-ahead, on a store filled by a real ingest. A rough upper estimate, at the list prices in the bundled Claude API reference ($2 and $10 per million input and output tokens), is about one US dollar; the actual spend is visible in your Claude Console. Every further run is asked for separately.

## 5. Scope

**Core first**
- The case type (question, fixed requests, expected values, expectation per mode with its reason) and the comparison rules.
- The evaluate use case with both modes. Full mode goes through the ask use case of #4. Tools mode calls the injected calculation tools directly.

**Wiring second**
- The cases and their expected values, and the derivation (Q3).
- The `eval` command in `adapter/cli`, and its wiring.
- Tools mode in CI (Q8).
- One full-mode run, with results recorded (Q10, Q11). Cases that fail are then marked as expected failures with their reasons; if none fails, the harder case is added (Q6).

**Not in this ticket**
- Runs with other models (#7). The README's account of the results (#8).

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge".

## 7. Acceptance criteria

Written from the spec. Criteria that depend on an open question say so and follow the answer.

- [ ] Given the seven cases, when `eval` runs, then it prints one line per case, each `pass`, `fail` or `expected-fail`, and a total.
- [ ] **Exit code.** Given every case matching its expectation (including expected failures that fail), then the exit code is 0. Given a case that differs from its expectation in either direction, then it is non-zero.
- [ ] **Tools mode needs no key.** Given no `ANTHROPIC_API_KEY`, when `eval` runs in tools mode, then it completes. Given no key and full mode, then it stops at start-up with a message naming `ANTHROPIC_API_KEY`.
- [ ] **Empty store.** Given no ingested invoices, when `eval` runs in either mode, then it stops with a message telling the user to run `ingest`.
- [ ] **Pass rules.** In tools mode a case passes when its fixed requests return the expected values. In full mode a case passes when the answer states the expected value and the citations are not empty; given a correct answer with no citations, then the case fails.
- [ ] **Expected values.** Each is a literal in the eval file, with its derivation recorded beside it, dated, with its assumptions. The derivation imports nothing from this project; a test checks that.
- [ ] No case is labelled pass or fail before the first full run. After it, every failing case carries the reason found, and at least one case in the eval is an expected failure.
- [ ] Tools mode runs in CI on every pull request, inside the `check (py3.14)` job, without a key and without the real embedding model.
- [ ] **Worked example, tools mode, on the real export** (layout follows Q10; the figures shown are the spec's profiled ones, and the money totals for cases 1, 3, 6 and 7 are filled in from the derivation once #2's rounding question is answered):

  ```
  1  pass  recognised revenue 2024
  2  pass  highest average MRR per account: LATAM 6,264.83
  3  pass  refunds
  4  pass  churned accounts: Enterprise 10 of 48, Starter 19 of 92
  5  pass  top 5 accounts by revenue
  6  pass  pending or failed: 903 invoices
  7  pass  recognised revenue and accounts per region
  7 cases: 7 as expected, 0 not as expected
  ```

- [ ] **Worked example, full mode** (the spec's feature-level line): "`eval` in full mode reports cases 1 to 6 as pass; case 7 is reported as measured; and at least one case in the eval is an expected failure with its reason." The run is made once after the owner's go-ahead and its output is posted on this ticket, whatever it shows.
- [ ] **End-to-end tests.** One runs the `eval` command's whole path in tools mode on the real export with the in-memory store and checks every line and the exit code. One runs full mode with a scripted model that answers some cases correctly and one wrongly, and checks the `pass`, `fail` and `expected-fail` lines and the exit code.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- Spec: `specs/invoice-qa.md`, "Behaviour: Eval", "Evaluation", "Known limitations", "Feature-level acceptance". The stakeholder questions: `docs/context.md`.
- Before: #5. Next: #7 runs the same cases with each candidate model; #8 puts the results in the README.

---
Working conventions: `.claude/process.md` (the loop, the five roles, verdicts, the pre-merge gate) and `.claude/CLAUDE.md` (code conventions, merging). Tests are written first and fail for the right reason; each sub-agent works in its own worktree; `./dev.sh check` passes before every commit and before reviewers start; each reviewer's verdict ends `cleared <full 40-char head>`; a separate agent merges with the `merge-pr` skill. Anything this ticket does not settle is asked here, not guessed.

---

**Comment 1 of 19 · The-Pied-Piper · 2026-12-03 20:18 UTC**

## Owner's answers to the open questions (2026-12-03)

The owner's reply in the coordinator session, verbatim:

> agree with #3 to #7
>
> for #8 i will write the readme myself

So Q1 to Q11 on this ticket are all decided as recommended in the ticket body.

---

**Comment 2 of 19 · The-Pied-Piper · 2026-12-03 21:02 UTC**

## Owner's answers, and an early start in parallel (2026-12-03)

**Answers.** The owner's reply in the coordinator session earlier today, verbatim: "agree with #3 to #7". All eleven open questions on this ticket are decided as recommended (recorded above).

**Early start.** The owner asked in the session, verbatim: "can we not start on the eval harness in parallel?" Yes, in two stages, because the harness sits on top of two tickets that are still being built:

*Stage 1, started now on branch `6-evals`, cut from `main`.* Everything that depends only on what is merged or already pinned:
- The derivation of the expected values (Q3): `evals/derive_expected.py`, standard library only, importing nothing from this project.
- The cases file (Q9), with each question, its fixed tools-mode requests (Q1) and its expected values.
- The comparison rules for full mode (Q2), which work on plain text and need no model.
- The harness in tools mode, written against names that are already pinned: #16's tool interface and in-memory store (merged), and #5's `build_calculation_tools(store)` and its input keys (pinned by #5's tests, recorded on #5).
- The `eval` command's own behaviour: the modes, the default mode (Q4), the line format (Q10), the exit code, expected failures per mode (Q5).

*Stage 2, when #4 and #5 are built.* This branch is rebased onto them; the full-mode tests are added against #4's ask use case; the tools-mode end-to-end test runs for real; then the implementer, the reviews, and the one full-mode run.

**Rounding.** #2's Q1 is decided and built: each invoice's USD amount is rounded to the cent, half-up, when cleaned, and totals are sums of those values. The derivation applies the same rule in its own code. For reference only, and not to be copied into the cases: #2's built code and its correctness reviewer's separate script both gave recognised revenue for 2024 as 27,793,767.36, refunds as −8,200,645.87 and pending plus failed as 26,611,016.44. The derivation must arrive at its figures on its own; a difference from these is a finding to report, not something to adjust away.

**Paid runs.** The owner has since said, verbatim: "since we are on a schedule please do not hold things for me. just build to the finish line". The one full-mode run in Q11 is therefore made when the code is ready, without a separate go-ahead, and its cost estimate and results are recorded here. It still needs a Claude key in `.env`, which only the owner can add.

---

**Comment 3 of 19 · The-Pied-Piper · 2026-12-03 21:12 UTC**

## Stage 1 report: the derivation, the cases, and the names for stage 2 (2026-12-03)

Stage 1 is written (test writer, Sonnet 5.5) and waits on branch `6-evals`, uncommitted, for #4 and #5.

### The independent derivation agrees with every reference figure
`evals/derive_expected.py` uses the standard library only and imports nothing from this project. Its full output:

```
invoices after cleaning and duplicates: 5000
accounts: 200
case 1: recognised revenue 2024 = 27793767.36
case 2: highest average MRR per account = LATAM 6264.83
case 2: region NA: 4098.92 over 49
case 2: region EMEA: 2868.27 over 47
case 2: region APAC: 3338.19 over 48
case 2: region LATAM: 6264.83 over 56
case 3: refunds = -8200645.87
case 4: enterprise: 10 of 48 churned = 20.8%
case 4: starter: 19 of 92 churned = 20.7%
case 5: 1. Oscorp Industries: 1906801.25, CSAT not low
case 5: 2. Nakatomi Labs: 1633761.90, CSAT not low
case 5: 3. Acme Partners: 1481443.15, CSAT no score
case 5: 4. Prestige Partners: 1433559.00, CSAT not low
case 5: 5. Umbrella Group: 1432698.87, CSAT not low
case 5: low CSAT among the five = 0
case 6: pending or failed = 903 invoices, 26611016.44
case 7: region NA: recognised 27952287.74, 200 accounts, average 139761.44
case 7: region EMEA: recognised 25068258.09, 200 accounts, average 125341.29
case 7: region APAC: recognised 26788876.66, 199 accounts, average 134617.47
case 7: region LATAM: recognised 20867890.98, 199 accounts, average 104863.77
```

This is now the third independent calculation of these figures (the coordinator's profile, #2's and #5's correctness reviewers, and this script), and all agree with each other, with the spec's profiled figures (LATAM 6,264.83; Enterprise 10 of 48; Starter 19 of 92) and with what #5's tools return.

### Two findings for the owner from the derivation
1. **Case 5 has nothing to flag.** None of the top five accounts by revenue has a CSAT of 2 or less. Four are not low and one, Acme Partners, has no score. A correct answer to "flag any with CSAT ≤ 2" therefore flags none, and should say that one account has no score.
2. **Case 7 divides by the accounts that have an invoice in the region** (200, 200, 199, 199), as the spec words it ("accounts with an invoice there"), not by the accounts whose current region it is (49, 47, 48, 56). The four expected averages are 139,761.44, 125,341.29, 134,617.47 and 104,863.77.

### Names stage 2 and the implementer build on
- `cloudnova.application.evaluation`: `Mode` (`tools`, `full`), `ValueKind` (`money`, `percent`, `count`, `text`), `CsatState` (`low`, `not low`, `no score`), `Outcome` (`pass`, `fail`, `expected-fail`, `unexpected-pass`); `ExpectedValue`, `RankedAccount`, `ToolRequest`, `EvalCase`, `CaseResult`; `parse_cases`, `states`, `states_in_order`, `judge_answer`, `run_tools_mode`, `format_report`, `exit_code`.
- `cloudnova.wiring.load_cases(path)`; `cloudnova.adapter.cli.eval_command.run_eval(mode, cases, store, out, clock=...)`; the `eval` command with `--mode` (`tools` by default, or `full`); `Settings.eval_cases_path` from `EVAL_CASES_PATH`, default `evals/cases.toml`.
- `evals/cases.toml`: seven cases with the questions word for word; fixed requests per case (1, 1, 1, 4, 2, 2 and 8 requests); no expectation recorded, which the harness reads as "expected to pass". After the first full run, a failing case gets an `expected_failure` entry for its mode, with the reason.

### Assumptions the tests pin
1. Each printed line is `<number>  <outcome>  <title>  <seconds>s`; a reason or other note follows on its own line, indented; the last line is `<n> cases: <a> as expected, <b> not as expected, <total>s`.
2. Money is matched by value to the cent, ignoring separators, currency signs and the minus sign, so "8,200,645.87 was refunded" matches −8,200,645.87. A percentage matches at one decimal place, with or without the sign. A count matches a whole number on its own.
3. For case 5 in full mode, the line naming each account must contain `low CSAT`, `not low` or `no score`. So the model's instructions must ask for those words. This is a change to the instructions agreed on #4 and is raised there.
4. In tools mode the CSAT check is a count only (0 low among the five); which account has no score, and the percentages of case 4, are checked in full mode only, as Q1 decided.
5. Seven settings now: `.env.example` gains `EVAL_CASES_PATH`, and the image copies `evals/`.

### What waits for stage 2
The full-mode run through a scripted model; the missing-key and empty-store behaviour of `eval`; the `eval` wiring; and the tools-mode end-to-end test running against #5's real tools, which the test writer could check only against its own guess of their output.

---

**Comment 4 of 19 · The-Pied-Piper · 2026-12-03 21:35 UTC**

## Stage 2 starts (2026-12-03)

Branch `6-evals` now sits on #4's head `3788e1e`, which carries #3 (ingest), #4 (ask) and the merged part of #5 (the calculation tools). Stage 1's files are in the worktree, uncommitted.

**What stage 2 adds, tests first**
1. Full mode through #4's ask use case, driven by a scripted model: a correct answer, a wrong one, an expected failure, checking the `pass`, `fail`, `expected-fail` and `unexpected-pass` lines, the exit code, and that a failing case is followed by the answer and its sources (Q10).
2. `eval` without a key: tools mode runs; full mode stops at start-up naming `ANTHROPIC_API_KEY`. `eval` on an empty store stops in either mode with the message to run `ingest`. An unreachable database gives the same message as the other commands.
3. The `eval` command in #4's command structure: an `eval` member of `Commands`, one handler in `adapter/cli/commands.py`, one line in `run_command_line`; `wiring.run(settings, argv, adapters)` stays the entry point. Stage 1 pinned a function `cloudnova.adapter.cli.eval_command.run_eval(...)` before that structure existed; the test writer moves those tests onto the structure as built, and says what changed.
4. The tools-mode end-to-end test now runs against #5's real tools.
5. `evals/results.md`, created by the first full run.

**Names from #4 this builds on** (recorded on #4): `cloudnova.application.ask.AskUseCase(model, tools, instructions, max_rounds).ask(question) -> Answer(text, sources)`, `ConsultedTool(tool_name, result)`, `RoundLimitReached`; `cloudnova.application.errors.MissingSetting` and `StoreEmpty`; `cloudnova.adapter.cli.commands.Commands` and `run_command_line`; `cloudnova.wiring.Adapters` and `run`.

**One thing for the instructions.** Stage 1's rule for case 5 needs each account's line to say `low CSAT`, `not low` or `no score`. The instructions agreed on #4 do not ask for those words. They are left as agreed for the first full run, as Q7 on this ticket requires; if case 5 fails for that reason, rewording is one of the two allowed changes and is recorded here.

---

**Comment 5 of 19 · The-Pied-Piper · 2026-12-03 21:44 UTC**

## Stage 2: the test writer's report (2026-12-03)

Stage 2 tests are written (Sonnet 5.5) and stage 1's are moved onto the command structure #4 built. The branch now sits on #5's second part (`31439e7`), so `ask` and full-mode `eval` have `search`, `sum`, `count` and `average`.

**The expected values hold against the real tools.** With a throwaway implementation of the harness in a scratch copy, the tools-mode end-to-end test ran against #5's real calculation tools on the real export: all seven cases passed and no figure in `evals/cases.toml` needed changing. Neither `evals/derive_expected.py` nor `evals/cases.toml` changed in stage 2.

**What changed from stage 1.** Two names stage 1 had pinned are dropped, because the structure #4 built makes them unnecessary: `cloudnova.adapter.cli.eval_command.run_eval` and `cloudnova.wiring.load_cases`. Behaviour is pinned through `cloudnova.wiring.run(settings, ["eval", ...], adapters)`, with the cases file chosen by `EVAL_CASES_PATH`. The `Commands` member and the handler for `eval` are left to the implementer. Still pinned: everything in `cloudnova.application.evaluation`, the parser's `eval` command with `--mode`, and `Settings.eval_cases_path`.

**Pinned in stage 2**
- *Start-up.* Tools mode needs no key and never starts the model. Full mode with no key stops naming `ANTHROPIC_API_KEY`, before the store is read and before anything is built. An empty store stops either mode with the message to run `ingest`. An unreachable store prints the adapter's message with no traceback. The default mode is tools.
- *Full mode, through the real ask use case with a scripted model.* Correct, cited answers pass. A wrong figure fails, and the case's line is followed by the answer and its sources, indented. A correct answer with no tool call fails; so does one whose only tool call failed, because an error result is not a citation. A case marked as an expected failure for full mode prints `expected-fail` with its reason when it fails and `unexpected-pass` when it passes; an expectation recorded for tools mode does not affect full mode. A case that reaches the round limit, or whose model call raises an application error, is a failed case showing the reason, and the run goes on to the next case. Each case starts a fresh conversation with the instructions and the tool list. The key appears in no output.
- *Tools mode on the real export, through the command:* seven `pass` lines, the total line, exit 0, nothing on standard error, the model never started.

**Assumptions**
1. **A missing or unreadable cases file** stops `eval` in either mode with a message naming `EVAL_CASES_PATH`. The ticket did not say; this mirrors a missing invoice file.
2. Order of the start-up checks: the key (full mode only), then the store, then the cases file.
3. In full mode only successful tool results count as citations.

---

**Comment 6 of 19 · The-Pied-Piper · 2026-12-03 21:54 UTC**

## Implementer's report, checks, and tools mode on the real store (2026-12-03)

Head: `197f4ca529612ec75a9d0eec3b01f682917bdff9` on branch `6-evals`, stacked on #5's second part (`cd2e443`), which is stacked on #4. Its pull request is opened when those two are on `main`; its formal review starts now on this head, against its own base (`git diff origin/5-wire-calculation-tools...HEAD`).

**Implementer (Sonnet 5.5).** No deviation reported.
- New `application/evaluation.py`: the case types, the comparison rules, tools mode, full mode, the report text and the exit code.
- New `adapter/cli/cases_file.py`: reads the cases file; a missing, unreadable or invalid file raises an error that prints as `EVAL_CASES_PATH: ...` and exits 1.
- The `eval` command with `--mode tools|full` (tools by default): one member of `Commands`, one handler, one line in `run_command_line`; the wiring builds what it needs.
- The seventh setting, `EVAL_CASES_PATH` (default `evals/cases.toml`), in the settings, `.env.example` and the spec's settings table; the image copies `evals/`.

**Its choices**
- Start-up order: the key (full mode only), then the store (an empty one says to run `ingest`), then the cases file.
- One ask use case is built per run; each case starts a fresh conversation.
- A failing full-mode case is followed, indented, by `answer:` and the model's answer, then `sources:` with each tool, its request and its first 10 invoice IDs. A round limit or a model error shows its message. An expected failure shows `expected to fail: <reason>` first.
- In full mode a citation is an invoice ID from a successful tool result; a successful result with no invoices does not count.
- A failing tools-mode case prints its `fail` line only.
- The report is printed once, when all cases have run, so a full run shows nothing until it ends.

**One thing the coordinator checked.** Seven test files changed while the implementer worked, which the rules forbid. Compared with the test writer's own copies, the only differences are the order of import lines and blank lines between them: the linter's automatic sorting, which becomes necessary once the new module exists. No test body changed. The expected values (`evals/cases.toml`) and the derivation script are byte for byte as the test writer left them.

**`./dev.sh check` on this head, with its own test database:** lint (7 import contracts kept), format, types and tests all pass (983 tests).

**Worked example, tools mode, against the real store.** Run by the coordinator on this head against the Postgres database that holds the real ingest (5,000 invoices, real embeddings), no key set:

```
1  pass  recognised revenue 2024  0.3s
2  pass  highest average MRR per account  0.8s
3  pass  refunds  0.4s
4  pass  churned accounts  1.2s
5  pass  top 5 accounts by revenue  0.7s
6  pass  pending or failed  0.7s
7  pass  recognised revenue and accounts per region  3.1s
7 cases: 7 as expected, 0 not as expected, 7.3s
```

Exit code 0. So every expected value, derived by a script that shares no code with the project, is what the calculation tools return from the real database.

Also checked on this head with no key: `eval --mode full` prints `ANTHROPIC_API_KEY is not set; full-mode `eval` needs your Claude key.` and exits 1; `ask` prints the same for `ask`.

**Still to come:** the formal review; and the one full-mode run with `claude-sonnet-5-5`, which needs the owner's Claude key in `.env`. `evals/results.md` is written from that run.

---

**Comment 7 of 19 · The-Pied-Piper · 2026-12-03 22:10 UTC**

## Formal review on `197f4ca`: findings and what is done with each

Both reviewers ran on `197f4ca529612ec75a9d0eec3b01f682917bdff9`, and a third agent tried to refute the blocking and medium findings. The two reports are kept unedited and are posted on the pull request, each as its own comment, when it is opened.

**Architecture reviewer: cleared.** One low finding and one nit.
**Correctness reviewer: not cleared, 1 issue.** It checked every expected value in `evals/cases.toml` against its own derivation, written from the spec and sharing no code with the project or with `evals/derive_expected.py`: all seven cases agree three ways.

### Fixed in this pull request

1. **(Correctness, medium, blocking.) The cases file accepts keys it does not know, and a case with nothing to check passes.** Misspelling `[[case.request]]` as `[[case.requests]]`, or `expect` as `expected`, turns a case green with nothing run. A file with no cases prints `0 cases` and exits 0.
   - The checker reproduced it and rated it not blocking: the committed file is guarded by `tests/evals/test_eval_cases_file.py`, so only a different file or an edit made without the checks is exposed. The reviewer's verdict stands as posted.
   - **Rule now pinned by tests.** When the cases file is read, each of these is refused, with a message naming what is wrong: a key that is not known, in the file, a case, a request, an expected value, a ranking entry; a request with no expected value (Q1: "each with its own expected value"); a file with no cases; `ordered` given as anything but true or false.
2. **(Correctness, low.) A numeric expected value that is not a number ends the command in a traceback.** Now refused when the file is read, like every other file problem.

### Split off with its question: #21

A case with no fixed request at all still passes in tools mode, and a case with no `full` values and no ranking passes in full mode on a citation alone. Whether that should be a pass, a refusal or a third "not checked" result is not decided anywhere, and the harder case agreed in Q6 may legitimately have no tools-mode request. `tests/application/test_eval_case_parsing.py` pins such a case as valid today. Under the project rule for a question that comes up mid-ticket, the part that needs no decision is fixed here and the rest is #21, which carries the question.

### Not changed; they follow what Q2 decided, and are for the owner's README

3. **(Correctness, medium, not blocking; the checker: as decided, not a defect.) Full-mode checks do not tie a figure to its label.** Answers that pass and are wrong: case 4 with the two percentages swapped; case 2 naming another region as highest while LATAM and 6,264.83 appear elsewhere; case 7 with the averages on the wrong regions; case 5 with wrong revenue figures or another account between the right five; a positive refunds figure. Q2 decided a fixed text check of the expected values. **So a full-mode pass shows the answer states the expected figures and cites invoices, not that each figure is attached to the right label. The README must not claim more.**
4. **(Correctness, low.) Right answers that fail, by Q2's exact matching:** "27.79 million", a rounded figure, "20.83%"; case 5 when a line says "no score (so not low)" or "no low CSAT", or when a name and its CSAT are on separate lines. The instructions do not ask for the words `low CSAT`, `not low` and `no score`, so case 5 is likely to fail the first full run on form; Q7 allows rewording for cases 1 to 6.
5. **(Correctness, low.) Matching quirks that could give a wrong pass, none of which happens on the real export:** tools mode searches the whole result text, share line included; text values match inside longer words ("4 groups" in "24 groups"); a number glued to letters or a hyphen counts.
6. **(Correctness, nit.)** Duplicate case numbers are accepted. Tools mode does not catch an exception raised inside a tool function.
7. **(Architecture, low.)** The spec names one evaluate use case called with a mode; the branch has two mode functions and the choice between them is in `wiring.py`. **(Nit.)** The full-mode key rule is written twice there.

Items 5 to 7 are noted on #11.

---

**Comment 8 of 19 · The-Pied-Piper · 2026-12-03 22:13 UTC**

## Findings 1 and 2 of the formal review are fixed; re-review head below

`./dev.sh check` passes on the new head (1,016 tests), and tools-mode `eval` still passes 7 of 7 against the real store.

What changed since the reviewed head `197f4ca`: a merge of the base branch that brings in #4's first review fix to the Claude adapter (two files, not this ticket's work), and one commit of this ticket's own. This ticket's diff against its base is `git diff origin/5-wire-calculation-tools...HEAD`.

- **Tests first** (`tests/application/test_eval_case_parsing.py`, `tests/e2e/test_eval_command.py`; 21 new cases, 19 failing before the change, the other two already refused for another reason):
  - an unknown key is refused naming it: in the file (`[note]`, `[[cases]]`), a case (`requests`), a request (`expected`, `tools`), an expected value (`valu`), a ranking entry (`score`);
  - a request with no `expect`, or an empty one, is refused;
  - a file with no cases is refused;
  - a money, percent or count value that is not a finite number (`abc`, `three`, empty, `NaN`, `Infinity`) is refused naming it;
  - `ordered` must be true or false;
  - through the command: a mistyped file stops `eval` with a message naming `EVAL_CASES_PATH`, no traceback, nothing on standard output and a non-zero exit code.
- **Code** (`src/cloudnova/application/evaluation.py`, the reading of cases only): each table is checked against its known keys; the four refusals above. Nothing in the comparison rules, the two modes or the report changed.

The coordinator wrote both, as a small fix under step 5 of the process.

Still as before, by decision: a case with no fixed request at all, or with no full-mode expectation, is valid and passes; that is #21's question. Reviewers: do not count it again, and do not count the findings recorded above as left unchanged.

---

**Comment 9 of 19 · The-Pied-Piper · 2026-12-03 22:22 UTC**

## Re-review of `2f4ec7c`: architecture cleared, correctness not cleared (3 issues)

Both reports are kept unedited for the pull request. A third agent reproduced all three issues and rated each real but not blocking (none is plausible in a hand-written cases file, and the committed file is pinned by tests). The reviewer's verdict stands; all three are small and are fixed here.

1. **(Medium.) An expected value such as `1e999999999999` passes the number check and overflows when compared**, ending the command in a traceback.
2. **(Low.) An array nested hundreds of levels deep in the cases file makes the TOML reader run out of stack**, which the file reader does not catch.
3. **(Medium.) An empty text value (`value = ""`) or an empty ranking name is accepted and matches any answer**, so the check is vacuous.

**The rule, restated so that it covers the class and not the three shapes.** When the cases file is read:
- a numeric expected value must be a plain decimal number: an optional minus sign, digits, and optionally a point and more digits, in ASCII, as `evals/derive_expected.py` prints them. Exponents, underscores, spaces and other digits are refused. (This narrows what the last head accepted: `1e5`, `1_000` and ` 12 ` are now refused.)
- no text in the file may be blank: title, question, tool, kind, value, name, CSAT state, and the reason of an expected failure;
- two cases may not have the same number;
- a file the TOML reader cannot get through, for any reason including depth, is a file problem, reported as every other one is.

Still not in the rule, and #21's question: a case with no fixed request at all, or no full-mode expectation.

---

**Comment 10 of 19 · The-Pied-Piper · 2026-12-03 22:25 UTC**

## The restated rule is built; re-review head `a9976f93d787020b89b048a07050880341924954`

`./dev.sh check` passes on it (1,051 tests), and tools-mode `eval` still passes 7 of 7 against the real store. The change since the last reviewed head is `git diff 2f4ec7c a9976f93d787020b89b048a07050880341924954`: `src/cloudnova/application/evaluation.py`, `src/cloudnova/adapter/cli/cases_file.py` and two test files.

- **Tests first** (35 new cases; 24 failed before the change): each part of the rule in the comment above, in the parsing tests and through the command in both modes (the overflowing number, an array nested 500 levels inside a case, a top-level array nested 5,000 levels, an empty text value, a file that is not TOML: each a plain message naming `EVAL_CASES_PATH`, no traceback, nothing on standard output, the model never asked).
- **Code:** a numeric expected value must match `-?[0-9]+(\.[0-9]+)?`; every text read from the file must be non-blank; repeated case numbers are refused; `RecursionError` from the TOML reader is a file problem.

One earlier test's expected message changed with the rule: an empty percent value is now refused as blank, where it was refused as not a number.

Reviewers: both roles re-run on this head. Still not in the rule: #21's question, and the findings recorded earlier as left unchanged.

---

**Comment 11 of 19 · The-Pied-Piper · 2026-12-03 22:29 UTC**

## The first full-mode run, as measured: 5 pass, 2 fail

Run on 2026-12-03 with the owner's key, model `claude-sonnet-5-5` (the default), against the real store (5,000 invoices, real embeddings), from an image built at head `a9976f9`:

```
docker run --rm --network ops-guru-take-home_default --env-file .env <image at a9976f9> eval --mode full
```

Exit code 1 (two cases not as expected), nothing on standard error, 36 seconds in all. Standard output, unedited:

````
1  pass  recognised revenue 2024  4.6s
2  pass  highest average MRR per account  2.7s
3  pass  refunds  4.2s
4  pass  churned accounts  4.2s
5  fail  top 5 accounts by revenue  4.9s
    answer:
      None of the top 5 appear in the low-CSAT list.
      
      **Top 5 accounts by recognised revenue (USD):**
      1. Oscorp Industries: $1,906,801.25
      2. Nakatomi Labs: $1,633,761.90
      3. Acme Partners: $1,481,443.15
      4. Prestige Partners: $1,433,559.00
      5. Umbrella Group: $1,432,698.87
      
      **CSAT flag:** none of these five has a CSAT of 2 or less. Each account's CSAT is the score on its most recent invoice. Of the 200 accounts, 33 are low-CSAT, and none of them is one of these five. Similar names such as Oscorp Co, Oscorp Corp, Nakatomi LLC and Umbrella Holdings are different accounts.
      
      I used recognised revenue, which is paid plus refunded invoices with refunds netted against revenue. Pending, failed and void invoices are excluded.
    sources:
      sum: {"records": "invoices", "field": "recognised_usd", "group_by": "account_name", "top_n": 5}
        INV-100006, INV-100016, INV-100162, INV-100255, INV-100275, INV-100281, INV-100300, INV-100325, INV-100351, INV-100437 and 129 more
      count: {"records": "accounts", "filters": {"low_csat": true}, "group_by": "account_name"}
        INV-100188, INV-100250, INV-100261, INV-100312, INV-100424, INV-100727, INV-100824, INV-101013, INV-101630, INV-101633 and 23 more
6  pass  pending or failed  3.7s
7  fail  recognised revenue and accounts per region  7.7s
    answer:
      **Average recognised revenue per account, by region**
      
      - NA: $570,454.85 (27,952,287.74 ÷ 49 accounts)
      - APAC: $558,101.60 (26,788,876.66 ÷ 48 accounts)
      - EMEA: $533,367.19 (25,068,258.09 ÷ 47 accounts)
      - LATAM: $372,640.91 (20,867,890.98 ÷ 56 accounts)
      
      I used recognised revenue, which is paid and refunded invoices in USD with refunds netted against revenue. I summed it by the region on each invoice. I divided each total by the number of accounts in that region, with an account's region taken from its most recent invoice. Churned accounts are included in the counts.
      
      An account that changed region over time has its revenue counted in each region where it was invoiced, but it is counted as an account only in its current region. The tools can't separate this effect, so the figures may be slightly off for any such accounts.
    sources:
      sum: {"records": "invoices", "field": "recognised_usd", "group_by": "region"}
        INV-100000, INV-100001, INV-100002, INV-100003, INV-100004, INV-100005, INV-100006, INV-100007, INV-100008, INV-100009 and 4990 more
      count: {"records": "accounts", "group_by": "region"}
        INV-100076, INV-100099, INV-100124, INV-100128, INV-100188, INV-100250, INV-100261, INV-100288, INV-100304, INV-100312 and 190 more
      count: {"records": "invoices", "group_by": "region"}
        INV-100000, INV-100001, INV-100002, INV-100003, INV-100004, INV-100005, INV-100006, INV-100007, INV-100008, INV-100009 and 4990 more
7 cases: 5 as expected, 2 not as expected, 31.9s
````

| Case | Result | Seconds | Reason found |
|---|---|---|---|
| 1 recognised revenue 2024 | pass | 4.6 | |
| 2 highest average MRR per account | pass | 2.7 | |
| 3 refunds | pass | 4.2 | |
| 4 churned accounts | pass | 4.2 | |
| 5 top 5 accounts by revenue | **fail** | 4.9 | The five accounts, their order and their figures are right. The answer does not state a CSAT state on each account's line, and it does not say that Acme Partners has no CSAT score: it checked the five only against the accounts with a low score, so "not low" and "no score" were not told apart. |
| 6 pending or failed | pass | 3.7 | |
| 7 recognised revenue and accounts per region | **fail** | 7.7 | The four regional totals are right. The model divided each by the number of accounts whose current region it is (49, 48, 47, 56). The expected value divides by the number of accounts invoiced in that region (200, 200, 199, 199), as the spec's Evaluation table derives it. The question does not say which, and no tool can take grouped results and aggregate them again, so the model has to choose the two steps itself. |

Cost: seven questions, about twenty requests to the model. The command does not print token usage, so this is an estimate, not a measurement: well under one US dollar.

### What follows, under Q7 and the spec

- **Case 7** is kept as an expected failure in full mode, with the reason above. Nothing is tuned for it (Q7).
- **Case 5: the first of the two rewordings Q7 allows.** The test writer's note on this ticket foresaw it: the instructions agreed on #4 never ask for the words the check looks for. Proposed addition to the "How to write the answer" paragraph of the instructions, after "Put each item of a list on its own line.":

  > When you are asked to flag accounts by CSAT, end each account's line with exactly one of: low CSAT, not low, no score. An account has no score when its most recent invoice has none, which is not the same as not low, so look at each account's most recent invoice before you write its flag.

  This is the coordinator's wording, made under Q7 so that the run is not held; the instructions are the owner's agreed text, and the owner can change this sentence at any time. Then one more full run, recorded here. If case 5 still fails, it is kept as an expected failure with its reason, or the second rewording is used.
- **`evals/results.md`** is written from the runs: for each run the date, the model, the head, each case's result and seconds, and the reason for any failure.

### How this is delivered

This ticket now has two pull requests, as #5 had. The first is the harness as built and reviewed (branch `6-evals`, `Refs #6`). The second (branch `6-eval-results`, stacked on it, `Closes #6`) carries what the full run leads to: the rewording, the expected failures in `evals/cases.toml`, and `evals/results.md`. That way the review of the harness is not reopened by the run's results.

---

**Comment 12 of 19 · The-Pied-Piper · 2026-12-03 22:29 UTC**

## The harness: both reviewers cleared `a9976f9`

Both reviewers ran on `a9976f93d787020b89b048a07050880341924954` and both cleared it, with no blocking findings. Their reports, and those of the two earlier rounds, are kept unedited and are posted on the first pull request, each as its own comment, when it is opened.

- **Correctness: cleared.** It could not get a file past the restated rule that ends the command in a traceback or passes a case with nothing checked, other than #21's shapes. Two notes, not blocking: a zero-width space is not blank to the check (such a value matches nothing, so the case fails, it does not pass); a case number of thousands of digits is accepted.
- **Architecture: cleared**, no findings.

What remains for the first pull request (`Refs #6`): #4 and #5 reach `main`; the branch takes their final heads and `main` by merges that change none of this ticket's files; CI passes; each reviewer confirms the final head. The second pull request (`Closes #6`, branch `6-eval-results`) carries the full run's results; a test writer starts on it now.

---

**Comment 13 of 19 · The-Pied-Piper · 2026-12-03 22:33 UTC**

## Second part, stage A: the test writer's report (posted by the coordinator, unedited)

The coordinator's checks follow in the next comment. Assumptions in section 4 are accepted as written: the sentence pair is joined to the paragraph by single spaces; case 7's reason carries both lists of account counts in the forms the tests name.

---

## Test writer report, ticket #6 second part (branch `6-eval-results`, nothing committed)

### 1. Files changed (all under `/home/umar/.cache/cloudnova-wt/t6b/`)
- `tests/application/test_instructions.py`
- `tests/evals/test_eval_cases_file.py`
- `tests/e2e/test_eval_tools_export.py`

Nothing under `src/` or `evals/` was touched. The live model, API keys and `.env` files were not used.

### 2. What each test pins

**`test_instructions.py`**
- Constant `CSAT_FLAGS` is the sentence pair exactly as quoted on the ticket: "When you are asked to flag accounts by CSAT, end each account's line with exactly one of: low CSAT, not low, no score. An account has no score when its most recent invoice has none, which is not the same as not low, so look at each account's most recent invoice before you write its flag."
- `test_the_csat_flag_sentences_are_in_the_instructions_word_for_word`: `INSTRUCTIONS.count(CSAT_FLAGS) == 1`.
- `test_they_come_directly_after_the_list_sentence_and_before_the_rule_sentence`: `"Put each item of a list on its own line. <CSAT_FLAGS> Say in one sentence which rule"` is in `INSTRUCTIONS`. Each sentence is separated by a single space.
- `test_they_are_in_the_how_to_write_the_answer_paragraph`: the text after `"\n\nHow to write the answer\n"` contains `CSAT_FLAGS` and has no blank line.
- `test_nothing_else_in_the_instructions_has_changed`: `INSTRUCTIONS.replace(" " + CSAT_FLAGS, "", 1) == BEFORE`. `BEFORE` is the whole current text, with `CALCULATING` spliced in. This test passes today, which is intended: it is the guard that nothing else moves.

**`test_eval_cases_file.py`**
- Replaces `test_no_case_is_labelled_pass_or_fail_in_advance` with `test_only_case_seven_is_expected_to_fail_and_only_in_full_mode`. Case 7 is the only case with `expected_failures`, its keys are exactly `[Mode.FULL]`, and no case has `Mode.TOOLS`. Case 5 is not mentioned by number, so a later case 5 expectation will fail this test and the test must then be edited.
- New `test_case_seven_s_reason_names_both_sets_of_account_counts`: `expected_failures[Mode.FULL]` contains the literals `49, 48, 47, 56` and `200, 200, 199, 199`, plus the words `current region` and `invoiced`. Please write the reason in `cases.toml` with those exact figure lists, e.g. "divided by the accounts whose current region it is (49, 48, 47, 56); the expected value divides by the accounts invoiced in the region (200, 200, 199, 199)". The source is the ticket's table, "Reason found", case 7.
- The existing tools-mode test (all seven `pass` on the real export) needed no change.

**`test_eval_tools_export.py`**
- New `test_full_mode_with_case_seven_answered_as_the_live_model_did_is_expected_fail`. It runs `run(settings(<committed cases.toml>), ["eval", "--mode", "full"], adapters)`.
  - The model is a `ScriptedLanguageModel`. Cases 1, 2, 3, 4 and 6 get correct short answers, each after a `search` tool call so there is a citation. Case 5 gets "No answer for case 5.". Case 7 gets the live answer from the ticket, with the figures 570,454.85, 558,101.60, 533,367.19, 372,640.91 and the 49, 48, 47, 56 counts.
  - It asserts results 1, 2, 3, 4 and 6 are `pass`, result 7 is `expected-fail`, and no `unexpected-pass` appears. Case 7's output block contains both `49, 48, 47, 56` and `200, 200, 199, 199`, which comes from the reason being printed. There are 8 result lines. The exit code is not 0, because case 5 is answered wrongly on purpose, so case 5's own result is not pinned.
  - It reuses `SEARCH`, `block`, `case_lines`, `results` and `settings` from `tests/e2e/test_eval_command.py`, the `store` fixture and `FakeEmbedder`. Only the small helper `answered()` and the constant `LIVE_CASE_7_ANSWER` are new, and no new machinery was needed. I did not paste the live answer's last paragraph in full, only the first two paragraphs and the approach sentence.

### 3. Names chosen that the ticket does not settle
`CSAT_FLAGS`, `LIST_SENTENCE` and `BEFORE` in the instructions test. `LIVE_CASE_7_ANSWER` and `answered` in the export test. The test function names above.

### 4. Assumptions the ticket does not settle
- Single-space joining: the pair is inserted as `"... own line. When you are asked ... flag. Say in one sentence ..."`, with no new line or paragraph.
- The reason text needs both account-count lists to be written exactly as `49, 48, 47, 56` and `200, 200, 199, 199`, with the words "current region" and "invoiced". The ticket gives the figures only in prose, so the reason must carry them in this form.
- The `[case.expected_failure]` table sits in case 7 with `full = "..."`. This is the format already documented in the header comment of `cases.toml`, and nothing is recorded for tools.
- If the owner changes the CSAT wording, the pinned text changes with it. Its agreed wording is to be confirmed.
- Not covered: case 5 stays without an expectation, and `evals/results.md` has no test. The case 5 line in the full-mode test is deliberately unpinned.

### 5. Test summary
Whole suite (`TEST_DATABASE_URL=...cloudnova_test_t6b ./dev.sh test`): 6 failed, 1051 passed. `./dev.sh format`, `lint` and `types` all pass.

Why each of the 6 fails today:
- `test_the_csat_flag_sentences_are_in_the_instructions_word_for_word` fails because `INSTRUCTIONS.count(CSAT_FLAGS)` is 0 (sentence pair missing).
- `test_they_come_directly_after_the_list_sentence_and_before_the_rule_sentence` fails because the pair is missing, so the joined text is not in `INSTRUCTIONS`.
- `test_they_are_in_the_how_to_write_the_answer_paragraph` fails because the pair is missing from that paragraph.
- `test_only_case_seven_is_expected_to_fail_and_only_in_full_mode` fails with `[] == [7]`: no case has an expected failure yet.
- `test_case_seven_s_reason_names_both_sets_of_account_counts` fails with `KeyError: Mode.FULL`: case 7 has no full-mode expected failure.
- `test_full_mode_with_case_seven_answered_as_the_live_model_did_is_expected_fail` fails with `'fail' == 'expected-fail'` at case 7, because it currently prints `fail`. Cases 1, 2, 3, 4 and 6 already pass in the scripted run.

---

**Comment 14 of 19 · The-Pied-Piper · 2026-12-03 22:38 UTC**

## First pull request, #23, is open on the final head `c259ab5`

#4 and #5 are on `main` (`f7921f1`). The harness branch took their final heads and then `main` itself by merges; the last one changed no file. Head: `c259ab50687e56fcd91cc3805841c9ba7e44027b`. `./dev.sh check` passes on it (1,072 tests).

Checked by the coordinator: the pull request's diff against `main` is this ticket's own 23 files, and it is line for line the diff both reviewers cleared on `a9976f9` (`git diff origin/main c259ab5` equals `git diff 4342ea5 a9976f9`).

The six review reports (on `197f4ca`, `2f4ec7c` and `a9976f9`) are posted on the pull request unedited. Each reviewer now confirms the final head. The pull request says `Refs #6`; the second one closes the ticket.

---

**Comment 15 of 19 · The-Pied-Piper · 2026-12-03 22:40 UTC**

## The second full-mode run, as measured: cases 1 to 6 pass, case 7 fails as expected

Run on 2026-12-03 with the owner's key, model `claude-sonnet-5-5`, against the real store, from an image built at head `dac66c9` of the second branch (`6-eval-results`). That head has the two changes of stage A, and nothing else, on top of the reviewed harness: the sentence pair added to the instructions (the first of the two rewordings Q7 allows; the second was not needed), and case 7 recorded as an expected failure in full mode.

```
docker run --rm --network ops-guru-take-home_default --env-file .env <image at dac66c9> eval --mode full
```

Exit code 0 (every case as expected), nothing on standard error, 49 seconds in all. Standard output, unedited:

````
1  pass  recognised revenue 2024  5.6s
2  pass  highest average MRR per account  3.4s
3  pass  refunds  2.8s
4  pass  churned accounts  4.8s
5  pass  top 5 accounts by revenue  16.3s
6  pass  pending or failed  4.3s
7  expected-fail  recognised revenue and accounts per region  7.5s
    expected to fail: The four regional totals are right. The model divided each by the number of accounts whose current region it is (49, 48, 47, 56 for NA, APAC, EMEA, LATAM). The expected value divides by the number of accounts invoiced in the region (200, 200, 199, 199 for NA, EMEA, APAC, LATAM), as the spec's Evaluation table derives it. The question does not say which, and no tool can aggregate grouped results again, so the model has to choose both steps itself.
    answer:
      **Average recognised revenue per account, by region:**
      
      - NA: $570,454.85 ($27,952,287.74 ÷ 49 accounts)
      - APAC: $558,101.60 ($26,788,876.66 ÷ 48 accounts)
      - EMEA: $533,367.19 ($25,068,258.09 ÷ 47 accounts)
      - LATAM: $372,640.91 ($20,867,890.98 ÷ 56 accounts)
      
      I used recognised revenue, which is paid invoices plus refunded invoices, with refunds netted against revenue. Each region's total is across all years. I divided it by the number of accounts in that region, where an account's region comes from its most recent invoice.
      
      The revenue tool can only group by the region printed on each invoice. It can't group by an account's current region. If any account has invoices in more than one region, these averages are approximate for that account. I couldn't check that with the tools available.
    sources:
      sum: {"records": "invoices", "field": "recognised_usd", "group_by": "region"}
        INV-100000, INV-100001, INV-100002, INV-100003, INV-100004, INV-100005, INV-100006, INV-100007, INV-100008, INV-100009 and 4990 more
      count: {"records": "accounts", "group_by": "region"}
        INV-100076, INV-100099, INV-100124, INV-100128, INV-100188, INV-100250, INV-100261, INV-100288, INV-100304, INV-100312 and 190 more
7 cases: 7 as expected, 0 not as expected, 44.8s
````

| Case | Run 1 (head `a9976f9`) | Seconds | Run 2 (head `dac66c9`) | Seconds |
|---|---|---|---|---|
| 1 recognised revenue 2024 | pass | 4.6 | pass | 5.6 |
| 2 highest average MRR per account | pass | 2.7 | pass | 3.4 |
| 3 refunds | pass | 4.2 | pass | 2.8 |
| 4 churned accounts | pass | 4.2 | pass | 4.8 |
| 5 top 5 accounts by revenue | fail | 4.9 | pass | 16.3 |
| 6 pending or failed | pass | 3.7 | pass | 4.3 |
| 7 recognised revenue and accounts per region | fail | 7.7 | expected-fail | 7.5 |
| Total | 5 as expected, 2 not | 31.9 | 7 as expected, 0 not | 44.8 |

- **Case 5** now passes. With the added sentence the model looks at each account's most recent invoice, which is why the case takes longer, and states one CSAT state on each account's line. Run 1's failure and its reason stay on record above.
- **Case 7** fails in the same way as in run 1, with the same four figures, and is reported `expected-fail` with its reason. Nothing was tuned for it.
- This is the spec's feature-level line: cases 1 to 6 pass; case 7 is reported as measured; one case is an expected failure with its reason. The harder case of Q6 is not added, because not every case passes.

Cost: seven questions each run. The command does not print token usage, so this is an estimate, not a measurement: well under one US dollar per run.

**Not validated:** only `claude-sonnet-5-5` was run. The comparison with other models (#7) was skipped by the owner, so nothing here says how another model does.

### `evals/results.md` (stage B)

Written from the two runs above and from nothing else; every figure in it is copied from this ticket. For each run: the date, the model, the head the image was built from, the command, each case's result and seconds, the total line, and for every failure the reason found. It says what changed between the runs (the one sentence pair, quoted, and case 7's expected failure), that case 5's run 1 failure is kept on record, what a full-mode pass does and does not show (the answer states the expected figures and cites invoices; the check does not tie each figure to its label, see finding 3 of the formal review above), and that no other model was run. It is a design document's kind of file: it describes results, cites no ticket numbers, and holds no key.

---

**Comment 16 of 19 · The-Pied-Piper · 2026-12-03 22:41 UTC**

## First pull request: both reviewers cleared the final head; handed to the merging agent

Both verdicts on `c259ab50687e56fcd91cc3805841c9ba7e44027b` are posted unedited on pull request #23 and end `cleared c259ab50687e56fcd91cc3805841c9ba7e44027b`, with no findings. The branch contains current `main`, `./dev.sh check` passes on that head (1,072 tests) and CI is green on it. A separate agent that did not build this now runs the `merge-pr` skill on the pull request. It says `Refs #6`, so the ticket stays open for the second pull request.

---

**Comment 17 of 19 · The-Pied-Piper · 2026-12-03 22:43 UTC**

## Second part, stage B: the test writer's report (posted by the coordinator, unedited)

The assumptions in section 4 are accepted as written: one combined table for both runs with the header naming both heads; the `Total` row's cells as given; the sentence "only `claude-sonnet-5-5` was run"; case 7's reason in full; case 5's run 1 reason carrying the two phrases. `evals/results.md` is treated as a design document: it describes results and cites no ticket numbers.

---

**Stage B test writer report**

**1. Files changed**
- Added `/home/umar/.cache/cloudnova-wt/t6b/tests/evals/test_eval_results_file.py`. It is the only change; nothing is committed, and nothing under `src/` or `evals/` was touched.
- The Dockerfile already has `COPY evals ./evals`, and `tests/test_project_files.py` line 116 pins it, so I did not duplicate that.

**2. What the tests pin, and the exact file shape expected**

The tests read `evals/results.md`, and a fixture asserts that it exists. Before matching text they strip `*`, backticks and leading `>` quote markers, and collapse white space. Bold, code and block-quoted text is therefore fine.

The file needs one Markdown table:
- A header row.
- A `---` separator row.
- Seven case rows, in case order. Each has five cells: `<number> <title>`, run 1 result, run 1 seconds, run 2 result, run 2 seconds. This is the same layout as the last comment's table.
- A final row whose first cell is `Total`.
- The seconds cells must be bare numbers that parse as floats, such as `4.6`. A cell like `4.6s` would not parse.

Rows are found by a first cell that starts with digits and a space, or is `Total` (case-insensitive). Other tables or rows in the file are ignored as long as they don't match.

Tests (all ten currently fail, see section 5):
- `test_it_has_one_row_per_case_in_order_with_the_titles_of_the_cases_file`: the first cells equal `f"{case.number} {case.title}"` for every case. The cases come from `parse_cases` on the committed `evals/cases.toml`.
- `test_each_case_row_has_the_two_results_and_the_two_times_of_the_runs`:
  - Run 1 results are pass, pass, pass, pass, fail, pass, fail. Seconds are 4.6, 2.7, 4.2, 4.2, 4.9, 3.7, 7.7.
  - Run 2 results are pass, pass, pass, pass, pass, pass, expected-fail. Seconds are 5.6, 3.4, 2.8, 4.8, 16.3, 4.3, 7.5.
- `test_the_total_row_has_the_counts_and_total_seconds_of_each_run`: the `Total` row cells are exactly `5 as expected, 2 not`, `31.9`, `7 as expected, 0 not`, `44.8`.
- `test_it_gives_the_date_the_model_the_heads_and_the_command_of_the_runs`: the file contains `2026-12-03`, `claude-sonnet-5-5`, `a9976f9`, `dac66c9`, and `eval --mode full` at least twice (once per run).
- `test_the_heads_are_named_with_their_runs_in_the_table_header`: the first raw line containing `a9976f9` also contains `dac66c9`, after it. This means the table header names both heads, as in `| Case | Run 1 (head a9976f9) | Seconds | Run 2 (head dac66c9) | Seconds |`. If the heads appear in prose before the table, that test fails. Put the table header before any line that mentions `a9976f9`, or put both heads on the first line that mentions either.
- `test_the_reason_for_case_seven_is_the_one_in_the_cases_file`: the white-space-normalised `expected_failures[Mode.FULL]` of case 7 is contained in the file. The file needs the reason written out in full, though it may be wrapped or bold.
- `test_the_reason_for_case_five_in_the_first_run_says_what_was_missing`: the file contains both the exact substrings `CSAT state on each account's line` and `Acme Partners has no CSAT score`. Both come from the ticket's run 1 reason, and the apostrophe must be a straight `'`.
- `test_it_quotes_the_added_sentence_pair_word_for_word`: the pair is cut out of `INSTRUCTIONS`, from `When you are asked to flag accounts by CSAT` up to (not including) ` Say in one sentence which rule`. It must end with `before you write its flag.`, and its normalised text must be in the file. I did not import `CSAT_FLAGS` from `tests/application/test_instructions.py`: there is no `tests/__init__.py`, so importing a test module is fragile. The text therefore cannot drift from the constant.
- `test_it_says_only_one_model_was_run_and_names_no_other`: the lower-cased file contains `only claude-sonnet-5-5 was run`. This is the ticket's own sentence, "only `claude-sonnet-5-5` was run". No other model name may appear: the regex is `claude-` not followed by `sonnet-5-5`, `gpt-…`, `haiku` or `opus`.
- `test_it_has_no_ticket_number_and_no_key`: the file has no `#` followed by digits, and no `sk-ant`.

**3. Names chosen that the ticket does not settle**
- The test file name `test_eval_results_file.py`.
- The helper names `plain`, `case_rows`, `total_row`, and the fixtures `raw`, `text`, `rows`, `cases`.
- The constants `RUN_ONE_HEAD` and so on.

**4. Assumptions the ticket does not settle** (for the coordinator to put on the ticket)
- Both runs go in one combined table, not one table per run, with the header and `Total` row as above.
- The `Total` row's count cells read exactly `5 as expected, 2 not` and `7 as expected, 0 not`.
- The sentence "only claude-sonnet-5-5 was run" is required nearly verbatim, with the model name in code marks or not. The ticket supplies it ("**Not validated:** only `claude-sonnet-5-5` was run").
- Case 7's reason must appear in full, as the text in `evals/cases.toml`. The `expected-fail` line in the second run's output also contains it, so including that output satisfies the test.
- Case 5's run 1 reason is pinned only by the two substrings, not by full text. The file must also contain the run 1 reason, which carries those substrings.
- The tests cannot check whether the sentence pair is placed under a "what changed between the runs" heading, nor the date per run. They check only that the date appears at least once.
- Whether `evals/results.md` counts as a design document under the project rules is unsettled. The file itself must carry no ticket numbers either way.

**5. Test summary**
- Run with `TEST_DATABASE_URL=postgresql://cloudnova:cloudnova@localhost:5432/cloudnova_test_t6b`: 1057 passed, 10 errors.
- All 10 errors are the new tests. Each fails in the `raw` fixture with `AssertionError: evals/results.md does not exist`, which is the intended reason (the missing file). They show as errors, not failures, because the assertion is in a fixture; this is the same pattern the other file-reading tests use.
- `./dev.sh lint` (7 contracts kept), `./dev.sh format` and `./dev.sh types` all pass.
- I could not check the tests against a passing file, because I must not create anything under `evals/`. The implementer should run them once `evals/results.md` exists and tell the coordinator if a pin is wrong.

---

**Comment 18 of 19 · The-Pied-Piper · 2026-12-03 22:46 UTC**

## Second pull request is open: #24, head `cb537bb`

Head: `cb537bbd0e858d8c1c902101f1e5f5bf8484c18e`, on top of current `main` (`8b7a1cb`, which holds the harness). `./dev.sh check` passes on it (1,088 tests). The pull request's diff against `main` is seven files: `evals/results.md` (new), `evals/cases.toml`, `src/cloudnova/application/instructions.py` and four test files.

**Stage A, implementer's report (in short):** the sentence pair is in the instructions word for word, in its place, and nothing else there changed; case 7 has an expected failure for full mode only, whose reason names both lists of account counts with their regions; the header comment of `evals/cases.toml` no longer says no case is labelled in advance, since that stopped being true. No test was edited.

**Stage B, implementer's report (in short):** `evals/results.md` is written from the two run comments above and nothing else. Choices the ticket did not settle: one opening paragraph, the combined table, a section per run, then what changed, what a pass shows, cost, and what was not validated; both the answering time from the total line and the whole-command time are given and labelled; case 7's reason is given as the ticket words it for run 1 and as the cases file words it for run 2. No test was edited, and all ten new tests pass.

**Coordinator's checks:** every figure in the file was compared with the two run outputs above (results, seconds, totals, exit codes, the four account counts each way); the quoted sentence pair is the text in `instructions.py`; the file names no other model, no ticket number and no key. Both reviewers now review the pull request's diff.

---

**Comment 19 of 19 · The-Pied-Piper · 2026-12-03 22:50 UTC**

## Second pull request: both reviewers cleared `cb537bb`; handed to the merging agent

Both verdicts on `cb537bbd0e858d8c1c902101f1e5f5bf8484c18e` are posted unedited on pull request #24 and end `cleared cb537bbd0e858d8c1c902101f1e5f5bf8484c18e`. No blocking finding. The branch contains current `main`; `./dev.sh check` passes on that head (1,088 tests).

- **Correctness: cleared.** Every figure in `evals/results.md` matches the two run outputs; the quoted sentence pair and case 7's reason match the code and the cases file word for word. It derived the two sets of account counts from the raw export itself: 49, 48, 47, 56 by current region (NA, APAC, EMEA, LATAM) and 200, 200, 199, 199 by region invoiced (NA, EMEA, APAC, LATAM), both as recorded. An answer written as the new sentence asks passes case 5 when the states are right and fails when one is wrong.
- **Architecture: cleared.** No harness change; the expected failure is in the form the harness already reads.

Nits, left unchanged and noted on #11:
1. The two runs used images built before the Claude adapter's last hardening (how an unreadable reply is refused), so the merged code is not byte for byte the code that was measured. The heads are stated correctly in the file; it does not point this out. The difference does not touch a normal answer.
2. "What a full-mode pass shows" leaves out that case 5 also checks the names in order and a CSAT state on each line.
3. The results test repeats the run figures, and pins two phrases of prose; the instructions test holds a full copy of the earlier text. A later wanted edit has to change both places.
4. Two test comments refer to ticket comment titles (no ticket numbers).

**For the owner's README:** nit 1 is worth one sentence wherever the eval results are quoted.
