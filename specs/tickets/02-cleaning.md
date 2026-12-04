# #2 Cleaning: invoice types, data contract, duplicates, reference data and derived values

- **State:** closed (completed)
- **Opened:** 2026-12-03 20:08 UTC by The-Pied-Piper
- **Closed:** 2026-12-03 20:49 UTC
- **Comments:** 6
- **Source:** https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues/2

Exported from GitHub. The body and every comment below are unedited.

---

## 1. Summary

Turn raw export rows into typed, cleaned invoices. This ticket is domain code only: the invoice types, every rule of the data contract, duplicate handling, the reference data (list prices and FX rates) and the three derived values (`amount_usd`, `recognised_usd`, `mrr_usd`). Pure code on the standard library, with no file, database or network access.

- Implements row 2 of the spec's "Breakdown into tickets" (`specs/invoice-qa.md`, decided by Umar on 2026-12-03).
- Depends on: #1.

## 2. Source text (confirmed 2026-12-03)

Quoted from `specs/invoice-qa.md` at commit `94213ab`. The spec's quotations of the briefing were checked against `docs/context.md` on the same day.

**Breakdown into tickets, row 2** ([L299–L300](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L299-L300), [L302](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L302))

> | # | Slice | Ports / adapters touched | Depends on | Ticket |
> |---|---|---|---|---|
> | 2 | Cleaning: invoice types, the data contract, duplicates, reference data, USD amount, recognised amount, MRR | none (domain) | 1 | to be filed |

**Rules and edge cases: recognised revenue, MRR, annual billing, dates, bad rows** ([L82](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L82), [L84–L85](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L84-L85), [L87](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L87), [L95](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L95))

> - **Recognised revenue.** Source: "only invoices whose status normalizes to **`paid`**. `pending`/`failed`/`void` are **not** revenue. `refunded` rows carry a **negative** amount and should net against revenue." (briefing, "Pricing & revenue rules"). Recognised revenue is the sum of USD amounts over `paid` and `refunded` invoices. Each invoice stores this as its recognised amount (see "Derived values"), so the rule lives in code and not in how the model chooses rows.
> - **MRR.** Source: "`list_price[plan] × seats × (1 − discount_pct/100)`, in USD. (Annual invoices still map to the same underlying MRR — don't double-count the annual lump sum.)" (briefing). MRR never uses the invoice amount or an FX rate.
> - **Annual billing.** Source: "Annual invoices bill 10 months, not 12" (briefing).
> - **Dates.** Source dates carry no time and no zone (profiled: none of the 10,250 date values has one). They are stored as given and assumed to be UTC calendar dates. This is an assumption, not something the data can confirm.
> - **Bad rows.** A row that cannot be cleaned is rejected with a reason, stored in the rejects table and counted in the ingest summary. It is never dropped silently.

**Data contract: fields** ([L97–L120](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L97-L120))

