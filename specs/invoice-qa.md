# CloudNova invoice Q&A

Owner: Umar · Status: decided · Date: 2026-12-03

This is the feature spec. It decides what to build and how it splits into tickets. Each ticket (see `process.md`, "Ticket layout") then carries only its own slice and links back here.

Sources read for this spec: `docs/Take-Home_ FDE (Data, ML & AI).md.docx` ("the brief"), `docs/context.md` ("the briefing"; the brief calls it `BUSINESS_CONTEXT.md`), and a profile of `data/cloudnova_invoices.csv` run on 2026-12-03. Figures marked "profiled" come from that profile.

## Goal
A finance lead can ask a plain-English question about CloudNova's invoices from the command line and get an answer that applies the business rules and names the invoices it came from. Today the ledger is a dirty export that cannot be summed or trusted as it stands.

## Source requirements
What the brief asked for, quoted from the original, and where it is met.

| # | Requirement (quoted) | Source | Met by |
|---|---|---|---|
| 1 | "Ingest + chunk + embed the data into a vector store (Chroma, FAISS, LanceDB, pgvector — your call; local is fine)." | Brief, Track A | Behaviour: ingest; ticket 3 |
| 2 | "A question-answering interface: CLI or a thin API endpoint (POST /ask). No frontend required." | Brief, Track A | Behaviour: ask; ticket 4 |
| 3 | "Answers must cite which rows/records they came from." | Brief, Track A | Rules: citations; ticket 4 |
| 4 | "It should handle at least a few of the stakeholder questions in BUSINESS_CONTEXT.md — including ones that require applying business rules (e.g. only paid invoices count as revenue), not just semantic lookup." | Brief, Track A | Search tool, ticket 4; calculation tools, ticket 5 |
| 5 | "Tell us honestly where pure RAG struggles with the aggregation-style questions." | Brief, Track A | Known limitations; Evaluation case 7, ticket 6; ticket 8 |
| 6 | "Use a framework if you like (LangChain, LlamaIndex, DSPy) or roll it by hand — justify the choice in the README." | Brief, Track A | Decisions; ticket 8 |
| 7 | "Either track should be runnable from a single command after setup (python -m app, etc.)." | Brief, "Pick one track" | Run and configuration; ticket 1 (entry point, image, compose) and ticket 4 (`ask` command) |
| 8 | "README.md with: What it does and how to run it (setup + the single demo command). The spec you wrote (inline or linked in /specs). Key design decisions and trade-offs, and what you'd do with another day. Known limitations and failure modes" | Brief, deliverable 1 | Ticket 8 |
| 9 | ".claude/ directory (or CLAUDE.md, .cursorrules, copilot-instructions.md — whatever your tool uses) showing how you configured and steered the AI." and "If your tool keeps a prompt/session log, include a trimmed version under /docs." | Brief, deliverable 2 | `.claude/` committed in ticket 1; session log committed in ticket 8 |
| 10 | "A system architecture diagram committed to the repo (/docs/architecture.*)." and "It must reflect what you actually built — data flow from raw input → processing → store → query/answer." | Brief, deliverable 3 | Architecture; ticket 8 |
| 11 | "/specs — the spec(s) that drove the build (schema spec, eval spec, API contract — whatever applies to your track)." | Brief, deliverable 4 | This file, in `/specs`, and the tickets that drove each slice, exported to `specs/tickets/`; export and README link in ticket 8 |
| 12 | "An eval harness (/evals or tests/) — a runnable script with a small set of cases and a way to see pass/fail. Even 5 cases is enough; seed them from the stakeholder questions in BUSINESS_CONTEXT.md. Include one case you expect to fail and say why." | Brief, deliverable 5 | Evaluation; ticket 6 |
| 13 | "One "production hardening" touch — e.g. a Dockerfile, a CI check (GitHub Action running the evals), input validation/guardrails, caching, or a cost/latency measurement. Pick one; don't gold-plate." | Brief, deliverable 6 (bonus) | Dockerfile and compose, ticket 1 |
| 14 | "Don't commit secrets. Use .env + .env.example. If an API key is required to run, say so in the README." | Brief, ground rules | Run and configuration; tickets 1 and 8 |
| 15 | "Include a git history that reflects the real build — small honest commits are better than one giant "initial commit."" | Brief, submission | Every ticket: one PR each, squash-merged |

## Scope
**In:**
- Cleaning the invoice export into typed records by the rules in "Data contract".
- Storing the cleaned records and one embedding per invoice in Postgres with pgvector.
- A command-line interface with three commands: `ingest`, `ask`, `eval`.
- An agent that answers a question by calling tools: a semantic search tool, and three generic calculation tools (sum, count, average) that work over all stored invoices and the accounts derived from them.
- Citations on every answer.
- An eval harness with the cases in "Evaluation".
- Docker Compose to run everything locally; README, architecture diagram and trimmed session log.

