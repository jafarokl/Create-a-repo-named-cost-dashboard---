#!/usr/bin/env python3
"""Build the Microsoft Copilot kit: python3 tools/finance/build_copilot.py <folder>
       one upload:       python3 tools/finance/build_copilot.py --one <folder>

Writes 8 skill packs (.zip), the agent instructions, a sample and a blank workbook, and the guide.
Reads only the agent files, the calculator and business-data/sample/. Never business-data/finance/.
"""
import csv, io, re, sys, tempfile, zipfile
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import starter
from build_kit import template

ROOT = Path(__file__).resolve().parents[2]
SAMPLE, AGENTS, SRC = ROOT / "business-data/sample", ROOT / ".claude/agents/finance", ROOT / "tools/finance"
PACKS = {
    "cash-funding": ([1, 9], "Cash, bank balance, 13-week cash forecast, overdue invoices, working capital, loans, bank conditions, refinancing, raising money, investors, selling the company."),
    "planning-investment": ([2, 8], "Budget, financial plan, forecast, best and worst case, variance against budget, investment decisions, payback, NPV, IRR, business cases, 'can we afford it'."),
    "pricing-profit": ([3, 4], "Prices, discounts, rebates, gross margin, product mix, and profit by customer, product or sales channel, cost to serve, why profit is falling."),
    "close-operations": ([5, 10], "Month-end close, monthly report, KPI scorecard, board pack, finance process design, automation, finance systems and data."),
    "controls-audit": ([6, 13], "Finance risks, internal controls, suspicious payments, fraud flags, external audit preparation, internal audit, process and control map, checking an answer, deals and valuation."),
    "tax-compliance": ([7], "Corporate tax estimate, tax planning, tax return files, filing deadlines, charges between group companies."),
    "operating-finance": ([11], "Customer credit limits and collections, suppliers and purchasing, payroll and hiring, stock, reconciliations and accounting quality."),
    "risk-resilience": ([12], "Currency and interest rate risk, business continuity, cyber, insurance, sanctions and money laundering checks, VAT and e-invoicing, emissions reporting."),
}


def specialist(path):
    t = path.read_text()
    name = re.search(r"^name: fin-(.+)$", t, re.M).group(1)
    grab = lambda a, b: re.search(rf"{a}\n(.*?)(?=\n## |\Z)" if b is None else rf"{a}(.*?){b}", t, re.S).group(1).strip()
    cmds = re.findall(r"^python3 tools/finance/fin\.py (.+)$", t, re.M)
    files = re.findall(r"`([a-z-]+)\.csv`", re.search(r"^3\. Open these files.*$", t, re.M).group(0))
    deliver = grab("## Deliver", None).split("\n\nReturn the full result")[0]
    body = f"""### {name}
**Question:** {grab(r'[*][*]The question you answer:[*][*]', chr(10))}
**Commands:** `{' + '.join(cmds)}`
**Tabs:** {', '.join(files) or 'none beyond the calculator'}
**Method:**
{grab('## Method', None)}
**Deliver:** {deliver}
**Watch out:**
{grab('## Watch out', None)}
"""
    for a, b in [("Save a copy in business-data/processes/ and add it to INDEX.md there", "Give it to the user as a Word file"), (" in tools/finance/fin.py", " in the calculator"), ("tools/finance/fin.py", "the calculator")]:
        body = body.replace(a, b)
    return name, body


def skill(key):
    depts, desc = PACKS[key]
    parts, names = [], []
    for d in depts:
        folder = next(AGENTS.glob(f"{d:02d}-*"))
        for f in sorted(folder.glob("fin-*.md")):
            n, b = specialist(f)
            names.append(n)
            parts.append(b)
    q = "\n".join(f"- `{n}`: {re.search(r'Question:.. (.+)', b).group(1)}" for n, b in zip(names, parts))
    return names, f"""---
name: finance-{key}
description: "Finance specialists for: {desc.replace(chr(34), '')}"
---

# Finance skill: {key}

## Run the calculator
From this skill's folder:
```
python scripts/run.py --workbook "<path of the user's workbook>" cash + debt
```
- Join several commands with ` + `. Run `python scripts/run.py list` to see all commands.
- Leave out `--workbook` only when the user attached no workbook. The output then starts with SAMPLE DATA. Keep that label in your answer.
- If it says CANNOT CALCULATE, tell the user which tab or cell to fix. Do not guess the figure.
- For tax, VAT, payroll, audit, financial crime or climate questions, read `uae-rules.md` first and quote the date it was checked.
- "Days left" and ages count from the latest date in the cash-position tab. State that date.

## Choose a specialist
{q}

## Specialists

""" + "\n".join(parts)