> ## Data contract
> One row per column of the export. "Briefing" means `docs/context.md`. Raw forms are those profiled in the file.
>
> | Field | Raw form (as it arrives) | Clean type | Rule | Source line |
> |---|---|---|---|---|
> | `invoice_id` | `INV-104380` | text, unique after dedup | Kept as given; the dedup key. | "Unique-ish invoice key (duplicated in the dirty near-dupes)." |
> | `account_id` | `ACC-8389` | text | Kept as given. Not used to identify an account; see "Known limitations". | "The customer account." |
> | `account_name` | `Initech Corp` | text | Trimmed. This is the account identifier. | "The customer account." |
> | `contact_email` | `billing@initech.com`, `billing_at_massive.com`, blank | text or null | `_at_` → `@`; blank → null. | "a few have `_at_` instead of `@`" |
> | `region` | `NA`, `EMEA`, `APAC`, `LATAM` | one of the four | Any other value → reject. | "NA / EMEA / APAC / LATAM." |
> | `industry` | `Retail`, blank | text or null | Blank → null. | "Account's industry (may be null)." |
> | `plan` | `Starter`, `starter`, ` Starter `, `STARTER`, `Start`, `Tier 1`; `Pro`, `pro`, `PRO`, `Pro `, `Professional`, `Tier 2`; `Enterprise`, `enterprise`, `enterprise `, `Enterprise `, `ENT`, `Tier 3` | `starter` / `pro` / `enterprise` | Trim, ignore case, map as grouped. Any other value → reject. | "(`Pro`/`pro`/`PRO`/`Professional`/`Tier 2`)". `Tier 1`, `Tier 3`, `Start` and `ENT` are not in the briefing; see the note below the table. |
> | `billing_cycle` | `monthly`, `Monthly`; `annual`, `Annual`, `annually`, `yearly` | `monthly` / `annual` | Ignore case, map as grouped. | "`billing_cycle` mixes `annual`/`Annual`/`annually`/`yearly`." |
> | `seats` | `100` | whole number > 0 | Not a positive whole number → reject. | "Licensed seats on the invoice." |
> | `currency` | `USD`, `EUR`, `GBP` | one of the three | Any other value → reject. | "USD / EUR / GBP — invoice is in this currency." |
> | `amount` | `52920.00`, `"$4,900.00"`, `31432`, `"4,165.00 USD"`, `€529.20`, `"$-4,900.00"` | `Decimal`, 2 places, in the invoice currency | Remove currency symbol or code and thousands separators; add `.00` when cents are missing; keep the sign. A symbol or code that disagrees with `currency` → reject (profiled: none disagree). | "some are clean floats, others are `"$4,900.00"`, `"31432"` (missing cents), or `"1,200.00 EUR"`. Refunds are negative." |
> | `discount_pct` | `0`, `10`, `15`, `20`, `25` | `Decimal`, 0–100 | Outside 0–100 → reject. | "Percentage discount applied." |
> | `status` | 25 spellings | `paid` / `pending` / `failed` / `refunded` / `void` | Ignore case, map by the briefing's table. Any other value → reject (profiled: every value maps). | "Status meanings (after you normalize them)" table |
> | `payment_method` | `credit_card`, `Credit Card`; `ACH`, `ach`; `wire`, `Wire Transfer`; `invoice`; blank | `credit_card` / `ach` / `wire` / `invoice` or null | Ignore case, map as grouped; blank → null. | "credit_card / ACH / wire / invoice (dirty; may be blank)." |
> | `signup_date` | five formats, see below | `date` | See "Date formats". | "Mixed date formats" |
> | `invoice_date` | five formats, see below | `date` | See "Date formats". | "Mixed date formats" |
> | `churned` | `true`, `TRUE`, `Yes`, `1`, `Y`; `false`, `FALSE`, `No`, `0`, `N` | boolean | Map as grouped. Any other value → reject. | "`churned` shows up as `true/TRUE/Yes/1/Y` and `false/FALSE/No/0/N`." |
> | `csat_score` | `1`–`5`, blank | whole number 1–5 or null | Blank → null. | "Latest CSAT 1–5 (may be null)." |
> | `support_tickets` | `0`, `3` | whole number ≥ 0 | Negative or not a number → reject. | "Tickets opened by the account." |

**Data contract: undocumented plan values** ([L122](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L122))

> **Undocumented plan values.** `Tier 1`, `Tier 3`, `Start` and `ENT` are mapped to Starter, Enterprise, Starter and Enterprise by analogy with the briefing's `Tier 2` → Pro. Profiled check: with that mapping, every one of the 5,125 amounts equals list price × seats × months billed × (1 − discount) × the currency's rate, to within one unit.

**Data contract: date formats** ([L124–L134](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L124-L134))

> **Date formats.**
>
> | Raw form | Example | Read as | Basis |
> |---|---|---|---|
> | `YYYY-MM-DD` | `2024-01-05` | year-month-day | Unambiguous. |
> | `YYYY/MM/DD` | `2024/01/05` | year-month-day | Unambiguous. |
> | `Mon D YYYY` | `Jan 5 2024` | month name, day, year | Unambiguous. |
> | `NN/NN/YYYY` | `01/05/2024` | month/day/year | Profiled: of 2,579 such dates, none has a first part above 12 and 1,532 have a second part above 12. |
> | `NN-NN-YYYY` | `05-01-2024` | day-month-year | Briefing: "genuinely ambiguous (day-vs-month). Decide and document your parsing rule." Profiled: of 532 such dates, 313 can only be day-first and none can only be month-first; reading the 207 ambiguous ones month-first puts 16 invoices before their account's signup date, and day-first puts none. |
>
> A date that matches none of these, or is not a real calendar date, → reject.

**Data contract: duplicates** ([L136–L140](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L136-L140))