**Out (non-goals):**
- A web UI or HTTP API. The brief asks for "CLI or a thin API endpoint"; this build is CLI only.
- Tools written for one specific question. The calculation tools are generic.
- A tool that does a two-step calculation in one call, where one result feeds another, such as "average revenue per account, by region". No tool takes another tool's output; the model has to combine the results of separate calls itself.
- Free-form queries written by the model, such as SQL.
- A second model provider or a second embedding provider. The ports allow one; none is built.
- Multi-turn conversation. Each `ask` is one question and one answer.
- Cloud deployment, authentication, and incremental or scheduled ingest.

## Behaviour

### Ingest
1. The user runs `ingest`.
2. The system reads every row of the export through the invoice source port, exactly as it appears.
3. The core cleans each row by the data contract, removes duplicates, and derives the USD amount, the recognised revenue amount and MRR.
4. The core renders each cleaned invoice as one short sentence and gets one embedding per invoice through the embedder port.
5. The store replaces its whole contents with the cleaned invoices, their embeddings and the rejected rows, in one transaction.
6. The system prints a summary: rows read, duplicates removed, conflicts resolved, rows rejected (with reasons), invoices stored.

Ingest is repeatable: running it twice leaves the same contents as running it once.

Example (counts profiled): 5,125 rows read, 5,000 distinct `invoice_id` values, 16 status conflicts resolved, 5,000 invoices stored. No row in the current file is expected to be rejected.

### Ask
1. The user runs `ask "<question>"`.
2. The application starts a conversation through the language model port, giving it the instructions, the question and the tool list.
3. The model either answers or asks for one or more tools. The application runs each requested tool and sends all the results back together. This repeats until the model answers or the round limit is reached.
4. The system prints the answer, then the citations. For each tool that was called: the request it was given, how many invoices it used, and the first 10 of their invoice IDs with a note of how many more there are. `ask --all-citations` prints every ID.

Example with search: `ask "Was Initech Corp's most recent invoice paid?"` → the model calls the search tool with that account name; the output states what it found and lists the invoice IDs search returned. Example with the calculation tools: `ask "How much have we given back in refunds?"` → the model calls the sum tool on the USD amount where status is `refunded`; the output states the total, the request the tool was given, the invoice count and the invoice IDs.

### Eval
1. The user runs `eval`.
2. For each case the harness obtains a result and compares it with the expected result.
3. The system prints one line per case (pass, fail, or expected-fail) and a total, and exits non-zero if any case differs from its expectation.

`eval` has two modes. "Full" mode asks each question in English through the model and needs a key. "Tools" mode calls the calculation tools directly with a fixed request per case and needs no key.

## Rules and edge cases
- **Recognised revenue.** Source: "only invoices whose status normalizes to **`paid`**. `pending`/`failed`/`void` are **not** revenue. `refunded` rows carry a **negative** amount and should net against revenue." (briefing, "Pricing & revenue rules"). Recognised revenue is the sum of USD amounts over `paid` and `refunded` invoices. Each invoice stores this as its recognised amount (see "Derived values"), so the rule lives in code and not in how the model chooses rows.
- **Period.** An invoice belongs to the calendar year of its `invoice_date`. An annual invoice counts in full in that year; it is not spread over months. The briefing does not address spreading; this is an assumption.
- **MRR.** Source: "`list_price[plan] × seats × (1 − discount_pct/100)`, in USD. (Annual invoices still map to the same underlying MRR — don't double-count the annual lump sum.)" (briefing). MRR never uses the invoice amount or an FX rate.
- **Annual billing.** Source: "Annual invoices bill 10 months, not 12" (briefing).
- **Account state.** An account is an `account_name`. Its current state is its most recent invoice by `invoice_date`, whatever that invoice's status. If that invoice is flagged churned, the account has churned and its MRR is 0; otherwise its plan and MRR are that invoice's. Its region and CSAT are those on that invoice; if that invoice has no CSAT, the account has none and is not flagged as low. Profiled: no account has two invoices on its most recent date. The briefing does not define this; it is the owner's rule.
- **Dates.** Source dates carry no time and no zone (profiled: none of the 10,250 date values has one). They are stored as given and assumed to be UTC calendar dates. This is an assumption, not something the data can confirm.
- **Citations.** Every tool result carries all the invoice IDs it used. The output prints the first 10 per tool call by default and all of them with `--all-citations`; the request line and the count are always printed. An answer produced without any tool call is printed with a warning that no records were consulted.
- **Round limit.** The tool loop stops after a configured number of rounds and reports that it could not finish.
- **Tool failure.** An unknown tool name, invalid tool input or an error inside a tool is returned to the model as an error result. It does not crash the command.
- **Empty store.** `ask` and `eval` on an empty store stop with a message telling the user to run `ingest`.
- **Missing key.** `ask` and full-mode `eval` without a Claude key stop at start-up with a message naming the setting. `ingest` and tools-mode `eval` run without one.
- **Model unavailable or refusing.** The adapter maps provider errors and refusals to application errors; the CLI prints a plain message and exits non-zero.
- **Database unreachable.** Any command stops with a message naming the setting and the host it tried.
- **Bad rows.** A row that cannot be cleaned is rejected with a reason, stored in the rejects table and counted in the ingest summary. It is never dropped silently.

