# #5 Calculation tools: account state, and sum, count and average over invoices and accounts

- **State:** closed (completed)
- **Opened:** 2026-12-03 20:08 UTC by The-Pied-Piper
- **Closed:** 2026-12-03 22:36 UTC
- **Comments:** 16
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/5

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Give the model the means to calculate: derive the accounts from the cleaned invoices by the "Account state" rule, and add three generic tools, `sum`, `count` and `average`, that run in our code over every matching invoice or account. They share one implementation and join the injected tool list; the tool loop and the Claude adapter do not change.

- Implements row 5 of the spec's "Breakdown into tickets" (`specs/invoice-qa.md`, decided by Umar on 2026-12-03).
- Depends on: #4.

## 2. Source text (confirmed 2026-12-03)

Quoted from `specs/invoice-qa.md` at commit `94213ab`.

**Breakdown into tickets, row 5** ([L299–L300](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L299-L300), [L305](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L305))

> | # | Slice | Ports / adapters touched | Depends on | Ticket |
> |---|---|---|---|---|
> | 5 | Calculation tools: the account-state derivation; `sum`, `count` and `average` over invoices and accounts, added to the injected tool list | none (domain and application) | 4 | to be filed |

**Source requirement 4** ([L15–L16](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L15-L16), [L20](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L20))

> | # | Requirement (quoted) | Source | Met by |
> |---|---|---|---|
> | 4 | "It should handle at least a few of the stakeholder questions in BUSINESS_CONTEXT.md — including ones that require applying business rules (e.g. only paid invoices count as revenue), not just semantic lookup." | Brief, Track A | Search tool, ticket 4; calculation tools, ticket 5 |

**Scope: what is in, and what is out** ([L38](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L38), [L45–L47](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L45-L47))

> - An agent that answers a question by calling tools: a semantic search tool, and three generic calculation tools (sum, count, average) that work over all stored invoices and the accounts derived from them.
> - Tools written for one specific question. The calculation tools are generic.
> - A tool that does a two-step calculation in one call, where one result feeds another, such as "average revenue per account, by region". No tool takes another tool's output; the model has to combine the results of separate calls itself.
> - Free-form queries written by the model, such as SQL.

**Rules and edge cases: recognised revenue, period, MRR, account state, tool failure** ([L82–L84](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L82-L84), [L86](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L86), [L90](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L90))

> - **Recognised revenue.** Source: "only invoices whose status normalizes to **`paid`**. `pending`/`failed`/`void` are **not** revenue. `refunded` rows carry a **negative** amount and should net against revenue." (briefing, "Pricing & revenue rules"). Recognised revenue is the sum of USD amounts over `paid` and `refunded` invoices. Each invoice stores this as its recognised amount (see "Derived values"), so the rule lives in code and not in how the model chooses rows.
> - **Period.** An invoice belongs to the calendar year of its `invoice_date`. An annual invoice counts in full in that year; it is not spread over months. The briefing does not address spreading; this is an assumption.
> - **MRR.** Source: "`list_price[plan] × seats × (1 − discount_pct/100)`, in USD. (Annual invoices still map to the same underlying MRR — don't double-count the annual lump sum.)" (briefing). MRR never uses the invoice amount or an FX rate.
> - **Account state.** An account is an `account_name`. Its current state is its most recent invoice by `invoice_date`, whatever that invoice's status. If that invoice is flagged churned, the account has churned and its MRR is 0; otherwise its plan and MRR are that invoice's. Its region and CSAT are those on that invoice; if that invoice has no CSAT, the account has none and is not flagged as low. Profiled: no account has two invoices on its most recent date. The briefing does not define this; it is the owner's rule.
> - **Tool failure.** An unknown tool name, invalid tool input or an error inside a tool is returned to the model as an error result. It does not crash the command.

**Data contract: derived values** ([L144–L147](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L144-L147))

> **Derived values.**
> - `amount_usd`: the amount divided by its currency's reference rate. The briefing gives "`EUR→USD 1.08`, `GBP→USD 1.27` (fine to treat as fixed for this exercise)" and calls them the rates "used to generate the data". Profiled: every amount in the file equals its USD list value multiplied by the rate, so dividing recovers the USD value. A EUR invoice of €52,920.00 becomes $49,000.00. USD amounts are divided by 1.
> - `mrr_usd`: "`list_price[plan] × seats × (1 − discount_pct/100)`, in USD", with "Starter `$49`, Pro `$99`, Enterprise `$299` (USD)" per seat per month.
> - `recognised_usd`: `amount_usd` when the status is `paid` or `refunded`, otherwise 0. Summing it over any set of invoices gives that set's recognised revenue.

**Data contract: accounts** ([L151–L161](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L151-L161))

> **Accounts.** One record per `account_name`, derived from the cleaned invoices by the "Account state" rule. It is computed in the domain when needed and not stored separately.
>
> | Field | Type | Rule |
> |---|---|---|
> | `account_name` | text | The account identifier. |
> | `plan` | `starter` / `pro` / `enterprise` | Plan on the most recent invoice. |
> | `region` | one of the four | Region on the most recent invoice. |
> | `churned` | boolean | Churn flag on the most recent invoice. |
> | `mrr_usd` | `Decimal` | 0 when churned, otherwise the MRR of the most recent invoice. |
> | `csat_score` | 1–5 or null | CSAT on the most recent invoice. If that invoice has none, the account has none; an older score is not used. |
> | `latest_invoice_id` | text | The invoice the record was taken from, used for citations. |

