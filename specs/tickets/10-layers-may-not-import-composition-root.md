# #10 Forbid the layers from importing the composition root

- **State:** closed (completed)
- **Opened:** 2026-12-03 20:28 UTC by The-Pied-Piper
- **Closed:** 2026-12-03 20:41 UTC
- **Comments:** 5
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/10

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Questions and small hardening items that the two reviewers raised on the project skeleton (#1). Both reviewers cleared #1 and marked every item below as not blocking. None was applied in #1, because each is either the owner's choice or a change to behaviour the ticket had already pinned. Filed at once, as the process requires for anything left out; decided by nobody yet.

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

**Q2. May the layers import the composition root?** Nothing forbids `domain`, `application` or an adapter from importing `cloudnova.settings`, `cloudnova.wiring` or `cloudnova.__main__`. The correctness reviewer showed that importing `wiring` is already caught indirectly; importing `settings` is not, so an adapter could read `Settings` itself and bypass "values are passed into each adapter's constructor".
*Recommendation:* add a forbidden contract: the three layers may not import those three modules. It needs one test changed, which today says those modules appear in no contract.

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
**Wiring second:** the import contracts and their tests (Q1, Q2); the build backend range (Q3); the agent briefs (Q6).
**Not in this ticket:** anything else.

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge".

## 7. Acceptance criteria

Each applies only if its question is answered yes.

- [ ] (Q1) Given a throwaway domain module that imports a package installed only as another package's dependency, when `./dev.sh check` runs, then it fails and names the module and the import.
- [ ] (Q2) Given a throwaway adapter module that imports `cloudnova.settings`, when `./dev.sh lint` runs, then it fails and names the contract.
- [ ] (Q3) `uv sync --locked` works with uv 0.12.18 and with uv 0.13.12, and the Docker build passes.
- [ ] (Q4) `1_0`, `+7`, and digits from other scripts are rejected for both count settings with the existing message; ` 5 ` is read as 5; `1` and `200` are accepted.
- [ ] (Q5) A setting made only of spaces gives the same settings as leaving it out.
- [ ] **Worked example:** `SEARCH_TOP_K=1_0 python -m cloudnova --help` exits 2 with `SEARCH_TOP_K must be a whole number of 1 or more` on standard error.
- [ ] **End-to-end test:** the worked example, run as a separate process.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- #1 and its pull request #9, where both reviewers' reports are posted in full.
- One more note from the review, for the owner's README (#8): `docker compose run app` needs `.env` to exist, as the spec's setup step says.

---
Working conventions: `.claude/process.md` and `.claude/CLAUDE.md`. Tests first; each sub-agent in its own worktree; `./dev.sh check` before every commit; a separate agent merges with the `merge-pr` skill. Anything this ticket does not settle is asked here, not guessed.

---

**Comment 1 of 5 · The-Pied-Piper · 2026-12-03 20:34 UTC**

## Owner's first reply (2026-12-03)

The owner's reply in the coordinator session, verbatim:

> #10:
> most of these are not important for a prototype. tell me what you mean by 2

No question on this ticket is decided by that reply. The coordinator has explained Q2 to the owner in the session and asked which items, if any, to build. Nothing here is started until the owner says.

---

**Comment 2 of 5 · The-Pied-Piper · 2026-12-03 20:35 UTC**

## Owner's answer to Q2, and the scope of the work now (2026-12-03)

After the coordinator explained Q2 in the session, the owner replied, verbatim:

> for #10 Q2
> yes but work it in parallel.

**Q2 is decided: yes.** A `forbidden` import contract is added: `cloudnova.domain`, `cloudnova.application` and `cloudnova.adapter` may not import `cloudnova.settings`, `cloudnova.wiring` or `cloudnova.__main__`. The existing test that says those three modules appear in no contract is changed to match: they appear in this contract and in no other. It is worked now, alongside #2, since the two touch different files.

**Scope of the pull request for this ticket: Q2 only.**
- Acceptance: the Q2 line in section 7 ("Given a throwaway adapter module that imports `cloudnova.settings`, when `./dev.sh lint` runs, then it fails and names the contract"), demonstrated by the coordinator with a throwaway import and posted here; a test that pins the contract's sources and forbidden modules; `./dev.sh check` passing and CI green.
- The worked example and end-to-end test in section 7 belong to Q4 and are not part of this pull request.

**Q1, Q3, Q4, Q5 and Q6 are not decided.** The owner's earlier remark was "most of these are not important for a prototype", which names none of them. Nothing is built for them. The pull request for Q2 says `Refs #10`, and this ticket stays open until the owner either answers those five or says to drop them.

---

**Comment 3 of 5 · The-Pied-Piper · 2026-12-03 20:37 UTC**

## Test writer's report for Q2 (2026-12-03)

One test changed in `tests/test_pyproject.py` (Sonnet 5.5). It fails today because no contract names the composition root's modules: 1 failed, 59 passed.

**What it pins.** Exactly one contract names `cloudnova.__main__`, `cloudnova.settings` or `cloudnova.wiring`. It is of type `forbidden`; its `source_modules` are `cloudnova.adapter`, `cloudnova.application` and `cloudnova.domain`; its `forbidden_modules` are those three modules. The contract's name is not pinned.

**Assumptions.** It is a new contract, separate from the third-party one, whose list is unchanged. The sources are the three layer packages, not their submodules. If import-linter needs an option such as `allow_indirect_imports` for the contract to hold, the implementer reports it.

---

**Comment 4 of 5 · The-Pied-Piper · 2026-12-03 20:38 UTC**

## This ticket now covers Q2 only; implementer's report and acceptance (2026-12-03)

**Split.** So that this ticket can be finished and closed, its five undecided questions (Q1, Q3, Q4, Q5, Q6) have moved, with the same numbers and text, to #11. This ticket is retitled "Forbid the layers from importing the composition root" and covers only Q2, which the owner decided. Its pull request therefore says `Closes #10`. The body above is left as filed, for the record; where it and this comment differ, this comment is current.

**Implementer (Sonnet 5.5).** One change, in `pyproject.toml`: a new contract named "The layers do not import the composition root", type `forbidden`, sources `cloudnova.adapter`, `cloudnova.application`, `cloudnova.domain`, forbidden modules `cloudnova.__main__`, `cloudnova.settings`, `cloudnova.wiring`. No import-linter option was needed. Nothing under `tests/` was touched (checksums verified). No deviation reported.

**`./dev.sh check`** on head `c3e11a3f6847aacd8ec6ffec0ca12c6f429add05`: lint (4 contracts kept), format, types and tests (60) all pass.

**Acceptance, run by the coordinator with a throwaway file that was not committed.** With `src/cloudnova/adapter/cli/throwaway.py` containing `from cloudnova.settings import Settings`, `./dev.sh lint` exited 1 and printed:

```
The layers do not import the composition root BROKEN
cloudnova.adapter is not allowed to import cloudnova.settings:
-   cloudnova.adapter.cli.throwaway -> cloudnova.settings (l.1)
```

---

**Comment 5 of 5 · The-Pied-Piper · 2026-12-03 20:41 UTC**

## Review results on head `c3e11a3f6847aacd8ec6ffec0ca12c6f429add05` (2026-12-03)

Both reviewers (Sonnet 5.5) cleared this head; their reports are on pull request #12 in full. CI passed on the same head.

- **Correctness:** approve, no finding. It tried seven throwaway imports across the three layers; the contract caught each one that reaches the composition root, including an import inside a function body.
- **Architecture:** conforms, no finding.

**Nits, none applied** (each reviewer marked them harmless): the changed test's name is long; the test finds the contract by a text match, which a future contract naming a module such as `cloudnova.settings_extra` would also match; a new top-level package beside the three layers would be outside the contract, and a new composition-root helper module would need adding to it.

**Question for the owner from the architecture reviewer, not blocking:** the spec says "the composition root and its helper modules" without naming `settings.py` and `wiring.py`. If the spec should name them, that is an edit to the spec for the owner to ask for.
