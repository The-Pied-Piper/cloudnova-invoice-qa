# #16 Ports and fakes: the four port interfaces, the tool interface and their test fakes

- **State:** closed (completed)
- **Opened:** 2026-12-03 20:47 UTC by The-Pied-Piper
- **Closed:** 2026-12-03 20:59 UTC
- **Comments:** 4
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/16

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Define every port and the tool interface first, with their test fakes, so that the tickets on either side of a port can be built at the same time. This ticket adds the interfaces in the application layer and the fakes that stand in for each adapter. It adds no adapter, no use case and no command.

- Carved out of #3 (the invoice source, embedder and invoice store ports) and #4 (the language model port and the tool interface), at the owner's suggestion on 2026-12-03. Those two tickets keep everything else: their use cases, adapters, commands and the search tool.
- Depends on: #2 (the raw row, invoice and rejection types). Once this ticket's interfaces exist, #3, #4 and #5 no longer depend on each other and are worked in parallel.

## 2. Source text (confirmed 2026-12-03)

Quoted from `specs/invoice-qa.md` on `main`.

**Architecture: the layers and the ports** ([L164](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L164), [L176–L182](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L176-L182))

> The domain holds the invoice types, the cleaning rules, the account-state rule and the calculations as pure code. The application layer holds the three use cases (ingest, ask, evaluate), the tool definitions, the tool loop and the port interfaces. Everything outside the process is reached through a port, and each adapter is a thin call into one library.
> | Port | Direction | Contract, in the core's own types | Adapter | Test fake | Must not cross the port |
> |---|---|---|---|---|---|
> | Command line | driving | Calls the three use cases directly with plain values (a question string, an eval mode). No separate interface. | `adapter/cli` | Tests call the use cases directly. | Argument-parser objects, exit codes, printing. |
> | Invoice source | driven | Yields raw rows: a row number and the 19 column values as text, unmodified. | `adapter/csv_source`, Python's `csv` module | In-memory list of raw rows. | File paths and handles, CSV dialect, any cleaning. |
> | Embedder | driven | Embed a list of document texts; embed one query text; report the vector size. Vectors are plain sequences of floats. | `adapter/embedder`, `fastembed` | Deterministic vectors derived from the text. | Model names, array library types, the query instruction prefix (the adapter adds it). |
> | Invoice store | driven | Replace all contents with cleaned invoices, their vectors and the rejects; return all cleaned invoices; return the nearest invoices to a vector, optionally restricted to one account name, with the number of invoices that matched; return one invoice by ID. | `adapter/postgres`, Postgres driver and pgvector | In-memory store. | SQL, connections, cursors, driver and pgvector types. |
> | Language model | driven | Start a conversation from instructions, a question and a tool list; send tool results; each step returns either a final answer or a list of tool-call requests. Tools are a name, a description, an input schema and a function. | `adapter/claude`, Anthropic SDK | Scripted sequence of steps. | SDK message and block types, thinking blocks, model IDs, the API key, provider stop reasons and error classes. |

**Architecture: dependency rule, tool loop, tool interface, tool injection** ([L184](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L184), [L187](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L187), [L189–L190](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L189-L190))

> - **Dependency rule.** `adapter` may import `application` and `domain`; `application` may import `domain`; `domain` imports only the standard library. Adapters do not import each other. Only the adapter that wraps a library imports it.
> - **Tool loop.** Lives in the application layer, written once for every provider. The model port carries only the standard types above. Provider state that must be replayed between steps (for Claude, the raw message history including thinking blocks) stays inside the adapter for the life of one conversation.
> - **Tool interface.** Tools have no port: they are application code, not something outside the process. The application layer defines one tool interface (a name, a description, an input schema and a function), and the tool loop depends only on it. Each calculation is a pure function in the domain; its tool wraps it and reads data through the store and embedder ports. Only a tool's name, description and schema cross the language model port; the function runs on our side.
> - **Tool injection.** The composition root builds the list of tools, giving each the ports it needs, and passes the list into the `ask` use case through its constructor, as it does the model. Adding a tool is three steps, none touching the loop or the Claude adapter: write the calculation in the domain, wrap it as a tool, add it to the list. There is no registry and no run-time discovery.

