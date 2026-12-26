#!/usr/bin/env python3
"""Build the shareable kit as a zip: python3 tools/finance/build_kit.py <file.zip>

Only listed files go in. Nothing is read from business-data/finance/, so real numbers cannot leak:
blank templates are made from the sample files, and the active data is always 'sample'.
"""
import csv, io, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOP = "ai-finance-team"
FILES = [".claude/agents/cfo.md", "finance-starter.xlsx", "FINANCE-TEAM.md", "tools/finance/fin.py", "tools/finance/starter.py", "tools/finance/test_fin.py",
         "outputs/finance/EXAMPLE-external-audit-readiness.md", "outputs/finance/EXAMPLE-suspect-payments.md"]
TREES = [".claude/agents/finance", ".claude/skills/finance-65-agent", ".claude/skills/monthly-money-brief", ".claude/skills/cash-forecast", ".claude/skills/deal-check", "business-data/sample"]
PROFILE = "# Company profile\n\n- **Business name:**\n- **What we sell:**\n- **Currency:**\n- **Target gross margin %:**\n- **Minimum cash buffer:**\n- **Top 3 goals this year:**\n"


def template(name, rows):
    head, body = rows[0], []
    if name == "assumptions.csv":
        body = [[r[0], "", r[2]] for r in rows[1:]]
    elif name == "process-controls.csv":
        body = [r[:6] + ["", r[7], "", "not tested"] for r in rows[1:]]
    elif name == "audit-requests.csv":
        body = [r[:3] + ["", "", "not started"] for r in rows[1:]]
    s = io.StringIO()
    csv.writer(s, lineterminator="\n").writerows([head, *body])
    return s.getvalue()


def build(path):
    out = {f: (ROOT / f).read_bytes() for f in FILES}
    for t in TREES:
        for f in sorted((ROOT / t).rglob("*")):
            if f.is_file() and f.suffix in (".md", ".csv"):
                out[str(f.relative_to(ROOT))] = f.read_bytes()
    for f in sorted((ROOT / "business-data/sample").glob("*.csv")):
        out[f"business-data/finance/{f.name}"] = template(f.name, list(csv.reader(f.read_text().splitlines()))).encode()
    guide = out["FINANCE-TEAM.md"].decode()
    out["FINANCE-TEAM.md"] = re.sub(r"## Use it in Microsoft Copilot\n.*?(?=## )", "", guide, flags=re.S).encode()  # that builder is not in this kit
    out["business-data/company-profile.md"] = PROFILE.encode()
    out["business-data/ACTIVE-DATA.txt"] = b"sample\n"
    out["business-data/processes/INDEX.md"] = b"# Process guides\n"
    out["README.md"] = (ROOT / "tools/finance/kit-README.md").read_bytes()
    # keeps a friend's own numbers and reports out of git by default
    out[".gitignore"] = b"__pycache__/\nbusiness-data/finance/\noutputs/finance/20*\n*.filled.xlsx\n"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(out.items()):
            z.writestr(f"{TOP}/{name}", data)
    return sorted(out)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(f"{len(build(sys.argv[1]))} files in {sys.argv[1]}")