**Architecture: calculations, tool interface, tool injection** ([L188–L190](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L188-L190))

> - **Calculations.** Done in the domain over cleaned invoices loaded from the store. At 5,000 rows this needs no SQL aggregation and keeps the business rules in pure, unit-tested code.
> - **Tool interface.** Tools have no port: they are application code, not something outside the process. The application layer defines one tool interface (a name, a description, an input schema and a function), and the tool loop depends only on it. Each calculation is a pure function in the domain; its tool wraps it and reads data through the store and embedder ports. Only a tool's name, description and schema cross the language model port; the function runs on our side.
> - **Tool injection.** The composition root builds the list of tools, giving each the ports it needs, and passes the list into the `ask` use case through its constructor, as it does the model. Adding a tool is three steps, none touching the loop or the Claude adapter: write the calculation in the domain, wrap it as a tool, add it to the list. There is no registry and no run-time discovery.

**Architecture: calculation tools, no chaining** ([L192–L193](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L192-L193))

> - **Calculation tools.** Three generic tools, `sum`, `count` and `average`, sharing one implementation. The model does not pass numbers; it describes the calculation and the code runs it over every matching record. Each takes: the records to use (invoices or accounts); for `sum` and `average`, the field (`amount_usd`, `recognised_usd`, `mrr_usd` or `seats`); optional exact filters; an optional column to group by; and an optional "top N" that keeps the N largest groups. Invoice filters: status (one or more), invoice year, region, plan, billing cycle, currency, payment method, account name (one or more). Account filters: account name (one or more), region, plan, churned, low CSAT (a score of 2 or less; an account with no score is not low). A grouped result states how many groups there are. Each returns the result, the request it was given, the number of records used and the invoice IDs behind them; `count` with a filter also returns the share of all records that matched. An unknown field, filter or value is returned to the model as an error naming the valid choices.
> - **No chaining.** The model may call several tools in a row and combine a few results itself, such as dividing one total by another. No tool takes another tool's output.

**Known limitations that come from this design** ([L240–L243](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L240-L243))