**Rules and edge cases: citations, tool failure** ([L88](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L88), [L90](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L90))

> - **Citations.** Every tool result carries all the invoice IDs it used. The output prints the first 10 per tool call by default and all of them with `--all-citations`; the request line and the count are always printed. An answer produced without any tool call is printed with a warning that no records were consulted.
> - **Tool failure.** An unknown tool name, invalid tool input or an error inside a tool is returned to the model as an error result. It does not crash the command.

The owner's message that prompted this ticket, in the coordinator session, verbatim:

> since they are not connected directly but rather through prots can we not start the service and port tickets in parallel?

## 3. Decisions already made

The owner's only. Each was made on the ticket named and is carried here unchanged.

**Spec, "Decisions"** ([L254](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L254), [L258](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L258), [L262](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/3efa4e362183dcc54149d66cc5a0dcb32c6beaa5/specs/invoice-qa.md#L262))

> - 2026-12-03 Hexagonal architecture. The CLI is the driving side. Claude is reached through a driven port with the user's own key; reading invoices is another port. Ports must not leak.
> - 2026-12-03 The tool loop lives in the application layer. The model port carries standard types and the adapter converts them to the provider's form.
> - 2026-12-03 Tools are an injected list behind one tool interface in the application layer, with no port of their own.

- From #3 (all questions agreed as recommended): the store port includes "return one invoice by ID" (Q9); the embedding sentence is rendered by the core, not by the embedder (Q1); the ingest use case reports progress through a plain callback (Q6).
- From #4 (all questions agreed as recommended): a tool result has three parts: the text the model reads, the one-line request that is printed, and the full list of invoice IDs, which stays in the application (Q3); money in any text for the model is decimal text, never a float (Q4); each tool parses its own input by hand, with no schema-validation library in the core (Q11).
- From `.claude/CLAUDE.md`: the core imports no adapter, no SDK and no database driver; every function is typed, with no `Any` and no `cast`.

## 4. Open questions

None blocks this ticket: every interface below is the spec's contract, with the answers already given on #3 and #4. One point is the coordinator's reading of the owner's suggestion, recorded so it can be corrected:

**The split and the new order.** The spec's breakdown table has no row for this ticket and says "The tickets run in order". As built here: this ticket comes first; then #3 (ingest), #4 (ask) and #5 (calculation tools) are worked side by side, each against the fakes; #6, #7 and #8 follow as before. This ticket's pull request adds its row to the spec's breakdown table and changes the "Depends on" cells of rows 3, 4 and 5 and the sentence under the table to match. If the owner meant a different split, that is said here and the table is changed back.

## 5. Scope

**Core first**
- Four port interfaces in the application layer, in the core's own types, each with exactly the operations of the spec's port table:
  - Invoice source: yields raw rows.
  - Embedder: embed a list of document texts; embed one query text; report the vector size. Vectors are plain sequences of floats.
  - Invoice store: replace all contents with cleaned invoices, their vectors and the rejects; return all cleaned invoices; return the nearest invoices to a vector, optionally restricted to one account name (ignoring case), with the number of invoices that matched; return one invoice by ID.
  - Language model: start a conversation from instructions, a question and a tool list; send tool results; each step returns either a final answer or a list of tool-call requests.
- The tool interface: a name, a description, an input schema and a function; the tool-call request the model makes; and the tool result with its three parts and an error flag.
- The application errors the adapters will raise for the cases the spec names (database unreachable, model unavailable or refusing), as types only.

**Wiring second**
- The test fakes, under `tests/`, one per port, as the spec's table lists them: an in-memory list of raw rows; deterministic vectors derived from the text; an in-memory store; a scripted sequence of model steps.
- Contract tests for the store and the embedder, written so that #3 can run the same tests against the real adapters.
- The spec's breakdown table, as section 4 describes.

**Not in this ticket**
- Any adapter, use case, tool, command, new dependency or change to the composition root.

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge".

## 7. Acceptance criteria

- [ ] Each of the four ports exists in the application layer with the operations of the spec's port table and no others, typed in the core's own types.
- [ ] **Nothing crosses a port.** No file path, CSV setting, SQL, driver type, array type, model name, SDK type, thinking block, key, provider stop reason or provider error class appears in any interface. The application layer imports only the domain and the standard library; the import contracts pass.
- [ ] **In-memory store.** Given invoices, vectors and rejects, when it replaces its contents, then "all invoices" returns exactly those invoices; replacing again leaves only the new contents; the nearest search returns the requested number, nearest first by cosine distance, with the number of invoices that matched; restricted to an account name in a different letter case, it searches only that account's invoices and reports that account's count; "one invoice by ID" returns the invoice, or nothing for an unknown ID.
- [ ] **Deterministic embedder.** The same text always gives the same vector; different texts give different vectors; the query form and the document form of one text differ; the reported size is the length of every vector.
- [ ] **Scripted model.** Given a script of steps, it returns them in order, records the instructions, question, tool list and each batch of tool results it was sent, and fails clearly if asked for more steps than the script holds.
- [ ] **Tool interface.** A tool can be built from a name, a description, an input schema and a function, with no `Any` in its types; a tool result carries the text for the model, the request line, the invoice IDs and whether it is an error.
- [ ] The spec's breakdown table has a row for this ticket, and rows 3, 4 and 5 depend on it and not on each other.
- [ ] **Worked example.** An in-memory store holding the 21 invoices of `Initech Corp` from the real export, cleaned by #2's code, plus 30 invoices of other accounts, embedded with the fake embedder: a nearest search for 5 restricted to `initech corp` (lower case) returns 5 invoices, all of that account, and reports 21 matched.
- [ ] **End-to-end test.** The worked example above as a test: the real export through #2's cleaning, the fake embedder and the in-memory store, with no adapter involved.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- Spec: `specs/invoice-qa.md`, "Architecture: ports and adapters". Carved from #3 and #4; unblocks #3, #4 and #5.

---
Working conventions: `.claude/process.md` (the loop, the five roles, verdicts, the pre-merge gate) and `.claude/CLAUDE.md` (code conventions, merging). Tests are written first and fail for the right reason; each sub-agent works in its own worktree; `./dev.sh check` passes before every commit and before reviewers start; each reviewer's verdict ends `cleared <full 40-char head>`; a separate agent merges with the `merge-pr` skill. Anything this ticket does not settle is asked here, not guessed.

---

**Comment 1 of 4 · The-Pied-Piper · 2026-12-03 20:51 UTC**

## Test writer's report: the names every later ticket builds on (2026-12-03)

The tests and fakes are written (Sonnet 5.5): `tests/fakes.py`, two contract modules, six test files under `tests/application/`, one end-to-end test and one test of the spec's breakdown table. They fail only because the three application modules do not exist. The branch now sits on `main` (#2 is merged).

### The public surface to implement, exactly

**`cloudnova.application.errors`**
- `ApplicationError(Exception)`, and three siblings under it: `DatabaseUnreachable`, `ModelUnavailable`, `ModelRefused`. Each takes a message.

**`cloudnova.application.tool`**
- `type JsonValue = str | int | float | bool | None | list[JsonValue] | dict[str, JsonValue]`
- `ToolResult(text: str, request_line: str, invoice_ids: tuple[str, ...], is_error: bool = False)`, a frozen dataclass.
- `ToolCall(name: str, arguments: Mapping[str, JsonValue])`
- `Tool(name: str, description: str, input_schema: Mapping[str, JsonValue], function: Callable[[Mapping[str, JsonValue]], ToolResult])`

**`cloudnova.application.ports`**
- `type Vector = Sequence[float]`
- `NearestInvoices(invoices: tuple[Invoice, ...], matched: int)`
- `FinalAnswer(text: str)`, `ToolCalls(calls: tuple[ToolCall, ...])`, `type ModelStep = FinalAnswer | ToolCalls`
- `InvoiceSource(Protocol)`: `rows() -> Iterator[RawRow]`
- `Embedder(Protocol)`: `vector_size() -> int`; `embed_documents(texts: Sequence[str]) -> list[Vector]`; `embed_query(text: str) -> Vector`
- `InvoiceStore(Protocol)`: `replace_all(invoices: Sequence[Invoice], vectors: Sequence[Vector], rejections: Sequence[Rejection]) -> None`; `all_invoices() -> list[Invoice]`; `nearest(vector: Vector, limit: int, account_name: str | None = None) -> NearestInvoices`; `get_invoice(invoice_id: str) -> Invoice | None`
- `LanguageModel(Protocol)`: `start(instructions: str, question: str, tools: Sequence[Tool]) -> ModelStep`; `send_tool_results(results: Sequence[ToolResult]) -> ModelStep`

**Test support, imported by #3, #4 and #5 as top-level modules** (`from fakes import ...`)
- `tests/fakes.py`: `FakeInvoiceSource(rows)`, `FakeEmbedder(size=8)`, `InMemoryInvoiceStore()`, `ScriptedLanguageModel(script)` (it records `instructions`, `question`, `tools` and each batch in `tool_results`), `ScriptExhausted`.
- `tests/store_contract.py`: `InvoiceStoreContract`, with `make_invoice(...)` and `vector_at(...)`. `tests/embedder_contract.py`: `EmbedderContract`.
- #3 runs the same contract tests against its real adapters by subclassing: `class TestPostgresStore(InvoiceStoreContract)` with a `store` fixture that returns a new, empty store, and `class TestFastembedEmbedder(EmbedderContract)` with an `embedder` fixture. A store whose vector size is not 8 also overrides the `vector_size` fixture.

### Assumptions the tests pin
1. The vector at position i of `replace_all` belongs to the invoice at position i.
2. A tool call and a tool result carry no call ID. Results are sent back in the same order as the requests, and the Claude adapter matches them to the provider's own IDs itself.
3. A model step is a final answer or a set of tool calls, with no stop reason on it.
4. The store has no operation to read rejects back; the spec lists none.
5. Nearest search is by cosine distance, nearest first; ties are not pinned. `matched` is the number of invoices searched (all of them, or the named account's), not the number returned. Account names are matched ignoring case.
6. An embedder returns plain Python `float` values, one vector per text in order, and `[]` for no texts. The contract also assumes a text embeds the same alone or in a batch; if #3 finds the real model differs slightly between the two, that test is relaxed there, with the finding recorded.
7. `JsonValue` includes `float`, because JSON numbers can be floats. The rule that money is never a float applies to the text a tool writes for the model, and is not affected.
8. The spec's breakdown table gains a row whose ticket cell is `#16`, depending on 2; rows 3, 4 and 5 each depend on 16 and on none of 3, 4, 5; the table then has 9 rows.

The test writer checked the tests against a throwaway prototype of the ports outside the worktree: with it, the 55 new tests pass and the type check is clean.

---

**Comment 2 of 4 · The-Pied-Piper · 2026-12-03 20:53 UTC**

## Implementer's report and checks before review (2026-12-03)

Head sent to reviewers: `892555f936562cec51e0cd08c1cf1dab75c9b047` on branch `16-ports-and-fakes`.

**Implementer (Sonnet 5.5).** Three new modules in `src/cloudnova/application/`: `errors.py`, `tool.py`, `ports.py`, with exactly the surface recorded above. Nothing under `tests/` was touched by it (checksums verified). Its choices beyond the ticket and tests:
- The spec's breakdown table: the new row is numbered `2a`, with `#16` in its ticket cell, so the existing rows keep their numbers and the prose that says "ticket 3" and so on stays right. Rows 3, 4 and 5 now depend on 16. The sentence under the table reads: "The ports ticket runs first after cleaning; ingest, ask and the calculation tools then run side by side, each against the fakes; the rest run in order."
- One lint exemption in `pyproject.toml`: rule `N818` (exception names should end in "Error") is switched off for `application/errors.py`, because the tests pin the names `DatabaseUnreachable`, `ModelUnavailable` and `ModelRefused`.
- `JsonValue` is written with `None` last in the union, which a lint rule requires; the type is the same.
- The ports are `Protocol` classes; the result and step types are frozen dataclasses, as in the domain.

**Deviation it reported, fixed by the coordinator.** Nine of the new test-support files had their imports in an order the linter rejects. The implementer may not edit tests, so it left lint failing and reported it. The coordinator applied the linter's own automatic fix to those nine files; only import order and blank lines changed.

**`./dev.sh check` on this head:** lint (4 import contracts kept), format, types and tests all pass (419 tests).

---

**Comment 3 of 4 · The-Pied-Piper · 2026-12-03 20:58 UTC**

## First review round on head `892555f`, and the fix (2026-12-03)

Both reports are on pull request #17 in full.

- **Architecture (Sonnet 5.5): cleared**, conforms with nits.
- **Correctness (Sonnet 5.5): not cleared, 1 issue.**

**The issue, fixed in this pull request.** The in-memory store's nearest search treated a negative limit as "count from the end": with 2 invoices, a limit of −1 returned 1 invoice. A real database would refuse it, so the fake and the real store disagreed, and three tickets are being built against the fake. The coordinator applied the reviewer's fix:
- `tests/fakes.py`: a limit below 0 raises `ValueError`.
- `tests/store_contract.py`: two new contract tests, which #3's real store must also pass: a limit of 0 returns no invoices and still reports how many matched; a limit below 0 raises `ValueError`.
- `application/ports.py`: the `nearest` docstring now states both rules.

New head: `08470d86cb48ba5811811acda089151648dcd984`. `./dev.sh check` passes on it (421 tests). Both reviewers are asked for fresh verdicts on this head.

**Low findings and nits, not applied; noted for #3 where they matter and otherwise added to #11:**
1. A zero vector makes the fake raise a division error where pgvector returns "not a number"; neither is pinned. Real embedders do not produce zero vectors.
2. The fake matches account names with Unicode case folding, under which `Straße` equals `STRASSE`; a database's `lower()` would not match those. The contract tests use plain ASCII names. #3 chooses the adapter's rule on purpose and says which.
3. From architecture: rows 3 and 4 of the spec's table still describe the ports this ticket now builds; the new row is numbered `2a`; the lint rule about exception names is switched off for `application/errors.py`; nothing enforces that an adapter never calls a tool's function itself.
4. Nits on the fake: a bare `assert` guards the lengths in `replace_all`; it does not check vector lengths against `vector_size()`.

**Questions the architecture reviewer raised for the owner.** They concern #4 and are answered there as rules that follow from decisions already recorded (one result per call in order, errors included; `start` begins a new conversation; the round limit belongs to the loop). They are reported to the owner as the coordinator's reading.

---

**Comment 4 of 4 · The-Pied-Piper · 2026-12-03 20:59 UTC**

## Second review round on head `08470d86cb48ba5811811acda089151648dcd984` (2026-12-03)

Both reviewers (Sonnet 5.5) gave fresh verdicts on this head and both cleared it; the reports are on pull request #17. Correctness confirmed the fix does what it asked and that a real store can pass the two new contract tests by checking the limit before it queries. Architecture confirmed that stating the rule on the port, and raising a plain `ValueError` for a caller's mistake, fits the port contract.
