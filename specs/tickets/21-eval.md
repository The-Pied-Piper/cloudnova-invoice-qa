# #21 Eval: what a case with nothing to check in a mode reports

- **State:** open
- **Opened:** 2026-12-03 22:09 UTC by The-Pied-Piper
- **Comments:** 0
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/21

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Decide what the eval reports for a case that has nothing to check in the mode being run, and build it. Today such a case passes. Found by the correctness review of #6 (head `197f4ca`), and split off because it carries a question only the owner can answer.

- Part of the spec's "Evaluation" and "Behaviour: Eval" (`specs/invoice-qa.md`).
- Depends on: #6.

## 2. Source text

From `specs/invoice-qa.md`, "Evaluation": "A case passes in tools mode when the fixed request for that case returns the expected value" and "in full mode when the answer states the expected value and the citations are not empty". From #6, Q1 as decided: "a case holds one or more fixed requests, each with its own expected value".

The spec does not say what happens to a case that has no fixed request (tools mode) or no expected value and no ranking (full mode).

## 3. Decisions already made

None on this point.

## 4. Open questions

**Q1. What does a mode report for a case it has nothing to check in?**
What happens today: in tools mode a case with no `[[case.request]]` prints `pass`; in full mode a case with no `full` values and no `ranking` passes on any answer that cites an invoice.
Why it cannot simply be refused: the harder case agreed on #6 (Q6, "Which month of 2024 had the highest recognised revenue?") may have no tools-mode request at all, because the tools filter and group by year only.
*Recommendation:* a third result, `not checked`, printed on the case's line with the reason "no fixed request" or "no expected value", counted in neither total and not changing the exit code; and refuse a case that has nothing to check in either mode when the file is read. *Alternatives:* refuse the file unless every case can be checked in both modes (the harder case would then need a tools-mode request, or could not be added); or keep today's pass.

## 5. Scope

**Core first**
- `src/cloudnova/application/evaluation.py`: the result decided in Q1, in both modes and in the report's total line.

**Wiring second**
- None expected.

**Already done on #6, not in this ticket:** unknown keys, a request with no expected value, a file with no cases and a numeric expected value that is not a number are refused when the file is read.

## 6. Merge path

Self-merge, once Q1 is answered.

## 7. Acceptance criteria

- [ ] A case with nothing to check in the mode being run reports what Q1 decides, in tools mode and in full mode.
- [ ] The seven committed cases report exactly as before.
- [ ] **Worked example.** The cases file of #6 with case 3's `[[case.request]]` table removed, run with `eval`: case 3's line shows what Q1 decides, not `pass`.
- [ ] **End-to-end test** of that example through the command.
- [ ] `./dev.sh check` passes, and CI is green.

## 8. Related

- #6 (the eval harness). The review report is on #6's pull request.
