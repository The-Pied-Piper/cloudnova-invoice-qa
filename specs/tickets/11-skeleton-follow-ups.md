# #11 Skeleton follow-ups not yet decided: stdlib-only check, build backend range, settings parsing, agent models

- **State:** open
- **Opened:** 2026-12-03 20:38 UTC by The-Pied-Piper
- **Comments:** 8
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/11

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Five questions the two reviewers raised on the project skeleton (#1) that the owner has not decided. They were first filed on #10 as Q1, Q3, Q4, Q5 and Q6 and keep those numbers here. #10 now covers only its Q2, which the owner decided and which is being built. Both reviewers marked every item below as not blocking.

The owner's remark on the whole list, 2026-12-03, verbatim: "most of these are not important for a prototype". That names no item, so none is decided or dropped. Nothing here is built until the owner answers, and the ticket can be closed unbuilt on the owner's word.

## 2. Source text (confirmed 2026-12-03)

From `specs/invoice-qa.md`, "Architecture":

> - **Dependency rule.** `adapter` may import `application` and `domain`; `application` may import `domain`; `domain` imports only the standard library. Adapters do not import each other. Only the adapter that wraps a library imports it.
> - **Enforcement.** An import linter checks the dependency rule as part of `./dev.sh lint`, and so in CI. The composition root and its helper modules are the only code exempt, because they must import every adapter.
> - **Wiring.** `__main__.py` is the composition root. It reads the environment into one typed settings object and passes values into each adapter's constructor. No adapter and no core code reads the environment.

From import-linter's documentation (read 2026-12-03): forbidden modules "may include root level external packages (i.e. `django`, but not `django.db.models`)". Its six contract types include none that means "may import only the standard library".

The reviewers' full reports are on pull request #9.

## 3. Decisions already made

None on these points. What #1 built: three import contracts (the layers in order; adapters independent; a hand-kept list of third-party packages the domain and application may not import), and a test that the list covers every declared runtime dependency.

## 4. Open questions

Each needs the owner's answer. Recommendations are the coordinator's and decide nothing.

**Q1. How "the domain imports only the standard library" is enforced.** Today it is a list of named packages, extended by each ticket that adds a dependency. A package installed only because another package needs it (for example `numpy` once `fastembed` arrives) is not on the list unless someone adds it.
*Recommendation:* keep the import-linter list for the libraries the project names, and add one test that reads every import in `cloudnova.domain` and `cloudnova.application` and fails on any module that is neither in the standard library nor in `cloudnova`. The test closes the gap exactly; the linter keeps the rule visible in `./dev.sh lint`. *Alternative:* accept the list as it is.

**Q3. The build backend's version range.** `pyproject.toml` requires `uv_build>=0.9,<0.13`; CI and the Dockerfile pin uv 0.13.12; the owner's laptop has uv 0.12.18. Both CI and the Docker build pass with it.
*Recommendation:* widen it to `<0.14`, so the pinned uv can use its own backend and the laptop's version still works.

**Q4. What counts as a whole number in a setting.** `SEARCH_TOP_K` and `MAX_TOOL_ROUNDS` accept whatever Python's `int()` accepts: `1_0` (10), `+7`, ` 5 ` with spaces, and digits from other scripts.
*Recommendation:* accept ASCII digits only, after trimming spaces.

**Q5. A setting made only of spaces.** Only the empty text counts as not set; `ANTHROPIC_API_KEY="   "` counts as a key.
*Recommendation:* trim every setting before deciding whether it is set, so a stray space in `.env` behaves as empty.

**Q6. Where the sub-agent model choice is recorded.** #1's Q13 chose Sonnet 5.5 for the four roles; it is recorded on that ticket only. `process.md` says the choice is "set per role in the project's copy".
*Recommendation:* add `model: sonnet` to the four agent briefs in `.claude/agents/`. This changes `.claude/`, which is the owner's configuration, so it is done only on the owner's word.

## 5. Scope

**Core first:** the settings parsing (Q4, Q5), if accepted.
**Wiring second:** the import test (Q1); the build backend range (Q3); the agent briefs (Q6).
**Not in this ticket:** anything else.

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge".

## 7. Acceptance criteria

Each applies only if its question is answered yes.

- [ ] (Q1) Given a throwaway domain module that imports a package installed only as another package's dependency, when `./dev.sh check` runs, then it fails and names the module and the import.
- [ ] (Q3) `uv sync --locked` works with uv 0.12.18 and with uv 0.13.12, and the Docker build passes.
- [ ] (Q4) `1_0`, `+7`, and digits from other scripts are rejected for both count settings with the existing message; ` 5 ` is read as 5; `1` and `200` are accepted.
- [ ] (Q5) A setting made only of spaces gives the same settings as leaving it out.
- [ ] **Worked example:** `SEARCH_TOP_K=1_0 python -m cloudnova --help` exits 2 with `SEARCH_TOP_K must be a whole number of 1 or more` on standard error.
- [ ] **End-to-end test:** the worked example, run as a separate process.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- #1 and its pull request #9, where both reviewers' reports are posted in full. #10, where these questions were first filed and where Q2 is built.
- One more note from the review, for the owner's README (#8): `docker compose run app` needs `.env` to exist, as the spec's setup step says.

---
Working conventions: `.claude/process.md` and `.claude/CLAUDE.md`. Tests first; each sub-agent in its own worktree; `./dev.sh check` before every commit; a separate agent merges with the `merge-pr` skill. Anything this ticket does not settle is asked here, not guessed.

---

**Comment 1 of 8 · The-Pied-Piper · 2026-12-03 20:45 UTC**

## Added from the reviews of #2 (cleaning), 2026-12-03

Both reviewers cleared #2; these are the points they raised that need the owner's word. None occurs in the current export. Recommendations are the coordinator's and decide nothing. The reviewers' full reports are on pull request #13.

**Q7. Numbers too large to handle.** A row whose `seats`, `csat_score` or `support_tickets` has thousands of digits, or whose `amount` has 30 or more, makes cleaning stop with an error where the spec says a bad row is rejected with a reason. Between those sizes, `mrr_usd` for an absurd seat count can lose precision without notice. Fixing it needs a limit, and the data contract gives none.
*Recommendation:* reject, with a reason, a whole number longer than 9 digits and an amount with more than 12 digits before the decimal point. Both are far above anything a real invoice holds.

**Q8. Letter case for `churned`.** The code accepts exactly the ten spellings the contract lists, so `yes` or `True` rejects the row, while the neighbouring fields ignore case.
*Recommendation:* leave it as it is; the contract lists these forms and every row in the file uses one of them.

**Q9. A status conflict whose surviving version then fails the sign rule.** The conflict is still reported as resolved, but the invoice is rejected, so the summary would list the conflict for an invoice that is not stored.
*Recommendation:* in that case report only the rejection, with a reason that names the conflict.

**Q10. An amount written `0,500.00`.** It is read as 500.00; a leading zero in a thousands group is accepted.
*Recommendation:* reject it, as the other unprofiled forms are rejected.

Smaller points the reviewers marked as nits, with no question for the owner: `cleaning.py` holds four jobs in 550 lines and could be split; duplicate versions are compared by listing `Invoice`'s fields by reflection, so a field added later joins the comparison unless excluded; `Conflict`'s statuses are typed as text where `Status` would be exact; one helper, `clean_currency_or_none`, is public and need not be; every `_at_` in an email is replaced, not only the first.

---

**Comment 2 of 8 · The-Pied-Piper · 2026-12-03 20:50 UTC**

## Deferred by the owner (2026-12-03)

The owner's message in the coordinator session, about this ticket, verbatim:

> leave this for now. we will only work on it if there is time later

So this ticket is parked. None of its ten questions is decided, nothing here is built, and no other ticket waits on it. It stays open so the questions are not lost; it is picked up only on the owner's word. New reviewer questions of the same kind are added here as comments and are not raised with the owner one by one.

---

**Comment 3 of 8 · The-Pied-Piper · 2026-12-03 20:58 UTC**

## Added from the review of #16 (ports and fakes), 2026-12-03

No question for the owner; noted so they are not lost. The spec's breakdown table still describes the ports in rows 3 and 4 although #16 now builds them; the new row is numbered `2a`. The application errors are named `DatabaseUnreachable`, `ModelUnavailable` and `ModelRefused`, without an `Error` suffix, and the lint rule about that is switched off for that one file. The in-memory store and pgvector differ on a zero vector, and on account names with letters such as `ß`. The fake store does not check vector lengths.

---

**Comment 4 of 8 · The-Pied-Piper · 2026-12-03 22:03 UTC**

## From the formal review of #4 (head `5fd5585`): left unchanged, for the owner when this ticket is picked up

Recorded in full on #4 ("Formal review on `5fd5585`: findings and what is done with each") and in the two reviewer reports on pull request #20. Nothing here is built.

1. **Search-tool text, for the owner to decide.** The agreed text says "The first line of the result says how many invoices matched and how many are shown." That is true of query and account searches. It is not true of a fetch by `invoice_id` (the invoice line alone), of "There is no invoice X." or of the no-such-account result. Either the text or those results would change; the text is the owner's agreed wording, so neither was touched.
2. The "cut to the maximum" note is printed whenever the requested limit is above the cap, even when fewer invoices exist than the cap.
3. `send_tool_results([])` after a final answer sends a request (port misuse only; the use case never does it), and no test pins the reset of the tool-use IDs.
4. An invoice ID is matched case-sensitively and the tool text does not say so; an empty `account_name` lists every account name.
5. `_ask` in `wiring.py` joins the key check, the empty-store check and building the use case; the empty-store check loads every invoice because the store port has no count.
6. A setting is named in an error message in three different ways; `Commands.ask` and `Commands.ingest` have different shapes; the SDK import contract lists the modules it bars instead of barring everything except the Claude adapter.

---

**Comment 5 of 8 · The-Pied-Piper · 2026-12-03 22:10 UTC**

## From the formal review of #6 (head `197f4ca`): left unchanged

Recorded in full on #6 ("Formal review on `197f4ca`: findings and what is done with each"). Nothing here is built. The open question about a case with nothing to check has its own ticket, #21.

1. Tools mode searches the whole result text, share line included, so a count of 20 would satisfy an expected 10 through "20 of 200 (10.0%)". Text values match inside longer words. A number glued to letters or a hyphen counts. None happens on the real export.
2. Duplicate case numbers are accepted. Tools mode does not catch an exception raised inside a tool function (`ask` does).
3. The spec names one evaluate use case called with a mode; the code has two mode functions with the choice in `wiring.py`, where the full-mode key rule is also written twice.

---

**Comment 6 of 8 · The-Pied-Piper · 2026-12-03 22:14 UTC**

## From the re-review of #5's second part (head `4342ea5`): nits left unchanged

1. A comment in `tests/application/test_instructions.py` refers to "the ticket" and quotes a ticket comment's title.
2. Unreadable tool arguments give a placeholder request line that shows in the `ask` source list; the spec is silent on it.
3. The "have no field" message relies on dataset names being plural.

---

**Comment 7 of 8 · The-Pied-Piper · 2026-12-03 22:31 UTC**

## From the fourth review of #4 (head `9d30a3b`): not blocking, left unchanged

1. A model reply whose answer text holds a lone surrogate character is accepted by the adapter, and printing it in `adapter/cli/ask_output.py` fails with `UnicodeEncodeError`, a traceback. The documented API does not send such text. A fix would refuse text that cannot be encoded as UTF-8, or print with replacement.
2. A kept reply with a number where a block's text field should be makes the SDK's serializer print warning lines to standard error when it is sent back.

---

**Comment 8 of 8 · The-Pied-Piper · 2026-12-03 22:50 UTC**

## From the review of #6's second pull request (head `cb537bb`): nits left unchanged

1. The two full-mode runs used images built at `a9976f9` and `dac66c9`, before the Claude adapter's last hardening reached those branches; `evals/results.md` states the heads correctly and does not say that the merged adapter differs in how it refuses an unreadable reply. A re-run on `main` would remove the gap.
2. "What a full-mode pass shows" in `evals/results.md` leaves out that case 5 also checks the names in order and a CSAT state on each line.
3. `tests/evals/test_eval_results_file.py` repeats the run figures and pins two phrases of prose; `tests/application/test_instructions.py` holds a full copy of the earlier instructions.
4. Two test comments refer to ticket comment titles.
