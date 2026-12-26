# AI finance team: 65 agents for Claude Code

A free starter kit. You ask one finance question in normal words. An AI CFO picks the right specialists, checks their figures and gives you one answer with up to three actions.

It covers 13 departments: cash, planning, pricing, profitability, month-end, controls, tax, investment, funding, finance operations, operating finance, risk, and audit.

## Try it in 10 minutes
You need [Claude Code](https://claude.com/claude-code) with a Claude account that includes it, and Python 3.10 or newer.

1. Download and unzip this kit.
2. Open the folder in Claude Code.
3. Type: `/finance-65-agent cash is tight, what do we do?`

It runs on an **invented sample company**, so you need no data of your own. Every sample answer says SAMPLE DATA at the top.

More to try:
- `/finance-65-agent which customers really make us money?`
- `/finance-65-agent do any payments look wrong?`
- `/finance-65-agent are we ready for the external auditor?`
- `/finance-65-agent do a full risk review`

Two finished examples are in `outputs/finance/`.

## Use your own numbers
1. Keep your copy private. Never put real figures in a public repository.
2. Fill in the yellow cells in `finance-starter.xlsx`. The tax settings are for the UAE. Change them if you are elsewhere.
3. In Claude Code type: `Load finance-starter.xlsx and use my real data`. This needs the Python package `openpyxl`, which Claude can install.
4. Ask your question again. The first line of the answer should no longer say SAMPLE DATA.

`FINANCE-TEAM.md` explains the departments and the extra files you can add later.

## Please know
- The team analyses and drafts. It does not pay, send, file or post anything. You decide.
- AI makes mistakes. Check important figures. Use a qualified accountant, auditor, tax agent or lawyer for their work.
- What you type and the files Claude reads are processed by Claude under your own account's terms. Check your company's rules first.
- UAE rules in the kit show the date they were checked. Check again before you rely on them.
- This is an independent project. It is not made or endorsed by Anthropic.