## Data contract
One row per column of the export. "Briefing" means `docs/context.md`. Raw forms are those profiled in the file.

| Field | Raw form (as it arrives) | Clean type | Rule | Source line |
|---|---|---|---|---|
| `invoice_id` | `INV-104380` | text, unique after dedup | Kept as given; the dedup key. | "Unique-ish invoice key (duplicated in the dirty near-dupes)." |
| `account_id` | `ACC-8389` | text | Kept as given. Not used to identify an account; see "Known limitations". | "The customer account." |
| `account_name` | `Initech Corp` | text | Trimmed. This is the account identifier. | "The customer account." |
| `contact_email` | `billing@initech.com`, `billing_at_massive.com`, blank | text or null | `_at_` → `@`; blank → null. | "a few have `_at_` instead of `@`" |
| `region` | `NA`, `EMEA`, `APAC`, `LATAM` | one of the four | Any other value → reject. | "NA / EMEA / APAC / LATAM." |
| `industry` | `Retail`, blank | text or null | Blank → null. | "Account's industry (may be null)." |
| `plan` | `Starter`, `starter`, ` Starter `, `STARTER`, `Start`, `Tier 1`; `Pro`, `pro`, `PRO`, `Pro `, `Professional`, `Tier 2`; `Enterprise`, `enterprise`, `enterprise `, `Enterprise `, `ENT`, `Tier 3` | `starter` / `pro` / `enterprise` | Trim, ignore case, map as grouped. Any other value → reject. | "(`Pro`/`pro`/`PRO`/`Professional`/`Tier 2`)". `Tier 1`, `Tier 3`, `Start` and `ENT` are not in the briefing; see the note below the table. |
| `billing_cycle` | `monthly`, `Monthly`; `annual`, `Annual`, `annually`, `yearly` | `monthly` / `annual` | Ignore case, map as grouped. | "`billing_cycle` mixes `annual`/`Annual`/`annually`/`yearly`." |
| `seats` | `100` | whole number > 0 | Not a positive whole number → reject. | "Licensed seats on the invoice." |
| `currency` | `USD`, `EUR`, `GBP` | one of the three | Any other value → reject. | "USD / EUR / GBP — invoice is in this currency." |
| `amount` | `52920.00`, `"$4,900.00"`, `31432`, `"4,165.00 USD"`, `€529.20`, `"$-4,900.00"` | `Decimal`, 2 places, in the invoice currency | Remove currency symbol or code and thousands separators; add `.00` when cents are missing; keep the sign. A symbol or code that disagrees with `currency` → reject (profiled: none disagree). | "some are clean floats, others are `"$4,900.00"`, `"31432"` (missing cents), or `"1,200.00 EUR"`. Refunds are negative." |
| `discount_pct` | `0`, `10`, `15`, `20`, `25` | `Decimal`, 0–100 | Outside 0–100 → reject. | "Percentage discount applied." |
| `status` | 25 spellings | `paid` / `pending` / `failed` / `refunded` / `void` | Ignore case, map by the briefing's table. Any other value → reject (profiled: every value maps). | "Status meanings (after you normalize them)" table |
| `payment_method` | `credit_card`, `Credit Card`; `ACH`, `ach`; `wire`, `Wire Transfer`; `invoice`; blank | `credit_card` / `ach` / `wire` / `invoice` or null | Ignore case, map as grouped; blank → null. | "credit_card / ACH / wire / invoice (dirty; may be blank)." |
| `signup_date` | five formats, see below | `date` | See "Date formats". | "Mixed date formats" |
| `invoice_date` | five formats, see below | `date` | See "Date formats". | "Mixed date formats" |
| `churned` | `true`, `TRUE`, `Yes`, `1`, `Y`; `false`, `FALSE`, `No`, `0`, `N` | boolean | Map as grouped. Any other value → reject. | "`churned` shows up as `true/TRUE/Yes/1/Y` and `false/FALSE/No/0/N`." |
| `csat_score` | `1`–`5`, blank | whole number 1–5 or null | Blank → null. | "Latest CSAT 1–5 (may be null)." |
| `support_tickets` | `0`, `3` | whole number ≥ 0 | Negative or not a number → reject. | "Tickets opened by the account." |

**Undocumented plan values.** `Tier 1`, `Tier 3`, `Start` and `ENT` are mapped to Starter, Enterprise, Starter and Enterprise by analogy with the briefing's `Tier 2` → Pro. Profiled check: with that mapping, every one of the 5,125 amounts equals list price × seats × months billed × (1 − discount) × the currency's rate, to within one unit.

**Date formats.**

| Raw form | Example | Read as | Basis |
|---|---|---|---|
| `YYYY-MM-DD` | `2024-01-05` | year-month-day | Unambiguous. |
| `YYYY/MM/DD` | `2024/01/05` | year-month-day | Unambiguous. |
| `Mon D YYYY` | `Jan 5 2024` | month name, day, year | Unambiguous. |
| `NN/NN/YYYY` | `01/05/2024` | month/day/year | Profiled: of 2,579 such dates, none has a first part above 12 and 1,532 have a second part above 12. |
| `NN-NN-YYYY` | `05-01-2024` | day-month-year | Briefing: "genuinely ambiguous (day-vs-month). Decide and document your parsing rule." Profiled: of 532 such dates, 313 can only be day-first and none can only be month-first; reading the 207 ambiguous ones month-first puts 16 invoices before their account's signup date, and day-first puts none. |

