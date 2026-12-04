# #7 Model validation: run the eval with each candidate model and confirm the default

- **State:** open
- **Opened:** 2026-12-03 20:08 UTC by The-Pied-Piper
- **Comments:** 2
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/7

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Check the choice of model. Run the eval in full mode with each of the three candidate models, changing `CLAUDE_MODEL` and nothing else; record pass or fail for each case and the time each model took; then the owner confirms `claude-sonnet-5-5` as the default or changes it.

- Implements row 7 of the spec's "Breakdown into tickets" (`specs/invoice-qa.md`, decided by Umar on 2026-12-03).
- Depends on: #6.

## 2. Source text (confirmed 2026-12-03)

Quoted from `specs/invoice-qa.md` at commit `94213ab`.

**Breakdown into tickets, row 7** ([L299–L300](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L299-L300), [L307](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L307))

> | # | Slice | Ports / adapters touched | Depends on | Ticket |
> |---|---|---|---|---|
> | 7 | Model validation: run the eval in full mode with each candidate model, record pass or fail per case and the time taken per model; the owner confirms or changes the default | none (settings only) | 6 | to be filed |

**Evaluation: model validation** ([L225](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L225))

> **Model validation.** After that run, the same cases are run in full mode with each candidate model by changing `CLAUDE_MODEL` only. The candidates are `claude-sonnet-5-5` (the default), `claude-opus-5-5` and `claude-haiku-5-5`. The results are recorded per model, and the owner confirms or changes the default.

**Evaluation: the pass rule** ([L237](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L237))

> A case passes in full mode when the answer states the expected value and the citations are not empty. A case passes in tools mode when the fixed request for that case returns the expected value.

**Run and configuration: the setting** ([L209–L210](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L209-L210), [L212](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L212))

> | Setting | Meaning | Default | Secret? |
> |---|---|---|---|
> | `CLAUDE_MODEL` | Model the Claude adapter calls. | `claude-sonnet-5-5` | no |

**Known limitation this ticket measures** ([L249](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L249))

> - Prompts and tool descriptions are tuned for one model; the vector column width is fixed by one embedding model — cause: both are provider-specific outside the ports — would fix: re-run evals after a model change; re-ingest after an embedder change.

From the Claude API reference bundled with Claude Code (its model table is marked "cached: 2026-11-03"; to be re-read from the live pricing page before the run): the three model IDs exist as written, and list prices per million input and output tokens are $2.00 and $10.00 for `claude-sonnet-5-5`, $4.00 and $20.00 for `claude-opus-5-5`, and $0.10 and $0.50 for `claude-haiku-5-5`. Default effort differs by model, which #4's Q1 addresses.

## 3. Decisions already made

The owner's only.

**Spec, "Decisions"** ([L273](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L273), [L277](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L277))

> - 2026-12-03 The default Claude model is `claude-sonnet-5-5`, set through `CLAUDE_MODEL`. A model validation ticket at the end runs the eval against other models to confirm or change that default.
> - 2026-12-03 Accepted as proposed: a limit of 8 tool rounds per question; a search request above the cap is trimmed with a note; the accounts list is derived when needed and not stored; each invoice stores its recognised revenue amount; model validation compares Sonnet 5.5, Opus 5.5 and Haiku 5.5 on pass or fail and time taken.

From the owner's kickoff message, 2026-12-03: "Ask me before any run that calls the model; the eval and model validation runs cost money."

## 4. Open questions

Each needs the owner's answer before the runs. Recommendations are the coordinator's and decide nothing.

**Q1. Run Sonnet 5.5 again, or reuse the run from #6?**
*Recommendation:* run all three models one after another, on the same commit and the same ingested store, so the times are comparable and no result comes from older instructions.

**Q2. How many runs per model.** Answers vary from run to run.
*Recommendation:* one run of the seven cases per model, recorded as measured, with a note in the results that one run does not show variation. *Alternative:* three runs per model, at three times the cost.

**Q3. What "time taken" is.**
*Recommendation:* wall-clock seconds as the harness prints them: per case, and the total for the seven cases, for each model.

