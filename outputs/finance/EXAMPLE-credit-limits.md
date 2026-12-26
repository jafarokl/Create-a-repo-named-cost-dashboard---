**SAMPLE DATA - not your numbers**

# Who to chase first, and credit limits

Prepared 2026-12-26. Data and days late are at 2026-11-30 (latest date in `cash-position.csv`). Currency: USD.

**Chase Delta Wholesale first, then Gulf Hotels.** Set Delta's limit at 150,000 (it has none today). Stop selling to Gulf on credit until it pays.

**The data is 26 days old.** Check the bank for receipts since 30 November before contacting anyone.

## Chase list

| # | Customer | Total owed | Overdue 30 Nov | Oldest days late | Overdue 26 Dec if nothing paid since | Action |
|---|---|---|---|---|---|---|
| 1 | Delta Wholesale | 293,959 | 81,092 | 37 | 192,594 | Call 28 Dec, get a payment date in writing |
| 2 | Gulf Hotels | 70,956 | 70,956 | 108 | 70,956 | Call 28 Dec, stop credit; consider legal steps if unpaid by 11 Jan |
| 3 | Bright Stores | 172,320 | 91,228 | 3 | 172,320 | Reminder 28 Dec, call 30 Dec |
| 4 | Harbor Traders | 60,820 | 60,820 | 4 | 60,820 | Reminder 28 Dec, call 31 Dec |

- Total overdue at 30 November: 304,096, which is 28.3% of the 1,074,469 owed.
- **Why Delta is first:** it owes the most, with no insurance, no limit and no review on file. Losing it all would cost about 15 months of its gross profit (sales less product cost).
- **Why not Bright:** it had the most overdue on 30 November, but only 3 days late, and it usually pays 8 days late. This order is a judgement; ranked by overdue money alone, Bright is first.
- **Also check receipts from** Alpha, City Clinics, Evergreen and Fast Online. Invoices of 344,640 fell due after 30 November.

## Proposed limits

| Customer | Owed | Insured | Limit now | Proposed | Owed above proposed | Rule |
|---|---|---|---|---|---|---|
| Alpha Retail | 283,822 | 200,000 | 300,000 | **300,000** | 0 | A |
| Bright Stores | 172,320 | 100,000 | 150,000 | **135,000** | 37,320 | B |
| City Clinics | 91,228 | 0 | 120,000 | **120,000** | 0 | A |
| Delta Wholesale | 293,959 | 0 | none | **150,000** | 143,959 | C |
| Evergreen Schools | 50,682 | 0 | 80,000 | **80,000** | 0 | A |
| Fast Online | 50,682 | 0 | 60,000 | **60,000** | 0 | A |
| Gulf Hotels | 70,956 | 0 | 60,000 | **0** | 70,956 | D |
| Harbor Traders | 60,820 | 50,000 | 90,000 | **90,000** | 0 | B |

**ASSUMPTION - the rules are ours, not company policy.** Normal need = average monthly sales for Sep-Nov x 12 / 365 x (payment terms + 15 days).

- **A, nothing overdue:** keep the current limit.
- **B, 1-30 days late:** the lower of the current limit and normal need, rounded up to 5,000.
- **C, 31-60 days late:** half of normal need, rounded to 5,000 (Delta: half of 300,462).
- **D, over 60 days late:** no new credit, cash in advance only.

Rules use lateness at 30 November. If later receipts are missing, rerun them: customers under A may move to B, and Delta would move to D (63 days late).

**What it could cost:** Delta buys about 121,854 a month (gross profit 19,612) and Gulf about 50,214 (gross profit 23,400). Hold new credit to Delta until it owes less than 150,000. Paying its two past-due invoices would bring it to 101,365. Its 60-day terms would also need to shorten, because the new limit covers only about 37 days of sales.

## Data gaps

- No receipts, invoices or sales after 30 November.
- No notes on disputes or payment promises, and no credit reports.
- If sales figures exclude VAT and invoices include it, normal need is understated.

## What I'd do this week

1. **Finance, 28 Dec:** match receipts since 30 November, then call Delta and Gulf.
2. **Owner, 28 Dec:** decide whether to stop Gulf's credit and hold Delta's.
3. **Owner, 31 Dec:** approve the limits and ask the insurer about cover for Delta.

---
Agent used: `fin-credit-collections`. Invoice totals, ages, sales, gross profit and normal need were recalculated separately and matched. The data check tied on all 7 lines. Source: `python3 tools/finance/fin.py credit`, `receivables.csv`, `customer-credit.csv`, `sales.csv`.