A date that matches none of these, or is not a real calendar date, → reject.

**Duplicates.** Source: "there are full-duplicate rows **and** near-duplicates (same `invoice_id`, different `status`/`amount`) from the systems disagreeing. Decide which record wins and document the rule." Profiled:
- 82 rows are exact copies of another row. They are dropped.
- 43 `invoice_id` values have two versions. In every case the only differing column is `status`; no amount differs.
- In 27 of the 43, both statuses normalise to the same value, so the versions become identical and one is dropped.
- In 16 of the 43, the statuses normalise differently. In every one, one version is `paid` and the other is not: paid/pending 7, paid/void 5, paid/refunded 2, paid/failed 2. The non-paid version wins. The export has no column saying which record is newer (both versions carry the same invoice date), so disputed money is not recognised as revenue. For the two paid/refunded invoices this agrees with the amounts, which are negative. Ingest lists the 16 invoice IDs in its summary.

**Rejected records.** Written to a rejects table with the row number, the raw values and the reason, and counted in the ingest summary.

**Derived values.**
- `amount_usd`: the amount divided by its currency's reference rate. The briefing gives "`EUR→USD 1.08`, `GBP→USD 1.27` (fine to treat as fixed for this exercise)" and calls them the rates "used to generate the data". Profiled: every amount in the file equals its USD list value multiplied by the rate, so dividing recovers the USD value. A EUR invoice of €52,920.00 becomes $49,000.00. USD amounts are divided by 1.
- `mrr_usd`: "`list_price[plan] × seats × (1 − discount_pct/100)`, in USD", with "Starter `$49`, Pro `$99`, Enterprise `$299` (USD)" per seat per month.
- `recognised_usd`: `amount_usd` when the status is `paid` or `refunded`, otherwise 0. Summing it over any set of invoices gives that set's recognised revenue.

The list prices and FX rates are `Decimal` constants in one domain module, each copied as printed in the briefing. They are business rules, not settings, and are not read from the environment.

**Accounts.** One record per `account_name`, derived from the cleaned invoices by the "Account state" rule. It is computed in the domain when needed and not stored separately.

| Field | Type | Rule |
|---|---|---|
| `account_name` | text | The account identifier. |
| `plan` | `starter` / `pro` / `enterprise` | Plan on the most recent invoice. |
| `region` | one of the four | Region on the most recent invoice. |
| `churned` | boolean | Churn flag on the most recent invoice. |
| `mrr_usd` | `Decimal` | 0 when churned, otherwise the MRR of the most recent invoice. |
| `csat_score` | 1–5 or null | CSAT on the most recent invoice. If that invoice has none, the account has none; an older score is not used. |
| `latest_invoice_id` | text | The invoice the record was taken from, used for citations. |

## Architecture: ports and adapters
The domain holds the invoice types, the cleaning rules, the account-state rule and the calculations as pure code. The application layer holds the three use cases (ingest, ask, evaluate), the tool definitions, the tool loop and the port interfaces. Everything outside the process is reached through a port, and each adapter is a thin call into one library.

```
src/cloudnova/
  __main__.py     composition root: reads settings, builds adapters, starts the CLI
  domain/         invoice types, cleaning, reference data, account state, calculations
  application/    ports, use cases, tools, tool loop
  adapter/
    cli/  claude/  embedder/  csv_source/  postgres/
tests/  evals/  scripts/  docs/
```

| Port | Direction | Contract, in the core's own types | Adapter | Test fake | Must not cross the port |
|---|---|---|---|---|---|
| Command line | driving | Calls the three use cases directly with plain values (a question string, an eval mode). No separate interface. | `adapter/cli` | Tests call the use cases directly. | Argument-parser objects, exit codes, printing. |
| Invoice source | driven | Yields raw rows: a row number and the 19 column values as text, unmodified. | `adapter/csv_source`, Python's `csv` module | In-memory list of raw rows. | File paths and handles, CSV dialect, any cleaning. |
| Embedder | driven | Embed a list of document texts; embed one query text; report the vector size. Vectors are plain sequences of floats. | `adapter/embedder`, `fastembed` | Deterministic vectors derived from the text. | Model names, array library types, the query instruction prefix (the adapter adds it). |
| Invoice store | driven | Replace all contents with cleaned invoices, their vectors and the rejects; return all cleaned invoices; return the nearest invoices to a vector, optionally restricted to one account name, with the number of invoices that matched; return one invoice by ID. | `adapter/postgres`, Postgres driver and pgvector | In-memory store. | SQL, connections, cursors, driver and pgvector types. |
| Language model | driven | Start a conversation from instructions, a question and a tool list; send tool results; each step returns either a final answer or a list of tool-call requests. Tools are a name, a description, an input schema and a function. | `adapter/claude`, Anthropic SDK | Scripted sequence of steps. | SDK message and block types, thinking blocks, model IDs, the API key, provider stop reasons and error classes. |

