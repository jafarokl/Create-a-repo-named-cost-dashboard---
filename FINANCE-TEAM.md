# Finance 65 Agent: your finance team of 13 departments

The CFO agent leads 65 finance specialists. They work on a sample company now, and on your own numbers when you are ready.

## Use it
Open this repository in Claude Code and type a question:

- `/finance-65-agent cash is tight, what do we do?`
- `/finance-65-agent which customers really make us money?`
- `/finance-65-agent prepare the board pack`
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
| 11 | Operating Finance | Credit and collections, purchasing, people cost, stock, accounting quality |
| 12 | Risk & Resilience | Currency and interest, continuity/cyber/insurance, financial crime, VAT and e-invoicing, sustainability |
| 13 | Assurance & Deals | External audit, internal audit, process and control map, independent checker, deals and valuation |

## Switch to your own numbers
1. **Work in a private copy.** If this folder is in a public GitHub repository, change it to private first: Settings, General, Danger Zone, Change visibility.
2. Fill in [the starter workbook](finance-starter.xlsx): 8 tabs. Load it with `python3 tools/finance/starter.py load <file>`, or upload it in a Claude Code chat and ask Claude to load it. This gives you cash, the 13-week forecast, scenarios, a 12-month plan, tax dates and debt.
   Add more later in `business-data/finance/`: `balance-sheet` and `budget`, then `sales`, then `customer-service`, then the rest. `business-data/sample/` shows a filled-in example of each.
3. Change the word in `business-data/ACTIVE-DATA.txt` from `sample` to `real`.
4. Run `python3 tools/finance/fin.py check`. It needs the balance sheet, debt and sales files too. An agent whose file is empty tells you what is missing.

The older CFO systems (`/monthly-money-brief`, `/cash-forecast`, `/deal-check`) always read `business-data/finance/`, not the sample.

## External audit and controls
- `/finance-65-agent are we ready for the external auditor?` uses `audit-requests.csv`: 15 standard document requests with owner, date and status.
- `/finance-65-agent show me every process and control gap` uses `process-controls.csv`: 27 steps across 9 processes. The template in `business-data/finance/` lists the steps already. Only fill in owner and status (working, partial, not tested, failing or missing).
- UAE rules are in [uae-rules.md](.claude/skills/finance-65-agent/uae-rules.md), with sources and the date they were checked.

## Use it in Microsoft Copilot
Run `python3 tools/finance/build_copilot.py <folder>` to make the Copilot kit: 8 skill packs, agent instructions, workbooks and a guide. Steps are in `COPILOT-GUIDE.md` inside that folder.

## How the numbers are made
Agents do not work out figures in their heads. They use one calculator, `tools/finance/fin.py` (`list` shows its commands), which has tests in `tools/finance/test_fin.py`.

The team analyses and drafts. It does not pay, send, file or post anything. Have a qualified professional review tax, audit, legal and valuation work.