> **Duplicates.** Source: "there are full-duplicate rows **and** near-duplicates (same `invoice_id`, different `status`/`amount`) from the systems disagreeing. Decide which record wins and document the rule." Profiled:
> - 82 rows are exact copies of another row. They are dropped.
> - 43 `invoice_id` values have two versions. In every case the only differing column is `status`; no amount differs.
> - In 27 of the 43, both statuses normalise to the same value, so the versions become identical and one is dropped.
> - In 16 of the 43, the statuses normalise differently. In every one, one version is `paid` and the other is not: paid/pending 7, paid/void 5, paid/refunded 2, paid/failed 2. The non-paid version wins. The export has no column saying which record is newer (both versions carry the same invoice date), so disputed money is not recognised as revenue. For the two paid/refunded invoices this agrees with the amounts, which are negative. Ingest lists the 16 invoice IDs in its summary.

**Data contract: rejected records and derived values** ([L142–L149](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L142-L149))

> **Rejected records.** Written to a rejects table with the row number, the raw values and the reason, and counted in the ingest summary.
>
> **Derived values.**
> - `amount_usd`: the amount divided by its currency's reference rate. The briefing gives "`EUR→USD 1.08`, `GBP→USD 1.27` (fine to treat as fixed for this exercise)" and calls them the rates "used to generate the data". Profiled: every amount in the file equals its USD list value multiplied by the rate, so dividing recovers the USD value. A EUR invoice of €52,920.00 becomes $49,000.00. USD amounts are divided by 1.
> - `mrr_usd`: "`list_price[plan] × seats × (1 − discount_pct/100)`, in USD", with "Starter `$49`, Pro `$99`, Enterprise `$299` (USD)" per seat per month.
> - `recognised_usd`: `amount_usd` when the status is `paid` or `refunded`, otherwise 0. Summing it over any set of invoices gives that set's recognised revenue.
>
> The list prices and FX rates are `Decimal` constants in one domain module, each copied as printed in the briefing. They are business rules, not settings, and are not read from the environment.

The status table the contract refers to ("map by the briefing's table"), from `docs/context.md`:

> | Canonical | Dirty variants you'll see | Counts as revenue? |
> |-----------|---------------------------|--------------------|
> | `paid`     | Paid, PAID, Complete, completed, success | ✅ yes |
> | `pending`  | Pending, PENDING, in_review, awaiting     | ❌ no  |
> | `failed`   | Failed, declined, error                   | ❌ no  |
> | `refunded` | Refunded, REFUND, charged_back            | ➖ negative (nets out) |
> | `void`     | Void, cancelled, canceled                 | ❌ no  |

**Coordinator's profile of `data/cloudnova_invoices.csv`, 2026-12-03** (a throwaway standard-library script, not committed). It agrees with every profiled figure quoted above, and adds:
- 5,125 data rows, each with 19 fields. 82 are exact copies. 43 invoice IDs have two versions and only `status` differs.
- Cleaning by the contract rejects no row. Every plan, cycle, status, payment method, boolean and date value maps.
- Rows removed as duplicates: 109 (82 exact copies, and one of each of the 27 pairs that become identical once cleaned). Conflicts: 16. 5,125 − 109 − 16 = 5,000 invoices.
- The 16 conflicts, with the non-paid status that is kept: `INV-100630` void, `INV-100829` void, `INV-101010` void, `INV-101109` pending, `INV-101631` pending, `INV-101678` failed, `INV-102076` refunded, `INV-102104` failed, `INV-102470` pending, `INV-102658` pending, `INV-102708` refunded, `INV-103320` pending, `INV-103437` pending, `INV-103655` pending, `INV-104009` void, `INV-104647` void.
- Only `plan` has values with surrounding spaces (1,023 of them). Blanks occur only in `contact_email` (292), `industry` (422), `payment_method` (637) and `csat_score` (623).
- Amounts have either two decimal places or none. A minus sign always sits directly before the digits (`-1960.00`, `$-4,900.00`, `-29900`). A currency appears as a leading `$`, `€` or `£`, or as a trailing ` USD`, ` EUR` or ` GBP`, never both.
- All 292 refunded invoices have a negative amount; every other invoice has a positive one. No amount is zero.
- Month-name dates use a three-letter English abbreviation with a capital (`Jan`) and a day without a leading zero.
- 163 of the 5,000 invoices (78 EUR, 85 GBP) do not divide to a whole number of cents; see Q1.

## 3. Decisions already made

The owner's only.

