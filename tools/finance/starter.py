#!/usr/bin/env python3
"""Starter workbook: 8 tabs that get the finance team going on real numbers. Needs openpyxl.

  python3 tools/finance/starter.py make  <file.xlsx>              write a blank workbook
  python3 tools/finance/starter.py load  <file.xlsx> [folder]     check it and write the CSV files
Default folder: business-data/finance. Nothing is written if a problem is found.
"""
import csv, sys
from datetime import date, datetime
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
KEYS = [("currency", "Needed now. For example USD, AED or INR"), ("tax_rate_pct", "Needed now. Profit tax rate, for example 9 for 9%"),
        ("tax_free_profit", "Yearly profit taxed at 0%. UAE corporate tax: 375000"),
        ("min_cash", "Needed now. Lowest bank balance you are comfortable with"), ("revenue_growth_pct", "Needed now. Expected sales growth, next 12 months"),
        ("cost_inflation_pct", "Needed now. Expected rise in overheads"), ("approval_limit", "Later. Payments above this need a second approval"),
        ("discount_rate_pct", "Later. Return you want from investments"), ("capital_budget", "Later. Most you would invest next year"),
        ("hourly_cost", "Later. Cost of one staff hour"), ("cost_per_order", "Later"), ("cost_per_delivery", "Later"),
        ("cost_per_support_hour", "Later"), ("exit_multiple", "Later. Company value as a multiple of EBITDA"),
        ("currency_shock_pct", "Later. Currency move to test, for example 10"), ("rate_shock_pct", "Later. Interest rate rise to test, for example 2"), ("slow_stock_days", "Later. Stock older than this is slow, for example 180")]
UAE = {"currency": "AED", "tax_rate_pct": 9, "tax_free_profit": 375000}
# column: (hint, type) type: t text, n number, d date, m month, ? = may be blank
TABS = {
    "cash-position": ("Every bank account, same day", [("date", "Balance date", "d"), ("account", "Bank account name (no account numbers)", "t"), ("balance", "Balance", "n")]),
    "receivables": ("Every unpaid customer invoice", [("customer", "Customer", "t"), ("invoice", "Invoice number", "t"), ("amount", "Amount still owed", "n"), ("issue_date", "Invoice date", "d"), ("due_date", "Due date", "d"), ("typical_days_late", "Days late they usually pay, 0 if on time", "n?")]),
    "payables": ("Every unpaid supplier bill", [("supplier", "Supplier", "t"), ("amount", "Amount you owe", "n"), ("due_date", "Due date", "d"), ("recurring(y/n)", "y or n", "t?")]),
    "recurring-cash": ("Regular payments not listed as bills", [("item", "Salaries, rent, loan payment...", "t"), ("direction", "out or in", "t"), ("amount", "Amount each time", "n"), ("frequency", "weekly, monthly, quarterly, yearly or once", "t"), ("next_date", "Next payment date", "d")]),
    "monthly-pnl": ("Profit and loss, last 12 months, one row per month", [("month", "2026-11", "m"), ("revenue", "Sales", "n"), ("cogs", "Direct cost of what you sold", "n"), ("payroll", "Salaries", "n"), ("rent", "Rent", "n"), ("marketing", "Marketing", "n"), ("software", "Software", "n"), ("other", "All other overheads", "n"), ("depreciation", "Leave blank if unsure", "n?"), ("interest", "Loan interest", "n?"), ("tax", "Profit tax", "n?")]),
    "debt": ("Loans and overdrafts. Leave empty if none", [("lender", "Bank", "t"), ("facility", "Term loan, Overdraft, Lease", "t"), ("limit", "Limit or original amount", "n"), ("balance", "Owed today", "n"), ("rate_pct", "Interest rate, 7.5 for 7.5%", "n"), ("monthly_payment", "Monthly payment, 0 for overdraft", "n"), ("maturity", "End date", "d"), ("min_dscr", "Cover ratio in the loan contract, blank if none", "n?")]),
    "tax-calendar": ("Next tax payments and filings. Leave empty if none", [("tax", "Tax or filing", "t"), ("period", "Q4 2026", "t"), ("due_date", "Due date", "d"), ("amount_estimate", "Amount, 0 for a filing", "n"), ("status", "open or filed", "t")]),
    "assumptions": ("Fill in the yellow value cells", [("key", "Do not change", "t"), ("value", "Your value", "t?"), ("note", "What it means", "t?")]),
}
NONE = {"debt": ["No loans", "None", "0", "0", "0", "0", "2099-12-31", ""], "tax-calendar": ["No tax dates given", "-", "2099-12-31", "0", "open"]}


