# Notes for the README

Assumptions and data findings to state in the final README. Each was decided on 2026-12-03 and is recorded in `specs/invoice-qa.md`. Figures come from a profile of `data/cloudnova_invoices.csv` (5,125 rows, 5,000 distinct invoice IDs).

## 1. Currency conversion: we divide, against the briefing's stated direction

- **What the briefing says:** "Reference FX used to generate the data: `EUR→USD 1.08`, `GBP→USD 1.27`". Read literally, that means multiply a euro amount by 1.08 to get dollars.
- **What the data shows:** every one of the 5,125 amounts equals list price × seats × months billed × (1 − discount) × rate. The file was built by multiplying dollar values by the rate.
- **What we do:** divide the invoice amount by the rate to get USD.
- **Example:** Starter, annual, 100 seats, no discount, billed in EUR. List value $49,000.00; invoice reads €52,920.00. Dividing gives $49,000.00; multiplying would give $57,153.60.
- **Why:** multiplying would put EUR invoices 16.6% and GBP invoices 61.3% above their list value, and revenue would no longer agree with the MRR formula.
- **Impact:** about 30% of invoices are in EUR (1,080 rows) or GBP (486 rows), so this moves every revenue, refund and exposure total.
- **To confirm with CloudNova:** how the export converts currency.

## 2. Ambiguous dates: `NN-NN-YYYY` is read day-first

- **What the briefing says:** "some `05-01-2024` that are genuinely ambiguous (day-vs-month). Decide and document your parsing rule."
- **What the data shows:** of 532 dates in this format, 313 can only be day-first and none can only be month-first. 207 could be either.
- **Supporting check:** reading the 207 month-first puts 16 invoices before their account's signup date; reading them day-first puts none.
- **What we do:** read every date in this format as day-month-year. The slash format (`01/05/2024`) is read month-day-year; none of its 2,579 dates has a first number above 12.
- **Impact:** a wrong reading would move an invoice to another month, never another year, so yearly figures are unaffected.

## 3. Conflicting statuses: the non-paid version wins

- **What the briefing says:** "near-duplicates (same `invoice_id`, different `status`/`amount`) from the systems disagreeing. Decide which record wins and document the rule."
- **What the data shows:** 43 invoice IDs appear in two versions. Only the status ever differs. In 27 the two statuses mean the same thing. In 16 one version is paid and the other is not: paid/pending 7, paid/void 5, paid/refunded 2, paid/failed 2.
- **What we do:** keep the non-paid version, so disputed money is not counted as revenue.
- **Why:** the export has no "last updated" column and both versions carry the same invoice date. We checked amount against plan and seats, payment method, discount, invoice age and row order; none separates the versions. Only the sign of the amount does, and it confirms the two refunds.
- **Impact:** if the paid versions were right, recognised revenue is understated by about $163,000 at list value.

## 4. Dates are assumed to be UTC

- **What the data shows:** none of the 10,250 date values has a time of day or a time zone.
- **What we do:** store dates as given and treat them as UTC calendar dates.
- **Impact:** if a source system recorded local dates, an invoice issued near midnight at a year boundary could fall in the wrong year. This cannot be detected.

## 5. Accounts are identified by name, not by account ID

- **What the data shows:** the 5,000 invoices carry 3,815 `account_id` values, about what 5,000 random numbers in the range 1000–9993 would give. Of the 980 IDs on more than one invoice, 976 carry more than one company name and 774 more than one region.
- **What we do:** use `account_name` as the account identifier (200 names, 13 to 37 invoices each). `account_id` is kept on each invoice but not used.

## 6. Account state: the most recent invoice decides plan, churn and MRR

- **What the briefing says:** MRR is "`list_price[plan] × seats × (1 − discount_pct/100)`" for "an active subscription", and `churned` is "whether the account has since churned". It does not say which invoice is the active subscription.
- **What the data shows:** 199 of the 200 accounts have some invoices flagged churned and others not. The flag sits on about 19% of invoices for every plan, year and position in an account's history, and billing continues after a flagged invoice (next invoice a median of 50 days later, against 49 after an unflagged one). An account's next invoice is on a different plan 61% of the time.
- **What we do:** an account's current state is its most recent invoice, whatever its status. If that invoice is flagged churned, the account has churned and its MRR is 0; otherwise its plan and MRR are that invoice's. Its region is that invoice's region.
- **CSAT:** taken from the same most recent invoice. For 23 of the 200 accounts that invoice has no score, so the account has none and cannot be flagged as low; an older score is not used.
- **Results under this rule:** 40 of 200 accounts churned. Enterprise 20.8% (10 of 48), Starter 20.7% (19 of 92). Highest average MRR per account: LATAM at $6,264.83.
- **How sensitive it is:** treating an account as a name within a region gives Enterprise 23.9% and Starter 18.2%, and puts LATAM ahead of APAC by 41 cents. Requiring the most recent paid invoice gives Enterprise 16.3% and Starter 18.8%.
- **To confirm with CloudNova:** their definitions of an active subscription and of churn.

## Other findings worth a line

- 62 invoices are dated in 2027. They are kept; nothing in the briefing says to exclude them.
- Plan values `Tier 1`, `Tier 3`, `Start` and `ENT` are not in the briefing. They are mapped to Starter, Enterprise, Starter and Enterprise; with that mapping every amount reconciles with its list price.
- 82 rows are exact copies of another row and are dropped.