- **Dependency rule.** `adapter` may import `application` and `domain`; `application` may import `domain`; `domain` imports only the standard library. Adapters do not import each other. Only the adapter that wraps a library imports it.
- **Enforcement.** An import linter checks the dependency rule as part of `./dev.sh lint`, and so in CI. The composition root and its helper modules are the only code exempt, because they must import every adapter.
- **Wiring.** `__main__.py` is the composition root. It reads the environment into one typed settings object and passes values into each adapter's constructor. No adapter and no core code reads the environment.
- **Tool loop.** Lives in the application layer, written once for every provider. The model port carries only the standard types above. Provider state that must be replayed between steps (for Claude, the raw message history including thinking blocks) stays inside the adapter for the life of one conversation.
- **Calculations.** Done in the domain over cleaned invoices loaded from the store. At 5,000 rows this needs no SQL aggregation and keeps the business rules in pure, unit-tested code.
- **Tool interface.** Tools have no port: they are application code, not something outside the process. The application layer defines one tool interface (a name, a description, an input schema and a function), and the tool loop depends only on it. Each calculation is a pure function in the domain; its tool wraps it and reads data through the store and embedder ports. Only a tool's name, description and schema cross the language model port; the function runs on our side.
- **Tool injection.** The composition root builds the list of tools, giving each the ports it needs, and passes the list into the `ask` use case through its constructor, as it does the model. Adding a tool is three steps, none touching the loop or the Claude adapter: write the calculation in the domain, wrap it as a tool, add it to the list. There is no registry and no run-time discovery.
- **Search tool.** The semantic search tool is built with the tool wiring. It takes the query text and the number of results the model wants, capped by `SEARCH_TOP_K`; it embeds the text and returns that many nearest invoices. A request above the cap is cut to the cap and the result says so. It also takes an optional account name, which the model decides whether to supply. When given, only that account's invoices are searched; matching ignores case; the result states how many invoices the account has and how many are shown; and a name that matches no account returns the account names containing that text.
- **Calculation tools.** Three generic tools, `sum`, `count` and `average`, sharing one implementation. The model does not pass numbers; it describes the calculation and the code runs it over every matching record. Each takes: the records to use (invoices or accounts); for `sum` and `average`, the field (`amount_usd`, `recognised_usd`, `mrr_usd` or `seats`); optional exact filters; an optional column to group by; and an optional "top N" that keeps the N largest groups. Invoice filters: status (one or more), invoice year, region, plan, billing cycle, currency, payment method, account name (one or more). Account filters: account name (one or more), region, plan, churned, low CSAT (a score of 2 or less; an account with no score is not low). A grouped result states how many groups there are. Each returns the result, the request it was given, the number of records used and the invoice IDs behind them; `count` with a filter also returns the share of all records that matched. An unknown field, filter or value is returned to the model as an error naming the valid choices.
- **No chaining.** The model may call several tools in a row and combine a few results itself, such as dividing one total by another. No tool takes another tool's output.
- **Storage.** One table of cleaned invoices holding the typed columns, the raw values and the embedding; one table of rejects. Source (pgvector README, read 2026-12-03): "By default, pgvector performs exact nearest neighbor search, which provides perfect recall." No vector index is added. Cosine distance (`<=>`) is used for search.
- **Embedding model.** `BAAI/bge-small-en-v1.5` through `fastembed`, run in-process. Source (fastembed supported-models list, read 2026-12-03): 384 dimensions, 0.067 GB, MIT licence. The model card recommends prefixing queries, not documents, with "Represent this sentence for searching relevant passages:". The model files are downloaded when the image is built. Measured 2026-12-03 on the owner's 8-core laptop with the library's default settings: 5,000 invoice sentences embedded in 147 seconds (about 34 a second). That is accepted as a one-off cost of ingest. The adapter uses the default settings and does not turn on the library's parallel option, which made the same machine unresponsive when tried.
- **No framework.** See "Decisions".
- **Constraints.** Python 3.14 (profiled 2026-12-03: every planned library publishes a 3.14 build; `onnxruntime`, which `fastembed` runs on, has none for 3.15). Money is `Decimal`. The Claude key is never logged or printed.
- **Claude adapter.** Written against the Anthropic SDK documentation as read when its ticket starts, including how refusals and tool calls are represented. Nothing about the SDK is specified here from memory.
- **Diagram.** `docs/architecture.md` (Mermaid), showing the same ports and adapters as the table and the flow raw CSV → cleaning → store → tools → answer.