def make(path):
    wb = Workbook()
    w = wb.active
    w.title = "Start here"
    w.column_dimensions["A"].width, w.column_dimensions["B"].width = 24, 90
    rows = [("Finance team starter file", ""), ("How to fill it in", "Type or paste into the yellow cells, from row 3 down. Do not change rows 1 and 2."),
            ("Numbers and dates", "Plain numbers, no currency sign. Dates like 2026-12-31. Use one currency everywhere."), ("Privacy", "No bank account, card or ID numbers. Names of accounts are enough."), ("Tab", "What goes in")]
    rows += [(k, v[0]) for k, v in TABS.items()]
    for r in rows:
        w.append(r)
    for r in w.iter_rows():
        r[0].font = Font(bold=True, size=16 if r[0].row == 1 else 11)
        r[1].alignment = Alignment(wrap_text=True, vertical="top")
    yellow, blue = PatternFill("solid", fgColor="FFF7CC"), PatternFill("solid", fgColor="0A2540")
    for name, (_, cols) in TABS.items():
        s = wb.create_sheet(name)
        s.append([c[0] for c in cols])
        s.append([c[1] for c in cols])
        for i, (_, hint, typ) in enumerate(cols, 1):
            s.cell(1, i).font, s.cell(1, i).fill = Font(bold=True, color="FFFFFF"), blue
            s.cell(2, i).font, s.cell(2, i).alignment = Font(italic=True, color="555555"), Alignment(wrap_text=True, vertical="top")
            s.column_dimensions[get_column_letter(i)].width = 58 if name == "assumptions" and i == 3 else 22
            for r in range(3, 3 + len(KEYS) if name == "assumptions" else 15 if name == "monthly-pnl" else 63):
                c = s.cell(r, i)
                if name != "assumptions" or i == 2:
                    c.fill = yellow
                c.number_format = {"d": "yyyy-mm-dd", "n": "#,##0.00##", "m": "@"}.get(typ[0], "General")
        s.row_dimensions[2].height, s.freeze_panes = 48, "A3"
        if name == "assumptions":
            for r, (k, n) in enumerate(KEYS, 3):
                s.cell(r, 1).value, s.cell(r, 2).value, s.cell(r, 3).value = k, UAE.get(k), n
    wb.save(path)


def clean(v, typ):
    if v is None or str(v).strip() == "":
        if typ.endswith("?"):
            return ""
        raise ValueError("is empty")
    if typ[0] == "n":
        try:
            x = float(str(v).replace(",", ""))
        except ValueError:
            raise ValueError(f"'{v}' is not a plain number")
        return f"{x:.6f}".rstrip("0").rstrip(".")
    if typ[0] in "dm":
        if isinstance(v, (datetime, date)):
            return v.strftime("%Y-%m-%d" if typ[0] == "d" else "%Y-%m")
        try:
            t = str(v).strip()
            return date.fromisoformat(t).isoformat() if typ[0] == "d" else date.fromisoformat(t[:7] + "-01").strftime("%Y-%m")
        except ValueError:
            raise ValueError(f"'{v}' should look like {'2026-12-31' if typ[0] == 'd' else '2026-11'}")
    return str(v).strip()


def read(path):
    wb, data, bad = load_workbook(path, data_only=True), {}, []
    for name, (_, cols) in TABS.items():
        if name not in wb.sheetnames:
            bad.append(f"Tab '{name}' is missing")
            continue
        rows = []
        for n, r in enumerate(wb[name].iter_rows(min_row=3, max_col=len(cols), values_only=True), 3):
            if not any(v is not None and str(v).strip() for v in r):
                continue
            out = []
            for (c, _, t), v in zip(cols, r):
                try:
                    out.append(clean(v, t))
                except ValueError as e:
                    bad.append(f"{name}, row {n}, {c}: {e}")
            rows.append(out)
        if not rows and name in NONE:
            rows = [NONE[name]]
        if not rows:
            bad.append(f"{name}: no rows filled in")
        data[name] = rows
    ok = lambda n, i, allowed: [bad.append(f"{n}: '{r[i]}' should be one of {', '.join(allowed)}") for r in data.get(n, []) if len(r) > i and r[i].lower() not in allowed]
    ok("recurring-cash", 1, ("in", "out"))
    ok("recurring-cash", 3, ("weekly", "monthly", "quarterly", "yearly", "once"))
    if len(data.get("monthly-pnl", [])) < 3:
        bad.append("monthly-pnl: at least 3 months are needed, 12 is best")
    vals = {r[0]: r[1] for r in data.get("assumptions", []) if len(r) > 1}
    bad += [f"assumptions: '{k}' is empty" for k, n in KEYS if n.startswith("Needed now") and not vals.get(k)]
    if not bad:
        for r in data["recurring-cash"]:
            r[1], r[3] = r[1].lower(), r[3].lower()
        data["monthly-pnl"].sort()
    return data, bad


def load(path, folder):
    data, bad = read(path)
    if bad:
        print("Nothing was loaded. Please fix:\n- " + "\n- ".join(bad))
        return 1
    Path(folder).mkdir(parents=True, exist_ok=True)
    for name, rows in data.items():
        with open(Path(folder) / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerows([[c[0] for c in TABS[name][1]], *rows])
        print(f"{name}: {len(rows)} rows")
    print("Loaded. Set business-data/ACTIVE-DATA.txt to 'real' to use it. Do not commit it to a public repository.")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "make":
        make(a[1])
    elif len(a) in (2, 3) and a[0] == "load":
        sys.exit(load(a[1], a[2] if len(a) == 3 else ROOT / "business-data/finance"))
    else:
        sys.exit(__doc__)
