"""Run: python3 tools/finance/test_fin.py"""
import contextlib, io, re, sys, unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import fin

ROOT = fin.ROOT


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = fin.main(list(args))
    return code, out.getvalue(), err.getvalue()


class Maths(unittest.TestCase):
    def test_investment_maths(self):
        self.assertAlmostEqual(fin.npv(.1, [-100, 110]), 0)
        self.assertAlmostEqual(fin.irr([-100, 60, 60]), .130662, 5)
        self.assertIsNone(fin.irr([100, 50]))
        self.assertAlmostEqual(fin.payback([-100, 40, 40, 40]), 2.5)
        self.assertIsNone(fin.payback([-100, 10]))

    def test_month_end_dates(self):
        self.assertEqual(fin.add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(fin.add_months(date(2026, 12, 15), 1), date(2027, 1, 15))

    def test_bridge_adds_up(self):
        fin.MODE = "sample"
        ms = [k for k, _ in fin.pnl_rows()]
        a, b = (fin.group(fin.sales(x), "product") for x in (ms[:3], ms[-3:]))
        diff = sum(v["margin"] for v in b.values()) - sum(v["margin"] for v in a.values())
        self.assertAlmostEqual(sum(fin.pvm(a, b)), diff, 4)

    def test_forecast_adds_up(self):
        fin.MODE = "sample"
        rows, _, _ = fin.forecast13()
        self.assertEqual(len(rows), 13)
        self.assertAlmostEqual(rows[-1][3], fin.cash_now() + sum(r[1] - r[2] for r in rows), 4)
        self.assertLess(min(r[3] for r in fin.forecast13(late=14)[0]), min(r[3] for r in rows))

    def test_red_flags(self):
        row = dict(date="2026-11-14", description="x", amount="-4950", counterparty="A", reference="1", entered_by="P", approved_by="P")
        flags = {f for f, _ in fin.red_flags([row, dict(row)], 5000)}
        self.assertEqual(flags, {"Weekend payment", "Just under the approval limit", "Same person entered and approved", "Possible duplicate"})


class Commands(unittest.TestCase):
    def test_all_run_on_sample(self):
        for c in fin.COMMANDS:
            code, out, err = run(c, "--data", "sample")
            self.assertEqual((code, err), (0, ""), c)
            self.assertIn("SAMPLE DATA", out)

    def test_missing_data_is_explained(self):
        code, _, err = run("variance", "--data", "sample", "--month", "2030-01")
        self.assertEqual(code, 1)
        self.assertIn("CANNOT CALCULATE", err)


class Team(unittest.TestCase):
    def test_all_agents_valid(self):
        files = sorted((ROOT / ".claude/agents/finance").glob("*/fin-*.md"))
        self.assertEqual(len(files), 65)
        skill = (ROOT / ".claude/skills/finance-team/SKILL.md").read_text()
        names = set()
        for f in files:
            t = f.read_text()
            self.assertIn(f"\nname: {f.stem}\n", t)
            names.add(f.stem)
            for line in re.findall(r"^python3 tools/finance/fin\.py (.+)$", t, re.M):
                self.assertEqual(run(*line.split(), "--data", "sample")[0], 0, f"{f.stem}: {line}")
            for csvname in re.findall(r"`([\w-]+)\.csv`", t):
                self.assertTrue((ROOT / f"business-data/sample/{csvname}.csv").exists(), f"{f.stem}: {csvname}")
        self.assertEqual(set(re.findall(r"`(fin-[\w-]+)`", skill)), names)

    def test_real_templates_match_sample_columns(self):
        for s in (ROOT / "business-data/sample").glob("*.csv"):
            r = ROOT / "business-data/finance" / s.name
            self.assertEqual(r.read_text().split("\n")[0], s.read_text().split("\n")[0], s.name)


class Operations(unittest.TestCase):
    def test_uae_tax_band(self):
        fin.MODE, keep = "sample", fin.assume
        fin.assume = lambda k, d=None: {"tax_free_profit": 100000, "tax_rate_pct": 9}.get(k) if k in ("tax_free_profit", "tax_rate_pct") else keep(k, d)
        try:
            out = run("tax", "--data", "sample")[1]
        finally:
            fin.assume = keep
        self.assertIn(f"| Tax at 9.0% on the rest | {round((158271 - 100000) * .09):,} |", out)

    def test_ties_between_files(self):
        self.assertIn("difference 0.", run("stock", "--data", "sample")[1])
        self.assertIn("| Difference | 0 |", run("people", "--data", "sample")[1])
        self.assertIn("disagree on: none", run("processes", "--data", "sample")[1])

    def test_ownership_adds_to_whole(self):
        out = run("ownership", "--data", "sample", "--raise", "100", "--value", "300")[1]
        self.assertIn("| New investor | 333 | - | 25.0% |", out)

    def test_debt_looks_forward(self):
        self.assertIn("BREACH EXPECTED", run("debt", "--data", "sample")[1])


class Kit(unittest.TestCase):
    def test_no_real_data_in_kit(self):
        if not (ROOT / "tools/finance/build_kit.py").exists():
            self.skipTest("this is the kit")
        import build_kit, shutil, tempfile, zipfile
        mark = "PRIVATE" + "-7731"  # split, because this test file is itself in the kit
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "repo"
            shutil.copytree(ROOT, fake, ignore=shutil.ignore_patterns(".git"))
            (fake / "business-data/finance/cash-position.csv").write_text(f"date,account,balance\n2026-01-01,{mark},1\n")
            (fake / "business-data/company-profile.md").write_text(mark)
            (fake / "business-data/ACTIVE-DATA.txt").write_text("real")
            old, build_kit.ROOT = build_kit.ROOT, fake
            try:
                build_kit.build(Path(d) / "k.zip")
            finally:
                build_kit.ROOT = old
            with zipfile.ZipFile(Path(d) / "k.zip") as z:
                text = b"".join(z.read(n) for n in z.namelist())
                self.assertNotIn(mark.encode(), text)
                self.assertEqual(z.read("ai-finance-team/business-data/ACTIVE-DATA.txt"), b"sample\n")


class Starter(unittest.TestCase):
    def test_eight_tabs_run_the_first_agents(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl not installed")
        import csv, tempfile
        import starter
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            x = Path(d) / "s.xlsx"
            starter.make(x)
            self.assertEqual(starter.load(x, Path(d) / "out"), 1)  # blank file is refused
            self.assertFalse((Path(d) / "out").exists())
            wb = openpyxl.load_workbook(x)
            for n in starter.TABS:
                if n in starter.NONE:
                    continue  # a business with no loans or tax dates
                with open(ROOT / f"business-data/sample/{n}.csv") as f:
                    rows = list(csv.reader(f))[1:]
                for i, r in enumerate(rows, 3):
                    for j, v in enumerate(r, 1):
                        wb[n].cell(i, j).value = v
            wb.save(x)
            self.assertEqual(starter.load(x, Path(d) / "out"), 0)
            old = fin.FOLDERS["real"]
            fin.FOLDERS["real"] = Path(d) / "out"
            try:
                for c in ("cash", "forecast13", "scenarios", "plan", "pnl", "tax", "debt"):
                    self.assertEqual(run(c, "--data", "real")[0], 0, c)
            finally:
                fin.FOLDERS["real"] = old


if __name__ == "__main__":
    unittest.main()