def hint(name, col, vals):
    v = [x for x in vals if x]
    eg = f". Example: {v[0]}" if v else ""
    test = lambda rx: v and all(re.fullmatch(rx, x) for x in v)
    return ("Date" if test(r"\d{4}-\d\d-\d\d") else "Month" if test(r"\d{4}-\d\d") else "Number" if test(r"-?\d+(\.\d+)?") else "Text") + eg


def workbook(sample):
    wb = Workbook()
    w = wb.active
    w.title = "Start here"
    w.column_dimensions["A"].width, w.column_dimensions["B"].width = 26, 95
    names = [*starter.TABS, *sorted(p.stem for p in SAMPLE.glob("*.csv") if p.stem not in starter.TABS)]
    for r in [("Finance team workbook", "SAMPLE DATA - an invented company" if sample else "YOUR DATA"),
              ("Start with", "The first 8 tabs after this one (blue). They are enough for cash, profit, tax and loan questions."),
              ("Later", "Fill in a grey tab only when you want that specialist. Leave the others empty."),
              ("How", "Type from row 3 down. Do not change rows 1 and 2, or this sheet's cell B1."),
              ("Numbers and dates", "Plain numbers, no currency sign. Dates like 2026-12-31. One currency everywhere."),
              ("Privacy", "No bank account, card or ID numbers. Use roles, not staff names.")]:
        w.append(r)
    for r in w.iter_rows():
        r[0].font, r[1].alignment = Font(bold=True), Alignment(wrap_text=True, vertical="top")
    yellow = PatternFill("solid", fgColor="FFF7CC")
    for name in names:
        rows = list(csv.reader((SAMPLE / f"{name}.csv").read_text().splitlines()))
        head, body = rows[0], rows[1:]
        need = name in starter.TABS
        hints = [c[1] for c in starter.TABS[name][1]] if need else [hint(name, c, [r[i] for r in body]) for i, c in enumerate(head)]
        kinds = [c[2][0] for c in starter.TABS[name][1]] if need else [h[0].lower() for h in hints]
        if not sample:
            body = list(csv.reader(io.StringIO(template(f"{name}.csv", rows))))[1:]
            if name == "assumptions":
                notes = dict(starter.KEYS)
                body = [[k, str(starter.UAE.get(k, "")), notes.get(k, n)] for k, _, n in body]
        s = wb.create_sheet(name)
        s.sheet_properties.tabColor = "0A2540" if need else "A0A7B0"
        s.append(head)
        s.append(hints)
        for i in range(1, len(head) + 1):
            s.cell(1, i).font, s.cell(1, i).fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0A2540" if need else "5B6570")
            s.cell(2, i).font, s.cell(2, i).alignment = Font(italic=True, color="555555"), Alignment(wrap_text=True, vertical="top")
            s.column_dimensions[get_column_letter(i)].width = 22
        for r in body:
            s.append([float(v) if k == "n" and v else v or None for v, k in zip(r, kinds)])
            if name == "assumptions":
                try:
                    s.cell(s.max_row, 2).value = float(r[1])
                except ValueError:
                    pass
        if not sample:
            for r in range(3, max(3 + len(body), 40)):
                for i in range(1, len(head) + 1):
                    if not s.cell(r, i).value and (name != "assumptions" or (i == 2 and r < 3 + len(body))):
                        s.cell(r, i).fill = yellow
        for i, k in enumerate(kinds, 1):
            if k == "m":
                for r in range(3, 60):
                    s.cell(r, i).number_format = "@"
        s.row_dimensions[2].height, s.freeze_panes = 48, "A3"
    return wb