> - A two-step calculation is not done by the tools — cause: no tool takes another tool's output, so the model must combine the results of separate calls itself; that is reliable for a handful of figures and unverified for hundreds. Eval case 7 measures it — would fix: more per-account figures on the accounts list, or a tool that can aggregate grouped results again.
> - The model chooses the rows and the field for each calculation, so a wrong choice gives a wrong but well-formed answer — cause: the calculation tools are generic; rules such as recognised revenue are stored as fields to reduce this, but the model must still pick them — would fix: more eval cases; every answer already prints the request the tool was given, so the choice can be checked.
> - `account_id` does not identify an account — cause: profiled, the 5,000 invoices carry 3,815 `account_id` values, about what 5,000 random numbers in the range 1000–9993 would give; of the 980 values on more than one invoice, 976 carry more than one company name and 774 more than one region — would fix: a real account key from the CRM. `account_name` is used instead: 200 names, 13 to 37 invoices each.
> - The MRR-by-region and churn-by-plan answers depend on the "Account state" rule — cause: the briefing does not say which invoice is an account's current subscription or when an account has churned, and the export's churn flag shows no pattern (about 19% of invoices for every plan, year and position in an account's history). Profiled: treating an account as a name within a region puts LATAM ahead of APAC by 41 cents, not $2,000; requiring the most recent paid invoice moves Enterprise churn from 20.8% to 16.3% — would fix: CloudNova's own definitions of an active subscription and of churn.

**Coordinator's profile of `data/cloudnova_invoices.csv`, 2026-12-03** (the same throwaway script as on #2; it applies the "Account state" rule independently). It agrees with the spec's profiled figures and adds:
- 200 account names; the count is the same when letter case and spacing are ignored.
- No account has two invoices on its most recent date.
- 40 accounts are churned. By current plan: Enterprise 10 of 48, Starter 19 of 92, Pro 11 of 60.
- 23 accounts have no CSAT; 33 have a CSAT of 2 or less.
- Accounts by region of the most recent invoice: NA 49, EMEA 47, APAC 48, LATAM 56. Average MRR per account, churned accounts at 0: NA 4,098.92, EMEA 2,868.27, APAC 3,338.19, LATAM 6,264.83.
- 198 of the 200 account names have invoices in all four regions, and 2 have them in three.
- 903 invoices are pending or failed (505 and 398).

## 3. Decisions already made

The owner's only.

**Spec, "Decisions"** ([L259](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L259), [L261](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L261), [L270–L271](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L270-L271), [L277](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L277))

> - 2026-12-03 The calculation tools are generic: `sum`, `count` and `average`, working over all stored records inside our code. They replace tools written for specific questions. The model may make several calls in a row; no tool takes another tool's output.
> - 2026-12-03 `account_name` is the account identifier. `account_id` is kept on each invoice but not used.
> - 2026-12-03 An account's current state is its most recent invoice, whatever its status. If that invoice is flagged churned, the account has churned and its MRR is 0; otherwise its plan and MRR are those of that invoice. An account is a name, not a name within a region.
> - 2026-12-03 An account's CSAT is the one on its most recent invoice. If that is blank, the account has no CSAT; an older score is not used.
> - 2026-12-03 Accepted as proposed: a limit of 8 tool rounds per question; a search request above the cap is trimmed with a note; the accounts list is derived when needed and not stored; each invoice stores its recognised revenue amount; model validation compares Sonnet 5.5, Opus 5.5 and Haiku 5.5 on pass or fail and time taken.

## 4. Open questions

Each needs the owner's answer before tests are written. Recommendations are the coordinator's and decide nothing.

**Q1. Which columns can be grouped by.** The spec says "an optional column to group by" and lists the filters, not the groupings.
*Recommendation:* the same columns that can be filtered. Invoices: status, invoice year, region, plan, billing cycle, currency, payment method, account name. Accounts: region, plan, churned, low CSAT.

**Q2. Which fields apply to accounts.** The four fields are `amount_usd`, `recognised_usd`, `mrr_usd` and `seats`; an account record has only `mrr_usd`.
*Recommendation:* for accounts, `sum` and `average` accept `mrr_usd` only; any other field returns the error that names the valid choices.

**Q3. Rounding of an average, and a calculation that matches nothing.**
*Recommendation:* an average is the sum divided by the number of matching records, rounded to two places, half-up (the same rule as #2's Q1). When no record matches: `sum` returns 0.00, `count` returns 0, and `average` returns a normal result saying no records matched. None of these is an error.

**Q4. The share that `count` returns.** The spec says "`count` with a filter also returns the share of all records that matched".
*Recommendation:* the share is the matched records over all records of that type, given as both numbers and a percentage to one decimal place, such as `903 of 5,000 (18.1%)`. With a group-by, only that overall share is given, not one per group. A per-group share of all records would read like a rate within the group and is not one: 10 churned Enterprise accounts are 5.0% of all 200 accounts and 20.8% of the 48 Enterprise accounts.

**Q5. Blank values.** Payment method can be null on an invoice.
*Recommendation:* there is no filter for "no payment method". When invoices are grouped by payment method, those without one form a group labelled `none`. Low CSAT is always true or false, and an account with no score is false, as the spec says.

**Q6. An account name in a filter that matches no account.** The spec says an unknown value returns "an error naming the valid choices"; for account names that would be 200 names.
*Recommendation:* matching ignores case, as in search; an unknown name returns an error listing the account names that contain that text, or saying none does.

**Q7. The order of groups and of the "top N".**
*Recommendation:* groups are returned largest value first, ties in ascending order of the group's name. "Top N" keeps the first N of that order and the result still states how many groups there were before the cut. "Top N" without a group-by, or below 1, is an input error.

**Q8. Two invoices on an account's most recent date.** The "Account state" rule assumes one; the profile finds no tie in this file.
*Recommendation:* break a tie by the higher invoice ID, and state that in the rule's documentation. *Alternative:* stop with an error naming the account.

**Q9. The order of the invoice IDs behind a result.** It decides which 10 the citations print first.
*Recommendation:* ascending invoice ID. For a calculation over accounts, the IDs are each used account's `latest_invoice_id`.

**Q10. The tool descriptions, and the addition to the instructions.**
*Recommendation:* as on #4's Q5: the coordinator posts the full draft text here before tests are written, for your edits; tests do not pin the wording.

## 5. Scope

**Core first**
- The account-state derivation in the domain: one account record per `account_name`, taken from its most recent invoice, with the fields of the spec's accounts table. Computed when needed, not stored.
- The calculation in the domain, as pure functions over cleaned invoices or accounts: filter, optional group-by, sum or count or average, optional top N.
- The request type the three tools share, and its validation, with errors that name the valid choices.

**Wiring second**
- Three tools in the application layer wrapping the one implementation, each returning the result, the request it was given, the number of records used and the invoice IDs behind them.
- The three tools added to the list the composition root builds.
- The instructions extended to describe them (Q10).

**Not in this ticket**
- Any tool for one specific question, any tool that takes another tool's output, any free-form query (all out of scope in the spec). The eval cases (#6).

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge".

## 7. Acceptance criteria

Written from the spec. Criteria that depend on an open question say so and follow the answer.

- [ ] **Account state.** Given an account whose most recent invoice is flagged churned, then the account is churned and its MRR is 0. Given one whose most recent invoice is not flagged, then its plan, region and MRR are that invoice's, whatever that invoice's status. Given a most recent invoice with no CSAT and an older one with a CSAT of 1, then the account has no CSAT and is not low. `latest_invoice_id` is the invoice the record was taken from.
- [ ] **Filters.** Each invoice filter (status, one or more; invoice year; region; plan; billing cycle; currency; payment method; account name, one or more) and each account filter (account name, one or more; region; plan; churned; low CSAT) selects exactly the matching records, alone and combined.
- [ ] **Fields.** `sum` and `average` work over `amount_usd`, `recognised_usd`, `mrr_usd` and `seats` for invoices. Summing `recognised_usd` over any set equals the sum of `amount_usd` over its paid and refunded invoices.
- [ ] **Group-by and top N.** A grouped result gives one value per group and states how many groups there are; top N keeps the N largest.
- [ ] **Result contents.** Every result carries the value, the request it was given, the number of records used and the invoice IDs behind them; `count` with a filter also gives the share of all records.
- [ ] **Errors.** An unknown field, filter, group-by column or value comes back to the model as an error naming the valid choices, and the command does not crash.
- [ ] Money is `Decimal` throughout; no result is computed with a `float`.
- [ ] Adding the three tools changes no line of the tool loop or of the Claude adapter.
- [ ] **Worked example, on the real export** (figures from the spec's evaluation table and the profile in section 2; none depends on the rounding question on #2):
  - `average` of `mrr_usd` over accounts, grouped by region, top 1 → LATAM, 6,264.83, "4 groups", 56 accounts used, cited by their latest invoice IDs.
  - `count` of accounts where plan is `enterprise` and churned is true → 10 of 200 (5.0%). `count` of accounts where plan is `enterprise` → 48 of 200 (24.0%).
  - `count` of accounts where plan is `starter` and churned is true → 19 of 200 (9.5%). `count` of accounts where plan is `starter` → 92 of 200 (46.0%).
  - `count` of invoices where status is `pending` or `failed` → 903 of 5,000 (18.1%).
- [ ] **End-to-end test.** A test cleans the real export, loads it into the in-memory store, calls the three tools directly with the requests of the worked example, and checks each value, count and number of cited invoices. A second test runs `ask` with a scripted model that calls `count` and checks the printed sources.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- Spec: `specs/invoice-qa.md`, "Architecture: Calculation tools", "Data contract: Accounts", "Known limitations". The owner's notes on the account-state rule: `docs/readme-notes.md`, section 6.
- Before: #4. Next: #6 calls these tools directly in tools mode and through the model in full mode.

---
Working conventions: `.claude/process.md` (the loop, the five roles, verdicts, the pre-merge gate) and `.claude/CLAUDE.md` (code conventions, merging). Tests are written first and fail for the right reason; each sub-agent works in its own worktree; `./dev.sh check` passes before every commit and before reviewers start; each reviewer's verdict ends `cleared <full 40-char head>`; a separate agent merges with the `merge-pr` skill. Anything this ticket does not settle is asked here, not guessed.

---

**Comment 1 of 16 · The-Pied-Piper · 2026-12-03 20:18 UTC**

## Owner's answers to the open questions (2026-12-03)

The owner's reply in the coordinator session, verbatim:

> agree with #3 to #7
>
> for #8 i will write the readme myself

So Q1 to Q10 on this ticket are all decided as recommended in the ticket body.

---

**Comment 2 of 16 · The-Pied-Piper · 2026-12-03 20:51 UTC**

## Draft for the owner's edits: the calculation tools' descriptions and the addition to the instructions (Q10)

Posted before any test is written, as Q10 decided. This is the coordinator's draft, not a decision. Edit it here or reply with changes. Tests do not pin the wording, so it can be tuned against the eval in #6.

### Added to the instructions agreed on #4, after "Where answers come from"

```text
Calculating
For any total, count or average, use the sum, count and average tools. They run in code over every matching record, so their figures are exact; search returns only a sample and must not be used to calculate. Choose the field that carries the rule you need: recognised_usd for recognised revenue; amount_usd when the question is about amounts whatever their status, such as refunds or money stuck in pending or failed invoices; mrr_usd over accounts for MRR, where a churned account counts as 0. No tool takes another tool's result. For a rate, or a figure per account, make the separate calls and divide yourself, and show the division. The share that count returns is of all records of that kind, not of one group.
```

### The three tools

They share their inputs. Names: `sum`, `count`, `average`.

`sum`
```text
Adds up one field over every record that matches, in code. Use it for totals, such as recognised revenue for a year or the amount refunded. It covers the whole ledger, not a sample.
```

`count`
```text
Counts the records that match, in code. With a filter it also gives the share of all records of that kind, as both numbers and a percentage. Grouped by account name over invoices, its number of groups is the number of accounts that have a matching invoice.
```

`average`
```text
Averages one field over every record that matches, in code: the total divided by the number of records. Over accounts with the field mrr_usd it gives average MRR per account, with churned accounts counted at 0.
```

Inputs (the same wording on all three; `field` is not an input of `count`):
- `records`: "Which records to use: `invoices` (one per invoice) or `accounts` (one per customer, taken from that customer's most recent invoice)."
- `field`: "The number to add up or average. For invoices: `amount_usd` (the invoice amount in US dollars, whatever its status; refunds are negative), `recognised_usd` (the same amount for paid and refunded invoices and 0 for the rest, so its total is recognised revenue), `mrr_usd` (monthly recurring revenue implied by the invoice's plan, seats and discount) or `seats`. For accounts: `mrr_usd` only."
- `filters`: "Optional. Keep only records with these exact values. For invoices: `status` (one or more of paid, pending, failed, refunded, void), `invoice_year`, `region` (NA, EMEA, APAC, LATAM), `plan` (starter, pro, enterprise), `billing_cycle` (monthly, annual), `currency` (USD, EUR, GBP), `payment_method` (credit_card, ach, wire, invoice), `account_name` (one or more). For accounts: `account_name` (one or more), `region`, `plan`, `churned` (true or false), `low_csat` (true when the account's CSAT is 2 or less; an account with no score is not low)."
- `group_by`: "Optional. Give one result per value of this column. Any column that can be filtered can be grouped."
- `top_n`: "Optional, only with `group_by`. Keep the N groups with the largest result. The result still says how many groups there were."

Each result states the value or values, the request it was given, and how many records it used.

---

**Comment 3 of 16 · The-Pied-Piper · 2026-12-03 20:51 UTC**

## Change of order: built in parallel on top of #16 (2026-12-03)

The owner asked in the coordinator session, verbatim: "since they are not connected directly but rather through prots can we not start the service and port tickets in parallel?" In answer, #16 ("Ports and fakes") now defines every port, the tool interface and the test fakes first, and #3, #4 and #5 are then worked side by side. This comment is current where it differs from the body above.

**Depends on:** #16 (and through it #2, which is merged). Not on the other two of #3, #4 and #5.

**What this ticket still builds:** the account-state derivation, the calculation in the domain, the three tools and their addition to the injected tool list.

**What changed.** Nothing moves out of this ticket. It no longer waits for #4: it builds against #16's tool interface and in-memory store.

**Working rules while three tickets are open at once**
- The names of the ports, the tool interface and the fakes are those recorded on #16. This ticket uses them as they are; if one does not fit, that is reported to the coordinator and not changed here.
- Three files are touched by all three tickets: `src/cloudnova/wiring.py`, `src/cloudnova/adapter/cli/__init__.py` and `pyproject.toml` (with `uv.lock`). Each ticket adds only its own lines to them. Whichever merges later is rebased, and a conflict that is more than both sides' lines kept is reviewed again.
- Until the other two merge, this ticket's tests use #16's fakes for anything the others build.

---

**Comment 4 of 16 · The-Pied-Piper · 2026-12-03 20:54 UTC**

## Start of work: branch, and where the names come from (2026-12-03)

- Branch `5-calculation-tools`, stacked on #16's branch at `892555f` (pull request #17, in review). The tool interface, the tool result, the store port and the in-memory store are in the tree; their names are recorded on #16 and are used as they are. The cleaned invoice type is #2's, which is merged.
- This ticket adds no dependency.
- The tool descriptions and the paragraph for the instructions are the coordinator's draft in the comment above. The owner has not yet answered it; tests do not pin the wording, so work starts on the draft and takes the owner's edits when they come.
- #4 builds the tool loop and the `ask` command at the same time. Until it merges, this ticket's tests call the tools directly and through #16's scripted model; the second end-to-end test in section 7 (running `ask` with a scripted model that calls `count`) needs #4's command and is added when this branch is rebased onto it.

---

**Comment 5 of 16 · The-Pied-Piper · 2026-12-03 20:54 UTC**

## Owner's answer on the draft (2026-12-03)

The owner's reply in the coordinator session, quoting the coordinator's note about this draft, verbatim:

> lgtm. make sure the correctness reviewer also checks the wording

So:
- The draft above (the "Calculating" paragraph for the instructions, the three tool descriptions and the input descriptions) is agreed as posted. The implementer uses that text. This replaces the sentence in the "Start of work" comment that says the owner had not yet answered.
- **Added to this ticket's review, at the owner's request:** the correctness reviewer also checks the wording. That means: the text in the code is the agreed text; and every statement the text makes about what the tools do is true of the code as built (the fields, the filters and their allowed values, what can be grouped, what the share means, what `top_n` keeps, that churned accounts count as 0).

---

**Comment 6 of 16 · The-Pied-Piper · 2026-12-03 21:00 UTC**

## Test writer's report: names and assumptions recorded before the implementer starts (2026-12-03)

The tests are written (Sonnet 5.5): `tests/domain/test_account_state.py`, `tests/application/test_calculation_tools.py`, `tests/e2e/test_calculation_export.py`, and a helper `tests/invoice_builders.py`. They fail only because two modules do not exist. The branch now sits on `main` (#16 is merged).

### Names the implementation must use
- `cloudnova.domain.accounts`: `Account` (fields, in order: `account_name`, `plan`, `region`, `churned`, `mrr_usd`, `csat_score`, `latest_invoice_id`; plus a `low_csat` attribute) and `derive_accounts(invoices: Iterable[Invoice]) -> list[Account]`, sorted by account name.
- `cloudnova.application.calculation_tools`: `build_calculation_tools(store: InvoiceStore) -> list[Tool]`, returning the tools named `sum`, `count`, `average` in that order. A tool reads the store when it is called, not when it is built.
- Tool inputs: `records` (`invoices` or `accounts`), `field`, `filters`, `group_by`, `top_n`. `records` is required on all three and `field` on `sum` and `average`.
- Filter keys: `status`, `invoice_year`, `region`, `plan`, `billing_cycle`, `currency`, `payment_method`, `account_name` for invoices; `account_name`, `region`, `plan`, `churned`, `low_csat` for accounts. `status` and `account_name` are lists; `invoice_year` is a whole number; `churned` and `low_csat` are true or false; the rest are single values.

The tests pin no name for the calculation in the domain. The spec says "Each calculation is a pure function in the domain; its tool wraps it", so the implementer puts it there and names it; it is exercised through the tools.

### Assumptions the tests pin
1. The share reads `N of M (P%)` with thousands separators, for example `903 of 5,000 (18.1%)`; a grouped result says `K groups`; money is decimal text to two places; a group's label comes before its value; true-or-false groups are labelled `true` and `false`.
2. An average over no records says "no records matched" and is not an error. A sum over no records is `0.00` and cites no invoices.
3. After `top_n`, the number of records used and the cited invoice IDs are those of the kept groups only (from the worked example: "top 1 → LATAM ... 56 accounts used").
4. `top_n` without `group_by`, or below 1, is an error whose text names `top_n`. An unknown input key, or no `records`, is an error.
5. An account name that matches no account is an error listing the account names that contain that text; if none does, the text says so.
6. Invalid input of any shape comes back as an error result and never raises.
7. A tie on an account's most recent date goes to the higher invoice ID (Q8).

### Figures in the whole-export test
Every figure is the ticket's (section 2 and the worked example) or plain arithmetic on its counts: 200 accounts, 40 churned, 23 with no CSAT, 33 low; accounts by region 49, 47, 48, 56; average MRR by region 6,264.83, 4,098.92, 3,338.19, 2,868.27; the eight account counts with their shares; and 903, 505 and 398 invoices of 5,000. None was taken from the code under test.

### Not covered here, and why
- Adding the three tools to the list the composition root builds, and the paragraph in the instructions: both need #4's tool list and instructions, which are being built in parallel. They are done when this branch is rebased onto #4, together with the second end-to-end test (`ask` with a scripted model calling `count`).

---

**Comment 7 of 16 · The-Pied-Piper · 2026-12-03 21:05 UTC**

## Implementer's report, checks, and how this ticket is split into two pull requests (2026-12-03)

Head sent to reviewers: `9947e6ce000c2f9b2d580e9001b9d58405d79430` on branch `5-calculation-tools`.

**Two pull requests for this ticket.** The first, opened now, carries the account-state derivation, the calculation and the three tools, tested directly; it says `Refs #5` and this ticket stays open. The second follows once #4 is merged and carries what needs #4: the tools added to the composition root's list, the "Calculating" paragraph in the instructions, and the end-to-end test that runs `ask`. It says `Closes #5`. This lets the calculation code be reviewed and merged while #4 is still being built, and lets #6 build on merged tools.

**Implementer (Sonnet 5.5).** Four new files; nothing under `tests/` touched (checksums verified); no deviation reported.
- `domain/accounts.py`: `Account` and `derive_accounts`.
- `domain/calculation.py`: the generic calculation, which names nothing specific to invoices or accounts: filter, group, sum or count or average, order (largest first, ties by label), top N, and the checks that name the valid choices.
- `domain/datasets.py`: the specific part: which columns of invoices and of accounts can be filtered and grouped, which fields are numbers, and which invoice IDs a record cites.
- `application/calculation_tools.py`: `build_calculation_tools(store)`, with the agreed descriptions word for word, the input schemas, and the text each result prints.

**Its choices beyond the ticket and tests**
- The request line is the tool's name followed by the arguments as given, as JSON. It is built before the input is checked, so a refused request still shows what was asked.
- A result's text has a `Request:` line, the result, one `label: value` line per group, the share line for a filtered count (`Share of all records that matched: N of M (P%)`), and `Records used: N`. Money and seat totals print with two decimal places and thousands separators.
- The share is of the records that matched the filters, before any cut to the top N.
- **Accounts can be grouped by account name**, giving one group per account. Q1's recommendation listed region, plan, churned and low CSAT for accounts; the agreed input text says "any column that can be filtered can be grouped", and account name is a filter for accounts. The implementer followed the agreed text. This is flagged for the reviewers and reported to the owner.
- An unknown account name returns the names containing that text, at most 20 with "and N more", or says none does.
- A filter given as a bare text value where a list is expected (`status`, `account_name`) is refused with a message saying to pass a list.
- Two `assert` statements in `calculation.py` guard states the earlier checks already rule out.

**`./dev.sh check` on this head:** lint (4 import contracts kept), format, types and tests all pass (539 tests).

**Review.** At the owner's request the correctness reviewer also checks the wording: that the descriptions in the code are the agreed text, and that everything they say about the tools is true of the code.

---

**Comment 8 of 16 · The-Pied-Piper · 2026-12-03 21:11 UTC**

## Review results on head `9947e6ce000c2f9b2d580e9001b9d58405d79430` (2026-12-03)

Both reviewers (Sonnet 5.5) cleared this head; their reports are on pull request #18 in full.

**Correctness: approve with nits.** It recomputed every figure with its own script, sharing no code with the project, and each matched the tools to the cent: recognised revenue for 2024 (27,793,767.36), total refunds (−8,200,645.87), pending and failed (903 invoices, 26,611,016.44), average MRR per account in all four regions, churned and total accounts for Enterprise (10 of 48) and Starter (19 of 92), the top 5 accounts by recognised revenue, and recognised revenue and account counts per region. 90,000 random and hostile inputs produced no crash.

**The wording check the owner asked for.** (a) The three tool descriptions and five input descriptions in the code are identical, as text, to the agreed draft. (b) Every statement in them was tested against the code and holds, with two places where the agreed text is looser than the code:
- the `filters` text says "exact values", while account names match ignoring case (as Q6 decided);
- it says "one or more" for `status` and `account_name` without saying a list is required; a bare text value is refused with a message that says to pass a list.
Both are in the text the owner agreed, so they are not changed here; they are reported to the owner.

**Architecture: conforms with nits.** The generic calculation names neither invoices nor accounts; the specifics are in their own module; #4 and #6 can use the surface as it is.

**Findings, and what is done with each**
1. Minor, correctness: building the request line can raise for inputs that cannot come from JSON (a 5,000-digit number, a list nested 100,000 deep). **Fixed in this ticket's second pull request.**
2. Minor, correctness: asking for a field that accounts do not have gives "sum over accounts needs a field", though a field was given. The valid choices are named, but the message misleads the model. **Fixed in the second pull request.**
3. Nits on the result text, **fixed in the second pull request** because the model reads this text: group lines lack thousands separators and say "1 records"; an empty store prints "(0%)" where other cases print "(0.0%)"; the share line "Share of all records that matched: N of M" can be read backwards.
4. Nits left as they are and noted on #11: the unknown-name error repeats the whole name given, however long; a date tie is broken by comparing invoice IDs as text, which is right while all IDs have the same width (they do); two `assert` statements guard states the earlier checks rule out.
5. Both reviewers accept grouping accounts by account name, because the agreed input text says any filterable column can be grouped. The Q1 recommendation had listed only region, plan, churned and low CSAT. The two parts of this ticket disagree; the code follows the later, agreed text. Reported to the owner.

**A note on the architecture reviewer's second question.** It read the owner's reply "agree with #3 to #7" as possibly leaving Q1, Q2, Q8, Q9 and Q10 unanswered. That reply named tickets, not questions: it agreed with the recommendations on tickets #3 to #7, this one included, as recorded above.

---

**Comment 9 of 16 · The-Pied-Piper · 2026-12-03 21:35 UTC**

## Second pull request: scope and start (2026-12-03)

Branch `5-wire-calculation-tools`, stacked on #4's head `3788e1e` (#4 is built and waiting for #3 to merge before its own review). This pull request finishes the ticket and says `Closes #5`.

**Scope**
1. **The tools reach `ask`.** `build_calculation_tools(store)` is added to the tool list the composition root builds (`_tools` in `wiring.py`), after `search`. Nothing in the tool loop or the Claude adapter changes.
2. **The "Calculating" paragraph** agreed above is added to the instructions, word for word, after "Where answers come from".
3. **The end-to-end test from section 7:** `ask` with a scripted model that calls `count`, checking the printed sources.
4. **The review's findings held for this pull request** (see "Review results" above), each in text the model or the reader sees:
   - building a tool's request line can no longer raise, whatever the arguments;
   - asking for a field accounts do not have says so ("accounts have no field `amount_usd`"), no longer "needs a field";
   - group lines use thousands separators and say "1 record";
   - an empty store prints its share as "(0.0%)" like every other case;
   - the share line reads unambiguously: the matched records over all records of that kind.

**Not in scope:** the two places where the agreed input text is looser than the code ("exact values" for account names, which match ignoring case; "one or more" without saying a list is needed). They are in text the owner agreed; changing that text is the owner's.

**Names from #4 this builds on** (recorded on #4): `cloudnova.wiring.run(settings, argv, adapters)`, `Adapters(model, store, embedder)`, `_tools(store, embedder, settings)`, `cloudnova.application.instructions.INSTRUCTIONS`, and the printed layout of sources.

---

**Comment 10 of 16 · The-Pied-Piper · 2026-12-03 21:38 UTC**

## Second pull request: the test writer's report, and one change by the coordinator (2026-12-03)

Tests are written (Sonnet 5.5). On the current tree 25 of them fail, each for the change it waits for; 805 pass; lint, format and types are clean.

**Pinned**
1. Through `ask` with a scripted model: the model receives the tools `search`, `sum`, `count`, `average`, in that order. A `count` call over 12 invoices prints its source in the same layout as a `search` source, and the result sent back to the model carries all 12 invoice IDs.
2. The "Calculating" paragraph is in the instructions word for word, after "Where answers come from" and before "The business rules", once.
3. The share line, as a whole line: `4 of 7 (57.1%) of all invoices matched the filters` (and `... of all accounts ...`). It cannot be read backwards and still contains `N of M (P%)`. On an empty store it prints `0 of 0 (0.0%)`. On the real export: `903 of 5,000 (18.1%) of all invoices matched the filters`.
4. Group lines: `paid: 3,600.00 (4 records)`, `failed: 700.00 (1 record)`.
5. A field accounts do not have: the error says ``accounts have no field `amount_usd` ``, names `mrr_usd`, and no longer says "needs a field".
6. Building the request line never raises: a 5,000-digit `top_n` and arguments nested 100,000 deep come back as error results, for all three tools.

**One change by the coordinator.** The command prints each source as `<n>. <tool>: <request line>`, and the calculation tools' request line itself began with the tool's name, so a source read `1. count: count {...}`. The test writer pinned that as it stood and flagged it. The coordinator changed the expectation to `1. count: {"records": "invoices", "filters": {"status": ["paid"]}}`, added a test that the request line of each of the three tools does not begin with the tool's name, and relaxed one earlier test that required the name inside the request line (the name must still be in the text the model reads).

---

**Comment 11 of 16 · The-Pied-Piper · 2026-12-03 21:39 UTC**

## Second pull request: implementer's report and checks (2026-12-03)

Head: `31439e7e2257917c26c902912b7e513cdcc4e29d` on branch `5-wire-calculation-tools`, stacked on #4's head. Its pull request is opened once #4 is merged, so that its diff shows this ticket's changes only; the formal review runs on the head that results.

**Implementer (Sonnet 5.5).** No deviation; nothing under `tests/` touched (checksums verified); the tool loop, the Claude adapter and the CLI adapter are unchanged.
- `wiring.py`: the tool list is `search` followed by `sum`, `count`, `average`. One function changed, one import added.
- `instructions.py`: the "Calculating" paragraph, word for word.
- `calculation_tools.py` and `domain/calculation.py`: the five fixes.

**Its choices**
- The request line is the arguments as JSON, with no tool name in front. If the arguments cannot be printed at all (a 5,000-digit number, nesting too deep), the call is an error result with the text "The arguments could not be read."
- The first line of the text the model reads is still `Request: <tool name> <arguments>`.
- A field that is given but not valid reads, for example, "accounts have no field `amount_usd`. Valid fields: mrr_usd." A missing field still reads "... needs a field. Valid fields: ...". Both apply to invoices as well as accounts.

**`./dev.sh check` on this head, with its own test database:** lint (7 import contracts kept), format, types and tests all pass (833 tests).

---

**Comment 12 of 16 · The-Pied-Piper · 2026-12-03 21:50 UTC**

## Formal review of the second pull request starts on a stacked head (2026-12-03)

Head `ce5630eae0402a8c55625242d085e890f7d06e18` (branch `5-wire-calculation-tools`, stacked on #4's head `5fd55853a21eb03e01a22ed1806cc297e6fb86df`). `./dev.sh check` passes on it: 847 tests. Its pull request is opened when #4 is on `main`; until then the diff to review is this pull request's own work, `git diff origin/4-ask...HEAD`.

---

**Comment 13 of 16 · The-Pied-Piper · 2026-12-03 22:05 UTC**

## Second part: review result on `ce5630e`, and the head now up for clearance, `4342ea5`

**The formal review of the second part ran on `ce5630eae0402a8c55625242d085e890f7d06e18` and both reviewers cleared it**, with nits only. Their reports are kept unedited and are posted on the pull request, each as its own comment, when it is opened (it waits for #4 to reach `main`, because CI runs only on pull requests into `main`).

**The branch head is now `4342ea564cb50ccfbb41b62bec4cabc54e2e5d34`.** It differs from the reviewed head only by merges of `4-ask`:
- one brings in `main` and changes no file;
- one brings in #4's review fix (commit `2000c0c`: a 200 reply that cannot be read as a message is an application error), two files, `src/cloudnova/adapter/claude/__init__.py` and its test file. Neither is this ticket's work.

Checked by the coordinator: `git diff ce5630e 4342ea5` is exactly `git diff 5fd5585 2000c0c` (#4's fix), and this ticket's own diff against its base is unchanged (`git diff origin/4-ask 4342ea5` equals `git diff 5fd5585 ce5630e`). `./dev.sh check` passes on `4342ea5` (859 tests).

At the owner's request ("please get 5 and 6 reviewed while they wait. no reason they can't be clearned now"), both reviewers re-run now on `4342ea5`, so that the ticket is cleared before #4 merges. The diff to review is this ticket's own work, `git diff origin/4-ask...HEAD`. When #4 is on `main`, the branch takes one more merge that changes no file, and each reviewer confirms that final head.

---

**Comment 14 of 16 · The-Pied-Piper · 2026-12-03 22:14 UTC**

## Second part: both reviewers cleared `4342ea5`

Both reviewers ran again on `4342ea564cb50ccfbb41b62bec4cabc54e2e5d34` and both cleared it. Their reports are kept unedited, to be posted on the pull request, each as its own comment, when it is opened.

- **Correctness: cleared.** Every figure the three tools print on the real export matches its own independent calculation and the spec's worked examples; the Calculating paragraph and every tool and input description are word for word the agreed text; the adapter change brought in from #4 does not change how a calculation tool request is read. One nit: a comment in `tests/application/test_instructions.py` refers to "the ticket" and quotes a ticket comment's title (no ticket number, so within the rule).
- **Architecture: cleared.** Two nits: unreadable arguments give a placeholder request line that shows in the source list, which the spec is silent on; the "have no field" message relies on dataset names being plural.

The nits are left as they are and noted on #11.

What remains before the merge: #4 reaches `main`; this branch takes #4's final head and then `main` by merges that change none of this ticket's files; the pull request is opened with `Closes #5`; CI passes; each reviewer confirms the final head.

---

**Comment 15 of 16 · The-Pied-Piper · 2026-12-03 22:33 UTC**

## Pull request #22 is open on the final head `1927756`

#4 is on `main` (`df9b3e9`). This branch then took #4's final head (two files of #4's adapter work, already on `main`) and `main` itself by merges; the last one changed no file. Head: `19277568ae4e8a4833246b140a874ffaae7c1e8e`. `./dev.sh check` passes on it (880 tests).

Checked by the coordinator: the pull request's diff against `main` is this ticket's own eight files, and it is line for line the diff both reviewers cleared on `4342ea5` (`git diff origin/main 1927756` equals `git diff 2000c0c 4342ea5`).

The four review reports (on `ce5630e` and on `4342ea5`) are posted on the pull request unedited. Each reviewer now confirms the final head.

---

**Comment 16 of 16 · The-Pied-Piper · 2026-12-03 22:36 UTC**

## Both reviewers cleared the final head; handed to the merging agent

Both verdicts on `19277568ae4e8a4833246b140a874ffaae7c1e8e` are posted unedited on pull request #22 and end `cleared 19277568ae4e8a4833246b140a874ffaae7c1e8e`, with no findings. The branch contains current `main`, `./dev.sh check` passes on that head (880 tests) and CI is green on it. A separate agent that did not build this now runs the `merge-pr` skill on the pull request.
