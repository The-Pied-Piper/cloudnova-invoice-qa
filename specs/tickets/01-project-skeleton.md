# #1 Project skeleton: uv project, checks, CI, Docker, settings and composition root

- **State:** closed (completed)
- **Opened:** 2026-12-03 20:08 UTC by The-Pied-Piper
- **Closed:** 2026-12-03 20:29 UTC
- **Comments:** 7
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/1

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Set up the project so every later ticket has a place for its code and a gate to pass: the `uv` project and package layout, the import-linter contracts, all four checks passing through `./dev.sh`, the CI workflow whose job reports as `check (py3.14)`, the Dockerfile, compose with the database, `.env.example`, the typed settings and the composition root.

- Implements row 1 of the spec's "Breakdown into tickets" (`specs/invoice-qa.md`, decided by Umar on 2026-12-03).
- Depends on: nothing. This is the first pull request that can merge, because `main` requires the check this ticket creates.
- This pull request also fills in the "Ticket" column of the spec's breakdown table (owner's instruction, 2026-12-03).

## 2. Source text (confirmed 2026-12-03)

Quoted from `specs/invoice-qa.md` at commit `94213ab`. Nothing below is retyped.

**Breakdown into tickets, row 1** ([L299–L301](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L299-L301))

> | # | Slice | Ports / adapters touched | Depends on | Ticket |
> |---|---|---|---|---|
> | 1 | Project skeleton: `uv` project, package layout, import-linter contracts, all four checks passing, CI workflow whose job reports as `check (py3.14)`, Dockerfile, compose with the database, `.env.example`, settings and composition root | Composition root | none | to be filed |

**Source requirements 7, 9, 13, 14 and 15** ([L15–L16](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L15-L16), [L23](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L23), [L25](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L25), [L29–L31](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L29-L31))

> | # | Requirement (quoted) | Source | Met by |
> |---|---|---|---|
> | 7 | "Either track should be runnable from a single command after setup (python -m app, etc.)." | Brief, "Pick one track" | Run and configuration; ticket 1 (entry point, image, compose) and ticket 4 (`ask` command) |
> | 9 | ".claude/ directory (or CLAUDE.md, .cursorrules, copilot-instructions.md — whatever your tool uses) showing how you configured and steered the AI." and "If your tool keeps a prompt/session log, include a trimmed version under /docs." | Brief, deliverable 2 | `.claude/` committed in ticket 1; session log committed in ticket 8 |
> | 13 | "One "production hardening" touch — e.g. a Dockerfile, a CI check (GitHub Action running the evals), input validation/guardrails, caching, or a cost/latency measurement. Pick one; don't gold-plate." | Brief, deliverable 6 (bonus) | Dockerfile and compose, ticket 1 |
> | 14 | "Don't commit secrets. Use .env + .env.example. If an API key is required to run, say so in the README." | Brief, ground rules | Run and configuration; tickets 1 and 8 |
> | 15 | "Include a git history that reflects the real build — small honest commits are better than one giant "initial commit."" | Brief, submission | Every ticket: one PR each, squash-merged |

**Architecture: layout** ([L164–L174](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L164-L174))

> The domain holds the invoice types, the cleaning rules, the account-state rule and the calculations as pure code. The application layer holds the three use cases (ingest, ask, evaluate), the tool definitions, the tool loop and the port interfaces. Everything outside the process is reached through a port, and each adapter is a thin call into one library.
>
> ```
> src/cloudnova/
>   __main__.py     composition root: reads settings, builds adapters, starts the CLI
>   domain/         invoice types, cleaning, reference data, account state, calculations
>   application/    ports, use cases, tools, tool loop
>   adapter/
>     cli/  claude/  embedder/  csv_source/  postgres/
> tests/  evals/  scripts/  docs/
> ```

**Architecture: dependency rule, enforcement, wiring** ([L184–L186](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L184-L186))

> - **Dependency rule.** `adapter` may import `application` and `domain`; `application` may import `domain`; `domain` imports only the standard library. Adapters do not import each other. Only the adapter that wraps a library imports it.
> - **Enforcement.** An import linter checks the dependency rule as part of `./dev.sh lint`, and so in CI. The composition root and its helper modules are the only code exempt, because they must import every adapter.
> - **Wiring.** `__main__.py` is the composition root. It reads the environment into one typed settings object and passes values into each adapter's constructor. No adapter and no core code reads the environment.

**Architecture: constraints** ([L197](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L197))

> - **Constraints.** Python 3.14 (profiled 2026-12-03: every planned library publishes a 3.14 build; `onnxruntime`, which `fastembed` runs on, has none for 3.15). Money is `Decimal`. The Claude key is never logged or printed.

**Run and configuration** ([L201–L218](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L201-L218))

