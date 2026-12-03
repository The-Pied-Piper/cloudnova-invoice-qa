# <Feature name>

Owner: <name> · Status: draft | decided | in progress | done · Date: <YYYY-MM-DD>

This is the feature spec. It decides what to build and how it splits into tickets. Each ticket (see `process.md`, "Ticket layout") then carries only its own slice and links back here.

## Goal
<One or two sentences: what the user can do afterward that they can't now, and why it matters.>

## Source requirements
What the brief or customer asked for, quoted from the original, and where it is met. Nothing is listed from memory.

| # | Requirement (quoted) | Source | Met by (section or ticket) |
|---|---|---|---|
| 1 | "<quote>" | <document, section> | <...> |

## Scope
**In:**
- <item>

**Out (non-goals):**
- <item> (deferred to its own ticket if it will be built later)

## Behaviour
<The flows, step by step: what the user does, what the system does back. Plain language.>

1. <step>
2. <step>

Example: <concrete values in, concrete result out>

## Rules and edge cases
- Validation and limits: <...>
- Empty, error and permission states: <...>
- Bad input: <what happens>
- Source of truth: <spec / standard / API / document, with a quote and citation, or "to be confirmed">

## Data contract
One row per field of the data the feature reads or produces. Every rule traces to a line in the source; a rule the source leaves to us is an open question until the owner decides it.

| Field | Raw form (as it arrives) | Clean type | Rule | Source line |
|---|---|---|---|---|
| <name> | <examples of what is seen> | <type / unit> | <normalisation, default, rejection> | <quote, or "owner decision <date>"> |

- Duplicates: <which record wins, and why>
- Rejected records: <where they go, how they are reported>
- Derived values: <formula, quoted from the source>

## Architecture: ports and adapters
<Approach in a few sentences. The core holds the rules and depends on nothing outside itself; everything outside is reached through a port.>

| Port | Direction (driving / driven) | Contract, in the core's own types | Adapter | Test fake | Must not cross the port |
|---|---|---|---|---|---|
| <name> | <...> | <operations, inputs, outputs> | <library or service it wraps> | <what stands in for it in tests> | <e.g. SDK types, SQL, provider model names> |

- Dependency rule: adapters import the core; the core imports no adapter.
- Wiring: <the one place adapters are chosen and connected, and what configures it>
- Must fit or mirror (only if code already exists): <file or commit>
- Constraints: performance, security, compatibility.
- Diagram: <path to the architecture diagram; it shows the same ports and adapters as the table>

## Run and configuration
- Setup: <steps from a fresh clone>
- Single command: <the one command that runs the demo>
- Services: <each container or process, what it is for, how readiness is checked>

| Setting | Meaning | Default | Secret? |
|---|---|---|---|
| <ENV_VAR> | <...> | <value, or "none, required"> | yes / no |

Secrets are read from the environment and never committed. An example file lists every setting with no real values.

## Evaluation
A small set of cases run by one command, with pass/fail shown per case.

| # | Question or input | Expected result | How the expected result was derived | Expected to pass? |
|---|---|---|---|---|
| 1 | <...> | <exact value or checkable property> | <independent calculation, with its assumptions> | yes / no: <why> |

At least one case is expected to fail, with the reason stated.

## Known limitations
What the feature gets wrong or does not handle, stated plainly.
- <limitation> — cause: <...> — would fix: <...>

## Decisions
Only the owner's decisions, with dates.
- <YYYY-MM-DD> <decision>

## Open questions
Answered before the tickets that depend on them are started. Each has a recommendation.
- [ ] <question> — Recommendation: <...> — blocks: <ticket/slice>

## Breakdown into tickets
One row per ticket. Each ticket is one PR, small enough for one coordinator run. Order by what must merge first.

| # | Slice | Ports / adapters touched | Depends on | Ticket |
|---|---|---|---|---|
| 1 | <e.g. data model and storage> | <...> | none | #<n> |
| 2 | <e.g. core logic> | <...> | 1 | #<n> |
| 3 | <e.g. wiring into the CLI> | <...> | 2 | #<n> |

Deferred parts get a row now, with a ticket filed at once.

## Feature-level acceptance
How we know the whole feature is done, once all tickets are merged. Per-ticket acceptance criteria live on the tickets.
- [ ] Given <state>, when <action>, then <exact result>.
- [ ] Worked example: <inputs and expected outputs>.
- [ ] End-to-end test covering the worked example passes on main.

## Related
- <docs, earlier features, outside references>
