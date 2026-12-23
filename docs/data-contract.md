# Data contract and metric definitions

Each refresh accepts a full snapshot of four UTF-8 CSVs. Use the exact headers in `data/`. All labels must be populated. The loader rejects unsafe spreadsheet prefixes, duplicate source keys, unmatched accounts and merchants, invalid refunds, missing months and missing or duplicate category plans.

| File | Grain and fields |
|---|---|
| accounts.csv | One row per positive integer `account_id`, with `segment` and `city`. The location is the customer's city. |
| merchants.csv | One row per positive integer `merchant_id` with a unique `merchant` name and one `category`. |
| payments.csv | One row per positive integer `payment_id`. Use `paid_at` in IST as `YYYY-MM-DD HH:MM:SS`, matching `account_id` and `merchant_id`, a `method`, positive integer `amount_paise`, `status` of Approved or Declined, and `refund_paise` between zero and the attempted value. Declines require zero refunds. |
| budgets.csv | One positive `budget_paise` per `period` (YYYY-MM) and `category`. Include every combination, even categories without payments that month. |

Amounts use integer paise throughout the warehouse. Divide by 100 for rupees. A lakh is 100,000 rupees and a crore is 10,000,000 rupees. Each payment has one cumulative refund amount. Later refunds restate the original purchase period. Cash settlement dates, exchange rates, chargebacks and reversals are outside this snapshot.

## Metric definitions

| Measure | Calculation |
|---|---|
| Transaction volume | All payment attempts including declines |
| Net spend | Approved value less refunds, with full refunds contributing zero |
| Average ticket | Net spend divided by approvals |
| Approval rate | Approved count divided by attempts |
| Refund rate | Refunded amount divided by gross approved value |
| Active customers | Distinct accounts with at least one approved payment |
| Growth | Current net spend divided by previous calendar month's net spend, less one. Blank when the prior month is absent or zero. |
| Budget variance | Net spend less budget. Positive values indicate overspend. |
| Cohort retention | Accounts from a first-approval month with another approval in the observation month divided by the cohort size. The acquisition month counts as 100%. A missing later cohort-month pair means zero observed returns within the sample window. |

Use the same time window for each metric. Distinct accounts cannot be added across months. Dashboard card comparisons use an immediately preceding period with the same number of months. A single-month selection shows daily trends. A percentage-point change compares rates directly.

## Review rules

Payments are ordered by local timestamp, then payment ID. History is calculated over the full snapshot before reporting filters. Each rule flags only the current approved transaction.

- **Possible duplicate** matches the same customer, merchant and amount within 300 seconds of a previous approval.
- **Unusual amount** requires a ticket of at least ₹25,000 and at least four times the customer's mean of up to 15 prior approvals in that category. At least five prior approvals are required.
- **Rapid attempts** requires four attempts, including the current payment, within 600 seconds. Earlier declines count towards the burst.

A payment can meet several rules. The ledger counts it once and retains each signal. The primary reason follows the order above. Browser review decisions are separate from source data and model totals. A new snapshot fingerprint creates a new set of decisions.

These are illustrative thresholds. No confirmed fraud labels are available. The rules provide a review list without measuring fraud detection accuracy or financial losses.

## Data flow

Pandas validates the inputs. The loader writes accounts, merchants, budgets and payments in one transaction. SQL joins the dimensions, computes historical windows and materializes a ledger. A second calculation checks row count and net spend against Pandas before commit. Python exports the SQL views, a brief, an audit file and the browser report. The Power BI generator embeds selected ledger columns in its own snapshot.

Use synthetic or de-identified records. Never include bank credentials, card numbers or directly identifying details. Store private inputs under `private/` and keep their reports out of public repositories.