> ## Run and configuration
> - **Setup.** Copy `.env.example` to `.env` and add a Claude key; `docker compose up -d db`; `docker compose run --rm app ingest`.
> - **Single command.** `docker compose run --rm app ask "<question>"`. Inside the container this is `python -m cloudnova ask "<question>"`.
> - **CI.** One GitHub Actions workflow runs `./dev.sh check` on every pull request to `main` and on every push to `main`. Its job must report under the exact name `check (py3.14)`. The `main` ruleset requires a passing check with that name, so a job named anything else means no pull request can merge, the one that adds the workflow included. Later CI steps, such as tools-mode `eval`, are added to the same job so the name does not change.
> - **Services.**
>   - `db`: Postgres with the pgvector extension, with a health check the app waits on. Image name and tag: to be confirmed from the pgvector README's Docker section when ticket 1 starts.
>   - `app`: this project's image, built from the repo's Dockerfile with the embedding model included. The repo's `data/` folder is mounted read-only into the container, so the export is read from the checkout and is not copied into the image.
>
> | Setting | Meaning | Default | Secret? |
> |---|---|---|---|
> | `ANTHROPIC_API_KEY` | The user's Claude key. Needed by `ask` and full-mode `eval` only. | none, required for those commands | yes |
> | `CLAUDE_MODEL` | Model the Claude adapter calls. | `claude-sonnet-5-5` | no |
> | `DATABASE_URL` | Postgres connection string. | the compose `db` service | yes |
> | `INVOICE_CSV_PATH` | Path to the export. | `data/cloudnova_invoices.csv` | no |
> | `SEARCH_TOP_K` | The most invoices one search may return. The model asks for the number it wants, up to this cap. | 200 | no |
> | `MAX_TOOL_ROUNDS` | Round limit for the tool loop. | 8 | no |
>
> Secrets are read from the environment and never committed. `.env` is git-ignored; `.env.example` lists every setting with no real values.

**Other sources read on 2026-12-03, used only in the recommendations below**
- pgvector README, "Docker" section (`github.com/pgvector/pgvector`, branch `master`).
- uv documentation, "Using uv in GitHub Actions" and "Using uv in Docker" (`docs.astral.sh/uv/guides/integration/`).
- The `main` ruleset, read through the GitHub API: the required check context is `check (py3.14)`, bound to the GitHub Actions app; the branch must be up to date; merge by squash or rebase only; review conversations must be resolved; nobody can bypass.

To be confirmed when the ticket starts: import-linter's contract types and configuration (its documentation), and the data directory the chosen Postgres image expects for a volume (the Postgres image's documentation).

## 3. Decisions already made

The owner's only.

**Spec, "Decisions"** ([L263–L265](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L263-L265), [L278](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L278))

> - 2026-12-03 Python 3.14, `uv`, `pytest`. The four checks run through `./dev.sh`, one script each in `scripts/`.
> - 2026-12-03 Code lives in `src/cloudnova/` under `domain/`, `application/` and `adapter/`. The composition root is `__main__.py` and its helper modules. An import linter enforces the layering.
> - 2026-12-03 Runs locally through Docker Compose.
> - 2026-12-03 Every ticket is self-merge.

From the owner's kickoff message, 2026-12-03:
- "main only accepts pull requests, and requires a passing check named exactly `check (py3.14)`. No CI exists yet. Ticket 1 creates it, so ticket 1's pull request is the first one that can merge."
- "The spec's "Ticket" column reads "to be filed". Fill in the issue numbers as part of ticket 1's pull request, since nothing can merge before it."
- "Do not run anything that uses every CPU core on this machine."

From `.claude/CLAUDE.md`: Python 3.14; every function typed, `mypy` strict, no `Any`, no `cast`, no `# type: ignore`; all configuration read from environment variables in one place and passed into adapters through their constructors; each check is one script in `scripts/`, called by `dev.sh`, and CI calls `./dev.sh`, never a tool directly.

## 4. Open questions

Each needs the owner's answer before tests are written. Recommendations are the coordinator's and decide nothing.

**Q1. Postgres image name and tag.** The pgvector README says: "Get the Docker image with: `docker pull pgvector/pgvector:pg19-trixie`", "This adds pgvector to the Postgres image (replace `19` with your Postgres server version, and run it the same way)", and lists as supported tags, among others, "`pg19-trixie`, `0.8.7-pg19-trixie`" and "`pg18-trixie`, `0.8.7-pg18-trixie`".
*Recommendation:* `pgvector/pgvector:0.8.7-pg19-trixie`: the README's own example, with the extension version pinned so a rebuild cannot change it. *Alternative:* `0.8.7-pg18-trixie` if you prefer a Postgres major that has been out longer.

**Q2. Command-line library.** Three commands and two options (`--all-citations`, the eval mode).
*Recommendation:* the standard library's `argparse`, with the parsed arguments read into a small typed object so no untyped value leaves the CLI adapter. No new dependency, in line with the "No framework" decision. *Alternatives:* `click` or `typer`; both ship type hints and each adds a dependency.