**Spec, "Decisions"** ([L261](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L261), [L266–L269](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/blob/94213abce3ee1f67af95791b666339cccf20245b/specs/invoice-qa.md#L266-L269))

> - 2026-12-03 `account_name` is the account identifier. `account_id` is kept on each invoice but not used.
> - 2026-12-03 Source dates are stored as given and documented as assumed UTC calendar dates.
> - 2026-12-03 Amounts are converted to USD by dividing by the briefing's reference rate, not multiplying. The briefing's stated direction is treated as a mistake, and the README states the finding.
> - 2026-12-03 When two versions of an invoice disagree on status, the non-paid version wins.
> - 2026-12-03 Dates written `NN-NN-YYYY` are read day-first.

From `docs/readme-notes.md` (the owner's notes, 2026-12-03): "62 invoices are dated in 2027. They are kept; nothing in the briefing says to exclude them."

From `.claude/CLAUDE.md`: money is `Decimal`, never `float`; dates are `date` values once parsed, and raw date strings never leave the cleaning step.

## 4. Open questions

Each needs the owner's answer before tests are written. Recommendations are the coordinator's and decide nothing.

**Q1. How `amount_usd` is rounded.** The spec says the amount is "divided by its currency's reference rate" and that eval totals are "exact to the cent", but not when rounding happens. Example from the file: `INV-101502` is billed `31432` in GBP, and 31432 ÷ 1.27 = 24,749.6063…. The choice moves totals by a few cents: recognised revenue for 2024 is $27,793,767.37 if exact values are summed and the total is rounded, and $27,793,767.36 if each invoice is rounded first (half-up and half-even give the same figures on this file).
*Recommendation:* round each invoice's `amount_usd` to the cent, half-up, when it is derived, and store two decimal places. Every total is then the plain sum of stored values, and a reader can reproduce it from the cited invoices. `recognised_usd` follows from it. `mrr_usd` needs no rounding for the discounts in the file; apply the same rule if a discount ever produces more than two places.

**Q2. A status conflict the decided rule does not cover.** The decision covers one `paid` version against one non-paid version, which is all 16 cases in the file. It does not cover two non-paid versions that differ (say `pending` and `void`), three or more versions, or versions that differ in a column other than `status`. None occurs in the file.
*Recommendation:* reject every version of that invoice ID, with a reason naming the conflict. No winner is picked by a rule you have not decided.

**Q3. One version of an invoice cleans and the other is rejected.** None occurs in the file.
*Recommendation:* keep the version that cleans; the other goes to the rejects as any bad row does.

**Q4. Which row represents a de-duplicated invoice.** The stored invoice keeps a row number and its raw values, and 27 pairs differ only in how the same status is spelt.
*Recommendation:* the earliest surviving row in file order. For a status conflict, that is the non-paid version's row.

**Q5. Row numbering.**
*Recommendation:* the first data row is row 1 and the header is not counted, so row numbers run 1 to 5,125 and agree with "rows read". *Alternative:* the line number in the file, where the first data row is line 2.

**Q6. Surrounding spaces, and blanks in fields the contract does not mention.** The contract says "Trim" for `plan` and `account_name` only.
*Recommendation:* trim every field before its rule is applied. A blank `invoice_id`, `account_id` or `account_name` rejects the row.

**Q7. Values outside a rule that has no "reject" clause.** The contract's rows for `billing_cycle`, `payment_method` and `csat_score` say how known values map and not what happens to an unknown one.
*Recommendation:* an unknown billing cycle, an unknown payment method, or a CSAT that is not a whole number from 1 to 5 rejects the row, under the spec's "Bad rows" rule. `contact_email` and `industry` accept any text.

**Q8. Amount and date forms beyond those in the file.**
*Recommendation:* accept exactly the forms profiled above and reject the rest with a reason. Amounts: an optional minus directly before the digits; an optional leading symbol or trailing code, not both; thousands separators; no decimal places or two. Rejected: one or three-plus decimal places, brackets for a negative, a minus before the symbol (`-$4,900.00`). Dates: the five formats, with three-letter English month abbreviations in any letter case and a one- or two-digit day; full month names are rejected. Parsing does not depend on the machine's locale.

**Q9. An amount whose sign disagrees with its status.** The briefing says "`refunded` rows carry a **negative** amount"; the contract has no rule for a positive refund or a negative non-refund. None occurs in the file.
*Recommendation:* reject a `refunded` row whose amount is zero or positive, and any other row whose amount is negative. A positive refund would otherwise add to revenue.

**Q10. The reason on a rejected row that breaks several rules.**
*Recommendation:* record every failing field with its raw value and what is allowed, not only the first, so a file can be corrected in one pass.

**Q11. Does any code use the "10 months" rule?** "Annual invoices bill 10 months, not 12" is in the spec's rules, but nothing computes from it: MRR never uses the invoice amount, and revenue uses the amount as billed.
*Recommendation:* no production constant, because nothing would read it. One test uses the rule to reconcile the worked example below. *Alternative:* add an ingest-time check that every amount reconciles with its list price, which the spec does not ask for.

## 5. Scope

**Core first (all of this ticket)**
- The raw row type: a row number and the 19 column values as text.
- The cleaned invoice type, with the contract's clean types, the three derived values, the row number and the raw values.
- The rejected-row type: row number, raw values, reasons.
- One cleaning function per contract field, mirroring the contract row by row, and the five date formats.
- Reference data in one domain module: list prices `49`, `99`, `299` and rates `1.08`, `1.27`, as `Decimal` constants copied as the briefing prints them.
- Duplicate handling: exact copies dropped; versions that clean to the same invoice dropped; a paid/non-paid conflict resolved to the non-paid version.
- A cleaning result that carries the invoices, the rejects, and the counts and conflict list the ingest summary needs: rows read, exact copies dropped, identical-after-cleaning dropped, and for each conflict the invoice ID with the kept and dropped statuses.

**Wiring second**
- None. Nothing in this ticket is reachable from the command line until #3.

**Not in this ticket**
- Reading the file, the ports, storage (#3). The account-state rule and the accounts record (#5).

## 6. Merge path

Self-merge. Basis: `.claude/CLAUDE.md`, "Every ticket in this project is self-merge".

## 7. Acceptance criteria

Written from the spec. Criteria that depend on an open question say so and follow the answer.

- [ ] **Every contract field.** For each of the 19 rows of the data contract, given each raw form the contract lists, when the row is cleaned, then the value is the contract's clean value; and given a value its rule rejects, then the row is rejected with a reason naming the field. In particular:
  - `plan`: all 18 raw forms map to `starter`, `pro` or `enterprise` as grouped, including `Tier 1`, `Tier 3`, `Start` and `ENT`.
  - `billing_cycle`: all 6 raw forms map to `monthly` or `annual`.
  - `status`: every spelling in the briefing's table maps, in any letter case.
  - `payment_method`: the 7 non-blank forms map to four values; blank is null.
  - `churned`: the 10 forms map to true or false.
  - `contact_email`: `billing_at_massive.com` becomes `billing@massive.com`; blank is null.
  - `amount`: `52920.00`, `"$4,900.00"`, `31432`, `"4,165.00 USD"`, `€529.20` and `"$-4,900.00"` become `52920.00`, `4900.00`, `31432.00`, `4165.00`, `529.20` and `-4900.00`; a symbol or code that disagrees with `currency` rejects the row.
- [ ] **Dates.** `2024-01-05`, `2024/01/05`, `Jan 5 2024` and `01/05/2024` are 5 January 2024; `05-01-2024` is 5 January 2024 (day first). `02/30/2024` and `2024-13-01` reject the row. A date in 2027 is kept.
- [ ] **Derived values.** Given EUR 52,920.00, then `amount_usd` is 49,000.00. Given Starter, 100 seats and no discount, then `mrr_usd` is 4,900.00, whatever the amount, currency or cycle. `recognised_usd` equals `amount_usd` when the status is `paid` or `refunded` and is 0 otherwise.
- [ ] **Duplicates.** Given two identical rows, then one invoice results. Given two versions whose statuses are `Paid` and `completed`, then one invoice results and no conflict is reported. Given versions `Complete` and `void`, then the `void` version is kept and a conflict is reported with the invoice ID and both statuses.
- [ ] **Never silent.** Every input row ends as exactly one of: a stored invoice, a dropped duplicate, the losing side of a reported conflict, or a reject with a reason. The counts add up to the rows read.
- [ ] The domain imports only the standard library; no money value is a `float`; no raw date text appears on a cleaned invoice other than inside its raw values.
- [ ] **Worked example, one row.** Row 1 of the export, as it is in the file:

  `INV-104380, ACC-8389, Initech Corp, billing@initech.com, LATAM, Education, STARTER, yearly, 100, EUR, 52920.00, 0, awaiting, (blank), 06/23/2023, 01/16/2026, N, 5, 0`

  cleans to: plan `starter`, cycle `annual`, 100 seats, currency `EUR`, amount 52,920.00, discount 0, status `pending`, payment method null, signup date 2023-06-23, invoice date 2026-01-16, not churned, CSAT 5, 0 support tickets; `amount_usd` 49,000.00 (52,920.00 ÷ 1.08); `mrr_usd` 4,900.00 (49 × 100 × 1); `recognised_usd` 0.00 because the invoice is pending. Reconciliation used by a test: 49 × 100 seats × 10 months × 1.08 = 52,920.00.
- [ ] **End-to-end test, the whole export.** A test reads `data/cloudnova_invoices.csv` with the standard library and passes all 5,125 rows through cleaning. Expected: 5,000 invoices with 5,000 distinct IDs; 0 rejects; 82 exact copies dropped; 27 dropped as identical after cleaning; 16 conflicts, with exactly the invoice IDs and kept statuses listed in section 2; status counts paid 3,417, pending 505, failed 398, void 388, refunded 292.
- [ ] `./dev.sh check` passes, and CI is green on the final head.

## 8. Related

- Spec: `specs/invoice-qa.md`, "Data contract", "Rules and edge cases", "Known limitations". Briefing: `docs/context.md`. The owner's notes on each data decision: `docs/readme-notes.md`.
- Before: #1. Next: #3 stores what this ticket produces; #5 derives accounts from it; #6 derives its expected values by a separate calculation, which depends on Q1.

---
Working conventions: `.claude/process.md` (the loop, the five roles, verdicts, the pre-merge gate) and `.claude/CLAUDE.md` (code conventions, merging). Tests are written first and fail for the right reason; each sub-agent works in its own worktree; `./dev.sh check` passes before every commit and before reviewers start; each reviewer's verdict ends `cleared <full 40-char head>`; a separate agent merges with the `merge-pr` skill. Anything this ticket does not settle is asked here, not guessed.

---

**Comment 1 of 6 · The-Pied-Piper · 2026-12-03 20:16 UTC**

## Owner's answers to the open questions (2026-12-03)

The owner's reply in the coordinator session, verbatim:

> #2
>
> > 7. Unknown billing cycle, payment method or CSAT → reject the row.
>
> yes but tell me once we have it built how many got left out as a sanity check
>
> agree with the rest

So Q1 to Q11 are all decided as recommended in the ticket body.

**Added by the owner on Q7:** once cleaning is built, the coordinator reports to the owner how many rows of the current export were rejected, and for which reasons, as a sanity check. This is added to the acceptance criteria:

- [ ] After the implementation, the number of rows the built code rejects from `data/cloudnova_invoices.csv`, with a count per reason, is posted on this ticket and reported to the owner.

For reference, the coordinator's profile of 2026-12-03 (a separate throwaway script, not this project's code) found that these rules reject no row of the current file: every billing cycle, payment method and CSAT value maps.

---

**Comment 2 of 6 · The-Pied-Piper · 2026-12-03 20:36 UTC**

## Test writer's report, one correction of the coordinator's own, and one reading for the owner to confirm (2026-12-03)

The tests for this ticket are written (Sonnet 5.5): six files under `tests/domain/`, one under `tests/e2e/`, and a row fixture in `tests/conftest.py`. They fail only because the three domain modules do not exist. They are committed with the implementation once the four checks pass.

### Names the test writer chose, which the implementation must use
- `cloudnova.domain.invoice`: `COLUMNS` (the 19 column names in file order), `RawRow(row_number, values)`, `Invoice`, `Rejection(row_number, raw_values, problems)`, `Problem(field, value, expected)`.
- `Invoice` fields: `row_number`, `raw_values`, the 19 column names as attributes, and `amount_usd`, `mrr_usd`, `recognised_usd`. Category values compare equal to plain text such as `"starter"`.
- `cloudnova.domain.cleaning`: one function per field (`clean_invoice_id`, `clean_account_id`, `clean_account_name`, `clean_contact_email`, `clean_region`, `clean_industry`, `clean_plan`, `clean_billing_cycle`, `clean_seats`, `clean_currency`, `clean_amount(raw, currency)`, `clean_discount_pct`, `clean_status`, `clean_payment_method`, `clean_churned`, `clean_csat_score`, `clean_support_tickets`, and `clean_date` for both date columns); `InvalidValue` (a `ValueError` with a non-empty `expected`); `clean_row(row) -> Invoice | Rejection`; `clean_rows(rows) -> CleaningResult`; `CleaningResult(invoices, rejections, conflicts, rows_read, exact_copies_dropped, identical_after_cleaning_dropped)`; `Conflict(invoice_id, kept_status, dropped_status)`.
- `cloudnova.domain.reference_data`: `LIST_PRICES` and `FX_RATES`, keyed by plain text, values `Decimal` printed as `49`, `99`, `299`, `1`, `1.08`, `1.27`.

### Assumptions the tests pin
- Exact copies are compared on the raw text of all 19 columns, not the row number.
- An invoice whose versions cannot be resolved (Q2) is rejected version by version, each with one problem on the field `invoice_id`.
- `discount_pct` accepts a fraction such as `12.5`; MRR then rounds to the cent, half-up (Q1's rule).
- The boolean forms for `churned` are matched as the contract lists them.
- `clean_rows` keeps file order.
- The whole-export test also pins recognised revenue for 2024 as 27,793,767.36, the coordinator's profiled figure under the rounding rule agreed in Q1. It is not a figure from the spec.

### Correction: the coordinator's fact under Q9 was wrong
The ticket body says under Q9 "None occurs in the file", and in section 2 "All 292 refunded invoices have a negative amount; every other invoice has a positive one." That is true of the 5,000 invoices after duplicates are resolved. It is not true of the raw rows: the paid-status versions of `INV-102076` (row 922, `completed`, `-1960.00`) and `INV-102708` (row 5105, `success`, `-29900.00`) carry negative amounts. They are the paid side of the two paid/refunded conflicts. The test writer found this; the coordinator has checked it against the file.

**Why it matters.** If the Q9 sign rule were applied to every row before duplicates are resolved, those two paid versions would be rejected: the file would give 2 rejected rows and 14 conflicts. The stored invoices would be the same either way, because the refunded versions are kept in both cases.

**What the spec says.** "16 status conflicts resolved", "No row in the current file is expected to be rejected", and of these two invoices: "For the two paid/refunded invoices this agrees with the amounts, which are negative." So the spec treats them as conflicts, not as bad rows.

**The reading the tests follow, for the owner to confirm or correct here.** A status conflict is resolved first; the Q9 sign rule is then applied to the invoice that survives. A single row with no other version is checked as Q9 says. On the current file this gives 16 conflicts and 0 rejected rows, as the spec expects. This is the coordinator's reading of how Q9 and the spec fit together, not the owner's decision.

### One test corrected by the coordinator
The whole-export test expected row numbers 1589 and 3672 for the kept versions of `INV-102076` and `INV-102708`. Counting data rows from 1 (Q5), as the test's own reader does, the file has them at rows 1588 and 3671. The two numbers were corrected; nothing else in the tests changed.

---

**Comment 3 of 6 · The-Pied-Piper · 2026-12-03 20:39 UTC**

## Owner's ruling on the sign rule and the two paid/refunded conflicts (2026-12-03)

The coordinator reported the correction above to the owner in the session. The owner's reply, quoting that report, verbatim:

> that is answered in the spec. please follow that

So the spec governs: "16 status conflicts resolved", "No row in the current file is expected to be rejected", and of the two paid/refunded invoices, "this agrees with the amounts, which are negative". A status conflict is resolved first, and the Q9 sign rule is applied to the invoice that survives. On the current file that gives 16 conflicts and 0 rejected rows. This is now the owner's decision, not the coordinator's reading, and it is what the tests already pin.

---

**Comment 4 of 6 · The-Pied-Piper · 2026-12-03 20:40 UTC**

## Implementer's report, checks, and the owner's sanity-check figure (2026-12-03)

Head sent to reviewers: `a8d697a3a71a75798fc2a9c3e5058fd7b295714d` on branch `2-cleaning`.

**Implementer (Sonnet 5.5).** Three new modules in `src/cloudnova/domain/`: `invoice.py` (the types), `reference_data.py` (list prices and FX rates), `cleaning.py` (one function per field, the date formats, `clean_row`, `clean_rows`). Nothing under `tests/` was touched (checksums verified). No deviation reported. Its choices beyond the ticket and tests:
- `clean_row` checks fields only; `clean_rows` applies the sign rule to each invoice that survives duplicate handling, as the owner ruled above. A sign failure is one problem on `amount`.
- Only rows that clean are grouped by invoice ID; a row that fails its fields is rejected on its own (Q3).
- Versions of an invoice are compared on every cleaned field except status. A conflict is resolvable when there are exactly two status versions, equal otherwise, one of them paid. Anything else rejects every version with a problem on `invoice_id` (Q2).
- When a conflict has extra copies, one row of the paid version counts as the conflict and the others as identical-after-cleaning, so the counts always add up to the rows read.
- Invoices and rejections are in row order; conflicts in the order their invoice IDs first appear.
- The category values are `StrEnum` types (`Region`, `Plan`, `BillingCycle`, `Currency`, `Status`, `PaymentMethod`). `churned` accepts only the ten forms the contract lists, so `yes` is rejected. Digits must be ASCII.
- One lint exemption in production code: `# noqa: N818` on `InvalidValue`, whose name the tests pin (ruff wants an `Error` suffix).
- One public helper beyond the contract's functions: `clean_currency_or_none`.

**`./dev.sh check` on this head:** lint, format, types and tests all pass (371 tests).

**The sanity check the owner asked for on Q7: how many rows were left out.** Run by the coordinator on this head, with the built code, over `data/cloudnova_invoices.csv`:

| | Rows |
|---|---|
| Rows read | 5,125 |
| Rejected | **0** (no reason to count) |
| Dropped as exact copies | 82 |
| Dropped as identical after cleaning | 27 |
| Losing side of a status conflict | 16 |
| Invoices kept | 5,000 |

5,000 + 0 + 82 + 27 + 16 = 5,125. Status of the kept invoices: paid 3,417, pending 505, failed 398, void 388, refunded 292. These equal the coordinator's separate profile of 2026-12-03, which shares no code with the project.

For reference, three totals from the built code, under the rounding rule of Q1: recognised revenue for 2024 is 27,793,767.36; refunds total −8,200,645.87; pending and failed invoices total 26,611,016.44. The eval's expected values are derived separately in #6.

---

**Comment 5 of 6 · The-Pied-Piper · 2026-12-03 20:45 UTC**

## Review results on head `a8d697a3a71a75798fc2a9c3e5058fd7b295714d` (2026-12-03)

Both reviewers (Sonnet 5.5) cleared this head; their reports are on pull request #13 in full.

- **Correctness:** approve with nits. It recomputed the whole export with its own script, sharing no code with the project, and got the same figures: 5,125 rows, 82 exact copies, 27 identical after cleaning, 16 conflicts, 0 rejects, 5,000 invoices, the same status counts, the same 16 conflict IDs, and the same three totals.
- **Architecture:** conforms with nits; the domain's public surface is what #3 and #5 need.

**Findings, and what was done with each.** None is applied in this pull request. Each needs a limit or a choice the owner has not made, and none can occur in the current file, so they are carried as questions on #11:
1. Medium, correctness: a number with thousands of digits, or an amount of 30 or more digits, stops cleaning with an error instead of rejecting the row (#11, Q7).
2. Low, correctness, and a question from architecture: a conflict is reported for an invoice whose surviving version is then rejected by the sign rule (#11, Q9).
3. Low, correctness: `0,500.00` is accepted as 500.00 (#11, Q10).
4. Question from architecture: `churned` spellings are case-sensitive (#11, Q8).
5. Nits from both, listed on #11 without a question: the size of `cleaning.py`, the reflection-based comparison of versions, `Conflict`'s status types, one public helper that could be private, and the replacement of every `_at_`.

**Next:** `main` has moved (the #10 contract merged), so this branch is brought up to date with it, the four checks are re-run, and the correctness reviewer gives a fresh verdict on the new head, as the merge rules require after a clean merge of `main`.

---

**Comment 6 of 6 · The-Pied-Piper · 2026-12-03 20:48 UTC**

## Fresh correctness verdict after merging `main` (2026-12-03)

`main` moved twice while this pull request was in review (#10 and #14 merged). The branch was brought up to date by merging `main` both times; its own files are unchanged. Head: `2f532fa54c6d3ea04b1469fbd3d7de577f96f9cf`. `./dev.sh check` passes on it (371 tests).

The correctness reviewer (Sonnet 5.5) gave a fresh verdict on that head, posted on pull request #13: approve; the difference from the head it cleared before is only what `main` brought in; the pull request's own lines are identical. The architecture reviewer's clearance stays on the earlier head, as the merge rules allow after a clean merge of `main`.
