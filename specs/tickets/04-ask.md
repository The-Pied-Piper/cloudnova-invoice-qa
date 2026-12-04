# #4 Ask: tool loop, search tool, model port, Claude adapter and the ask command with citations

- **State:** closed (completed)
- **Opened:** 2026-12-03 20:08 UTC by The-Pied-Piper
- **Closed:** 2026-12-03 22:31 UTC
- **Comments:** 21
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/4

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Make `ask "<question>"` work: the application sends the question, the instructions and a list of tools to the model through a port, runs the tools the model asks for, and prints the answer followed by the invoices each tool used. This ticket adds the tool interface, the tool loop, tool injection, the semantic search tool, the language model port with its scripted fake, the Claude adapter, and the `ask` command with citations.

- Implements row 4 of the spec's "Breakdown into tickets" (`specs/invoice-qa.md`, decided by Umar on 2026-12-03).
- Depends on: #3.

## 2. Source text (confirmed 2026-12-03)

Quoted from `specs/invoice-qa.md` at commit `94213ab`.

**Breakdown into tickets, row 4** ([L299–L300](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L299-L300), [L304](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L304))

> | # | Slice | Ports / adapters touched | Depends on | Ticket |
> |---|---|---|---|---|
> | 4 | Ask: tool interface, tool loop, tool injection, search tool, model port; Claude adapter; `ask` command with citations | Language model, CLI | 3 | to be filed |

**Source requirements 2, 3, 4 and 7** ([L15–L16](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L15-L16), [L18–L20](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L18-L20), [L23](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L23))

> | # | Requirement (quoted) | Source | Met by |
> |---|---|---|---|
> | 2 | "A question-answering interface: CLI or a thin API endpoint (POST /ask). No frontend required." | Brief, Track A | Behaviour: ask; ticket 4 |
> | 3 | "Answers must cite which rows/records they came from." | Brief, Track A | Rules: citations; ticket 4 |
> | 4 | "It should handle at least a few of the stakeholder questions in BUSINESS_CONTEXT.md — including ones that require applying business rules (e.g. only paid invoices count as revenue), not just semantic lookup." | Brief, Track A | Search tool, ticket 4; calculation tools, ticket 5 |
> | 7 | "Either track should be runnable from a single command after setup (python -m app, etc.)." | Brief, "Pick one track" | Run and configuration; ticket 1 (entry point, image, compose) and ticket 4 (`ask` command) |

**Behaviour: ask** ([L66–L72](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L66-L72))

> ### Ask
> 1. The user runs `ask "<question>"`.
> 2. The application starts a conversation through the language model port, giving it the instructions, the question and the tool list.
> 3. The model either answers or asks for one or more tools. The application runs each requested tool and sends all the results back together. This repeats until the model answers or the round limit is reached.
> 4. The system prints the answer, then the citations. For each tool that was called: the request it was given, how many invoices it used, and the first 10 of their invoice IDs with a note of how many more there are. `ask --all-citations` prints every ID.
>
> Example with search: `ask "Was Initech Corp's most recent invoice paid?"` → the model calls the search tool with that account name; the output states what it found and lists the invoice IDs search returned. Example with the calculation tools: `ask "How much have we given back in refunds?"` → the model calls the sum tool on the USD amount where status is `refunded`; the output states the total, the request the tool was given, the invoice count and the invoice IDs.

**Rules and edge cases: citations to database unreachable** ([L88–L94](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L88-L94))

> - **Citations.** Every tool result carries all the invoice IDs it used. The output prints the first 10 per tool call by default and all of them with `--all-citations`; the request line and the count are always printed. An answer produced without any tool call is printed with a warning that no records were consulted.
> - **Round limit.** The tool loop stops after a configured number of rounds and reports that it could not finish.
> - **Tool failure.** An unknown tool name, invalid tool input or an error inside a tool is returned to the model as an error result. It does not crash the command.
> - **Empty store.** `ask` and `eval` on an empty store stop with a message telling the user to run `ingest`.
> - **Missing key.** `ask` and full-mode `eval` without a Claude key stop at start-up with a message naming the setting. `ingest` and tools-mode `eval` run without one.
> - **Model unavailable or refusing.** The adapter maps provider errors and refusals to application errors; the CLI prints a plain message and exits non-zero.
> - **Database unreachable.** Any command stops with a message naming the setting and the host it tried.

**Architecture: the command-line and language model ports** ([L176–L178](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L176-L178), [L182](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L182))

> | Port | Direction | Contract, in the core's own types | Adapter | Test fake | Must not cross the port |
> |---|---|---|---|---|---|
> | Command line | driving | Calls the three use cases directly with plain values (a question string, an eval mode). No separate interface. | `adapter/cli` | Tests call the use cases directly. | Argument-parser objects, exit codes, printing. |
> | Language model | driven | Start a conversation from instructions, a question and a tool list; send tool results; each step returns either a final answer or a list of tool-call requests. Tools are a name, a description, an input schema and a function. | `adapter/claude`, Anthropic SDK | Scripted sequence of steps. | SDK message and block types, thinking blocks, model IDs, the API key, provider stop reasons and error classes. |

**Architecture: tool loop** ([L187](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L187))

> - **Tool loop.** Lives in the application layer, written once for every provider. The model port carries only the standard types above. Provider state that must be replayed between steps (for Claude, the raw message history including thinking blocks) stays inside the adapter for the life of one conversation.

**Architecture: tool interface, tool injection, search tool** ([L189–L191](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L189-L191))

> - **Tool interface.** Tools have no port: they are application code, not something outside the process. The application layer defines one tool interface (a name, a description, an input schema and a function), and the tool loop depends only on it. Each calculation is a pure function in the domain; its tool wraps it and reads data through the store and embedder ports. Only a tool's name, description and schema cross the language model port; the function runs on our side.
> - **Tool injection.** The composition root builds the list of tools, giving each the ports it needs, and passes the list into the `ask` use case through its constructor, as it does the model. Adding a tool is three steps, none touching the loop or the Claude adapter: write the calculation in the domain, wrap it as a tool, add it to the list. There is no registry and no run-time discovery.
> - **Search tool.** The semantic search tool is built with the tool wiring. It takes the query text and the number of results the model wants, capped by `SEARCH_TOP_K`; it embeds the text and returns that many nearest invoices. A request above the cap is cut to the cap and the result says so. It also takes an optional account name, which the model decides whether to supply. When given, only that account's invoices are searched; matching ignores case; the result states how many invoices the account has and how many are shown; and a name that matches no account returns the account names containing that text.

**Architecture: no chaining** ([L193](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L193))

> - **No chaining.** The model may call several tools in a row and combine a few results itself, such as dividing one total by another. No tool takes another tool's output.

**Architecture: constraints, Claude adapter** ([L197–L198](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L197-L198))

> - **Constraints.** Python 3.14 (profiled 2026-12-03: every planned library publishes a 3.14 build; `onnxruntime`, which `fastembed` runs on, has none for 3.15). Money is `Decimal`. The Claude key is never logged or printed.
> - **Claude adapter.** Written against the Anthropic SDK documentation as read when its ticket starts, including how refusals and tool calls are represented. Nothing about the SDK is specified here from memory.

**Run and configuration: the single command and the settings used here** ([L203](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L203), [L209–L212](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L209-L212), [L215–L216](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L215-L216))

> - **Single command.** `docker compose run --rm app ask "<question>"`. Inside the container this is `python -m cloudnova ask "<question>"`.
> | Setting | Meaning | Default | Secret? |
> |---|---|---|---|
> | `ANTHROPIC_API_KEY` | The user's Claude key. Needed by `ask` and full-mode `eval` only. | none, required for those commands | yes |
> | `CLAUDE_MODEL` | Model the Claude adapter calls. | `claude-sonnet-5-5` | no |
> | `SEARCH_TOP_K` | The most invoices one search may return. The model asks for the number it wants, up to this cap. | 200 | no |
> | `MAX_TOOL_ROUNDS` | Round limit for the tool loop. | 8 | no |

**To be confirmed, not yet source text.** The spec says the Claude adapter is "Written against the Anthropic SDK documentation as read when its ticket starts, including how refusals and tool calls are represented." Before tests are written, the coordinator reads the live documentation for the Messages API in Python (tool definitions, tool-use and tool-result blocks, thinking blocks and how they are replayed, stop reasons including refusal, error classes) and posts the passages the adapter depends on as a comment here.

A first reading, from the Claude API reference bundled with Claude Code (its model table is marked "cached: 2026-11-03"), raises Q1 and Q2 below. For `claude-sonnet-5-5` it says: thinking cannot be switched off with `disabled`; effort defaults to `high`; forcing a tool choice is rejected; non-default sampling parameters are rejected; a refusal arrives as a normal response whose stop reason is `refusal`; thinking blocks must be passed back unchanged. It also says the default effort differs by model: `high` on Sonnet 5.5, `medium` on Opus 5.5 and Haiku 5.5.

## 3. Decisions already made

The owner's only.

**Spec, "Decisions"** ([L254](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L254), [L258](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L258), [L260](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L260), [L262](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L262), [L272–L273](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L272-L273), [L275](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L275), [L277](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L277))

> - 2026-12-03 Hexagonal architecture. The CLI is the driving side. Claude is reached through a driven port with the user's own key; reading invoices is another port. Ports must not leak.
> - 2026-12-03 The tool loop lives in the application layer. The model port carries standard types and the adapter converts them to the provider's form.
> - 2026-12-03 The model chooses how many results a search returns, up to a cap of 200.
> - 2026-12-03 Tools are an injected list behind one tool interface in the application layer, with no port of their own.
> - 2026-12-03 Search takes an optional exact account name, and the model decides whether to supply it.
> - 2026-12-03 The default Claude model is `claude-sonnet-5-5`, set through `CLAUDE_MODEL`. A model validation ticket at the end runs the eval against other models to confirm or change that default.
> - 2026-12-03 Citations print the tool's request, the invoice count and the first 10 invoice IDs; `--all-citations` prints every ID.
> - 2026-12-03 Accepted as proposed: a limit of 8 tool rounds per question; a search request above the cap is trimmed with a note; the accounts list is derived when needed and not stored; each invoice stores its recognised revenue amount; model validation compares Sonnet 5.5, Opus 5.5 and Haiku 5.5 on pass or fail and time taken.

From the owner's kickoff message, 2026-12-03: "I will put a Claude API key in .env when the ask ticket needs one. Ask me before any run that calls the model; the eval and model validation runs cost money."

## 4. Open questions

Each needs the owner's answer before tests are written. Recommendations are the coordinator's and decide nothing.

**Q1. Request settings the spec does not list: effort, thinking, output limit, streaming.** The settings table has `CLAUDE_MODEL` only. Because the default effort differs between the three models that #7 compares, leaving it unset would compare them at different settings.
*Recommendation:* the adapter sends one explicit effort, `medium`, for every model (the reference suggests starting there on Sonnet 5.5 for multi-step tool use); leaves thinking at the model's default; asks for at most 16,000 output tokens; and does not stream, since the command prints only when the answer is complete. These are constants in the Claude adapter's module, not settings. *Alternative:* a `CLAUDE_EFFORT` setting, which adds a row to the spec's table.

**Q2. Refusals: fall back to another model, or stop?** The reference recommends turning on a server-side fallback for Sonnet 5.5, so that a refused request is retried on another model. The spec says "The adapter maps provider errors and refusals to application errors; the CLI prints a plain message and exits non-zero."
*Recommendation:* follow the spec: no fallback. The model that answers is then always the one named in `CLAUDE_MODEL`, which the model validation in #7 relies on.

**Q3. What a tool hands the model, and what it keeps for the citations.** The spec says every tool result "carries all the invoice IDs it used". A sum over the 3,417 paid invoices would then send 3,417 IDs into the conversation on every such call.
*Recommendation:* a tool result has three parts: the text the model reads; the one-line request that is printed; and the full list of invoice IDs, which stays in the application for the citations. The model is given the count, and for search it sees each returned invoice with its ID. *Alternative:* send every ID to the model as well.