## Run and configuration
- **Setup.** Copy `.env.example` to `.env` and add a Claude key; `docker compose up -d db`; `docker compose run --rm app ingest`.
- **Single command.** `docker compose run --rm app ask "<question>"`. Inside the container this is `python -m cloudnova ask "<question>"`.
- **CI.** One GitHub Actions workflow runs `./dev.sh check` on every pull request to `main` and on every push to `main`. Its job must report under the exact name `check (py3.14)`. The `main` ruleset requires a passing check with that name, so a job named anything else means no pull request can merge, the one that adds the workflow included. Later CI steps, such as tools-mode `eval`, are added to the same job so the name does not change.
- **Services.**
  - `db`: Postgres with the pgvector extension, with a health check the app waits on. Image name and tag: to be confirmed from the pgvector README's Docker section when ticket 1 starts.
  - `app`: this project's image, built from the repo's Dockerfile with the embedding model included. The repo's `data/` folder is mounted read-only into the container, so the export is read from the checkout and is not copied into the image.

| Setting | Meaning | Default | Secret? |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | The user's Claude key. Needed by `ask` and full-mode `eval` only. | none, required for those commands | yes |
| `CLAUDE_MODEL` | Model the Claude adapter calls. | `claude-sonnet-5-5` | no |
| `DATABASE_URL` | Postgres connection string. | the compose `db` service | yes |
| `INVOICE_CSV_PATH` | Path to the export. | `data/cloudnova_invoices.csv` | no |
| `EVAL_CASES_PATH` | Path to the eval cases file, read by `eval`. | `evals/cases.toml` | no |
| `SEARCH_TOP_K` | The most invoices one search may return. The model asks for the number it wants, up to this cap. | 200 | no |
| `MAX_TOOL_ROUNDS` | Round limit for the tool loop. | 8 | no |

Secrets are read from the environment and never committed. `.env` is git-ignored; `.env.example` lists every setting with no real values.

## Evaluation
Seeded from the briefing's "Questions a stakeholder might actually ask". Expected values are literals in the eval file. Each is derived by a calculation that does not import this project's code, recorded beside the case with its date and assumptions.

No case is labelled pass or fail in advance. The eval is run once the search and calculation tools are in place, and each result is recorded as measured. A case that fails is then kept as an expected failure with the reason found. If every case passes, a harder case is added so that one case is expected to fail.

**Model validation.** After that run, the same cases are run in full mode with each candidate model by changing `CLAUDE_MODEL` only. The candidates are `claude-sonnet-5-5` (the default), `claude-opus-5-5` and `claude-haiku-5-5`. The results are recorded per model, and the owner confirms or changes the default.

| # | Question | Expected result | How derived |
|---|---|---|---|
| 1 | "What was our total recognized revenue in USD for **paid** invoices in 2024?" | USD total, exact to the cent | Independent sum over paid and refunded invoices dated 2024 |
| 2 | "Which **region** has the highest average MRR per account?" | Region name and its average. Profiled 2026-12-03: LATAM, $6,264.83 | Independent calculation by the "Account state" rule, churned accounts counted at 0 |
| 3 | "How much have we given back in **refunds**?" | USD total, exact to the cent | Independent sum over refunded invoices |
| 4 | "What's the **churn rate** among Enterprise accounts vs Starter?" | Two percentages. Profiled 2026-12-03: Enterprise 20.8% (10 of 48), Starter 20.7% (19 of 92) | Independent calculation by the "Account state" rule, accounts grouped by current plan |
| 5 | "List the top 5 accounts by revenue, and flag any with **CSAT ≤ 2**." | Five account names in order, each marked low CSAT, not low, or no score | Independent sum of recognised revenue per `account_name`; CSAT by the "Account state" rule |
| 6 | "How many invoices are stuck in **pending/failed** and what's the exposed $?" | Count and USD total, exact | Independent count and sum over pending and failed invoices |
| 7 | "What is the average recognised revenue per account in each region?" | Four USD averages, exact to the cent | Independent calculation: for each region, recognised revenue of its invoices divided by the number of accounts with an invoice there |

A case passes in full mode when the answer states the expected value and the citations are not empty. A case passes in tools mode when the fixed request for that case returns the expected value.

