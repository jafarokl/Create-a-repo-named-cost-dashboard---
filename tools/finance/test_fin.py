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
    def test_fifty_valid_agents(self):
        files = sorted((ROOT / ".claude/agents/finance").glob("*/fin-*.md"))
        self.assertEqual(len(files), 50)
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


if __name__ == "__main__":
    unittest.main()