**Q4. A candidate that rejects the request.** The adapter sends the same request settings to every model (#4, Q1), and the reference shows that the models do not all accept the same settings.
*Recommendation:* record it as measured, with the provider's message, and add no per-model code. A model that cannot run with the project's settings is a finding for the decision.

**Q5. The cost, and the go-ahead.**
*Recommendation:* before the runs, the coordinator posts an estimate here, based on #6's run and the list prices above, and waits for your go-ahead. A rough upper estimate today is a few US dollars for all three models.

**Q6. Recording the decision, and what the pull request contains.**
*Recommendation:* the results table is posted here and added to `evals/results.md` (#6, Q10). You then write the decision as a comment on this ticket. If the default stays, the pull request carries the results and the test below. If it changes, the same pull request also changes the settings default, `.env.example`, and the spec's settings table and decision line.

## 5. Scope

**Core first**
- None. No domain or application code changes.

**Wiring second**
- Three full-mode eval runs, one per candidate, by changing `CLAUDE_MODEL` only.
- The results recorded: pass or fail per case per model, and time per model.
- The owner's decision recorded, and the default changed everywhere it appears if the decision changes it.

**Not in this ticket**
- Rewording the instructions for a particular model. The README's account of the results (#8).

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge". The choice of default is the owner's and is made on this ticket before the pull request is finished.

## 7. Acceptance criteria

Written from the spec.

- [ ] Given each of `claude-sonnet-5-5`, `claude-opus-5-5` and `claude-haiku-5-5` in `CLAUDE_MODEL`, with no other change, when `eval` runs in full mode, then a result is recorded for each of the cases, and the time taken for that model.
- [ ] The three runs use the same commit and the same ingested store, and the results say so, with the date.
- [ ] The owner's decision is on this ticket in the owner's words, and the default in the settings, `.env.example` and the spec agree with it.
- [ ] No prompt, tool description or code path differs between the three runs.
- [ ] **Worked example.** The results table, in this layout, filled in from the runs and posted here and in `evals/results.md`:

  | Case | `claude-sonnet-5-5` | `claude-opus-5-5` | `claude-haiku-5-5` |
  |---|---|---|---|
  | 1 to 7, one row each | pass or fail | pass or fail | pass or fail |
  | Time for all cases (s) | measured | measured | measured |

- [ ] **End-to-end test.** Given each of the three model IDs in `CLAUDE_MODEL`, when `ask` runs against a stubbed HTTP layer, then the request the Claude adapter sends names that model; and with `CLAUDE_MODEL` unset it names the decided default. No test calls the live model.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- Spec: `specs/invoice-qa.md`, "Evaluation: Model validation", "Run and configuration".
- Before: #6 (the harness and the first run), #4 (the adapter and its request settings). Next: #8 reports the results in the README.

---
Working conventions: `.claude/process.md` (the loop, the five roles, verdicts, the pre-merge gate) and `.claude/CLAUDE.md` (code conventions, merging). Tests are written first and fail for the right reason; each sub-agent works in its own worktree; `./dev.sh check` passes before every commit and before reviewers start; each reviewer's verdict ends `cleared <full 40-char head>`; a separate agent merges with the `merge-pr` skill. Anything this ticket does not settle is asked here, not guessed.

---

**Comment 1 of 2 · The-Pied-Piper · 2026-12-03 20:18 UTC**

## Owner's answers to the open questions (2026-12-03)

The owner's reply in the coordinator session, verbatim:

> agree with #3 to #7
>
> for #8 i will write the readme myself

So Q1 to Q6 on this ticket are all decided as recommended in the ticket body.

---

**Comment 2 of 2 · The-Pied-Piper · 2026-12-03 21:45 UTC**

## Skipped by the owner (2026-12-03)

The owner's messages in the coordinator session, verbatim:

> we will skip https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/7 since we don't have time for it.
>
> leave the ticket unfinished

> we will jsut use a sonnet model which was the default

So this ticket is not worked: no eval runs with `claude-opus-5-5` or `claude-haiku-5-5`, no results table, no pull request. It stays open and unfinished, as the owner asked.

**The decision this ticket existed to make is made by the owner:** the default model stays `claude-sonnet-5-5`, as the spec already has it. It has not been compared with the other two models; anything that says the default was validated would be wrong, and the spec's known limitation about prompts tuned for one model stands as written.

Not changed by this: the spec's rows and decision line about model validation are left as they are, since editing the spec is the owner's call (#8 is the owner's too).
