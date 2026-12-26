# Your finance team: 10 departments, 50 agents

The CFO agent leads 50 finance specialists. They work on a sample company now, and on your own numbers when you are ready.

## Use it
Open this repository in Claude Code and type a question:

- `/finance-team cash is tight, what do we do?`
- `/finance-team which customers really make us money?`
- `/finance-team prepare the board pack`
- `Ask fin-pricing-analysis what a 5% price rise would do`

The CFO picks one to six specialists, checks their work and gives you one answer. Reports are saved in `outputs/finance/`, and [this example](outputs/finance/EXAMPLE-suspect-payments.md) was written by the team from the sample data.

## Departments
| | Department | Agents |
|---|---|---|
| 1 | Cash & Treasury | Cash position, 13-week forecast, liquidity, working capital, treasury actions |
| 2 | Planning & Forecasting | Financial plan, budgeting, forecast update, scenarios, variance |
| 3 | Pricing & Margins | Pricing, margin, price-pack mix, discounts and rebates, margin optimisation |
| 4 | Profitability Analytics | P&L deep dive, customers, products, channels, cost to serve |
| 5 | Close & Reporting | Month-end close, management report, KPI scorecard, board pack, reporting automation |
| 6 | Controls & Risk | Internal controls, risk, SOX, fraud analytics, issues |
| 7 | Tax & Compliance | Tax planning, provision, compliance, transfer pricing, tax reporting |
| 8 | Investment & Capital | Investment cases, capital allocation, ROI/IRR, portfolio, business case |
| 9 | Funding & Exit | Funding strategy, debt, refinancing, exit readiness, investor materials |
| 10 | Finance Operations | Process design, shared services, automation, data and systems, playbooks |

## Switch to your own numbers
1. **Make this repository private first.** On GitHub: Settings, General, Danger Zone, Change visibility.
2. Fill in [the starter workbook](finance-starter.xlsx): 8 tabs. Load it with `python3 tools/finance/starter.py load <file>`, or upload it in a Claude Code chat and ask Claude to load it. This gives you cash, the 13-week forecast, scenarios, a 12-month plan, tax dates and debt.
   Add more later in `business-data/finance/`: `balance-sheet` and `budget`, then `sales`, then `customer-service`, then the rest. `business-data/sample/` shows a filled-in example of each.
3. Change the word in `business-data/ACTIVE-DATA.txt` from `sample` to `real`.
4. Run `python3 tools/finance/fin.py check`. It needs the balance sheet, debt and sales files too. An agent whose file is empty tells you what is missing.

The older CFO systems (`/monthly-money-brief`, `/cash-forecast`, `/deal-check`) always read `business-data/finance/`, not the sample.

## How the numbers are made
Agents do not work out figures in their heads. They use one calculator, `tools/finance/fin.py` (`list` shows its commands), which has tests in `tools/finance/test_fin.py`.

The team analyses and drafts. It does not pay, send, file or post anything. Have a qualified professional review tax, audit, legal and valuation work.