**Q4. What the model sees for each invoice a search returns, and whether it must say how many it wants.**
*Recommendation:* a first line stating the counts ("Showing 20 of 5,000 invoices, nearest first", or "Initech Corp has 21 invoices; showing 21"), then one line per invoice with fixed cleaned fields: invoice ID, account name, invoice date, status, plan, billing cycle, seats, currency and amount, USD amount, region, payment method, discount, churn flag and CSAT. Money is written as decimal text, never as a float. This is separate from the sentence used for embedding (#3, Q1). The number of results is a required input, a whole number of 1 or more. *Alternative:* return only the embedded sentence for each invoice.

**Q5. The instructions and the tool descriptions.** The spec says they exist and that they are tuned for one model; it does not give them, and "nothing lives ... in an agent prompt" (`process.md`).
*Recommendation:* the coordinator posts the full draft as a comment on this ticket before tests are written, for your edits. Proposed content: what the data is; the business rules, each quoted from the spec (recognised revenue, MRR, account state); that every figure in an answer must come from a tool result; that the answer says which rule it applied; and that the model says so plainly when the tools cannot answer. Tests check that the instructions and the tool list reach the model port unchanged, not their wording, so the wording can be tuned against the eval in #6 with each change recorded there. The search tool is named `search`.

**Q6. The wording of the output.**
*Recommendation:* as in the worked example in section 7. The answer first; then a "Sources" list with one numbered entry per tool call, in the order the calls were made: the tool's name and the request it was given, then the invoice count and the first 10 IDs with "and N more". `--all-citations` prints every ID. A tool call that failed is listed with its error and no invoices. With no tool call at all, the answer is followed by `Warning: no records were consulted for this answer.` and the exit code is still 0. A blank question is a usage error.

**Q7. What counts as a round, and what the command prints at the limit.**
*Recommendation:* a round is one model step that asks for tools, plus running them. With `MAX_TOOL_ROUNDS=8` the model may ask for tools in eight steps; if its ninth step asks again, the loop stops and those tools are not run. The command prints `Could not finish: the model was still calling tools after 8 rounds (MAX_TOOL_ROUNDS).`, then the sources consulted so far, and exits non-zero.

**Q8. How the Claude adapter is tested without a live model.**
*Recommendation:* the tests replace the SDK's HTTP layer and feed it response bodies copied from the API documentation as read when the ticket starts: an answer, a tool request, a refusal, an authentication error, a rate-limit or server error, and a connection failure. One live `ask` run is made by the coordinator after asking you (it costs a few cents), and its output is posted here as the live worked example.

**Q9. An account name that matches nothing.** The spec says such a search "returns the account names containing that text".
*Recommendation:* the match ignores case; every account name containing the text is returned, sorted; if none contains it, the result says so. No invoices are returned in either case, and it is a normal result, not an error.

**Q10. The order of the start-up checks for `ask`.**
*Recommendation:* the key first (it needs no network), then the database, then whether the store is empty. A user with nothing set up is told about the key first.

**Q11. How tool inputs are checked.** The spec says invalid input "is returned to the model as an error result".
*Recommendation:* each tool parses its own input into a typed request by hand and returns an error that names the valid choices. No schema-validation library is added to the core.

## 5. Scope

**Core first**
- The tool interface in the application layer: a name, a description, an input schema and a function; and the tool result (Q3).
- The language model port in standard types, and its scripted fake.
- The tool loop, written once for every provider: start a conversation, run each requested tool, send all results back together, stop at an answer or at the round limit. An unknown tool, invalid input or an error inside a tool goes back to the model as an error result.
- The search tool, built on the embedder and store ports: query text, number of results capped by `SEARCH_TOP_K` with a note when cut, an optional account name; and an optional invoice ID if #3's Q9 is accepted.
- The ask use case, which receives the model and the tool list through its constructor.
- The instructions text (Q5).

**Wiring second**
- `adapter/claude` on the Anthropic SDK: converts the standard types to the provider's; keeps the raw message history, including thinking blocks, for the life of one conversation; maps provider errors and refusals to application errors; never logs or prints the key.
- The `ask` command and its `--all-citations` option in `adapter/cli`; the composition root builds the tool list and passes it in.

**Not in this ticket**
- The calculation tools (#5); until they merge, `ask` has the search tool only. The eval (#6).

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge".

## 7. Acceptance criteria

Written from the spec. Criteria that depend on an open question say so and follow the answer.

- [ ] **Loop.** Given a scripted model that asks for two tools in one step and then answers, then both tools run, both results are sent back together in one step, and the answer is returned.
- [ ] **Round limit** (follows Q7). Given `MAX_TOOL_ROUNDS=2` and a scripted model that always asks for a tool, then the loop stops after two rounds, the command reports that it could not finish, and exits non-zero.
- [ ] **Tool failure.** Given a request for a tool that does not exist, a request with invalid input, and a tool that raises, then each comes back to the model as an error result, the command does not crash, and the model's next step is used.
- [ ] **Search.** Given a store of invoices and the fake embedder: a search for 5 returns the 5 nearest; a request for 500 with `SEARCH_TOP_K=200` returns 200 and the result says it was cut; with an account name in a different letter case, only that account's invoices are searched and the result states how many the account has and how many are shown; with a name that matches no account, the result lists the account names containing that text.
- [ ] **Citations.** Every tool result carries all the invoice IDs it used. The output shows, per tool call, the request, the count and the first 10 IDs with the number remaining; `--all-citations` shows every ID. Given an answer with no tool call, then the warning that no records were consulted is printed.
- [ ] **Missing key.** Given no `ANTHROPIC_API_KEY`, when `ask` runs, then it stops at start-up with a message naming `ANTHROPIC_API_KEY`, before anything is sent, and exits non-zero. `ingest` still runs without it.
- [ ] **Empty store.** Given a database with no ingested invoices, when `ask` runs, then it stops with a message telling the user to run `ingest`.
- [ ] **Database unreachable.** Given a `DATABASE_URL` that does not answer, then the message names `DATABASE_URL` and the host, with no password.
- [ ] **Model unavailable or refusing.** Given a provider error (authentication, rate limit, server error, no connection) or a refusal, then the adapter raises an application error, the CLI prints a plain message with no stack trace, and exits non-zero.
- [ ] **Nothing crosses the port.** No SDK type, thinking block, model ID, key, provider stop reason or provider error class appears in the application or domain layers; the tool loop imports nothing from the Claude adapter. The import contracts pass.
- [ ] **Thinking blocks are replayed.** Given a model step that carries a thinking block and a tool request, then the next request the adapter sends contains that block unchanged.
- [ ] The key never appears in output, logs or error messages. `CLAUDE_MODEL` is the model named in the request the adapter sends.
- [ ] **Worked example, scripted** (wording follows Q6). A store holds 12 invoices of the account `Initech Corp`, `INV-000001` to `INV-000012`. The scripted model first asks for `search` with the query "most recent invoice", the account "Initech Corp" and 12 results, then answers "Yes. Initech Corp's most recent invoice, INV-000012 dated 2026-01-16, is paid." The command `ask "Was Initech Corp's most recent invoice paid?"` prints:

  ```
  Yes. Initech Corp's most recent invoice, INV-000012 dated 2026-01-16, is paid.

  Sources
  1. search: query "most recent invoice", account "Initech Corp", 12 results
     12 invoices: INV-000001, INV-000002, INV-000003, INV-000004, INV-000005, INV-000006, INV-000007, INV-000008, INV-000009, INV-000010, and 2 more
  ```

  With `--all-citations` the last line lists all 12 IDs. The IDs appear in the order the search returned them; the example shows ascending order only for readability.
- [ ] **Worked example, live.** After the owner's go-ahead, and on a store filled by a real ingest, the coordinator runs `docker compose run --rm app ask "Was Initech Corp's most recent invoice paid?"` once and posts the output here. It is correct when the answer names the invoice with the latest `invoice_date` among Initech Corp's 21 invoices and states that invoice's status.
- [ ] **End-to-end test.** A test runs the `ask` command's whole path with the scripted model, the in-memory store, the fake embedder and the real search tool, and checks the printed output of the scripted worked example character for character, with and without `--all-citations`.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- Spec: `specs/invoice-qa.md`, "Behaviour: Ask", "Rules and edge cases", "Architecture", "Known limitations" (the model chooses the rows; tool choice is checked only by full-mode eval).
- Before: #3. Next: #5 adds the calculation tools to the injected list without touching the loop or the Claude adapter; #6 runs the eval through this path; #7 changes `CLAUDE_MODEL` only.

---
Working conventions: `.claude/process.md` (the loop, the five roles, verdicts, the pre-merge gate) and `.claude/CLAUDE.md` (code conventions, merging). Tests are written first and fail for the right reason; each sub-agent works in its own worktree; `./dev.sh check` passes before every commit and before reviewers start; each reviewer's verdict ends `cleared <full 40-char head>`; a separate agent merges with the `merge-pr` skill. Anything this ticket does not settle is asked here, not guessed.

---

**Comment 1 of 21 · The-Pied-Piper · 2026-12-03 20:18 UTC**

## Owner's answers to the open questions (2026-12-03)

The owner's reply in the coordinator session, verbatim:

> agree with #3 to #7
>
> for #8 i will write the readme myself

So Q1 to Q11 on this ticket are all decided as recommended in the ticket body.

---

**Comment 2 of 21 · The-Pied-Piper · 2026-12-03 20:32 UTC**

## Draft for the owner's edits: the instructions and the search tool's description (Q5)

Posted before any test is written, as Q5 decided. This is the coordinator's draft, not a decision. Edit it here or reply with changes; the agreed text is what the implementer uses. Tests do not pin the wording, so it can be tuned against the eval in #6, with each change recorded there. #5 adds a paragraph for the calculation tools; that draft will be posted on #5.

The business rules are taken from the spec's "Rules and edge cases"; where a sentence is the spec's own, it is unchanged.

### Instructions (the system prompt)

```text
You answer questions about CloudNova's invoice ledger for its finance team. CloudNova is a B2B software company that bills customer accounts per seat, monthly or annually. The ledger has one record per invoice. It has already been cleaned and de-duplicated, and every amount is also held in US dollars.

Where answers come from
Every fact and every figure in your answer must come from a tool result in this conversation. Do not answer from general knowledge and do not estimate. If the tools cannot answer the question, or can answer only part of it, say so plainly and say what is missing. You may combine a few tool results yourself, for example dividing one total by another, and you should show that step. Do not add up or average long lists of invoices by hand: that goes wrong, and the reader cannot check it.

The business rules
- Status: each invoice is paid, pending, failed, refunded or void.
- Recognised revenue is the sum of USD amounts over paid and refunded invoices. Refunded invoices carry a negative amount, so they net against revenue. Pending, failed and void invoices are not revenue.
- Period: an invoice belongs to the calendar year of its invoice date. An annual invoice counts in full in that year; it is not spread over months.
- MRR (monthly recurring revenue) is list price for the plan × seats × (1 − discount ÷ 100), in USD. It never uses the invoice amount. List prices per seat per month are Starter $49, Pro $99 and Enterprise $299.
- An account is identified by its account name. Its current state is its most recent invoice by invoice date, whatever that invoice's status. If that invoice is flagged churned, the account has churned and its MRR is 0; otherwise its plan, region and MRR are that invoice's. Its CSAT is the score on that invoice; if that invoice has no score, the account has none. A CSAT of 2 or less is low.
- Dates are calendar dates with no time of day.

How to write the answer
Lead with the answer itself. Give money in US dollars to the cent, exactly as the tool returned it, and percentages to one decimal place. Put each item of a list on its own line. Say in one sentence which rule you applied, for example that refunds were netted against paid invoices. When the answer rests on a few invoices, name them by invoice ID. Keep it short: the invoices each tool used are printed after your answer, so do not list them all.
```

### The search tool

Name: `search`

```text
Finds invoices by meaning. It compares your query with a one-sentence description of each invoice and returns the closest ones, nearest first. Use it to look up particular invoices or to read an account's invoices. It does not calculate: it returns a limited number of invoices, never the whole ledger, so do not use it to total or count.

Each returned invoice shows its invoice ID, account name, invoice date, status, plan, billing cycle, seats, currency and amount, USD amount, region, payment method, discount, churn flag and CSAT. The first line of the result says how many invoices matched and how many are shown.
```

Inputs:
- `query` (text): "What to look for, in plain words, such as 'refunded annual Enterprise invoices' or 'most recent invoice'."
- `limit` (whole number, 1 or more): "How many invoices to return. Ask for as many as you need to answer; a request above the maximum is cut to the maximum and the result says so."
- `account_name` (text, optional): "Search only this account's invoices. Give the account's name; letter case does not matter. If no account has that name, the result lists the account names that contain your text, and you can search again with the right one."
- `invoice_id` (text, optional): "Fetch this one invoice directly, for example INV-104380. When given, the query and limit are not used."

### Two points for the owner in this draft
1. The instruction "exactly as the tool returned it ... percentages to one decimal place ... each item of a list on its own line" is there for #6's Q2, which checks answers by fixed text matching.
2. `invoice_id` on the search tool follows #3's Q9 as agreed. With it, `query` and `limit` cannot both be required inputs; the draft makes the tool accept either an invoice ID alone, or a query with a limit.

---

**Comment 3 of 21 · The-Pied-Piper · 2026-12-03 20:34 UTC**

## Owner's answer on the draft (2026-12-03)

The owner's reply in the coordinator session, verbatim:

> #4: yes that looks good

So the draft instructions and the `search` tool's description and input descriptions in the comment above are agreed as posted. The implementer uses that text. Tests do not pin the wording; any later change made while tuning against the eval is recorded on #6.

---

**Comment 4 of 21 · The-Pied-Piper · 2026-12-03 20:39 UTC**

## Source text confirmed before tests: the Anthropic SDK and API (2026-12-03)

The spec says the Claude adapter is "Written against the Anthropic SDK documentation as read when its ticket starts". A research agent (Sonnet 5.5) read the Claude API reference bundled with Claude Code and the live documentation pages it lists, and compared them. Its full notes, with sources and quotes, follow. What they mean for this ticket:

1. **SDK version and HTTP layer.** `anthropic` 2.17.0 uses `httpx2`, not `httpx`. A custom client is passed as `http_client=`, and `httpx2.MockTransport` is the documented way to feed canned responses. Q8's test approach stands, on `httpx2`.
2. **Retries in tests.** The SDK retries connection errors, timeouts and 408, 409, 429 and 5xx responses, twice by default. Tests that return those must build the client with `max_retries=0`, or they wait through the backoff.
3. **The key is sent as `Authorization: Bearer`** by the 2.x SDK, not `x-api-key`. Any test that checks the key reaches the request checks that header; no output or error ever shows it.
4. **Q1's settings are all accepted.** Every one of the three models accepts an explicit effort of `medium`; leaving `thinking` out runs adaptive thinking on all three; a non-streaming request with 16,000 output tokens is under the SDK's 21,333 limit for non-streaming. The adapter sends no `temperature` (rejected on these models), no `thinking` setting, and no forced tool choice (rejected on Sonnet 5.5 and Opus 5.5).
5. **Telling the steps apart.** The adapter branches on `stop_reason`: `tool_use` is a tool request; `end_turn` is the answer; `refusal` (an ordinary HTTP 200) and `max_tokens` become application errors. `pause_turn` and `model_context_window_exceeded` are also possible and are mapped to application errors, since this tool uses no server tools.
6. **Replaying history.** The assistant turn sent back is `response.content` exactly as received, thinking blocks included; all tool results for one step go in a single user message, first in its content; the system prompt, the tool list and earlier messages must not change between requests of one conversation. Changing or dropping a thinking block returns a 400.
7. **Errors.** The SDK's classes are `AuthenticationError`, `PermissionDeniedError`, `NotFoundError`, `RateLimitError`, `BadRequestError`, `InternalServerError`, `APIStatusError`, `APIConnectionError` and `APITimeoutError`, all imported from `anthropic`. The adapter catches the narrow ones first and maps each to an application error with a plain message.
8. **Refusal fallback.** Not used, as Q2 decided. For the record: the server-side fallback exists for Sonnet 5.5 and Opus 5.5 and not for Haiku 5.5.
9. **Tool names** must match `^[a-zA-Z0-9_-]{1,128}$`; `search`, `sum`, `count` and `average` all do.

**Not confirmed from a source, so each is settled by a test or left out:** whether the SDK hides the key in its own debug output (the adapter never logs the client, and a test checks the key appears nowhere in what the command prints); the exact layout of a tool-use response that carries a thinking block, and of 401 and 429 error bodies (the docs give fragments only; the test bodies are assembled from those fragments and say so, and the one live run in this ticket's acceptance is the real check); whether a dictionary copy of the content can be replayed in place of the SDK's own objects (the adapter replays the objects it received).

---

# Research T4: Anthropic Python SDK adapter facts

Fetched 2026-12-03. Abbreviations:
- B = bundled reference at `/tmp/claude-1000/bundled-skills/2.1.335/9e0729dde7a4f2300a059012ee47b5b8/claude-api/` (paths below are relative to it).
- L = live docs at `https://platform.claude.com/docs/en/...` (`.md` variants, saved copies in `/tmp/claude-1000/s/907009785098/scratchpad/live/`).
- PyPI = `https://pypi.org/pypi/anthropic/2.17.0/json` (package metadata only, read-only).

IMPORTANT version note. The bundled `python/claude-api/README.md` and `sdk-upgrade.md` describe the **1.x** SDK ("`anthropic` 1.x is built on httpx2"). `sdk-upgrade.md` says: "This file stops at 1.x, which sends API version `2023-06-01`; 2.x sends `2026-10-21` and is upgraded to through `shared/api-version-migration.md`". The project uses **2.17.0**. For 2.x, `shared/api-version-migration.md` and live `api/migration-2026-10-21` apply. Where B (1.x text) and L differ I say so.

---

## A. Client

### A1. Explicit api_key
- L `cli-sdks-libraries/sdks/python` (fetched as `api/sdks/python.md`):
  ```python
  import os
  from anthropic import Anthropic

  client = Anthropic(
      # This is the default and can be omitted
      api_key=os.environ.get("ANTHROPIC_API_KEY"),
  )
  ```
- B `python/claude-api/README.md`: `client = anthropic.Anthropic(api_key="your-api-key")` under "Explicit API key (only when you must inject a specific key)".
- 2.x credential rule, L `api/migration-2026-10-21` ("A client holds one credential"): "Pass at most one. Two or more in the constructor, or in one `copy()` or `with_options()` call, raise `ValueError`." The credential is one of `api_key`, `auth_token`, `credentials`, `config`, `profile`.
- 2.x header change, L `api/migration-2026-10-21`: "The SDK and the CLI send your API key as `Authorization: Bearer <key>` instead of in the `X-Api-Key` header". A test stub must therefore check `Authorization`, not `x-api-key`. "The Claude API accepts a key in either header."
- Conclusion: `Anthropic(api_key=<str>, ...)`; in 2.x pass only `api_key` (no `auth_token`) and the SDK sends it as `Authorization: Bearer`.
- Never printing the key: the docs say "Set `ANTHROPIC_LOG=debug` (or `info`) to enable SDK logging" (B README). Whether SDK debug logs or `repr(client)` redact the key in Python is **not confirmed** (the CLI doc says `Authorization: Bearer <REDACTED>` for `--debug`; Python not stated).

### A2. Defaults for timeout and max_retries
- L Python SDK: "By default requests time out after 10 minutes. You can configure this with a `timeout` option, which accepts a float or an `httpx2.Timeout` object" and `timeout=20.0,  # 20 seconds (default is 10 minutes)`. "On timeout, the SDK raises an `APITimeoutError`." "requests that time out are retried twice by default".
- L Python SDK (Retries): "By default, the SDK retries certain errors up to two times (three attempts in all). It retries connection errors, timeouts, 408 Request Timeout, 409 Conflict, 429 Too Many Requests, and 5xx server errors." `max_retries=0,  # default is 2`. "If a response has an `x-should-retry` header (`true` or `false`), the SDK follows it instead of the status. Between attempts, the SDK waits as long as the `retry-after` header says, or it uses a short exponential backoff."
- L `api/errors` (Retries): "exponential backoff from 0.5 to 8 seconds".
- B README agrees: "Default request timeout is 10 minutes", "`max_retries` (default 2)". `anthropic.Timeout` is `httpx2.Timeout`; `anthropic.Timeout(60.0, read=5.0, write=10.0, connect=2.0)`.
- Conclusion: timeout 600 s, max_retries 2 (3 attempts). Both settable on the client and via `client.with_options(...)`.

### A3. Custom HTTP client / transport, and which HTTP library
- Parameter: `http_client=`. L: "The SDK sends requests with httpx2, an API-compatible fork of `httpx`. To customize the HTTP client, including proxies and transports, pass your own httpx2 client as `http_client`":
  ```python
  import httpx2
  from anthropic import Anthropic, DefaultHttpxClient

  client = Anthropic(
      # Or use the `ANTHROPIC_BASE_URL` env var
      base_url="http://my.test.server.example.com:8083",
      http_client=DefaultHttpxClient(
          proxy="http://my.test.proxy.example.com",
          transport=httpx2.HTTPTransport(local_address="0.0.0.0"),
      ),
  )
  ```
- L note: "Use `DefaultHttpxClient` and `DefaultAsyncHttpxClient` instead of raw `httpx2.Client` and `httpx2.AsyncClient` to ensure the SDK's default configuration (such as timeouts and connection limits) is preserved. The `http_client` argument must be an `httpx2` client. Passing a client from the separate `httpx` package raises a `TypeError`."
- Library: **`httpx2`**, import `import httpx2` (B sdk-upgrade also allows `import httpx2 as httpx`). Confirmed for 2.17.0 by PyPI `requires_dist`: `httpx2<3,>=2.0.0`; `requires_python >=3.10`. B sdk-upgrade: "`httpx2` has its own version line starting at 2.0 - write `httpx2>=2.0`" and "it arrives transitively with `anthropic`, but direct imports should be declared".
- B README: "an object from the `httpx` package (`httpx.Timeout`, `httpx.Client`, transports, limits) is rejected or fails at request time."
- Conclusion: tests and the adapter must import `httpx2`, not `httpx`.

### A4. Stubbing responses in tests
- B `python/claude-api/sdk-upgrade.md` (Step 3, last bullet): "Transport-level fakes (`httpx2.Client(transport=httpx2.MockTransport(handler))`, a handler typed `httpx2.Request -> httpx2.Response`) only need the import swap."
- L Python SDK: "Tracing and mocking tools that patch `httpx` itself, such as OpenTelemetry's `HTTPXClientInstrumentor`, Sentry's `httpx` integration, `respx`, or `pytest-httpx`, do not see the SDK's requests by default. To use them, call `httpx2.alias_httpx()` once at startup, before anything imports `httpx`."
- B sdk-upgrade shows the pytest wiring for that alias (`addopts = "-p tests._alias_httpx"`).
- The exact combination `Anthropic(api_key=..., http_client=DefaultHttpxClient(transport=httpx2.MockTransport(handler)))` is not shown verbatim; the two halves are (DefaultHttpxClient accepts `transport=` in the L example; `httpx2.MockTransport(handler)` appears in B). Passing `DefaultHttpxClient(transport=MockTransport(...))` is **inferred, not quoted**.
- Test-relevant retry facts (quoted above): canned 408/409/429/5xx responses are retried up to 2 times with backoff unless `max_retries=0` or the canned response carries `x-should-retry: false`.
- Conclusion: documented stub route is an `httpx2` transport (MockTransport) given through `http_client`; no SDK-specific test double is documented.

---

## B. Request

### B1. `client.messages.create` parameters
- B `python/claude-api/tool-use.md` and README, e.g.:
  ```python
  response = client.messages.create(
      model="claude-opus-5-5",
      max_tokens=16000,
      system="You are a helpful coding assistant. Always provide examples in Python.",
      messages=[{"role": "user", "content": "How do I read a JSON file?"}],
      tools=tools,
  )
  ```
- L API reference `api/messages/create`: `max_tokens: number` ("The maximum number of tokens to generate before stopping." minimum 0); `messages: array of MessageParam`; `system: optional string or array of TextBlockParam` (`{"type": "text", "text": ..., "cache_control": ...}`, `text` minLength 1); `tools: optional array of ToolUnion`; `thinking: optional ThinkingConfigParam`; `tool_choice: optional ToolChoice`; `stream: optional boolean`; `output_config: optional OutputConfig`.
- Messages (L): "Our models are trained to operate on alternating `user` and `assistant` conversational turns... Consecutive `user` or `assistant` turns in your request will be combined into a single turn."
- 2.x typing (L migration): "A message written as a dict literal, such as `{"role": "user", "content": "Hello"}`, needs no change." `MessageParam` is now a union of `UserMessageParam`, `AssistantMessageParam`, `SystemMessageParam`; "Calling either name now raises a `TypeError`... Write the message as a dict: `message: MessageParam = {"role": "user", "content": "Hello"}`". "A dict whose `role` is a variable that can hold more than one role matches no type in the union, so build the dict for one role at a time" (matters for mypy strict).
- Conclusion: standard shapes; build message dicts one role at a time for strict mypy.

### B2. Effort
- L `build-with-claude/effort`: "Set `output_config.effort` on the request. With no value, the model's default level applies." API reference: `effort: optional "low" or "medium" or "high" or 2 more or null` "Valid values are `low`, `medium`, `high`, `xhigh`, or `max`."
  ```python
  output_config={"effort": "high"},  # low | medium | high | xhigh | max   (B README)
  ```
- Per model (L effort page):
  - Opus 5.5: "Claude Opus 5.5 supports all five effort levels, and `medium` is the default."
  - Sonnet 5.5: "Claude Sonnet 5.5 supports all five effort levels, and `high` is the default on the Claude API."
  - Haiku 5.5: "Claude Haiku 5.5 supports all five effort levels, and `medium` is the default."
  - Also: "Most Claude models default to high effort...; Claude Opus 5.5 and Claude Haiku 5.5 default to medium." and "Setting `effort` to the model's default (`"medium"` on Claude Opus 5.5 and Claude Haiku 5.5, `"high"` on other models) produces exactly the same behavior as omitting the `effort` parameter entirely."
  - B agrees (Opus 5.5 section: "The API default is `medium`... **Set `effort` explicitly**"; Sonnet 5.5: "the Claude API default is `high`"; Haiku 5.5: "the default is **`medium`**... so sending `"medium"` is the same as omitting the parameter").
- "Don't pass `adaptive` as an `effort` value: `adaptive` is a thinking mode, not an effort level." (L)
- Changing top-level effort between requests invalidates the prompt cache (B); it does NOT break the thinking prefix check: L prefix-checks "What doesn't count": "`model`, `effort`, `max_tokens`, `tool_choice`, `metadata`, `thinking.display`, and other parameters".
- Sonnet 5.5 recommended starting points (B): "`medium` for agentic coding and multistep tool use; `low` for chat, content generation, classification, extraction, and search."
- Conclusion: all three models accept all five values via `output_config={"effort": ...}`; sending one explicit value is fine on all three.

### B3. Thinking parameter rules (L `build-with-claude/thinking`, "Configuring thinking" table, verbatim rows)
| Model | No `thinking` field | `"adaptive"` | `"enabled"` with `budget_tokens` | `"between_tools"` | `"disabled"` |
|---|---|---|---|---|---|
| Claude Opus 5.5 | Adaptive thinking | Adaptive thinking | 400 error | 400 error | 400 error |
| Claude Sonnet 5.5 | Adaptive thinking | Adaptive thinking | 400 error | Up-front thinking off at `high` effort or below | 400 error |
| Claude Haiku 5.5 | Adaptive thinking | Adaptive thinking | 400 error | 400 error | Thinking off at `high` effort or below |

- "On Claude 5 and later models and Claude Mythos Preview, thinking is already on and needs no configuration. `display` defaults to `"omitted"` on these models, so the thinking text is hidden until you opt in. Opt in with `thinking: {"type": "adaptive", "display": "summarized"}`."
- Errors (L `api/errors` "Thinking cannot be disabled"): Opus 5.5 `disabled` -> `"thinking.type.disabled" is not supported for this model. Use "thinking.type.adaptive" and "output_config.effort" to control thinking behavior.` Sonnet 5.5 `disabled` -> `To turn thinking off on this model, send "thinking": {"type": "between_tools"} instead of {"type": "disabled"}...` "Claude Sonnet 5.5 and Claude Haiku 5.5 also reject `"enabled"` with a 400 error." "Omit the `thinking` parameter and the request runs with adaptive thinking."
- B (Opus 5.5): "Omit the `thinking` field or send `{type: "adaptive"}`, which is equivalent." B (Haiku 5.5): "Claude Haiku 5.5 runs adaptive thinking when the request doesn't set `thinking`".
- Omitted display text: B (Haiku): "Each `thinking` block comes back with an empty `thinking` field and only a `signature`... A serializer that skips empty blocks removes the thinking - keep the block even when its text is empty."
- Conclusion: the safe common shape for all three models is to omit `thinking` (adaptive). Never send `disabled` or `enabled`.
- `thinking` plus `max_tokens`: B: "Thinking counts toward `max_tokens` even though its text isn't returned under the default `display`", so a small cap can yield `stop_reason: "max_tokens"` after a `thinking` block and before any text.

### B4. `temperature`
- L `build-with-claude/thinking` "Sampling parameters": "On Claude ... Claude Opus 5.5, ... Claude Sonnet 5.5, ... and Claude Haiku 5.5, non-default `temperature`, `top_p`, or `top_k` values return a 400 error on every request... Starting with API version `2026-10-21`, a request that includes `temperature`, `top_p`, or `top_k` at any value returns a 400 error on every model."
- B `shared/api-version-migration.md`: "On `2026-10-21`, a Messages request that sends `temperature`, `top_p` or `top_k` returns a 400 error on every model - even at its default value, such as `"temperature": 1`."
- B `python/claude-api/sdk-upgrade.md` Step 6 (1.x): "`temperature`, `top_p`, `top_k` are no longer accepted by `messages.create()`... (passing them is a `TypeError`)".
- L API reference for `messages.create` lists no `temperature` body parameter.
- Conclusion: do NOT send `temperature` (nor top_p/top_k); 2.17.0 sends API version 2026-10-21 and the API 400s on them.

### B5. Recommended non-streaming `max_tokens`
- No single recommended value is stated. Facts:
  - L `build-with-claude/thinking` "Long requests": "The SDK requires streaming when `max_tokens` is greater than 21,333, to avoid HTTP timeouts on long-running requests. This is a client-side validation, not an API restriction."
  - L Python SDK: "The SDK raises a `ValueError` if a non-streaming request is expected to take longer than approximately 10 minutes. Passing `stream=True` or overriding the `timeout` option at the client or request level disables this error."
  - B Haiku 5.5 section: "(stream above ~16K, as on every model)" - differs from the live 21,333 figure; live is current.
  - Examples: B uses `max_tokens=16000` for tool loops; L tool-use overview uses 1024; effort page: "Starting at 64k tokens and tuning from there is a reasonable default" (only for xhigh/max long agentic coding, Opus 5/4.8/4.7; B says 64K "has worked well" for long agentic coding turns on Opus 5.5/Sonnet 5.5).
  - Model max output: 128K for Opus 5.5, Sonnet 5.5, Haiku 5.5 (L).
  - Thinking tokens count toward the limit (B).
- Conclusion: keep `max_tokens` <= 21,333 to avoid the SDK's client-side streaming requirement; 16000 is the value the bundled loop example uses. A final value is a project decision, not set by the docs.

---

## C. Tools

### C1. Definition shape
- L `agents-and-tools/tool-use/define-tools`: user-defined tool has `name`, `description` ("A detailed plain text description of what the tool does, when it should be used, and how it behaves."), `input_schema` ("A JSON Schema object defining the expected parameters for the tool."), optional `input_examples`; other optional properties include `cache_control`, `strict`, `defer_loading`, `allowed_callers`.
  ```json
  {
    "name": "get_weather",
    "description": "Get the current weather in a given location",
    "input_schema": {
      "type": "object",
      "properties": {
        "location": {"type": "string", "description": "The city and state, e.g. San Francisco, CA"},
        "unit": {"type": "string", "enum": ["celsius", "fahrenheit"], "description": "..."}
      },
      "required": ["location"]
    }
  }
  ```
- L API reference: "`description`: Optional, but strongly-recommended description of the tool."

### C2. Tool name constraint
- L define-tools: "`name` | The name of the tool. Must match the regex `^[a-zA-Z0-9_-]{1,128}$`."

### C3. `strict: true`
- L `strict-tool-use`: "Setting `strict: true` on a tool definition guarantees Claude's tool inputs match your JSON Schema by constraining the model's token sampling to schema-valid outputs"; "Set `"strict": true` as a top-level property in your tool definition, alongside `name`, `description`, and `input_schema`."
- Schema requirements, L `build-with-claude/structured-outputs` "JSON Schema limitations": "`required` and `additionalProperties` (must be set to `false` for objects)". Not supported (400): recursive schemas, `oneOf`, `not`, external `$ref`, "Numerical constraints (such as `minimum`, `maximum`, `multipleOf`)", "String constraints (`minLength`, `maxLength`)", "Array constraints beyond `minItems` of 0 or 1", `additionalProperties` other than `false`. "If you use an unsupported feature, you'll receive a 400 error with details."
- B `python/claude-api/tool-use.md`: `tools=[{**tool, "strict": True} for tool in tools],  # schemas must set additionalProperties: false`; B tool-use-concepts: "`additionalProperties: false` (required for all objects)".
- Supported on all three models (L structured-outputs page lists Opus 5.5, Sonnet 5.5, Haiku 5.5).
- SDK `messages.create` does not transform the schema (transformation is in helpers, L "How SDK transformation works"); so the adapter must send a schema that already complies.
- Conclusion: with `strict: true`, every object in `input_schema` needs `additionalProperties: false`, and min/max/length-type constraints must be absent.

### C4. Forced `tool_choice`
- L `api/errors` "Forced tool use not supported": "Claude Fable 5.2, Claude Mythos 5.2, **Claude Opus 5.5, Claude Sonnet 5.5**, Claude Fable 5.1, and Claude Mythos 5.1 don't support forced tool use. Sending `tool_choice: {"type": "any"}` or `tool_choice: {"type": "tool", "name": "..."}` to any of these models, including on the token counting endpoint, returns a 400 `invalid_request_error`: `tool_choice: type "tool" and "any" are not supported for this model.` `tool_choice: {"type": "auto"}` (the default) and `{"type": "none"}` are accepted."
- Haiku 5.5 is NOT in that list: L define-tools: "models with thinking on by default, such as Claude Opus 5 and Claude Haiku 5.5, accept it, but a forced call skips thinking". B Haiku section: "Claude Haiku 5.5 accepts a forced `tool_choice` (`any` or a named tool)... but the response then starts with the tool call and has no `thinking` block."
- B tool-use.md: "auto does not guarantee a call - check for a tool_use block and re-prompt if none came back".
- Conclusion: forced tool_choice 400s on Opus 5.5 and Sonnet 5.5 (accepted on Haiku 5.5). Use default auto on all three.

---

## D. Responses

### D1. Content blocks
- L tool use: "`id`: A unique identifier for this particular tool use block... `name`: The name of the tool being used. `input`: An object containing the input being passed to the tool, conforming to the tool's `input_schema`."
  ```json
  {"type": "tool_use", "id": "toolu_01A09q90qw90lq917835lq9", "name": "get_weather", "input": {"location": "San Francisco, CA", "unit": "celsius"}}
  ```
- Text block: `{"citations": null, "text": "Hi! My name is Claude.", "type": "text"}` (L API reference response).
- Thinking block (L thinking-tool-workflows): `{"type": "thinking", "thinking": "...", "signature": "BDaL4VrbR2Oj0hO4XpJxT28J5T...."}`. L API reference `ThinkingBlockParam`: `type: "thinking"`, `signature: string`, `thinking: string`. Also `redacted_thinking` blocks exist (`RedactedThinkingBlockParam`; L: "`redacted_thinking` blocks are a distinct content block type returned when thinking is safety-redacted").
- B README: "response.content is a list of content block objects (TextBlock, ThinkingBlock, ToolUseBlock, ...). Check .type before accessing .text." Progress-update `thinking` blocks may appear before a `tool_use` on Opus 5.5 / Sonnet 5.5 (B): "notes longer than a sentence or two come back as progress-update `thinking` blocks".

### D2. `stop_reason` values
- L API reference:
  - `"end_turn"`: the model reached a natural stopping point
  - `"max_tokens"`: we exceeded the requested `max_tokens` or the model's maximum
  - `"stop_sequence"`: one of your provided custom `stop_sequences` was generated
  - `"tool_use"`: the model invoked one or more tools
  - `"pause_turn"`: we paused a long-running turn. You may provide the response back as-is in a subsequent request to let the model continue.
  - `"refusal"`: when streaming classifiers intervene to handle potential policy violations
  - `"model_context_window_exceeded"`: we exceeded the model's context window
  - "In non-streaming mode this value is always non-null."
- `pause_turn` arises with server tools (L/B: "A server-tool loop reached its iteration limit"); the project has only client tools, so not expected.
- B README table lists six values (omits `model_context_window_exceeded`); live lists seven. Live wins.
- Conclusion: the adapter must map at least `end_turn`, `tool_use`, `max_tokens`, `refusal`; treat `stop_sequence`, `pause_turn`, `model_context_window_exceeded` as unexpected/error.

### D3. `stop_details` on refusal
- L API reference: `stop_details: RefusalStopDetails or null`; `type: "refusal"`; `category: "cyber" or "bio" or "frontier_llm" or 2 more or null` (the five: `cyber`, `bio`, `frontier_llm`, `reasoning_extraction`, `general_harms`); `explanation` ; "This is `null` when the `stop_reason` has no additional detail to report."
- L refusals-and-fallback: "`explanation`: a human-readable description. The text is not stable, so display it rather than parse it." "`category` and `explanation` are both `null` when the refusal does not map to a named category. That `null` is a normal, permanent value." "`recommended_model`: present only on requests that set `fallbacks`". "`stop_details` itself is `null` for every stop reason other than `refusal`."

### D4. Final answer versus tool request
- L: "Claude responds with `stop_reason: "tool_use"` and one or more `tool_use` blocks." B tool-use-concepts: "Loop until `stop_reason == "end_turn"`, always append the full `response.content`". Also L tool-use: "check for a tool_use block and re-prompt if none came back" (B).
- Discriminate on `stop_reason`, read blocks by `type`, never by position (B: "Read content blocks by `type`, not by position... code that reads the first content block as the answer (`response.content[0].text`) breaks").
- Caution: the bundled manual-loop example only handles `end_turn` and `pause_turn` and otherwise assumes `tool_use`; it does not handle `refusal` or `max_tokens`. The adapter must branch on all values.

---

## E. Tool results and history

### E1. Follow-up user message
- L handle-tool-calls:
  - "`tool_use_id`: The `id` of the `tool_use` block that this result answers."
  - "`content` (optional): The result of the tool as a string or a list of content blocks."
  - "`is_error` (optional): Set to `true` if the tool failed or the call was invalid."
  ```json
  {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_01A09q90qw90lq917835lq9", "content": "15 degrees"}]}
  ```
- B tool-use.md: `{"type": "tool_result", "tool_use_id": ..., "content": "Error: ...", "is_error": True}`.

### E2. One user message for all results; ordering
- L handle-tool-calls: "Add a `user` message with one `tool_result` block for each `tool_use` block in that content, even if the tool failed." "Tool result blocks must immediately follow their corresponding tool use blocks in the message history. You cannot include any messages between the assistant's tool use message and the user's tool result message." "the `tool_result` blocks must come FIRST in the content array. Any text must come AFTER all tool results." Error hint: "tool_use ids were found without tool_result blocks immediately after".
- L parallel-tool-use: "**Wrong:** a separate user message for each tool result / **Correct:** all tool results together in a single user message". B: "send all results back in a single `user` message".
- Mid-turn user text (B Sonnet 5.5/Haiku 5.5): "Never put user text inside a `tool_result` block".

### E3. Echo `response.content` unchanged as the assistant turn
- L handle-tool-calls: "In a new request, keep the earlier messages and add the response's `content` unchanged as an `assistant` message."
- L thinking: "Pass every `thinking` block back to the API complete and unmodified, alongside the `tool_use` block it accompanied." "Required: within a tool-use turn, pass thinking blocks back." "Within the latest assistant message, the sequence of consecutive `thinking` blocks must match what the model generated in the original request: you can't rearrange, edit, or partially drop them. This includes `redacted_thinking` blocks." "Modified thinking blocks are rejected with a 400 error."
- L `api/errors` "Thinking blocks cannot be modified": 400 `invalid_request_error`; message "contains": "`thinking` or `redacted_thinking` blocks in the latest assistant message cannot be modified. These blocks must remain as they were in the original response." "pass back every `thinking` and `redacted_thinking` block from the assistant turn exactly as received, including blocks whose `thinking` field is empty. If your application filters content blocks by type before resending, include both `thinking` and `redacted_thinking`."
- L thinking-tool-workflows: "dropping thinking blocks loses the reasoning in them, even without an error."
- L: "A tool-use loop is one assistant turn."; "you can't toggle thinking in the middle of a turn".
- Dropped vs altered: dropped block in latest turn -> 400 (sequence must match); the one exception: "text placed in the empty `thinking` field of an omitted block is ignored rather than rejected." (L).
- Docs pass the SDK objects directly: `{"role": "assistant", "content": response.content}`. Whether `response.content` pydantic objects vs `.to_dict()`/`model_dump()` output serialise identically on replay is **not confirmed** (B shows `message.to_dict()` and `to_json()` exist).

### E4. Preserved-thinking / history-editing rules (Sonnet 5.5, Opus 5.5, Haiku 5.5)
- Retention (L thinking, "Thinking block preservation by model"): "Keep all prior turns: Claude Opus 4.5 and later Opus models, Claude Sonnet 4.6 and later Sonnet models, Claude Haiku 5.5, ..."; "Pass all thinking blocks back in multi-turn conversations, and the API automatically filters them".
- Model binding (L/B): blocks are readable only by the producing model and some others; "Keep passing blocks back unchanged when you switch models; don't strip them yourself." For these three models: Opus 5.5 reads Sonnet 5.5 and Haiku 5.5 blocks on the Claude API; Sonnet 5.5 reads Haiku 5.5 blocks; Haiku 5.5 reads neither Opus 5.5 nor Sonnet 5.5; unreadable blocks "drops ... unbilled". Relevant only if the model setting changes mid-conversation (a conversation should stay on one model).
- Account binding (B Sonnet 5.5 / Haiku 5.5): "A block Claude Sonnet 5.5 produced works only in the account that produced it, or in an account linked to it; another account's blocks are dropped and the request succeeds".
- Prefix check (L `preserved-thinking/prefix-checks`): "A prefix check fails if `system`, `tools`, or an earlier message changed after Claude produced a block. It also fails if a thinking block between others was left out or moved." Three habits: "1. Send each assistant turn back exactly as the API returned it, including thinking blocks whose text is empty. 2. Build `system` and `tools` once for each conversation, and send that copy every time. 3. Put every update in a new message at the end, and leave it there."
- Outcome (L table): Opus 5.5, Sonnet 5.5, Haiku 5.5 -> "Possible 400 error" ("a request that fails the prefix check might get a 400 error or no error. When no error is returned, the failing blocks reach the model... you're billed for them"). Error text (L `api/errors`): `messages.{i}.content.{j}: Invalid `signature` in `thinking` block. The block is bound to a different conversation. Remove the block, or set `thinking.block_binding.prefix_mismatch_behavior` to "drop_block".`
- B (bundled, differs in framing): "enforced by default for accounts created on or after August 31, 2026, 00:00 UTC (... on those accounts a request that replays a block after such an edit is a 400)"; older accounts opt in by setting `thinking.block_binding.prefix_mismatch_behavior`. Live page does not repeat the account-date rule for the Claude API (it gives the date only for Bedrock and Google Cloud Google-managed). Both say: handle both outcomes; keep history append-only.
- `block_binding` and `prefix_mismatch_behavior` need beta header `thinking-binding-controls-2026-08-01`; "Sending `thinking.block_binding` without the `thinking-binding-controls-2026-08-01` beta header returns a 400". B Sonnet 5.5/Haiku 5.5: "`block_binding` works only with `thinking: {"type": "adaptive"}`".
- What does not count as a change (L): `model`, `effort`, `max_tokens`, `tool_choice`, `metadata`, `thinking.display`; "JSON formatting or key order"; `cache_control` markers.
- Allowed removals (B): "removing a *leading* run of thinking blocks, oldest first..., a trailing run, or all of them". L: "you can leave out the oldest, the newest, or all of them, but not one in between."
- Corruption: "A tampered or undecryptable signature is a different failure: ... always a 400" (B).
- Conclusion: store assistant `content` exactly as returned; resend `system` and `tools` byte-identical every request; only append.

---

## F. Refusals

- Wire (L refusals-and-fallback): "A refusal is a successful HTTP 200 response with `stop_reason: "refusal"`". Same in B: "A classifier decline arrives as a normal HTTP 200 with `stop_reason: "refusal"` and a `stop_details` object naming the category". So no SDK exception is raised; it is a normal `Message`.
- Categories (L): `cyber`, `bio`, `frontier_llm`, `reasoning_extraction`, `general_harms`. Billing before output: not billed for `cyber`, `general_harms`; billed for `bio`, `frontier_llm`, `reasoning_extraction`. "The request still counts against your rate limits."
- Per model (B): Opus 5.5 -> `cyber`, `bio`, `reasoning_extraction` (and others "..."); L says `reasoning_extraction` may be returned by Opus 5.5, Sonnet 5.5, Haiku 5.5. Sonnet 5.5 (B): five categories `cyber`, `bio`, `frontier_llm`, `reasoning_extraction`, `general_harms`. Haiku 5.5 (B): "four categories": `cyber`, `bio`, `frontier_llm`, `general_harms` (the L page lists Haiku 5.5 as possibly returning `reasoning_extraction`, so B's "four" and L differ; live is current). Opus 5.5 full list is not enumerated per model in B beyond "broader safety-classifier set (`bio` joins `cyber` and `reasoning_extraction`)".
- Branch rule (L Common pitfalls): "Branch on `stop_reason` or `stop_details.type`, not on `content` or the inner `stop_details` fields. The `stop_details` object is always present on a refusal, but its `category` and `explanation` fields can be `null`." B: "Branch on `stop_reason`, never on `stop_details`".
- Content may be empty ("`content` is empty (pre-output)") or partial; "treat any partial output as incomplete and discard it" (L).
- `reasoning_extraction`: "This category has no recommended fallback model, so change the prompt rather than retry the request." Avoid asking the model to write its reasoning into the answer or tool inputs (a `reasoning`/`trace` field in tool input or JSON output counts, L).
- Server-side `fallbacks` (facts only; project does not use it):
  - L: "Server-side fallback is in beta on the Claude API and on Claude Models on Google Cloud (Anthropic managed)." Needs beta `server-side-fallback-2026-07-01` via `client.beta.messages.create(..., betas=[...], fallbacks=[{"model": "..."}])` (B example; array form also accepts `-2026-06-01`).
  - Opus 5.5: supported (B: targets read from `allowed_fallback_models`, "expect Claude Opus 5 / claude-opus-4-8"). Sonnet 5.5: supported (B: "retries `cyber` and `frontier_llm` declines on Claude Sonnet 5; it doesn't retry `bio`, `reasoning_extraction`, or `general_harms`"). Haiku 5.5: none: "Claude Haiku 5.5 has no server-side fallback: with `fallbacks: "default"`, a declined request stays declined, and a list of fallback models returns a 400 error." (L) The live availability table does list Haiku 5.5 in a "Beta" row, which conflicts with that sentence; the explicit prose (L and B) says no.
  - "Fallbacks are not automatic on the API - a request without them simply stops on a refusal" (B). It triggers on policy declines only (B).
  - A fallback model runs without the original's thinking blocks except specific pairs (B).

---

## G. Errors (Python)

- Import path: all classes are in the `anthropic` package: "These classes are in the `anthropic` package unless a row names another." (L `api/errors`, Python tab). Example `import anthropic; except anthropic.RateLimitError`.
- Table (L, verbatim):
  - 400 `BadRequestError`; 401 `AuthenticationError`; 403 `PermissionDeniedError`; 404 `NotFoundError`; 409 `ConflictError`; 413 `ContentTooLargeError`; 422 `UnprocessableEntityError`; 429 `RateLimitError`; 504 `GatewayTimeoutError`; 529 `OverloadedError`
  - "Every 5xx, such as 500, 504, and 529 | `InternalServerError`"
  - "Every error response | `APIStatusError`"
  - "A client timeout (the SDK stopped waiting) | `APITimeoutError`"
  - "Every connection failure before a response arrives (including a client timeout) | `APIConnectionError`"
  - "A connection that drops or stalls in mid-stream | `httpx2.TransportError`" (streaming only)
  - "Every error in this table except a dropped stream | `APIError`"
  - "For a status that has no row, such as 402, catch `APIStatusError` and compare its `status_code`."
- Hierarchy statements: L Python SDK: "The SDK raises a subclass of `anthropic.APIError` when it can't connect to the API or when the API returns an error response (4xx or 5xx)." "`APIConnectionError` | The SDK can't reach the API, or the request times out (the subclass `APITimeoutError`)". B error-codes: "`APIConnectionError`... is a subclass of `APIError`, and in Python a sibling of `APIStatusError`"; "The >=500 class also catches a 504 or 529, so catch those first." L: "A class also catches its subclasses, so put the narrower class first. For example, `RateLimitError` also catches `EnforcedSpendLimitReachedError`." So: `APIError` > {`APIStatusError` > {status classes}, `APIConnectionError` > `APITimeoutError`}; `GatewayTimeoutError` and `OverloadedError` are narrower than `InternalServerError` (stated by B's "catch those first"; the exact class tree beyond these statements is not printed in the docs - not confirmed).
- Useful attributes (L Python SDK / handle-errors): `e.status_code`, `e.type` ("error.type"), `e.request_id`, `e.response` (raw `httpx2.Response`), `__cause__` on `APIConnectionError`; `e.message` (B README). Python also has `e.error_code` / `e.details` for coded errors (`anthropic.EnforcedSpendLimitReachedError`, "Python (2.5.0)" per B error-codes).
- Error-codes 429: "A tier spend-cap 429 has no `retry-after` header and keeps failing until access resumes... A spend-cap 429 keeps failing until access resumes, so limit your retries after a 429." (L). Branch on type/status/`error.details.error_code`, never message text (B: "never match or parse them in code").
- Automatically retried (L): connection errors, timeouts, 408, 409, 429, and 5xx ("500 and above"), 2 retries by default; `x-should-retry` header overrides. Not retried: 400, 401, 403, 404, 413, 422 (not in the list). Mid-stream errors are not retried (not relevant; no streaming).
- Authentication failure vs permission vs not-found: 401 `AuthenticationError` ("an API key that's malformed, revoked, or expired"), 403 `PermissionDeniedError`, 404 `NotFoundError` (also unknown/unavailable model: B "A model that does not exist and a model your organization cannot use return the same response"). Overloaded: 529 `OverloadedError`.
- B README's chain: `BadRequestError`, `AuthenticationError`, `PermissionDeniedError`, `NotFoundError`, `RateLimitError`, `APIStatusError` (`e.status_code >= 500`), `APIConnectionError`.

---

## H. JSON examples

### H1. Response with `stop_reason: "tool_use"`, one thinking block, one tool_use block
**No full example in the docs.** Closest documented fragments:
- Content array (L `build-with-claude/thinking-tool-workflows`, "Output"):
  ```json
  {
    "content": [
      {
        "type": "thinking",
        "thinking": "The user wants to know the current weather in Paris. I have access to a function `get_weather`...",
        "signature": "BDaL4VrbR2Oj0hO4XpJxT28J5T...."
      },
      {
        "type": "tool_use",
        "id": "toolu_01CswdEQBMshySk6Y9DFKrfq",
        "name": "get_weather",
        "input": {"location": "Paris"}
      }
    ]
  }
  ```
- Partial envelope with `stop_reason: "tool_use"` (L `agents-and-tools/tool-use/handle-tool-calls`; text + tool_use, no thinking, no `type`/`usage`):
  ```json
  {
    "id": "msg_01Aq9w938a90dw8q",
    "model": "claude-opus-5-5",
    "stop_reason": "tool_use",
    "role": "assistant",
    "content": [
      {"type": "text", "text": "I'll check the current weather in San Francisco for you."},
      {"type": "tool_use", "id": "toolu_01A09q90qw90lq917835lq9", "name": "get_weather", "input": {"location": "San Francisco, CA", "unit": "celsius"}}
    ]
  }
  ```
- The complete envelope field set is in H2 below (L API reference). Combining the pieces into one full tool_use response would be assembling, not quoting.

### H2. Final `end_turn` text response (L `api/messages/create`, "Response (200)", verbatim)
```json
{
  "id": "msg_013Zva2CMHLNnXjNJJKqJ2EF",
  "container": {
    "id": "container_011CpZohnwH4vuy7gazohgSP",
    "expires_at": "2019-12-27T18:11:19.117Z",
    "skills": [{"skill_id": "pdf", "type": "anthropic", "version": "latest"}]
  },
  "content": [{"citations": null, "text": "Hi! My name is Claude.", "type": "text"}],
  "diagnostics": null,
  "model": "claude-opus-5-5",
  "role": "assistant",
  "stop_details": null,
  "stop_reason": "end_turn",
  "stop_sequence": null,
  "type": "message",
  "usage": {
    "cache_creation": {"ephemeral_1h_input_tokens": 0, "ephemeral_5m_input_tokens": 0},
    "cache_creation_input_tokens": 2051,
    "cache_read_input_tokens": 2051,
    "inference_geo": "global",
    "input_tokens": 2095,
    "output_tokens": 503,
    "output_tokens_details": {"thinking_tokens": 0},
    "server_tool_use": {"web_fetch_requests": 2, "web_search_requests": 0},
    "service_tier": "standard",
    "speed": "standard"
  }
}
```
(The `container` and `server_tool_use` fields are part of the reference example; a minimal example from L `handling-stop-reasons` "Example response" is `{"id": "msg_01234", "type": "message", "role": "assistant", "content": [{"type": "text", "text": "Here's the answer to your question..."}], "stop_reason": "end_turn", "stop_sequence": null, "stop_details": null, "usage": {"input_tokens": 100, "output_tokens": 50}}`. That minimal one has no `model` field.)

### H3. Refusal response (L `refusals-and-fallback`, "What a refusal looks like", verbatim)
```json
{
  "id": "msg_01XFUDYJgAACzvnptvVoYEL",
  "type": "message",
  "role": "assistant",
  "model": "claude-fable-5",
  "content": [],
  "stop_reason": "refusal",
  "stop_details": {
    "type": "refusal",
    "category": "cyber",
    "explanation": "This request was declined because it could enable cyber harm."
  },
  "usage": {"input_tokens": 412, "output_tokens": 0}
}
```
(Docs example names `claude-fable-5`; no per-model example for the three project models.)

### H4. Error bodies
- Documented shape (L `api/errors`, "Error shapes", verbatim; this example is a 404):
  ```json
  {
    "type": "error",
    "error": {"type": "not_found_error", "message": "The requested resource could not be found."},
    "request_id": "req_011CSHoEeqs5C35K2UUqR7Fy"
  }
  ```
- **429**: only the spend-cap variant has a documented full body (L `api/errors`, "Error codes", verbatim):
  ```json
  {
    "type": "error",
    "error": {
      "type": "rate_limit_error",
      "message": "You have reached your API usage limits: ...",
      "details": {"error_code": "enforced_spend_limit_reached"}
    },
    "request_id": "req_018EeWyXxfu5pfWkrYcMdjWG"
  }
  ```
  No full example for a plain per-minute 429 (error.type is `rate_limit_error`; a plain 429 has no `details`, per "On the Messages API, the spend-cap response adds a code").
- **401**: no full example in the docs. Closest documented facts: status 401 -> `error.type` `authentication_error` (L `api/errors`: "401 - `authentication_error`"); the envelope is the shape above. A 400 example body (B error-codes):
  ```json
  {"type": "error", "error": {"type": "invalid_request_error", "message": "messages: roles must alternate between \"user\" and \"assistant\""}, "request_id": "req_011CSHoEeqs5C35K2UUqR7Fy"}
  ```
  A 401 canned body built from the envelope with `"type": "authentication_error"` is composition, not a quote.
- Status/type table (B error-codes): 400 `invalid_request_error`, 401 `authentication_error`, 402 `billing_error`, 403 `permission_error`, 404 `not_found_error`, 409 `conflict_error`, 413 `request_too_large`, 429 `rate_limit_error`, 500 `api_error`, 504 `timeout_error`, 529 `overloaded_error`.
- Response header `request-id` appears as `request_id` in bodies; SDK exposes it as `e.request_id` on errors and `message._request_id` on success.

---

## I. Things that could break the plan

1. **Sampling parameters.** `temperature`/`top_p`/`top_k` at any value return 400 on every model with API version 2026-10-21 (what 2.x sends). The adapter must not send `temperature`.
2. **`thinking` disabled/enabled.** Do not send `thinking: {"type": "disabled"}` (400 on Opus 5.5 and Sonnet 5.5; allowed on Haiku 5.5 only at effort <= `high`) or `{"type": "enabled", "budget_tokens": N}` (400 on all three). Omit `thinking`. `between_tools` is accepted by Sonnet 5.5 only (400 elsewhere), so a single request body for all three models cannot use it.
3. **Forced `tool_choice`** 400s on Opus 5.5 and Sonnet 5.5 (not Haiku 5.5). Use auto only.
4. **No model rejects an explicit effort value.** All five levels are accepted on all three models. The default differs (Opus 5.5 and Haiku 5.5 `medium`; Sonnet 5.5 `high`), so one explicit value gives the same behavior as omitting only on the model where it equals the default.
5. **No requirement to stream** (it is optional), but the SDK enforces a client-side check: `ValueError` if the non-streaming request is expected to take longer than about 10 minutes, and "requires streaming when `max_tokens` is greater than 21,333". Keep `max_tokens` <= 21,333 (or set an explicit `timeout`, which disables the error). Thinking tokens count against `max_tokens`; too small a value gives `stop_reason: "max_tokens"` after a thinking block with no text.
6. **Thinking-block replay.** Altering/dropping a block in the latest assistant turn -> 400 "cannot be modified". Changing `system`, `tools`, or earlier messages between requests -> possible 400 "bound to a different conversation" on all three models. The adapter must freeze `system` and `tools` per conversation (byte-identical, same order is safe: "reordering `tools` without changing them" is allowed per B) and only append. Keep empty-`thinking` blocks.
7. **Refusal is HTTP 200**, not an exception; `content` may be empty; `stop_details` and its fields may be `null`.
8. **SDK 2.x auth header** is `Authorization: Bearer <key>`; tests asserting `x-api-key` will fail. Passing both `api_key` and `auth_token` raises `ValueError`.
9. **Retries in tests.** Canned 408/409/429/5xx are retried (2 retries, backoff 0.5 to 8 s, `retry-after` honoured). Tests that expect an immediate error should set `max_retries=0` or send `x-should-retry: false`.
10. **HTTP library.** `http_client` must be an `httpx2` client; `httpx.Client` raises `TypeError`. The project must `import httpx2` (declared dependency `httpx2>=2.0`).
11. **Bundled README is 1.x text.** Statements like "anthropic 1.x is built on httpx2" and "Python 3.10+" are 1.x-era; 2.17.0 metadata (PyPI) confirms `httpx2<3,>=2.0.0` and `>=3.10`. Python 3.14 compatibility of 2.17.0 is not stated in the docs read (PyPI `requires_python` is `>=3.10`; classifiers not checked).
12. `claude-haiku-5-5` and `claude-sonnet-5-5` have different max-token/prefill/other limits only as listed; prefill (last assistant message) 400s on all of them, so the history must always end with a user turn (true for a tool loop).
13. Tool schema with `strict: true` needs `additionalProperties: false` on every object, and no `minimum`/`maximum`/`minLength`/`maxLength`, else 400.

## Not confirmed (neither source settles)
- That SDK debug logging or `repr(client)` never exposes the Python API key.
- Exact Python exception subclass tree (e.g. that `OverloadedError` and `GatewayTimeoutError` subclass `InternalServerError`) beyond the quoted statements.
- That `anthropic.Anthropic(http_client=DefaultHttpxClient(transport=httpx2.MockTransport(handler)))` works as written (inferred from two separate documented snippets).
- Whether serialising `response.content` with `.to_dict()`/`model_dump()` and replaying it is accepted byte-for-byte; docs only show passing `response.content` objects directly.
- Whether, on the Claude API, accounts created before 2026-08-31 can get "no error" on a prefix-check failure for these three models (B says yes via the account-date rule; L says "Possible 400 error" and gives the date rule only for Bedrock and Google Cloud).
- Full single-document example JSON for a `tool_use` response that contains a thinking block; a full 401 body; a full plain (non-spend-cap) 429 body; a refusal example for the three project models.
- The category list per model for Opus 5.5 (B names `cyber`, `bio`, `reasoning_extraction`; L's table is generic).
- Python 3.14 support statement for 2.17.0.

---

**Comment 5 of 21 · The-Pied-Piper · 2026-12-03 20:51 UTC**

## Change of order: built in parallel on top of #16 (2026-12-03)

The owner asked in the coordinator session, verbatim: "since they are not connected directly but rather through prots can we not start the service and port tickets in parallel?" In answer, #16 ("Ports and fakes") now defines every port, the tool interface and the test fakes first, and #3, #4 and #5 are then worked side by side. This comment is current where it differs from the body above.

**Depends on:** #16 (and through it #2, which is merged). Not on the other two of #3, #4 and #5.

**What this ticket still builds:** the tool loop, the search tool, the ask use case, the instructions, the Claude adapter and the `ask` command with citations.

**What changed.** The language model port, the tool interface, the tool result type and the scripted model move to #16.

**Working rules while three tickets are open at once**
- The names of the ports, the tool interface and the fakes are those recorded on #16. This ticket uses them as they are; if one does not fit, that is reported to the coordinator and not changed here.
- Three files are touched by all three tickets: `src/cloudnova/wiring.py`, `src/cloudnova/adapter/cli/__init__.py` and `pyproject.toml` (with `uv.lock`). Each ticket adds only its own lines to them. Whichever merges later is rebased, and a conflict that is more than both sides' lines kept is reviewed again.
- Until the other two merge, this ticket's tests use #16's fakes for anything the others build.

---

**Comment 6 of 21 · The-Pied-Piper · 2026-12-03 20:54 UTC**

## Start of work: branch, library, and where the names come from (2026-12-03)

- Branch `4-ask`, stacked on #16's branch at `892555f` (pull request #17, in review). The language model port, the tool interface, the tool result, the application errors, the scripted model and the other fakes are in the tree; their names are recorded on #16 and are used as they are.
- So that tests can be written against the real SDK, the coordinator added this ticket's dependency to the branch before the test writer started: `anthropic` 2.17.0 (which brings `httpx2` 2.17.1), with `uv.lock`, and added `anthropic` to the import contract that keeps third-party packages out of the domain and the application. `./dev.sh check` passes with it. The contract that keeps the SDK inside the Claude adapter is the implementer's to add.
- The instructions and the search tool's text are the draft the owner agreed above.
- No test calls the live model. The one live `ask` run in this ticket's acceptance is made by the coordinator, after asking the owner.

---

**Comment 7 of 21 · The-Pied-Piper · 2026-12-03 20:56 UTC**

## Three rules for the tool loop and the Claude adapter, from the review of #16 (2026-12-03)

The architecture reviewer of #16 pointed out three things the port's shape implies for this ticket. They follow from decisions already recorded (#16's assumptions 2 and 3, and this ticket's Q7), so they are written here as rules for the tests and the code, and reported to the owner as the coordinator's reading:

1. **One result per call, in the same order, errors included.** A tool call and its result carry no ID, so the Claude adapter pairs each result with the provider's tool-use ID by position. The tool loop therefore sends back exactly one result for every call the model made, in the order the calls were made. An unknown tool, invalid input or an error inside a tool produces an error result in that call's position; nothing is dropped or reordered.
2. **`start` begins a new conversation.** One model object may answer many questions (the eval does this). Each call to `start` discards any earlier conversation state in the adapter, including its message history and thinking blocks.
3. **The round limit is the loop's.** "Could not finish" is decided and reported by the tool loop and the ask use case. The port gains no extra step or error type for it.

---

**Comment 8 of 21 · The-Pied-Piper · 2026-12-03 21:07 UTC**

## Test writer's report: names and assumptions recorded before the implementer starts (2026-12-03)

The tests are written (Sonnet 5.5): six new files, 101 tests. They fail because the new modules do not exist. The branch now sits on `main` (#16 is merged). The test writer checked them against a throwaway prototype outside the worktree, using the real SDK 2.17.0 with its HTTP layer replaced: all 101 passed.

### Names the implementation must use
- `cloudnova.application.ask`: `AskUseCase(model, tools, instructions, max_rounds)` with `ask(question) -> Answer`; `Answer(text, sources)`; `ConsultedTool(tool_name, result)`; `RoundLimitReached`, an `ApplicationError` with `rounds` and `sources`. The tool loop lives in the use case; there is no separate loop module.
- `cloudnova.application.instructions`: `INSTRUCTIONS`, the agreed text.
- `cloudnova.application.search_tool`: `build_search_tool(store, embedder, top_k) -> Tool`, a tool named `search` with inputs `query`, `limit`, `account_name`, `invoice_id`.
- `cloudnova.adapter.claude`: `ClaudeLanguageModel(api_key, model, http_client=None, max_retries=2)`.
- `cloudnova.wiring`: `Adapters(model, store, embedder)` and `run(settings, argv, adapters=None)`.

### Assumptions the tests pin
1. **Start-up order for `ask`:** a blank question is a usage error (exit 2); then the key (the message names `ANTHROPIC_API_KEY`); then the database; then an empty store (the message says to run `ingest`). With no key, nothing is built and nothing is sent.
2. **Streams and exit codes:** the answer and its sources go to standard output, exit 0. The warning that no records were consulted follows the answer on standard output, exit 0. Every error goes to standard error with a non-zero exit. At the round limit, the "Could not finish" line and the sources consulted so far go to standard error, and standard output is empty.
3. **The round-limit message** is exactly `Could not finish: the model was still calling tools after 2 rounds (MAX_TOOL_ROUNDS).` (with the configured number).
4. **Request lines:** `query "<text>", account "<as typed>", <requested number> results`, or `invoice "<ID>"`. The requested number is shown, not the capped one.
5. **Search result text:** first line `Showing 5 of 1,000 invoices, nearest first` or `Initech Corp has 21 invoices; showing 5` (the stored spelling of the name); a note containing "cut" with both numbers when the request exceeded the cap; one line per invoice with the agreed fields, money as decimal text. An account name or invoice ID that matches nothing is a normal result, not an error. An invoice ID wins over a query given with it.
6. **Invalid search input** (missing or wrong-typed fields, a limit below 1, an unknown field) is an error result naming the field and the valid inputs.
7. **The Claude adapter:** sends `max_tokens` 16,000 and effort `medium`; sends no temperature, thinking setting, tool choice or streaming; maps 401, 403, 404, 429, 5xx, connection failures and timeouts to `ModelUnavailable`; maps the `refusal` stop reason to `ModelRefused`, with the provider's explanation when there is one; maps `max_tokens`, `pause_turn` and `model_context_window_exceeded` to an `ApplicationError`; replays the assistant's content, thinking blocks included, unchanged; pairs results with tool-use IDs by order; starts a fresh conversation on `start`; never shows the key.
8. **Import contracts:** `anthropic` is barred from everything but `cloudnova.adapter.claude`; the independence contract lists the Claude adapter with the others.

### Response bodies used in the adapter tests
The end-of-turn body and the refusal body are copied from the documentation as quoted above. Every other body (a tool request with a thinking block; the 401, 403, 404, 429, 500 and 529 errors; `max_tokens`, `pause_turn`, `model_context_window_exceeded`) is assembled from documented fragments and marked "assembled" beside it in the test file, because the documentation gives no full example. The live run in this ticket's acceptance is the real check of those shapes.

### One thing to reconcile with #3: the test seam in `wiring.run`
#3's tests call `run(settings, argv, embedder=...)`; this ticket's tests call `run(settings, argv, adapters=Adapters(model, store, embedder))`. Both were written at the same time. Coordinator's plan: `Adapters` is the one seam; its three members are optional, and any that is not given is built for real. #3 merges first with its keyword; when this branch is rebased onto it, the `embedder=` keyword is replaced by `Adapters(embedder=...)` in #3's code and in the four places its end-to-end test calls it, in this pull request, where both reviewers see it.

### What waits for #3
With no adapters passed, `ask` must build the real store and embedder, which are #3's. Until this branch is rebased onto #3, the composition root builds only the Claude model for real; the tests pass the store and embedder in. The real wiring is completed at the rebase, before review.

### Dependency
`httpx2` is imported directly by the adapter's signature and the tests, so the coordinator declared it in `pyproject.toml` (`httpx2>=2.0`) and added it to the third-party import contract.

---

**Comment 9 of 21 · The-Pied-Piper · 2026-12-03 21:16 UTC**

## Implementer's report, and what happens before review (2026-12-03)

**Implementer (Sonnet 5.5).** New: `application/ask.py` (the use case and the tool loop), `application/instructions.py`, `application/search_tool.py`, `adapter/claude/__init__.py`, `adapter/cli/ask_output.py`. Edited with this ticket's lines only: the CLI adapter (the `ask` command with `--all-citations`), `wiring.py` (`Adapters`, `run`, `_ask`), and the import contracts. Nothing under `tests/` was touched (checksums verified). Lint, format and types pass; 521 tests pass and 1 fails (below).

**Its choices beyond the ticket and tests**
- **Instructions and search text** are the agreed draft word for word.
- **The tool loop:** an unknown tool, or a tool that raises, becomes an error result in that call's position, so results always match calls one to one. The texts are `There is no tool named 'x'. Available tools: a, b.` and `The x tool failed: <error>`.
- **The search tool:** an invoice ID given alone fetches that invoice and the other inputs are ignored. Each invoice line reads `INV-… | account … | date … | status … | plan … | cycle … | seats … | amount EUR … | USD amount … | region … | payment method … | discount …% | churned yes/no | CSAT …`, with `none` for a missing payment method or CSAT. The note for a request above the maximum is `Note: N results were requested; the request was cut to the maximum of K.` Account names that contain the text asked for are found by reading all invoices from the store.
- **Printing:** each source prints as `N. <tool>: <request>` and then `   <count> invoices: <IDs>, and K more`; a failed call prints `   error: <text>`. The round-limit report goes to standard error: the message, a blank line, then the sources.
- **Exit codes:** a blank question exits 2; a missing key, an empty store, any application error and the round limit exit 1; no traceback is printed.
- **Start-up order:** blank question, the key, the store and embedder, the empty-store check (by reading all invoices), then the model.
- **The Claude adapter's conversation state:** `start` resets everything and stores the instructions, the tool definitions and the first user message. After a tool request it appends the assistant turn as the SDK's own content blocks, exactly as received, so thinking blocks are replayed unchanged, and remembers that step's tool-use IDs. `send_tool_results` checks the count, then appends one user message of tool results in order, paired with the IDs by position. The history only grows. The key is not kept on the adapter object.
- **Provider errors**, each mapped to `ModelUnavailable` with a plain message that never repeats the provider's text or the key: a rejected key (says to check `ANTHROPIC_API_KEY`); access denied; unknown model (says to check `CLAUDE_MODEL`); rate limit; a provider error with its HTTP status; no answer in time; could not be reached; any other refusal of the request with its status. A `refusal` stop is `ModelRefused` with the provider's explanation when there is one. `max_tokens`, `pause_turn`, a context-window stop, a tool-use stop with no tool block, and anything unknown are application errors.

**Deviation it reported: two tests that cannot both pass.** An existing test (from #10) says the composition root's modules appear in exactly one import contract. A new test for this ticket requires `cloudnova.settings` and `cloudnova.wiring` to be barred from importing the SDK, which names them in a second contract. The implementer satisfied the new test and left the old one failing, as the process requires. The coordinator reconciles them: the old test's rule becomes "no contract other than the layers contract and the library contracts names them as a place that may be imported", which is what #10 decided.

**What is not finished until this branch joins #3.** `wiring.py` has two builders for the real store and the real embedder that are empty, because those adapters are #3's. #3 is in a fix round after review. When it is ready, this branch is rebased onto it, and in the same step:
- the two builders build the real adapters;
- `ingest` moves from its `embedder=` keyword to `Adapters`, with its end-to-end test's call sites changed to match;
- following #3's architecture review, building the adapters and turning application errors into a message and an exit code each move to one place shared by both commands, and printing sits in the CLI adapter.

**An early defect hunt is running now** on this uncommitted code, ahead of the formal review: four reviewers, each with one lens (the tool loop; the Claude adapter against the real SDK; the search tool, the wording and the printed output; design conformance), and a second agent that tries to refute each finding. Confirmed findings are posted here and fixed before the formal review.

---

**Comment 10 of 21 · The-Pied-Piper · 2026-12-03 21:26 UTC**

## Joined with #3, the early defect hunt's results, and the second round of work (2026-12-03)

### The branch now sits on #3's head
`4-ask` is stacked on `3-ingest` at `442f89c` (which includes `main` with #5's calculation tools). The coordinator joined the two tickets' versions of four shared files:
- `pyproject.toml`: both sets of dependencies; the Claude adapter added to the independence contract and to the per-library contracts; one contract barring the Anthropic SDK and `httpx2` from every adapter but the Claude one, and from `settings` and `wiring`.
- `adapter/cli/__init__.py`: both commands in one parser.
- `wiring.py`: `Adapters(model, store, embedder)` is the one seam for both commands; each real adapter is built in one function, and the embedding library and the SDK are imported only when their adapter is built; one function, `_report`, turns an application error into a message naming its setting and exit code 1, for both commands. The two empty builders are gone: with no adapters given, `ask` builds the real embedder, store and model.
- #3's end-to-end test: its four `embedder=` call sites now pass `Adapters(embedder=...)`.

`./dev.sh check` on the joined tree: lint, format and types pass; 753 tests pass and 2 fail. Both failures are tests whose rule the join changes on purpose, listed under round two below.

### Early defect hunt: nothing high or medium survived
Four reviewers with one lens each read and probed the uncommitted code, and a second agent tried to refute every finding rated medium or higher (7 agents; the real SDK driven through a stubbed HTTP layer; no network). Outcome:

- **Tool loop:** no defect. One result per call in order holds for unknown tools, raising tools and error results; the round limit behaves as Q7 says and the tools of the step past the limit are not run; an interrupt is not swallowed; a second question on the same use case starts clean.
- **Claude adapter:** the request body is exactly as decided on the first and later requests; the assistant turn is replayed unchanged, including thinking blocks with empty text and fields the adapter does not know; results are paired by position; `start` resets fully, also after a conversation that ended in an error; every stop reason and every error class tested becomes an application error; the key appears in no `repr`, message, traceback or debug log.
- **Search tool, wording and output:** the instructions and the search tool's text are the agreed text; the worked example prints character for character.
- **Design:** no SDK type in the application or domain; no `Any`, `cast` or `type: ignore`.

Confirmed, all rated low after the challenge, and fixed in round two because each is cheap and on this ticket's scope:
1. A reply with status 200 whose body is not a message (an HTML page from a proxy, a JSON list) makes the adapter fail with a traceback instead of an application error.
2. A tool request whose input is not an object makes the adapter fail the same way.
3. The SDK contract did not cover `__main__` or the other adapters (covered now for the adapters by the join; `__main__` is added in round two).
4. A tool that raises an error with an empty message gives the model the text "The x tool failed: " with nothing after it.
5. Building the request line for a failed call can itself fail for arguments that are not a plain dictionary.
6. A model step that asks for tools but names none is sent back as an empty batch and burns a round.
7. An empty final answer prints blank lines and exits 0, as if the question had been answered.

Refuted or left, and noted on #11: an account name given with surrounding spaces is not trimmed (the ticket does not ask for it); the printed request line shows the number asked for, not the number after the cut; an account that does not exist prints "0 invoices" in the sources, the same as an empty result; the SDK's default timeout of 10 minutes per attempt is kept.

### Round two: what the test writer and then the implementer do
1. **Reconcile two contract tests the join breaks.** "All four adapters are independent" becomes five. The rule from #10, that the composition root's modules appear in exactly one contract, becomes: they are *forbidden to be imported* in exactly one contract (the layers one); they may also appear as places that are themselves barred from importing a library.
2. **`__main__`** is barred from the SDK like `settings` and `wiring`.
3. **Tests for the seven low findings above**, each pinned as an application error or a clear text, never a traceback.
4. **An end-to-end test of `ask` with the real store:** after an ingest into the test database with the fake embedder, `ask` with a scripted model and no store given builds the real Postgres store, searches it and prints the sources.
5. **`ask` on a database that cannot be reached or has a bad connection string:** the message names `DATABASE_URL` as `ingest`'s does, with no password.
6. **Printing and exit codes move to the CLI adapter**, as the spec's port table says and as #3's architecture reviewer and the hunt's design reviewer both found: `wiring.py` keeps only building adapters, tools and use cases; `adapter/cli` holds the command handlers, the one place that turns an application error into a message and an exit code, and all printing. `wiring.run(settings, argv, adapters)` stays the entry point the tests call.
7. **`--help` loads neither the SDK nor the embedding library**, extending #3's test.

---

**Comment 11 of 21 · The-Pied-Piper · 2026-12-03 21:29 UTC**

## Round two: the test writer's report (2026-12-03)

Round-two tests are written (Sonnet 5.5). On the joined tree: lint, format and types pass; 764 tests pass and 24 fail, each of the 24 a new test for a round-two item.

**Pinned**
1. The two contract tests are reconciled: the independence contract lists exactly the five adapters; the composition root's modules are *forbidden to be imported* in exactly one contract, the layers one, and may appear elsewhere only as places barred from a library. `anthropic` and `httpx2` are barred from the domain, the application and every adapter but the Claude one. `cloudnova.__main__` must also be barred from the SDK (failing).
2. Finding 1: a reply with status 200 that is not a message (an HTML page, a JSON list, a JSON string, an empty body), on the first step or after a tool step, raises an application error whose message does not contain the key.
3. Finding 2: a tool request whose input is not an object raises an application error.
4. Finding 4: a tool that raises with no message still gives the model a text that says what went wrong.
5. Finding 5: arguments that are not a plain dictionary do not break a failed call.
6. Finding 6: a step that asks for tools but names none raises an application error, is not counted as the round limit, and sends nothing back.
7. Finding 7: an empty or whitespace-only final answer is an application error in the use case; the command prints a plain message on standard error, nothing on standard output, and exits non-zero.
8. `ask` against the real store (passing already, kept as guards): after an ingest of 12 invoices into the test database with the fake embedder, `ask` with a scripted model and no store given prints the worked example's layout character for character; a database never ingested says to run `ingest`; an unreachable database and an unusable connection string give the same messages as `ingest`, with no password.
9. Structure: `wiring.py` contains no `print` call, does not import `sys`, and has no `except` clause. Where the handlers sit in the CLI adapter, and their names, are left to the implementer and the reviewers.
10. Importing the composition root loads none of `fastembed`, `onnxruntime` and `anthropic`.

**Assumptions**
- Findings 1, 2, 6 and 7 are pinned as an `ApplicationError` without choosing a subclass.
- The empty-answer check lives in the use case, not in the CLI.
- For finding 4 only "more than `The x tool failed:`" is pinned, not the wording.

---

**Comment 12 of 21 · The-Pied-Piper · 2026-12-03 21:35 UTC**

## Round two: implementer's report and checks (2026-12-03)

Head: `3788e1e388a635312705c3aa83b0fc43ad71a680` on branch `4-ask`, stacked on #3's head `dd44713`. The pull request is opened once #3 is merged, so that its diff shows this ticket's changes only; the formal review runs on the head that results.

**Implementer (Sonnet 5.5).** No deviation; nothing under `tests/` touched (checksums verified).
- **New `adapter/cli/commands.py`:** `Commands` (what each command runs, built by the composition root), `run_command_line(argv, commands, setting_names)`, the `ingest` and `ask` handlers, all printing and exit codes, and the one function that turns an application error into a message.
- **`wiring.py`** now only builds: the adapters (each heavy library imported when its adapter is built), the tool list in one function `_tools(store, embedder, settings)`, and the use cases. It has no `print`, no `sys` import and no `except`. `run(settings, argv, adapters=None)` is unchanged as the entry point.
- **Naming the setting in an error without the CLI importing another adapter:** the wiring passes the CLI a mapping from an error class to a setting's name (`InvoiceFileError` → `INVOICE_CSV_PATH`). The CLI itself knows the two application-layer errors that concern `DATABASE_URL`.
- **Two new application errors** replace direct prints: `MissingSetting` ("ANTHROPIC_API_KEY is not set; `ask` needs your Claude key.") and `StoreEmpty` ("The store is empty; run `ingest` first.").
- **The seven findings:** a 200 reply that is not a message, and a tool request whose input is not an object, are application errors; `__main__` is barred from the SDK; a tool that raises with no message reports the error's class ("The broken tool failed: RuntimeError"); a failed call's request line is built from a plain dictionary, falling back to a plain description; a step naming no tools raises "The model asked for tools but named none."; an empty final answer raises "The model gave an empty answer." in the use case.
- **Start-up order for `ask`:** blank question (exit 2), the key, the embedder and store, the empty check, the model.
- **Left ready for the next two tickets:** #5 adds its tools in `_tools` and its paragraph in `instructions.py`; #6 adds an `eval` member to `Commands`, one handler and one line in `run_command_line`.

**`./dev.sh check` on this head, with its own test database:** lint (7 import contracts kept), format, types and tests all pass (805 tests, including #3's and #5's).

**Still to come on this ticket:** the formal review; and the one live `ask` run, which needs the owner's Claude key in `.env`.

---

**Comment 13 of 21 · The-Pied-Piper · 2026-12-03 21:50 UTC**

## Formal review starts on a stacked head (2026-12-03)

To stop this ticket waiting behind #3, its formal review starts now on head `5fd55853a21eb03e01a22ed1806cc297e6fb86df` (branch `4-ask`, stacked on #3's head `6c27694`). #3 is being merged on the owner's instruction. Once it is on `main`, this branch is rebased onto `main` and its pull request opened; the rebase changes none of this ticket's own lines, so under the merge rules the correctness reviewer gives a fresh verdict on the rebased head and the architecture verdict stands.

For the reviewers: the diff to review is this ticket's own work, `git diff origin/3-ingest...HEAD`, not the diff against `main`, which also contains #3.

One test changed since the round-two report, by the coordinator: #3's rule for naming a database host became stricter (an address with an unencoded `@` in the password names no host), so the `ask` test for that address now requires `DATABASE_URL` in the message and no part of the password, and no longer requires the host. `./dev.sh check` on this head: 819 tests pass.

---

**Comment 14 of 21 · The-Pied-Piper · 2026-12-03 21:59 UTC**

## Formal review on `5fd5585`: findings and what is done with each

Both reviewers ran on `5fd55853a21eb03e01a22ed1806cc297e6fb86df` (pull request #20's head `e4c408f` is that head plus a merge of `main` that changes no file). Their reports are posted unedited on the pull request. A third agent then tried to refute the one blocking finding.

**Architecture reviewer: cleared.** One low and three nits, none blocking.

**Correctness reviewer: not cleared, 1 issue.**

### Fixed in this pull request

1. **(Correctness, medium, blocking.) A 200 reply labelled JSON whose body is not usable still ends in a traceback.** The round-two fix covered a 200 that is not a message only when the body was not labelled JSON. With `content-type: application/json` and an empty, truncated or non-JSON body, the SDK raises `json.JSONDecodeError`, which is not an application error, so `ask` crashes. The same root cause: a JSON object with `content` missing or null, a text block whose `text` is null, or a tool-use block whose `name` is null passes the `isinstance(reply, Message)` check, because the SDK builds the message without validating it, and then fails with `TypeError`.
   - The checker reproduced it and could not refute it. It rated it low, not blocking, because the documented API never returns these bodies and no acceptance criterion names them. The reviewer's verdict stands as posted; the fix is a few lines and round two's aim for this class was "never a traceback", so it is fixed here rather than deferred.
   - Rule now pinned by tests: any 200 reply that cannot be read as a message (undecodable JSON under a JSON content type; `content` not a list; a text block whose text is not a string; a tool-use block whose ID or name is not a string) is an application error with the existing "not a message" text. Never a traceback.

### Not changed; noted on #11 for the owner (parked)

2. **(Correctness, low.) The agreed search-tool text says "The first line of the result says how many invoices matched and how many are shown."** That is true of query and account searches, not of a fetch by `invoice_id` (the invoice line alone) or of the "There is no invoice X." and no-such-account results. The text is the owner's agreed wording, so neither it nor the result is changed here.
3. **(Correctness, low.) The "cut to the maximum" note is printed whenever the requested limit is above the cap, even when fewer invoices exist than the cap.** Not false, since the text says only that a limit above the maximum is cut.
4. **(Correctness, low.) `send_tool_results([])` after a final answer sends a request.** Port misuse only; the use case never does it.
5. **(Correctness, nits.) An invoice ID is matched case-sensitively; an empty `account_name` lists every account name.**
6. **(Architecture, low.) `_ask` in `wiring.py` joins the key check, the empty-store check and building the use case**, so the empty-store rule cannot be reused as it stands by tools-mode `eval`, which runs without a key; and the check loads every invoice because the store port has no count. #6 is already built on this head; its own review judges how it handled this.
7. **(Architecture, nits.)** A setting is named in an error message in three ways; `Commands.ask` and `Commands.ingest` have different shapes; the SDK import contract lists the modules it bars instead of barring everything but the Claude adapter (the same shape as the two existing library contracts, and guarded by tests).

---

**Comment 15 of 21 · The-Pied-Piper · 2026-12-03 22:02 UTC**

## Finding 1 of the formal review is fixed; re-review head `2000c0c`

Head for re-review: `2000c0ce93b9fb65f3861b1208bc93cc1025bef5`. `./dev.sh check` passes on it (831 tests) and CI is green on it.

What changed since the reviewed head `5fd5585`: one merge of `main` that changes no file, and one commit. The diff to re-review is `git diff 5fd5585 2000c0c`, two files.

- **Tests first** (`tests/adapter/claude/test_claude_language_model.py`, 12 new cases, all failing before the fix for the reason the reviewer gave):
  - a 200 labelled `application/json` (also with `; charset=utf-8`) whose body is empty, truncated, HTML or plain text, on the first step and after a tool step;
  - a 200 JSON object shaped like a message with `content` missing, null or a string; a text block whose `text` is null or a number; a tool-use block whose `name` or `id` is null.
  - Each must raise an application error with a non-blank message that does not contain the key.
- **Code** (`src/cloudnova/adapter/claude/__init__.py`): the decode failure (`ValueError`, which `json.JSONDecodeError` is) around the create call maps to the existing "not a message" application error; after the `isinstance(reply, Message)` check, the reply's parts are checked (`content` is a list, each text block's text is a string, each tool-use block's ID and name are strings) and anything else is the same error.

The coordinator wrote both, as a small fix under step 5 of the process. Reviewers: both roles re-run on this head; the earlier reports and the findings left unchanged are in the comment above.

---

**Comment 16 of 21 · The-Pied-Piper · 2026-12-03 22:07 UTC**

## Re-review of `2000c0c`: architecture cleared, correctness not cleared (1 issue); the rule is now stated for the whole class

Both verdicts are posted unedited on pull request #20.

**Correctness, finding 1 (blocking, low).** A 200 refusal whose `stop_details` is not an object (`"x"`, `[1]`) still ends in a traceback: `_refusal_message` reads `details.explanation` and gets `AttributeError`. The last fix checked the parts of text and tool-use blocks only.

**Correctness, finding 2 (not blocking).** A 200 body nested very deeply under a JSON content type gives `RecursionError`, which is not a `ValueError`.

Both are the same class as the finding fixed in `2000c0c`: the SDK builds a reply object from whatever JSON arrives without checking it, so any part the adapter reads can be something other than its declared type. Fixing one shape per round does not end it. **The rule, replacing the list of shapes in the earlier comment:**

> Whatever goes wrong while a 200 reply is decoded or while the adapter reads its parts is the one application error "The model provider's reply was not a message; a proxy or gateway may be answering instead of the provider." Never a traceback.

How it is built, so that it holds for shapes nobody has listed:
1. **Decoding:** `ValueError` (which `json.JSONDecodeError` is) and `RecursionError` around the create call map to that error.
2. **Reading:** the one function that turns a reply into a step runs inside a guard that maps `AttributeError` and `TypeError`, the two errors that reading a part of the wrong type raises, to that error. Application errors raised inside it pass through unchanged.
3. **Replaying:** every item of `content` must be one of the SDK's block objects, and the text, ID and name the adapter uses must be strings, checked before anything is kept, so a reply that is not a message is never stored and sent back on the next request.

Tests first, then the code. New cases: a refusal whose `stop_details` is a string or a list, on the first step and after a tool step; a deeply nested body labelled JSON; a tool request whose `content` also holds an item that is not a block (null, a number, a string).

Not in the rule: resource exhaustion from a hostile reply (a body too large for memory, for example). No test or guard is added for that.

---

**Comment 17 of 21 · The-Pied-Piper · 2026-12-03 22:12 UTC**

## The rule above is built; re-review head `8c55ef0`

Head for re-review: `8c55ef0aaa972b1e5efba36247c481a6eb0dd33c`. `./dev.sh check` passes on it (839 tests) and CI is green on it. The diff since the last reviewed head is `git diff 2000c0c 8c55ef0`, two files.

- **Tests first** (8 new cases, all failing before the change): a refusal whose `stop_details` is a string, a list or a number, on the first step and after a tool step; a body of 100,000 `[` labelled JSON; a tool request whose `content` also holds null, a number or a string, which must be refused after one request and never sent back.
- **Code** (`src/cloudnova/adapter/claude/__init__.py`), the three parts of the rule:
  1. `ValueError` and `RecursionError` around the create call map to the "not a message" error.
  2. `_next_step` calls the one function that reads the reply, `_step_of`, inside a guard that maps `AttributeError` and `TypeError` to the same error.
  3. `_step_of` first refuses a reply whose `content` is not a list of the SDK's block objects, or whose text, tool-use ID or tool name is not a string.

**The coordinator's own check of the class, not just the listed shapes.** A throwaway script took three documented replies (an answer, a tool request with thinking, a refusal), and at every position in each replaced, deleted or inserted one of twenty wrong values (null, numbers, strings, lists, objects, block-like objects), then added 20,000 replies with two to four such changes at random positions. Each was sent as the first reply and as the reply after a tool step, with the conversation carried on for up to three more steps so that anything kept is also sent back. 25,248 conversations: every one ended in an application error or a normal step; none raised anything else, and no message contained the key. The script used the real SDK over `httpx2.MockTransport`, with no network.

Reviewers: both roles re-run on this head.

---

**Comment 18 of 21 · The-Pied-Piper · 2026-12-03 22:17 UTC**

## Re-review of `8c55ef0`: architecture cleared, correctness not cleared (1 issue)

Both verdicts are posted unedited on pull request #20.

**Correctness, finding 1 (blocking, medium).** A tool request whose input is nested about 1,000 or more levels deep (a body of about 3 KB) decodes, and then the adapter's own conversion of the input to plain values (`_json`) runs out of stack: `RecursionError`, which the reading guard does not catch, since it lists `AttributeError` and `TypeError` only. The coordinator's fuzz missed it because it never nested that deep.

**What changes.** The rule on the ticket already says "whatever goes wrong while ... the adapter reads its parts". The guard listed two error types, and a list of error types can miss one just as a list of shapes did. So the reading guard now does what the rule says: any error raised while the reply is read, other than an application error, which passes through with its own message, is the "not a message" error. The decoding guard around the create call stays as it is (`ValueError`, `RecursionError`): the reviewer attacked it with wrong top-level types, encodings, character sets and depth, and it held.

Tests first: a tool input nested 1,500 and 5,000 levels, on the first step and after a tool step; a refusal whose explanation, and a stop reason, that are lists nested 900 levels (deep enough to decode, and deep enough to fail when printed into a message).

**Not blocking, left unchanged:** `RecursionError` raised while a request is being built would also read "not a message" (the reviewer could not make it happen); a refusal whose explanation is a number, list or object is printed as it is.

**Architecture, a note, not counted as an issue:** the guard wraps the whole function that reads the reply, so a future programming error there would read "not a message" with the cause chained, not a traceback. That is the price of the rule, and it is now wider by design; the tests on every documented reply are what would catch such an error.

---

**Comment 19 of 21 · The-Pied-Piper · 2026-12-03 22:25 UTC**

## The wider reading guard is built; re-review head `9d30a3b`

Head for re-review: `9d30a3be191410df885f6f613c3b7957583d9c98`. `./dev.sh check` passes on it (852 tests) and CI is green on it. The diff since the last reviewed head is `git diff 8c55ef0 9d30a3b`, two files.

- **Tests first** (13 new cases; the three deep tool-input cases failed before the change, the ten deep stop-reason and explanation cases already held and are kept as pins).
- **Code:** in `_next_step`, any error raised while the reply is read, other than an application error, is the "not a message" error.

**The coordinator's check of the class.** The fuzz of the earlier comment was extended with values nested 300 to 5,000 levels, as lists and as objects, put at every position of the three documented replies: 30,368 conversations, none ended in anything but an application error or a normal step. A second sweep sent a tool request for `search` whose input held a value nested 880 to 1,009 levels, one level at a time, as a list and as an object, in each input field, through the ask use case with the real search tool: 1,300 questions, none raised anything but an application error.

Reviewers: both roles re-run on this head.

---

**Comment 20 of 21 · The-Pied-Piper · 2026-12-03 22:27 UTC**

## The live worked example: run and correct

Run on 2026-12-03 with the owner's key, against the real store (5,000 invoices, real embeddings), with the real model (`claude-sonnet-5-5`, the default), from an image built at head `9d30a3b`:

```
docker run --rm --network ops-guru-take-home_default --env-file .env <image at 9d30a3b> ask "Was Initech Corp's most recent invoice paid?"
```

Exit code 0, nothing on standard error, 8.6 seconds. Standard output, unedited:

```
Yes. Initech Corp's most recent invoice, INV-101179 dated 2026-10-21, has status paid. It is a Starter monthly invoice for 1 seat. The amount is EUR 44.98, which is $41.65 in USD.

I checked all 21 of the account's invoices and compared their invoice dates. The next most recent is INV-104380 on 2026-01-16, which is pending.

Sources
1. search: query "most recent invoice", account "Initech Corp", 5 results
   5 invoices: INV-104941, INV-102434, INV-103539, INV-101179, INV-104567
2. search: query "latest invoices 2026", account "Initech Corp", 25 results
   21 invoices: INV-104941, INV-104380, INV-102413, INV-103539, INV-102695, INV-102434, INV-104567, INV-103914, INV-101179, INV-104190, and 11 more
```

**Checked against the store directly** (a read-only query on the `invoices` table): Initech Corp has 21 invoices; the latest by `invoice_date` is INV-101179, 2026-10-21, status paid, Starter, monthly, 1 seat, EUR 44.98, 41.65 in USD; the next is INV-104380, 2026-01-16, pending. Every statement in the answer matches, and both source lines list invoices the tool returned.

So the acceptance item is met: the answer names the invoice with the latest `invoice_date` among the account's 21 invoices and states its status, with the request each tool was given and the invoices it used.

Cost: one question, two search calls, three requests to the model. The command does not print token usage, so the cost is an estimate, not a measurement: a few US cents.

The key is in `.env`, which git ignores; it appears in no output above and on no ticket.

---

**Comment 21 of 21 · The-Pied-Piper · 2026-12-03 22:31 UTC**

## Both reviewers cleared `9d30a3b`; handed to the merging agent

Both verdicts on `9d30a3be191410df885f6f613c3b7957583d9c98` are posted unedited on pull request #20 and end `cleared 9d30a3be191410df885f6f613c3b7957583d9c98`. Before the handoff: the branch contains current `main`; `./dev.sh check` passes on that head (852 tests); CI is green on that head. The live worked example is recorded above. A separate agent that did not build this now runs the `merge-pr` skill on the pull request.

Not blocking, left unchanged and noted on #11:
1. A reply whose answer text holds a lone surrogate character is a string, so the adapter accepts it, and printing it fails with `UnicodeEncodeError`. It is outside the rule's words (decoding, and the adapter reading the reply's parts); the reviewer did not count it.
2. A kept reply with a number where a block's text field should be can make the SDK's serializer print warning lines to standard error. No traceback, no change of exit code.