def one_pack():
    """The same 65 specialists as one skill: SKILL.md lists them, one file per group holds the methods."""
    files, roster = {}, []
    for key, (_, desc) in PACKS.items():
        names, text = skill(key)
        files[f"specialists/{key}.md"] = f"# {key}\n\n" + text.split("## Specialists\n\n", 1)[1]
        roster.append(f"### `specialists/{key}.md`\n" + text.split("## Choose a specialist\n", 1)[1].split("\n\n## Specialists", 1)[0])
    run = re.search(r"## Run the calculator.*?(?=\n## Choose)", text, re.S).group(0)
    files["SKILL.md"] = f"""---
name: finance-team
description: "A finance team of 65 specialists with a calculator. Use for every finance question: cash, forecast, budget, prices, profit, month-end, board, tax, VAT, loans, investors, suppliers, stock, hiring, risk, fraud, controls, external audit."
---

# Finance team

{run}
## Choose specialists
Pick 1 to 3, never more than 6. Then open the file named above each list and follow that specialist's method.

""" + "\n\n".join(roster) + "\n"
    return files


def one_instructions():
    t = (SRC / "copilot/AGENT-INSTRUCTIONS.txt").read_text()
    for a, b in [("inside your 8 skills", "inside your finance-team skill"),
                 ("Open the skill that holds each specialist. Follow the specialist's method and run its commands. Every skill has the full calculator, so you can run any command from the skill you are in.", "Open the finance-team skill, then the file in its specialists folder that holds each specialist. Follow the method and run its commands."),
                 ("# Playbooks (skill: specialists)", "# Playbooks (file in the specialists folder: specialists)"), ("in uae-rules.md in each skill", "in uae-rules.md in the skill")]:
        assert a in t, a
        t = t.replace(a, b)
    return t


def build_one(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    workbook(True).save(out / "finance-workbook-SAMPLE.xlsx")
    workbook(False).save(out / "finance-workbook-blank.xlsx")
    (out / "1-PASTE-INTO-INSTRUCTIONS.txt").write_text(one_instructions())
    (out / "0-START-HERE.txt").write_bytes((SRC / "copilot/START-HERE.txt").read_bytes())
    files = one_pack()
    assert len(files["SKILL.md"]) < 20000
    with zipfile.ZipFile(out / "2-UPLOAD-THIS-SKILL-finance-team.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for n, t in files.items():
            z.writestr(n, t)
        z.writestr("uae-rules.md", (ROOT / ".claude/skills/finance-65-agent/uae-rules.md").read_text())
        for f, n in [(SRC / "copilot/run.py", "run.py"), (SRC / "fin.py", "fin.py"), (SRC / "starter.py", "starter.py"), (out / "finance-workbook-SAMPLE.xlsx", "sample.xlsx")]:
            z.write(f, f"scripts/{n}")


def build(out):
    out = Path(out)
    (out / "skills").mkdir(parents=True, exist_ok=True)
    workbook(True).save(out / "finance-workbook-SAMPLE.xlsx")
    workbook(False).save(out / "finance-workbook-blank.xlsx")
    for f in ("AGENT-INSTRUCTIONS.txt", "COPILOT-GUIDE.md"):
        (out / f).write_bytes((SRC / "copilot" / f).read_bytes())
    total = []
    for key in PACKS:
        names, text = skill(key)
        total += names
        assert len(text) < 20000, (key, len(text))
        with zipfile.ZipFile(out / "skills" / f"finance-{key}.zip", "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("SKILL.md", text)
            z.writestr("uae-rules.md", (ROOT / ".claude/skills/finance-65-agent/uae-rules.md").read_text())
            z.write(SRC / "copilot/run.py", "scripts/run.py")
            z.write(SRC / "fin.py", "scripts/fin.py")
            z.write(SRC / "starter.py", "scripts/starter.py")
            z.write(out / "finance-workbook-SAMPLE.xlsx", "scripts/sample.xlsx")
    return total


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--one":
        sys.exit(build_one(sys.argv[2]))
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(f"{len(build(sys.argv[1]))} specialists in {len(PACKS)} skill packs")