**Q3. What the CI workflow contains beyond the required check.**
*Recommendation:* one file, `.github/workflows/check.yml`, and nothing more than this:
- Triggers: pull requests to `main`, and pushes to `main` (as the spec says).
- One job whose `name:` is the literal text `check (py3.14)`, with no matrix, so the reported name cannot drift.
- `ubuntu-latest`; `permissions: contents: read`; a 10-minute timeout; a `concurrency` group that cancels a superseded run of the same pull request.
- Steps, as the uv guide gives them: check out; `astral-sh/setup-uv` with its cache on and the uv version pinned; `uv python install` (reads `.python-version`, which says 3.14); `uv sync --locked`; `./dev.sh check`.
- Actions pinned by commit SHA with the version in a comment, as the uv guide's examples are.
- uv pinned to the version the guide shows when the ticket starts (0.13.12 on 2026-12-03). Your laptop has 0.12.18; the Dockerfile uses the same pin as CI.
- Not in this ticket: a Postgres service container (asked on #3), an eval step (asked on #6).
- No Docker image build in CI. The image is built locally as part of this ticket's and #3's acceptance, and again in #8's fresh-clone run. *Alternative:* a second, non-required job that builds the image on every pull request, at a few minutes per run.

**Q4. Lint and type-check settings.** `scripts/lint.sh` runs `ruff check .` and `lint-imports`; `scripts/types.sh` runs `mypy .`. The rule sets are not decided.
*Recommendation:* ruff at its default line length (88), targeting Python 3.14, with these rule families: pycodestyle and pyflakes (`E`, `W`, `F`), import order (`I`), bugbear (`B`), pyupgrade (`UP`), naming (`N`), simplify (`SIM`), comprehensions (`C4`), pathlib (`PTH`), annotations (`ANN`, which includes the rule against `Any`), timezone-aware datetimes (`DTZ`), and Ruff's own (`RUF`). The banned-API rule (`TID251`) bans `typing.Any`, `typing.cast`, `os.environ` and `os.getenv` everywhere except the composition root, so two of the project's conventions are enforced by lint and not only by review. mypy: `strict = true` plus `disallow_any_explicit` and `warn_unreachable`. `# type: ignore` has no tool that bans it outright and stays a review item.

**Q5. Do the checks cover `.claude/`?** `.claude/skills/ticket-board/scripts/build_board.py` was written before the tooling. Run with ruff's defaults on 2026-12-03 it has one lint finding (`UP017`) and would be reformatted, so `./dev.sh check` would fail on the first run.
*Recommendation:* exclude `.claude/` from ruff and mypy, under the process rule "Not retroactive". The checks cover `src/`, `tests/`, `evals/` and `scripts/`. *Alternative:* fix that file in this pull request and keep `.claude/` under the checks.

**Q6. How settings are built, and who loads `.env`.**
*Recommendation:* a frozen dataclass from the standard library, built by one function from a plain mapping of names to text, so tests pass a dictionary and only `__main__.py` passes the real environment. No settings library. The application does not read `.env` itself: compose passes it with `env_file`, and outside compose the user exports the variables or runs `uv run --env-file .env`. *Alternative:* `pydantic-settings`, which adds validation and `.env` loading and one dependency.

**Q7. An invalid setting.** The spec covers a missing key and an unreachable database, not a value such as `SEARCH_TOP_K=abc` or `MAX_TOOL_ROUNDS=0`.
*Recommendation:* stop at start-up, before any command runs, with a message naming the setting and what is allowed (both are whole numbers of 1 or more). A secret's value is never echoed.

**Q8. Exit codes and output streams.** The spec says "exits non-zero" without numbers.
*Recommendation:* 0 for success; 1 for a failure while running (an application error, an eval case that differs from its expectation, the round limit); 2 for a usage or configuration error (bad arguments, an invalid or missing setting). Results go to standard output; messages, warnings and progress go to standard error.

**Q9. The compose database's name, user and password, and the `DATABASE_URL` default.** The spec gives the default as "the compose `db` service" and marks the setting secret.
*Recommendation:* the `db` service uses fixed, local-only values (database, user and password all `cloudnova`), written in the compose file; the setting's default is `postgresql://cloudnova:cloudnova@db:5432/cloudnova`; the port is published on `127.0.0.1` only. The setting still counts as secret: when it points anywhere else it carries a real password, so no message ever prints more than its host. *Alternative:* no default password anywhere; `.env` must supply one, which adds a setup step for a reviewer.

**Q10. What the entry point does before any command exists.** The three commands arrive in #3, #4 and #6.
*Recommendation:* `python -m cloudnova --help` prints the usage and exits 0; with no command it prints the usage to standard error and exits 2. No command is stubbed here; each ticket adds its own.

**Q11. Names of the composition root's helper modules, and the test layout.** The spec says "The composition root is `__main__.py` and its helper modules" without naming them; the import contracts must name what is exempt.
*Recommendation:* `src/cloudnova/settings.py` (the typed settings, built from a mapping) and `src/cloudnova/wiring.py` (builds the adapters and use cases). `__main__.py` is the only file that touches `os.environ`; it hands the mapping to `settings`, the result to `wiring`, and starts the CLI. These three are the exempt modules. Tests mirror the source tree: `tests/domain/`, `tests/application/`, `tests/adapter/<name>/`, and `tests/e2e/` for end-to-end tests.

**Q12. The application image: base, and what this ticket puts in it.** The spec says the image is "built from the repo's Dockerfile with the embedding model included"; `fastembed` only becomes a dependency in #3.
*Recommendation:* base `python:3.14-slim-trixie`, with uv copied in from `ghcr.io/astral-sh/uv:<pinned version>` and the project installed with `uv sync --locked`, as the uv Docker guide shows; a non-root user; `ENTRYPOINT ["python", "-m", "cloudnova"]`, so `docker compose run --rm app ask "<question>"` works as the spec writes it. The step that downloads the embedding model is added in #3, with the dependency it needs. *Alternative:* add `fastembed` and the download step now, with no code using them yet.

**Q13. Which model each sub-agent role runs on.** `process.md` says "Model choice: set per role in the project's copy. Default: all roles on the same mid-tier model", and each reviewer's verdict must name its model. The agent briefs set none, so today every role would inherit the coordinator's model, the most expensive one.
*Recommendation:* Sonnet 5.5 for the test writer, the implementer and both reviewers on every ticket. No ticket here is on the review track, which is the only place the process calls for the strongest model.

**Q14. Pull request titles and the squash commit.** `CLAUDE.md` gives the commit format `<summary> (#ticket)`. The `merge-pr` skill checks for the title "Part of #n: <ticket title>" "(or the project's ticket form)". GitHub's squash default here is the pull request title with the pull request's own number appended.
*Recommendation:* the pull request title is `<ticket title> (#<ticket>)`; the merging agent sets the squash subject to exactly that, and the body carries `Closes #<ticket>`.

## 5. Scope

**Core first**
- Packages only, no behaviour: `src/cloudnova/` with `domain/`, `application/` and `adapter/`, and `adapter/cli/` holding the argument parser with no commands.
- The typed settings object: the six settings of the spec's table, with their defaults.

**Wiring second**
- `pyproject.toml` (Python 3.14 only; development dependencies ruff, mypy, pytest, import-linter), `uv.lock`, `.python-version`.
- Import-linter contracts for the spec's dependency rule: the three layers in order; adapters independent of each other; `domain` importing only the standard library; the composition root exempt.
- `__main__.py` as the composition root.
- `.gitignore` (none exists today), `.dockerignore`, `.env.example`.
- `Dockerfile`; `compose.yaml` with `db` (health check) and `app` (waits for a healthy `db`, receives `.env`, mounts `data/` read-only).
- `.github/workflows/check.yml`.
- The "Ticket" column of the spec's breakdown table filled in with #1 to #8.

**Not in this ticket**
- Any domain code, port or adapter other than the empty CLI parser.
- The README (#8).
- `.claude/` is already tracked on `main`, so requirement 9's "committed in ticket 1" needs no change here.

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge", and the spec's decision of 2026-12-03, "Every ticket is self-merge."

## 7. Acceptance criteria

Written from the spec; where one depends on an open question it says so and follows the answer.

- [ ] Given a fresh clone, when `uv sync --locked` runs, then the environment is created on Python 3.14 from the committed lock file.
- [ ] Given the repository, when `./dev.sh check` runs, then lint (ruff and import-linter), format, types (mypy strict) and tests all pass.
- [ ] Given a throwaway import that breaks each rule in turn (domain importing application; application importing an adapter; one adapter importing another; domain importing a third-party package), when `./dev.sh lint` runs, then it fails and names the broken contract. The four outputs are posted on this ticket; nothing that breaks a rule is committed.
- [ ] Given an environment with none of the six settings, when the settings are built, then `CLAUDE_MODEL` is `claude-sonnet-5-5`, `INVOICE_CSV_PATH` is `data/cloudnova_invoices.csv`, `SEARCH_TOP_K` is 200, `MAX_TOOL_ROUNDS` is 8, `DATABASE_URL` is the compose `db` service (Q9) and `ANTHROPIC_API_KEY` is absent. Given a value for each, then that value is used.
- [ ] Given settings holding a Claude key and a database password, when the settings object is printed or shown in an error, then neither value appears.
- [ ] Given the source tree, then the environment is read in one place only (enforced by lint if Q4 is accepted).
- [ ] `.env.example` lists exactly the six settings with no real values, checked by a test against the settings object; `.env` is ignored by git.
- [ ] Given this pull request, when CI runs, then GitHub shows a check named exactly `check (py3.14)`, it passes, and the `main` ruleset reports the required check as satisfied.
- [ ] Given `docker compose up -d db`, then the service becomes healthy and `CREATE EXTENSION vector` succeeds in it. Output posted on this ticket.
- [ ] Given the built image, then the export is readable inside the container at the default `INVOICE_CSV_PATH`, comes from the read-only mount, and is not in the image.
- [ ] The spec's breakdown table shows #1 to #8 in its "Ticket" column.
- [ ] **Worked example** (follows Q10): `docker compose run --rm app --help` prints the usage and exits 0; `docker compose run --rm app` with no command prints the usage to standard error and exits 2. Both outputs posted on this ticket.
- [ ] **End-to-end test:** a test starts `python -m cloudnova --help` as a separate process with an empty environment and checks the exit code and the usage text, which covers the whole path from the entry point through settings and the composition root to the CLI.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- Spec: `specs/invoice-qa.md`. Process: `.claude/process.md`. Conventions: `.claude/CLAUDE.md`. Pull request template: `.github/pull_request_template.md`.
- Next: #2 (cleaning). #3 adds the embedding-model step to the Dockerfile and, if agreed there, a database service to the CI job. #6 adds tools-mode eval to CI.

---
Working conventions: `.claude/process.md` (the loop, the five roles, verdicts, the pre-merge gate) and `.claude/CLAUDE.md` (code conventions, merging). Tests are written first and fail for the right reason; each sub-agent works in its own worktree; `./dev.sh check` passes before every commit and before reviewers start; each reviewer's verdict ends `cleared <full 40-char head>`; a separate agent merges with the `merge-pr` skill. Anything this ticket does not settle is asked here, not guessed.

---

**Comment 1 of 7 · The-Pied-Piper · 2026-12-03 20:16 UTC**

## Owner's answers to the open questions (2026-12-03)

The owner's reply in the coordinator session, verbatim:

> for #1
>
> 6. use dotenv in the composeition root
>
> agree with the rest.
>
> please start that ticket now

So Q1 to Q5 and Q7 to Q14 are decided as recommended in the ticket body, and Q6 is decided differently. In short:

| Q | Decided |
|---|---|
| 1 | Postgres image `pgvector/pgvector:0.8.7-pg19-trixie`. |
| 2 | `argparse`, with the parsed arguments read into a typed object. |
| 3 | One workflow, `.github/workflows/check.yml`; one job with the literal name `check (py3.14)` and no matrix; triggers, permissions, timeout, concurrency, steps and pins as listed in Q3; no image build, no database service and no eval step in this ticket. |
| 4 | Ruff at line length 88 for Python 3.14 with the rule families listed in Q4; `TID251` bans `typing.Any`, `typing.cast`, `os.environ` and `os.getenv` outside the composition root; mypy `strict` plus `disallow_any_explicit` and `warn_unreachable`. |
| 5 | `.claude/` is excluded from ruff and mypy. |
| 6 | **Owner: "use dotenv in the composeition root".** The `.env` file is loaded by the `dotenv` library in the composition root. |
| 7 | An invalid setting stops the program at start-up with a message naming the setting and what is allowed; a secret's value is never echoed. |
| 8 | Exit codes 0, 1 and 2 as described; results to standard output, messages to standard error. |
| 9 | Compose `db` uses the fixed local values (database, user, password all `cloudnova`); `DATABASE_URL` defaults to `postgresql://cloudnova:cloudnova@db:5432/cloudnova`; the port is published on `127.0.0.1` only; no message prints more of the setting than its host. |
| 10 | `--help` prints usage and exits 0; no command prints usage to standard error and exits 2; no command is stubbed. |
| 11 | `src/cloudnova/settings.py`, `src/cloudnova/wiring.py`, `__main__.py`; these three are exempt from the import contracts; tests mirror the source tree, with `tests/e2e/`. |
| 12 | Base image `python:3.14-slim-trixie`, uv copied from the pinned uv image, non-root user, `ENTRYPOINT ["python", "-m", "cloudnova"]`; the embedding-model step is left to #3. |
| 13 | Sonnet 5.5 for the test writer, the implementer and both reviewers. |
| 14 | Pull request title `<ticket title> (#<ticket>)`; the squash subject is exactly that; the body carries `Closes #<ticket>`. |

---

**Comment 2 of 7 · The-Pied-Piper · 2026-12-03 20:16 UTC**

## Source text confirmed before tests, and the coordinator's notes (2026-12-03)

Read today from the originals. Quotes are the documents' own words.

### python-dotenv (README, `main` branch), for Q6

- "By default, `load_dotenv()` will:" "Look for a `.env` file in the same directory as the Python script (or higher up the directory tree)." and "**Not override** existing environment variables (`override=False`). Pass `override=True` to override existing variables."
- `FOO=` gives an empty string.
- "Disable load_dotenv": setting `PYTHON_DOTENV_DISABLED=1` stops `load_dotenv()` from loading anything.
- PyPI: `python-dotenv` 1.2.4, requires Python 3.10 or later, ships type hints.

**How the coordinator reads the owner's answer to Q6. These points are the coordinator's, not the owner's; the owner corrects them here if any is wrong.**
1. `__main__.py` calls `load_dotenv()` with the library's defaults, before it reads the environment. A variable already set in the environment wins over the file, as the library's default does.
2. The rest of Q6 stands: the settings are a frozen dataclass built by one function from a plain mapping, with no settings library. `__main__.py` is still the only place that touches `os.environ`.
3. `dotenv` is imported by the composition root only. It joins the packages that `domain`, `application` and `adapter` may not import.
4. Compose still hands `.env` to the container with `env_file`, because `.env` is not in the image (it is in `.dockerignore`). Inside the container `load_dotenv()` finds no file and the environment is used.
5. Tests must not depend on a developer's own `.env`. Any test that starts the program as a separate process sets `PYTHON_DOTENV_DISABLED=1`. One test covers the loading itself, with a temporary `.env`.
6. A setting whose value is empty counts as not set. `.env.example` lists `ANTHROPIC_API_KEY=` with nothing after it, and a copy of that file must behave as "no key", not as a key that is the empty text.

### import-linter (documentation, `stable`)

- Layers: "Layers contracts enforce a 'layered architecture', where higher layers may depend on lower layers, but not the other way around." Layers are listed from higher to lower. Siblings separated by `|` are "'independent' in the same layer" and "are not allowed to import from each other."
- Independence: "They do this by checking that there are no imports in any direction between the modules, even indirectly."
- Forbidden: "Forbidden contracts check that one set of modules is not imported by another set of modules." "External packages may also be forbidden." Forbidden modules "may include root level external packages (i.e. `django`, but not `django.db.models`)", and the top-level option `include_external_packages` must be true.
- The documentation names six contract types (forbidden, protected, layers, independence, private modules, acyclic siblings). None expresses "may import only the standard library".
- Configuration lives in `pyproject.toml` under `[tool.importlinter]` and `[[tool.importlinter.contracts]]`. PyPI: `import-linter` 2.17.

**Consequence for this ticket.** The rule "`domain` imports only the standard library" and the rule "Only the adapter that wraps a library imports it" are written as forbidden contracts that name each third-party package. The list is kept by hand, so:
- each later ticket that adds a dependency adds its package to the contracts in the same pull request;
- a test in this ticket checks the list is complete: for every dependency declared in `pyproject.toml`, each of its importable top-level packages is forbidden to `cloudnova.domain` and `cloudnova.application`.
- Not covered by a deny-list: a package that is installed only because another package needs it. That gap is reported to the owner with this ticket's results.

Modules not named in the layers contract (`cloudnova.__main__`, `cloudnova.settings`, `cloudnova.wiring`) are not constrained by it, which is how the composition root is exempt.

### Postgres image (docker-library documentation), for the compose volume

- "the `PGDATA` environment variable of the image was changed to be version specific in PostgreSQL 18 and above"
- "The defined `VOLUME` was changed in 18 and above to `/var/lib/postgresql`." "Mounts and volumes should be targeted at the updated location."
- `POSTGRES_PASSWORD`: "This environment variable sets the superuser password for PostgreSQL." `POSTGRES_USER`: "This variable will create the specified user with superuser power and a database with the same name."
- The page gives no health-check guidance. The health check uses `pg_isready`, which ships with PostgreSQL.

So the `db` volume is mounted at `/var/lib/postgresql`, not `/var/lib/postgresql/data`.

### uv guides, for CI and the Dockerfile

- GitHub Actions guide, as shown today: `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`; `astral-sh/setup-uv@c771a70e6277c0a99b617c7a806ffedaca235ff9 # v9.0.0` with `enable-cache: true` and `version: "0.13.12"` ("It is considered best practice to pin to a specific uv version."); `uv python install`, which "will respect the Python version pinned in the project"; `uv sync --locked`.
- Docker guide: `COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /uvx /bin/`; a first `uv sync --frozen --no-install-project` with the lock file bound in, then `uv sync --locked` after the project is copied; `ENV UV_COMPILE_BYTECODE=1`, `ENV UV_LINK_MODE=copy`, `ENV UV_NO_DEV=1`; `ENV PATH="/app/.venv/bin:$PATH"`; "It is best practice to add `.venv` to a .dockerignore file".
- All three images exist today: `pgvector/pgvector:0.8.7-pg19-trixie`, `python:3.14-slim-trixie`, `ghcr.io/astral-sh/uv:0.13.12`.
- PyPI today: `ruff` 0.17.6, `mypy` 2.4.1, `pytest` 9.2.0.

### Note for the test writer: this ticket has no project file yet

`pyproject.toml` is production scope, so it does not exist while the tests are written, and `./dev.sh test` cannot run until the implementer adds it. For this ticket only, the test writer writes the tests, states for each one the reason it will fail today (the package, module, file or setting it needs does not exist), and does not run the four checks. The coordinator runs the full checks once the implementer has finished, as the loop requires.

---

**Comment 3 of 7 · The-Pied-Piper · 2026-12-03 20:19 UTC**

## Owner's correction to Q6 (2026-12-03): no dotenv

The owner's reply in the coordinator session, verbatim:

> sorry my compose I thought you meant composition root. forget about dotenv. use the docker compose file as you suggested

**This replaces the Q6 row of the answers table above and the python-dotenv section of the notes above.** Q6 is decided as first recommended in the ticket body:

- The settings are a frozen dataclass from the standard library, built by one function from a plain mapping of names to text. No settings library.
- The application does not read `.env` itself and has no `dotenv` dependency. Compose passes `.env` to the container with `env_file`. Outside compose the user exports the variables or runs `uv run --env-file .env`.
- `__main__.py` is the only place that touches `os.environ`.

Withdrawn with it: points 1, 3 and 5 of "How the coordinator reads the owner's answer to Q6" (the `load_dotenv()` call, the `dotenv` import contract, and `PYTHON_DOTENV_DISABLED` in tests). No test loads a `.env` file, and none sets `PYTHON_DOTENV_DISABLED`.

Still standing, as the coordinator's reading for the owner to correct: a setting whose value is empty counts as not set, because `.env.example` lists `ANTHROPIC_API_KEY=` with nothing after it and compose passes that through as empty text.

The project now has no third-party runtime dependency in this ticket. The test that checks the forbidden-package list is complete still applies, over whatever `pyproject.toml` declares.

---

**Comment 4 of 7 · The-Pied-Piper · 2026-12-03 20:20 UTC**

## Test writer's report: names and assumptions recorded before the implementer starts (2026-12-03)

The tests for this ticket are written (seven files under `tests/`, model: Sonnet 5.5). As the note above allows, they were not run: there is no project file yet. They are not committed until the implementer has finished and the four checks pass.

**Names the test writer chose, which the implementation must use**
- `cloudnova.settings`: `Settings` (a frozen dataclass), `SettingsError`, and `settings_from_mapping(env: Mapping[str, str]) -> Settings`.
- `Settings` fields: `anthropic_api_key: str | None`, `claude_model: str`, `database_url: str`, `invoice_csv_path: Path`, `search_top_k: int`, `max_tool_rounds: int`.
- `cloudnova.adapter.cli`: `build_parser() -> argparse.ArgumentParser`, with the program name `cloudnova`, so usage begins `usage: cloudnova`.

**Assumptions the ticket did not settle, as the tests pin them**
1. The message for an invalid `SEARCH_TOP_K` or `MAX_TOOL_ROUNDS` names the setting and contains the words "whole number" and "1 or more". Rejected values include `abc`, `0`, `-1`, `1.5` and a blank made of spaces; `1` is accepted.
2. Settings are checked before the command line is parsed, so `--help` with `SEARCH_TOP_K=abc` exits 2, not 0 (Q7: "before any command runs").
3. Import contracts: one layers contract in the order `cloudnova.adapter`, `cloudnova.application`, `cloudnova.domain`; one independence contract that lists `cloudnova.adapter.cli` for now, to which each later ticket adds its adapter; `__main__`, `cloudnova.settings` and `cloudnova.wiring` appear in no contract. If import-linter does not accept an independence contract with a single module, the implementer reports it and the test is left failing, as the process requires.
4. The completeness test covers the runtime dependencies in `[project].dependencies`, not the development tools.
5. Ruff: `target-version = "py314"`; the banned-API rule is switched off for `src/cloudnova/__main__.py` and for no other path.
6. The workflow, Dockerfile and compose tests match exact text: the pinned action SHAs and uv version, `run: ./dev.sh check`, `FROM python:3.14-slim-trixie`, the uv `COPY --from` line, `ENTRYPOINT ["python", "-m", "cloudnova"]`, a non-root `USER`, the Postgres image tag, `pg_isready`, the `127.0.0.1:` port, a volume ending `:/var/lib/postgresql`, `condition: service_healthy`, `env_file`, and a `- ./data:<path>:ro` mount.
7. `python -m cloudnova` and the tests find the package through the installed project (`uv sync`), with no `PYTHONPATH`; there are no `__init__.py` files under `tests/`.
8. The spec's breakdown table shows `#1` to `#8` in its last column.

**Left to the ticket's manual acceptance runs, done by the coordinator:** the CI result, the database's health and `CREATE EXTENSION vector`, the read-only mount, the four throwaway-import lint failures, and the `docker compose run` outputs.

---

**Comment 5 of 7 · The-Pied-Piper · 2026-12-03 20:26 UTC**

## Implementer's report, the coordinator's changes, and checks before review (2026-12-03)

Head sent to reviewers: `9ab50fb13606e9b06b7f2e8448827dae9a7b519c` on branch `1-project-skeleton`.

**Implementer (Sonnet 5.5).** Added the project files, the package skeleton, the settings, the composition root, the Dockerfile, the compose file and the workflow, and filled in the spec's "Ticket" column. It changed nothing under `tests/` (checksums verified). Its choices beyond the ticket and tests:
- Build backend `uv_build`, required as `>=0.9,<0.13`; `requires-python = ">=3.14,<3.15"`.
- The two secret fields of `Settings` are left out of its printed form.
- `SettingsError` is a `ValueError`; its message is `<NAME> must be a whole number of 1 or more` and never includes the value.
- `wiring.run(settings, argv)` parses the arguments and, as no command exists yet, prints the usage to standard error and returns 2.
- `.dockerignore` also excludes `data`, `tests`, `.git`, `.github`, `.claude` and tool caches. Compose mounts `./data:/app/data:ro`; the database volume is `db-data:/var/lib/postgresql`.
- The independence contract with the single module `cloudnova.adapter.cli` is accepted by import-linter.

**Deviation it reported: a wrong test.** `test_spec_breakdown_names_each_ticket` matched every spec line beginning `| N |`, and three tables in the spec have such rows, so it could never pass. It was left failing and reported, as the process requires.

**Changes the coordinator made**
1. Fixed that test to look only inside the "Breakdown into tickets" section. Its assertions are unchanged.
2. The implementer had switched off three lint rules for `tests/**` because the tests tripped them. The coordinator removed that exemption and fixed the five findings in the tests instead (one `dict.fromkeys`, two nested `if`s merged, two automatic fixes). No assertion changed.
3. Added a third import contract, "The domain and the application import no third-party package" (type `forbidden`), naming the packages installed today. Without it the fourth rule of the acceptance criterion could not fail, because the project has no runtime dependency yet. Later tickets add their libraries to it.

**`./dev.sh check` on this head:** lint, format, types and tests all pass (60 tests).

**Acceptance: each import rule fails with a throwaway import** (nothing committed):
- Domain imports application → `Adapters use the application, the application uses the domain BROKEN`: "cloudnova.domain is not allowed to import cloudnova.application".
- Application imports an adapter → the same contract: "cloudnova.application is not allowed to import cloudnova.adapter".
- One adapter imports another (a throwaway second adapter) → `Adapters do not import each other BROKEN`: "cloudnova.adapter.other is not allowed to import cloudnova.adapter.cli".
- Domain imports a third-party package (`pytest`) → `The domain and the application import no third-party package BROKEN`: "cloudnova.domain is not allowed to import pytest".
Each run of `./dev.sh lint` exited 1.

**Acceptance: the database.** `docker compose up -d db` reached `healthy`. In it, `CREATE EXTENSION vector;` succeeded and `SELECT extname, extversion FROM pg_extension` returned `vector | 0.8.7`. Server version 19.0. The port is published as `127.0.0.1:5432`.

**Acceptance: the app image.** `docker compose build app` succeeded. The image holds `pyproject.toml`, `src` and `uv.lock` under `/app` and no `data` folder. The `--help`, no-command and read-only-mount runs are still to be done and will be posted here: Docker Desktop refused to mount a folder under `/tmp`, where the worktree was, so the worktree has been moved under the home folder.

**Not yet done:** the CI run, which needs the pull request.

---

**Comment 6 of 7 · The-Pied-Piper · 2026-12-03 20:27 UTC**

## Acceptance: the app image, run on head `9ab50fb` (2026-12-03)

Run by the coordinator with `.env` copied from `.env.example`.

**Worked example**

`docker compose run --rm app --help` printed this to standard output and exited 0:

```
usage: cloudnova [-h]

options:
  -h, --help  show this help message and exit
```

`docker compose run --rm app` printed nothing to standard output, printed `usage: cloudnova [-h]` to standard error, and exited 2.

**The export and the mount.** Inside the container, as user `app` on Python 3.14.10: `data/` holds `cloudnova_invoices.csv`, its first line is the 19-column header, and `touch data/x` fails with "Read-only file system". The image run on its own, without compose, has `pyproject.toml`, `src` and `uv.lock` under `/app` and no `data` folder.

The containers, the volume and the image from these runs have been removed.

---

**Comment 7 of 7 · The-Pied-Piper · 2026-12-03 20:28 UTC**

## Review results on head `9ab50fb13606e9b06b7f2e8448827dae9a7b519c` (2026-12-03)

Both reviewers (Sonnet 5.5) cleared this head. Their reports are posted in full, unedited, on pull request #9.

- **Correctness:** approve with nits; no blocking or major finding. It re-ran `./dev.sh check` (60 tests pass) and probed the entry point, the settings errors, the banned-API lint rule and the import contracts.
- **Architecture:** conforms with nits; no spec decision contradicted and no open question guessed.
- **CI:** `check (py3.14)` passed on this head.

**Findings, and what was done with each.** All were marked non-blocking by the reviewer who raised them. None is applied in this pull request; they are carried by https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/10, because each is either the owner's choice or changes behaviour this ticket pinned:
1. The domain's "standard library only" rule is a hand-kept list; packages installed only as another package's dependency are not covered (both reviewers; already noted above).
2. Nothing stops the layers importing the composition root's modules; importing `settings` is not caught (architecture).
3. The build backend range `uv_build>=0.9,<0.13` does not include the pinned uv 0.13.12, though CI and the Docker build pass (both).
4. Count settings accept `1_0`, `+7`, padded spaces and non-ASCII digits (correctness).
5. A setting made only of spaces counts as set (correctness).
6. The sub-agent model choice (Q13) is recorded only on this ticket, not in `.claude/` (architecture).

Also noted for the owner's README: `docker compose run app` fails if `.env` does not exist, which matches the spec's setup step.

**The coordinator's reading that an empty setting counts as not set** was implemented and neither reviewer objected; it remains the coordinator's reading until the owner confirms it.