## Known limitations
- A two-step calculation is not done by the tools — cause: no tool takes another tool's output, so the model must combine the results of separate calls itself; that is reliable for a handful of figures and unverified for hundreds. Eval case 7 measures it — would fix: more per-account figures on the accounts list, or a tool that can aggregate grouped results again.
- The model chooses the rows and the field for each calculation, so a wrong choice gives a wrong but well-formed answer — cause: the calculation tools are generic; rules such as recognised revenue are stored as fields to reduce this, but the model must still pick them — would fix: more eval cases; every answer already prints the request the tool was given, so the choice can be checked.
- `account_id` does not identify an account — cause: profiled, the 5,000 invoices carry 3,815 `account_id` values, about what 5,000 random numbers in the range 1000–9993 would give; of the 980 values on more than one invoice, 976 carry more than one company name and 774 more than one region — would fix: a real account key from the CRM. `account_name` is used instead: 200 names, 13 to 37 invoices each.
- The MRR-by-region and churn-by-plan answers depend on the "Account state" rule — cause: the briefing does not say which invoice is an account's current subscription or when an account has churned, and the export's churn flag shows no pattern (about 19% of invoices for every plan, year and position in an account's history). Profiled: treating an account as a name within a region puts LATAM ahead of APAC by 41 cents, not $2,000; requiring the most recent paid invoice moves Enterprise churn from 20.8% to 16.3% — would fix: CloudNova's own definitions of an active subscription and of churn.
- Dates may be a day out at a period boundary — cause: source dates have no time zone and are assumed UTC — would fix: timestamps with zones from the source systems.
- `NN-NN-YYYY` dates where both parts are 12 or less cannot be verified individually (profiled: 207 values) — cause: the format is ambiguous; they are read day-first on the evidence in "Date formats". A wrong reading would move an invoice to another month but never another year — would fix: an ISO date from the source.
- 16 invoices with conflicting statuses are treated as not paid — cause: the export has no "last updated" column, so the non-paid version is kept. Profiled: no other field separates the two versions. Amount against plan and seats, payment method, discount, invoice age and row order were each checked and show no relationship with status; only the sign of the amount does, which identifies the two refunds. If the paid versions were right, recognised revenue is understated by about $163,000 at list value — would fix: a record timestamp or a system-of-record column.
- USD amounts are converted against the direction the briefing states — cause: the briefing writes "EUR→USD 1.08", which read literally means multiply; the file was built by multiplying USD values by the rate, so multiplying again would put EUR invoices 16.6% and GBP invoices 61.3% above their list value. Amounts are divided instead — would fix: confirmation from CloudNova of how the export converts currency.
- Tool choice and tool inputs are decided by the model and are checked only by full-mode eval — cause: they cannot be tested without a live model — would fix: more eval cases, run on a schedule.
- Prompts and tool descriptions are tuned for one model; the vector column width is fixed by one embedding model — cause: both are provider-specific outside the ports — would fix: re-run evals after a model change; re-ingest after an embedder change.

## Decisions
Only the owner's decisions, with dates.
- 2026-12-03 Track A of the brief (agentic RAG), with a semantic search tool plus deterministic calculation tools run in code.
- 2026-12-03 Hexagonal architecture. The CLI is the driving side. Claude is reached through a driven port with the user's own key; reading invoices is another port. Ports must not leak.
- 2026-12-03 pgvector is the store.
- 2026-12-03 Embeddings come from a local model run in-process, with no separate container: `BAAI/bge-small-en-v1.5` through `fastembed`, with default settings. About 2.5 minutes to embed the ledger at ingest is acceptable.
- 2026-12-03 No framework (LangChain, LlamaIndex, DSPy). Every part one would supply is either unnecessary for this data or covered by a small library call behind a port.
- 2026-12-03 The tool loop lives in the application layer. The model port carries standard types and the adapter converts them to the provider's form.
- 2026-12-03 The calculation tools are generic: `sum`, `count` and `average`, working over all stored records inside our code. They replace tools written for specific questions. The model may make several calls in a row; no tool takes another tool's output.
- 2026-12-03 The model chooses how many results a search returns, up to a cap of 200.
- 2026-12-03 `account_name` is the account identifier. `account_id` is kept on each invoice but not used.
- 2026-12-03 Tools are an injected list behind one tool interface in the application layer, with no port of their own.
- 2026-12-03 Python 3.14, `uv`, `pytest`. The four checks run through `./dev.sh`, one script each in `scripts/`.
- 2026-12-03 Code lives in `src/cloudnova/` under `domain/`, `application/` and `adapter/`. The composition root is `__main__.py` and its helper modules. An import linter enforces the layering.
- 2026-12-03 Runs locally through Docker Compose.
- 2026-12-03 Source dates are stored as given and documented as assumed UTC calendar dates.
- 2026-12-03 Amounts are converted to USD by dividing by the briefing's reference rate, not multiplying. The briefing's stated direction is treated as a mistake, and the README states the finding.
- 2026-12-03 When two versions of an invoice disagree on status, the non-paid version wins.
- 2026-12-03 Dates written `NN-NN-YYYY` are read day-first.
- 2026-12-03 An account's current state is its most recent invoice, whatever its status. If that invoice is flagged churned, the account has churned and its MRR is 0; otherwise its plan and MRR are those of that invoice. An account is a name, not a name within a region.
- 2026-12-03 An account's CSAT is the one on its most recent invoice. If that is blank, the account has no CSAT; an older score is not used.
- 2026-12-03 Search takes an optional exact account name, and the model decides whether to supply it.
- 2026-12-03 The default Claude model is `claude-sonnet-5-5`, set through `CLAUDE_MODEL`. A model validation ticket at the end runs the eval against other models to confirm or change that default.
- 2026-12-03 No eval case is labelled pass or fail in advance. The eval run decides, and a two-step question is included as an unlabelled seventh case. There is no separate search-only baseline run.
- 2026-12-03 Citations print the tool's request, the invoice count and the first 10 invoice IDs; `--all-citations` prints every ID.
- 2026-12-03 Specs live in `/specs` at the repo root, as the brief names it. The tickets count as specs too and are exported there.
- 2026-12-03 Accepted as proposed: a limit of 8 tool rounds per question; a search request above the cap is trimmed with a note; the accounts list is derived when needed and not stored; each invoice stores its recognised revenue amount; model validation compares Sonnet 5.5, Opus 5.5 and Haiku 5.5 on pass or fail and time taken.
- 2026-12-03 Every ticket is self-merge.

## Open questions
Answered before the tickets that depend on them are started. Each has a recommendation.

- [x] **1. FX direction.** Decided 2026-12-03: divide. See "Derived values" and "Known limitations".
- [x] **2. Which version wins when statuses conflict.** Decided 2026-12-03: the non-paid version. See "Duplicates".
- [x] **3. `NN-NN-YYYY` dates.** Decided 2026-12-03: day-first. See "Date formats".
- [x] **4. What identifies an account.** Decided 2026-12-03: `account_name`.
- [x] **5. Definitions for the MRR and churn questions.** Decided 2026-12-03. See "Account state" under "Rules and edge cases".
- [x] **6. Default Claude model.** Decided 2026-12-03: `claude-sonnet-5-5`, with a model validation ticket at the end.
- [x] **7. The case expected to fail.** Decided 2026-12-03: none is predicted. A two-step question is added as case 7 with no label, and the eval run decides. See "Evaluation".
- [x] **8. Embedding model.** Decided 2026-12-03: `BAAI/bge-small-en-v1.5` through `fastembed`, default settings; about 2.5 minutes for ingest is acceptable.
- [x] **9. Where the spec lives.** Decided 2026-12-03: `/specs` at the repo root. Moved.
- [x] **10. How citations are printed for large results.** Decided 2026-12-03: the request, the count and the first 10 IDs, with `--all-citations` for the full list.
- [x] **11. Which metric tools to build.** Closed 2026-12-03: replaced by the generic calculation tools.
- [x] **12. An account's CSAT when its most recent invoice has none.** Decided 2026-12-03: it has none. An older score is not used. Profiled: 23 of the 200 accounts.

## Breakdown into tickets
One row per ticket. Each ticket is one PR, small enough for one coordinator run. Order by what must merge first. Tickets are filed once the repository exists.

| # | Slice | Ports / adapters touched | Depends on | Ticket |
|---|---|---|---|---|
| 1 | Project skeleton: `uv` project, package layout, import-linter contracts, all four checks passing, CI workflow whose job reports as `check (py3.14)`, Dockerfile, compose with the database, `.env.example`, settings and composition root | Composition root | none | #1 |
| 2 | Cleaning: invoice types, the data contract, duplicates, reference data, USD amount, recognised amount, MRR | none (domain) | 1 | #2 |
| 2a | Ports and fakes: the four port interfaces, the tool interface, the application errors, and the test fake for each port | Invoice source, Embedder, Invoice store, Language model | 2 | #16 |
| 3 | Ingest: source, embedder and store ports; ingest use case; CSV, `fastembed` and Postgres adapters; `ingest` command | Invoice source, Embedder, Invoice store, CLI | 16 | #3 |
| 4 | Ask: tool interface, tool loop, tool injection, search tool, model port; Claude adapter; `ask` command with citations | Language model, CLI | 16 | #4 |
| 5 | Calculation tools: the account-state derivation; `sum`, `count` and `average` over invoices and accounts, added to the injected tool list | none (domain and application) | 16 | #5 |
| 6 | Evals: harness with both modes, the cases and their expected values, `eval` command, tools mode run in CI, full-mode run with results recorded | CLI | 5 | #6 |
| 7 | Model validation: run the eval in full mode with each candidate model, record pass or fail per case and the time taken per model; the owner confirms or changes the default | none (settings only) | 6 | #7 |
| 8 | README with the eval and model validation results, architecture diagram, export of every ticket (title, body and comments) to `specs/tickets/`, link to the specs, commit of the trimmed coordinator session log | none | 7 | #8 |

The ports ticket runs first after cleaning; ingest, ask and the calculation tools then run side by side, each against the fakes; the rest run in order.

## Feature-level acceptance
How we know the whole feature is done, once all tickets are merged. Per-ticket acceptance criteria live on the tickets.
- [ ] Given a fresh clone with a key in `.env`, when the setup steps are run and then `ask` with stakeholder question 1, then the answer states the expected USD figure, the request the tool was given, and the invoices it used.
- [ ] Given the export, when `ingest` runs twice, then the stored invoice count is the same both times and equals the number of distinct invoice IDs less the rejected rows.
- [ ] Given no Claude key, when `ingest` and tools-mode `eval` run, then both complete; when `ask` runs, then it stops with a message naming `ANTHROPIC_API_KEY`.
- [ ] Worked example: `eval` in full mode reports cases 1 to 6 as pass; case 7 is reported as measured; and at least one case in the eval is an expected failure with its reason.
- [ ] `./dev.sh check` passes on main, including the import-linter contracts.
- [ ] End-to-end test covering the worked example passes on main.

## Related
- `docs/Take-Home_ FDE (Data, ML & AI).md.docx`: the brief.
- `docs/context.md`: the briefing and data dictionary.
- `.claude/process.md`, `.claude/CLAUDE.md`: how tickets are worked.
- Anthropic embeddings guide, read 2026-12-03: "Anthropic does not offer its own embedding model."
