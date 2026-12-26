#!/usr/bin/env python3
"""Finance calculator for Microsoft Copilot. Reads one Excel workbook.

  python scripts/run.py cash                                  sample company
  python scripts/run.py --workbook FILE.xlsx cash             the user's own workbook
  python scripts/run.py --workbook FILE.xlsx cash + debt      several at once, split by +
  python scripts/run.py list                                  all commands
"""
import csv, io, sys, tempfile
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fin, starter
from openpyxl import load_workbook

NEEDED = list(starter.TABS)


def text(v):
    if v is None:
        return ""
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float):
        return f"{v:.6f}".rstrip("0").rstrip(".")
    return str(v).strip()


def unpack(path, folder):
    """Write one CSV per filled tab. Returns (is_sample, problems)."""
    wb = load_workbook(path, data_only=True)
    if "Start here" not in wb.sheetnames:
        return False, ["This is not the finance team workbook. Use finance-workbook-blank.xlsx or the sample."]
    sample = "SAMPLE" in text(wb["Start here"]["B1"].value).upper()
    data, bad = starter.read(path)
    for name in wb.sheetnames:
        if name in NEEDED or name == "Start here":
            continue
        s = wb[name]
        head = [text(c.value) for c in s[1]]
        while head and not head[-1]:
            head.pop()
        hints, rows = [text(c.value) for c in s[2]][:len(head)], []
        for n, r in enumerate(s.iter_rows(min_row=3, max_col=len(head), values_only=True), 3):
            v = [text(x) for x in r]
            if not any(v):
                continue
            for i, h in enumerate(hints):
                kind = "n?" if h.startswith("Number") else "d?" if h.startswith("Date") else "m?" if h.startswith("Month") else "t?"
                try:
                    v[i] = starter.clean(r[i], kind) if kind != "t?" else v[i]
                except ValueError as e:
                    bad.append(f"{name}, row {n}, {head[i]}: {e}")
            rows.append(v)
        if rows:
            data[name] = rows
        starter.TABS.setdefault(name, ("", [(h, "", "t?") for h in head]))
    if bad:
        return sample, bad
    folder.mkdir(parents=True)
    for name, (_, cols) in starter.TABS.items():
        with open(folder / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f, lineterminator="\n").writerows([[c[0] for c in cols], *data.get(name, [])])
    return sample, []


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    book = HERE / "sample.xlsx"
    if argv[0] == "--workbook":
        if len(argv) < 3:
            print(__doc__)
            return 1
        book, argv = Path(argv[1]), argv[2:]
        if not book.exists():
            print(f"CANNOT CALCULATE: workbook not found at {book}. Do not use the sample instead.")
            return 1
    jobs, code = [[]], 0
    for a in argv:
        jobs.append([]) if a == "+" else jobs[-1].append(a)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        sample, bad = unpack(book, t / "workbook")
        if bad:
            print("CANNOT CALCULATE. Please fix the workbook:\n- " + "\n- ".join(bad))
            return 1
        mode = "sample" if sample else "real"
        fin.ROOT, fin.FOLDERS = t, {mode: t / "workbook"}
        print("**SAMPLE DATA - not your numbers**" if sample else f"Data: your workbook {book.name}")
        fin.MODE = mode
        cur = [r["value"] for r in fin.load("assumptions") if r["key"] == "currency"]
        print(f"Currency: {cur[0] if cur and cur[0] else 'NOT GIVEN, ask the user'}")
        for j in filter(None, jobs):
            print(f"\n## {' '.join(j)}\n")
            buf = io.StringIO()
            with redirect_stdout(buf), redirect_stderr(buf):
                try:
                    code = max(code, fin.main([*j, "--data", mode] if j[0] != "list" else j))
                except SystemExit:
                    buf = io.StringIO(f"CANNOT CALCULATE: unknown command '{' '.join(j)}'. Run: list\n")
                    code = 1
            keep = [x for x in buf.getvalue().splitlines() if not x.startswith(("**SAMPLE DATA", "Data: your files"))]
            print("\n".join(keep).strip().replace("workbook/", "tab ").replace(".csv", ""))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
