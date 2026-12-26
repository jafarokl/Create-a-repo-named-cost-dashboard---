#!/usr/bin/env python3
"""Finance calculator for the finance team. Standard library only.

  python3 tools/finance/fin.py <command> [options]
  python3 tools/finance/fin.py list            all commands
  python3 tools/finance/fin.py check           test that the data ties together

Data: the word in business-data/ACTIVE-DATA.txt picks the folder.
  sample -> business-data/sample/      real -> business-data/finance/
The two are never mixed. Use --data sample|real to override for one run.
"""
import argparse, csv, sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BD = ROOT / "business-data"
FOLDERS = {"sample": BD / "sample", "real": BD / "finance"}
OPEX = ["payroll", "rent", "marketing", "software", "other"]
MODE = "sample"


class DataError(Exception):
    pass


# ---------- loading ----------
def num(v):
    v = (v or "").strip().replace(",", "")
    return float(v) if v else 0.0


def load(name):
    p = FOLDERS[MODE] / f"{name}.csv"
    if not p.exists():
        raise DataError(f"Missing file: {p.relative_to(ROOT)}")
    with p.open(newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        rows = [x for x in r if any((v or "").strip() for v in x.values() if isinstance(v, str))]
    if not rows:
        raise DataError(f"No rows yet in {p.relative_to(ROOT)}. Columns needed: {', '.join(r.fieldnames or [])}")
    return rows


def assume(key, default=None):
    for r in load("assumptions"):
        if r["key"] == key:
            if default is not None and not (r["value"] or "").strip():
                return default
            try:
                return float(r["value"])
            except ValueError:
                raise DataError(f"'{key}' in assumptions.csv must be a number, found '{r['value']}'")
    if default is not None:
        return default
    raise DataError(f"Add a row '{key}' to {FOLDERS[MODE].relative_to(ROOT)}/assumptions.csv")


def day(s):
    return date.fromisoformat(s.strip())


def asof():
    return max(day(r["date"]) for r in load("cash-position"))


def cash_now():
    last = asof()
    return sum(num(r["balance"]) for r in load("cash-position") if day(r["date"]) == last)


# ---------- maths ----------
def div(a, b):
    return a / b if b else 0.0


def npv(rate, flows):
    return sum(f / (1 + rate) ** i for i, f in enumerate(flows))


def irr(flows):
    if not (any(f < 0 for f in flows) and any(f > 0 for f in flows)):
        return None
    lo, hi = -0.99, 10.0
    if npv(lo, flows) * npv(hi, flows) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(lo, flows) * npv(mid, flows) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def payback(flows):
    c = flows[0]
    for i, f in enumerate(flows[1:], 1):
        if c < 0 <= c + f:
            return i - 1 + -c / f
        c += f
    return None


def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    last = (date(y + m // 12, m % 12 + 1, 1) - timedelta(1)).day
    return date(y, m, min(d.day, last))


def pl(r):
    x = {k: num(r.get(k)) for k in ["revenue", "cogs", *OPEX, "depreciation", "interest", "tax"]}
    x["gross_profit"] = x["revenue"] - x["cogs"]
    x["opex"] = sum(x[k] for k in OPEX)
    x["ebitda"] = x["gross_profit"] - x["opex"]
    x["profit_before_tax"] = x["ebitda"] - x["depreciation"] - x["interest"]
    x["net_profit"] = x["profit_before_tax"] - x["tax"]
    return x


def add(rows):
    t = defaultdict(float)
    for r in rows:
        for k, v in r.items():
            t[k] += v
    return t


def pnl_rows(name="monthly-pnl"):
    return [(r["month"], pl(r)) for r in sorted(load(name), key=lambda r: r["month"])]


def sales(months=None):
    out = []
    for r in load("sales"):
        if months and r["month"] not in months:
            continue
        u, lp = num(r["units"]), num(r["list_price"])
        gross = u * lp
        disc, reb = gross * num(r["discount_pct"]) / 100, gross * num(r["rebate_pct"]) / 100
        net, cost = gross - disc - reb, u * num(r["unit_cost"])
        out.append(dict(r, units=u, list=gross, disc=disc, rebate=reb, net=net, cost=cost, margin=net - cost))
    if not out:
        raise DataError("No sales rows for that period")
    return out


def group(rows, key):
    g = defaultdict(lambda: defaultdict(float))
    for r in rows:
        for k in ("units", "list", "disc", "rebate", "net", "cost", "margin"):
            g[r[key]][k] += r[k]
    return g


def service_cost(r):
    return (num(r["orders"]) * assume("cost_per_order") + num(r["deliveries"]) * assume("cost_per_delivery")
            + num(r["support_hours"]) * assume("cost_per_support_hour") + num(r["returns_value"]))


# ---------- printing ----------
def m(v):
    return f"{v:,.0f}"


def pc(v):
    return f"{v * 100:.1f}%"


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def h(t):
    print(f"### {t}\n")


def note(t):
    print(f"Assumption: {t}\n")


COMMANDS = {}


def cmd(name, text):
    def wrap(f):
        COMMANDS[name] = (f, text)
        return f
    return wrap


# ---------- 1 cash & treasury ----------
@cmd("cash", "Cash by account, headroom and months of cover")
def c_cash(a):
    d, c, floor = asof(), cash_now(), assume("min_cash")
    h(f"Cash position at {d}")
    table(["Account", "Balance"], [(r["account"], m(num(r["balance"]))) for r in load("cash-position") if day(r["date"]) == d])
    od = sum(max(0, num(r["limit"]) - num(r["balance"])) for r in load("debt") if "overdraft" in r["facility"].lower())
    fixed = pnl_rows()[-1][1]["opex"]
    table(["Measure", "Value"], [("Total cash", m(c)), ("Minimum buffer", m(floor)), ("Above / below buffer", m(c - floor)),
          ("Unused overdraft", m(od)), ("Cash + unused overdraft", m(c + od)), ("Months of overheads covered by cash", f"{div(c, fixed):.1f}")])


def forecast13(rev=1.0, late=0, cost=1.0):
    """13 weekly buckets. Returns rows of (week start, in, out, close)."""
    start = asof() + timedelta(1)
    end = start + timedelta(91)
    ins, outs = [0.0] * 13, [0.0] * 13

    def put(b, d, v):
        if d < end:
            b[max(0, (d - start).days // 7)] += v
    owed = load("receivables")
    total = sum(num(r["amount"]) for r in owed)
    for r in owed:
        exp = day(r["due_date"]) + timedelta(num(r["typical_days_late"]) + late)
        put(ins, exp if exp >= start else start + timedelta(28), num(r["amount"]))
    bills = load("payables")
    for r in bills:
        put(outs, day(r["due_date"]), num(r["amount"]))
    last3 = add([x for _, x in pnl_rows()[-3:]])
    # new trading after the start date, collected/paid after the current average delay
    dso = div(total, last3["revenue"] / 91)
    dpo = div(sum(num(r["amount"]) for r in bills), last3["cogs"] / 91)
    for w in range(13):
        mid = start + timedelta(w * 7 + 3)
        put(ins, mid + timedelta(round(dso) + late), last3["revenue"] / 13 * rev)
        put(outs, mid + timedelta(round(dpo)), last3["cogs"] / 13 * rev * cost)
    step = {"monthly": 1, "quarterly": 3, "yearly": 12}
    for r in load("recurring-cash"):
        first, f, n = day(r["next_date"]), r["frequency"].strip(), 0
        if f not in ("once", "weekly", *step):
            raise DataError(f"recurring-cash.csv: unknown frequency '{f}'")
        d = first
        while d < end:
            if d >= start:
                put(ins if r["direction"] == "in" else outs, d, num(r["amount"]))
            if f == "once":
                break
            n += 1
            d = first + timedelta(7 * n) if f == "weekly" else add_months(first, step[f] * n)
    for r in load("tax-calendar"):
        if not r["status"].startswith("filed"):
            put(outs, day(r["due_date"]), num(r["amount_estimate"]))
    c, rows = cash_now(), []
    for w in range(13):
        c += ins[w] - outs[w]
        rows.append((start + timedelta(w * 7), ins[w], outs[w], c))
    return rows, dso, dpo


@cmd("forecast13", "13-week cash forecast (--late days, --revenue %, --cost %)")
def c_f13(a):
    rows, dso, dpo = forecast13(1 + a.revenue / 100, a.late, 1 + a.cost / 100)
    floor = assume("min_cash")
    h(f"13-week cash forecast, opening {m(cash_now())}")
    table(["Week", "Starts", "In", "Out", "Net", "Closing", "Flag"],
          [(i, d, m(x), m(y), m(x - y), m(c), "BELOW ZERO" if c < 0 else "below buffer" if c < floor else "")
           for i, (d, x, y, c) in enumerate(rows, 1)])
    lo = min(rows, key=lambda r: r[3])
    print(f"Lowest point: {m(lo[3])} in the week starting {lo[0]}. Minimum buffer: {m(floor)}.\n")
    note(f"new sales follow the last 3 months' average and are collected after {dso:.0f} days; new purchases are paid after {dpo:.0f} days. "
         "Invoices already past their usual payment date are assumed to arrive in week 5. Overdraft is not counted as cash.")


@cmd("liquidity", "Current and quick ratio, and receivables ageing")
def c_liq(a):
    b = {k: num(v) for k, v in load("balance-sheet")[-1].items() if k != "month"}
    od = sum(num(r["balance"]) for r in load("debt") if "overdraft" in r["facility"].lower())
    cl = b["payables"] + b["accruals"] + b["tax_payable"] + od
    quick = b["cash"] + b["receivables"]
    h("Liquidity")
    table(["Measure", "Value"], [("Current ratio", f"{div(quick + b['inventory'] + b['prepaid'], cl):.2f}"), ("Quick ratio", f"{div(quick, cl):.2f}"),
          ("Cash ratio", f"{div(b['cash'], cl):.2f}")])
    note("short-term liabilities include the overdraft; the coming year's term-loan repayments are not included.")
    d, g = asof(), defaultdict(lambda: [0.0] * 5)
    for r in load("receivables"):
        o = (d - day(r["due_date"])).days
        g[r["customer"]][0 if o <= 0 else 1 if o <= 30 else 2 if o <= 60 else 3] += num(r["amount"])
        g[r["customer"]][4] += num(r["amount"])
    rows = sorted(g.items(), key=lambda x: -x[1][4])
    tot = [sum(v[i] for _, v in rows) for i in range(5)]
    table(["Customer", "Not due", "1-30 late", "31-60", "60+", "Total", "Share"],
          [(k, *map(m, v), pc(div(v[4], tot[4]))) for k, v in rows + [("Total", tot)]])


@cmd("working-capital", "DSO, DIO, DPO, cash cycle and cash tied up")
def c_wc(a):
    p = dict(pnl_rows())
    rows = []
    for r in load("balance-sheet"):
        x = p[r["month"]]
        y, mo = map(int, r["month"].split("-"))
        n = (add_months(date(y, mo, 1), 1) - date(y, mo, 1)).days
        s, i, q = div(num(r["receivables"]), x["revenue"]) * n, div(num(r["inventory"]), x["cogs"]) * n, div(num(r["payables"]), x["cogs"]) * n
        rows.append((r["month"], s, i, q, s + i - q, num(r["receivables"]) + num(r["inventory"]) - num(r["payables"])))
    h("Working capital")
    table(["Month", "Days to collect", "Days of stock", "Days to pay", "Cash cycle (days)", "Cash tied up"],
          [(r[0], *(f"{v:.0f}" for v in r[1:5]), m(r[5])) for r in rows])
    x = pnl_rows()[-1][1]
    print(f"Cash freed by improving one day: collect {m(x['revenue'] / 30)}, stock {m(x['cogs'] / 30)}, pay {m(x['cogs'] / 30)}.\n")


# ---------- 2 planning ----------
def variance(act, bud):
    good = {"revenue": 1, "gross_profit": 1, "ebitda": 1, "profit_before_tax": 1, "net_profit": 1}
    for k in ["revenue", "cogs", "gross_profit", *OPEX, "ebitda", "depreciation", "interest", "profit_before_tax", "tax", "net_profit"]:
        v = act[k] - bud[k]
        yield k, act[k], bud[k], v, v * (1 if k in good else -1)


@cmd("variance", "Actual vs budget (--month YYYY-MM, or --ytd)")
def c_var(a):
    p, b = pnl_rows(), dict(pnl_rows("budget"))
    mo = a.month or p[-1][0]
    ms = [x for x, _ in p if x[:4] == mo[:4] and x <= mo] if a.ytd else [mo]
    if mo not in dict(p) or any(x not in b for x in ms):
        raise DataError(f"Need actuals and budget for {mo}")
    act, bud = add([dict(p)[x] for x in ms]), add([b[x] for x in ms])
    h(f"Actual vs budget: {ms[0]}" + (f" to {ms[-1]}" if len(ms) > 1 else ""))
    table(["Line", "Actual", "Budget", "Difference", "%", ""], [(k.replace("_", " "), m(x), m(y), m(v), pc(div(v, abs(y))) if y else "-",
          "good" if g > 0 else "bad" if g < 0 else "") for k, x, y, v, g in variance(act, bud)])
    dr = act["revenue"] - bud["revenue"]
    gb, ga = div(bud["gross_profit"], bud["revenue"]), div(act["gross_profit"], act["revenue"])
    print(f"Gross profit difference split: {m(dr * gb)} from sales volume/price, {m((ga - gb) * act['revenue'])} from margin rate ({pc(gb)} budget, {pc(ga)} actual).\n")


def project(rev, gm, over):
    base = pnl_rows()[-12:]
    last = base[-1][1]
    y, mo = map(int, base[-1][0].split("-"))
    avg = add([x for _, x in base])["revenue"] / len(base)
    out = []
    for i in range(1, 13):
        d = add_months(date(y, mo, 1), i)
        same = dict(base).get(f"{d.year - 1}-{d.month:02d}")
        r = (same["revenue"] if same else avg) * (1 + rev)
        x = {"revenue": r, "cogs": r * (1 - gm), "depreciation": last["depreciation"], "interest": last["interest"], "tax": 0}
        for k in OPEX:
            x[k] = last[k] * (1 + over)
        x = pl({k: str(v) for k, v in x.items()})
        x["tax"] = max(0, x["profit_before_tax"] - assume("tax_free_profit", 0) / 12) * assume("tax_rate_pct") / 100
        x["net_profit"] = x["profit_before_tax"] - x["tax"]
        out.append((f"{d.year}-{d.month:02d}", x))
    return out


def last_gm(n=3):
    t = add([x for _, x in pnl_rows()[-n:]])
    return div(t["gross_profit"], t["revenue"])


@cmd("plan", "Next 12 months P&L and draft budget (--revenue %, --margin points, --cost %)")
def c_plan(a):
    g, i = assume("revenue_growth_pct") + a.revenue, assume("cost_inflation_pct") + a.cost
    gm = last_gm() + a.margin / 100
    rows = project(g / 100, gm, i / 100)
    h("Next 12 months")
    keys = ["revenue", "gross_profit", "opex", "ebitda", "net_profit"]
    t = add([x for _, x in rows])
    table(["Month", "Revenue", "Gross profit", "Overheads", "EBITDA", "Net profit"], [(k, *(m(x[c]) for c in keys)) for k, x in rows + [("Total", t)]])
    base = add([x for _, x in pnl_rows()[-12:]])
    print("Last 12 months: " + ", ".join(f"{c.replace('_', ' ')} {m(base[c])}" for c in keys) + ".\n")
    note(f"sales {g:+.1f}% on the same month last year, gross margin {pc(gm)} (last 3 months plus any change), overheads {i:+.1f}% on the latest month.")


@cmd("forecast", "Full-year outlook: actuals to date plus the remaining months")
def c_fore(a):
    p = pnl_rows()
    yr = p[-1][0][:4]
    act = [(k, x) for k, x in p if k[:4] == yr]
    t = add([x for _, x in p[-3:]])
    left = 12 - int(p[-1][0][5:])
    run = {k: v / 3 for k, v in t.items()}
    fy, bud = add([x for _, x in act] + [run] * left), add([x for k, x in pnl_rows("budget") if k[:4] == yr])
    nb = sum(1 for k, _ in pnl_rows("budget") if k[:4] == yr)
    h(f"{yr} outlook ({len(act)} actual + {left} forecast months)")
    table(["Line", "Actual to date", "Full-year outlook"], [(k.replace("_", " "), m(add([x for _, x in act])[k]), m(fy[k])) for k in ["revenue", "gross_profit", "opex", "ebitda", "net_profit"]])
    print(f"Budget file covers {nb} months of {yr}: revenue {m(bud['revenue'])}, net profit {m(bud['net_profit'])}.\n")
    note("remaining months equal the average of the last 3 months.")


@cmd("scenarios", "Best, base and worst case: profit and lowest cash")
def c_scen(a):
    g, i = assume("revenue_growth_pct"), assume("cost_inflation_pct")
    sets = [("Best", g + 5, 2, i, 5, -7), ("Base", g, 0, i, 0, 0), ("Worst", g - 15, -3, i + 3, -10, 14)]
    h("Scenarios")
    out = []
    for n, r, gm, c, cr, late in sets:
        t = add([x for _, x in project(r / 100, last_gm() + gm / 100, c / 100)])
        w = min(x[3] for x in forecast13(1 + cr / 100, late)[0])
        out.append((n, f"{r:+.0f}%", f"{gm:+d} pts", f"{c:+.0f}%", m(t["revenue"]), m(t["ebitda"]), m(t["net_profit"]), f"{late:+d} days", m(w)))
    table(["Case", "Sales", "Margin", "Overheads", "12m revenue", "12m EBITDA", "12m net profit", "Customer payment", "Lowest cash, 13 weeks"], out)
    note("scenario sizes are set in fin.py (scenarios); the 13-week view uses sales of +5% / 0% / -10%.")


# ---------- 3 pricing ----------
def last_months(n):
    return [k for k, _ in pnl_rows()[-n:]]


@cmd("pricing", "List vs real price, and the volume you can lose (--price %)")
def c_price(a):
    h("Real price by product, last 3 months")
    ch, out = a.price / 100, []
    for k, v in sorted(group(sales(last_months(3)), "product").items(), key=lambda x: -x[1]["net"]):
        net, cost = v["net"] / v["units"], v["cost"] / v["units"]
        be = -ch * net / (net * (1 + ch) - cost) if net * (1 + ch) > cost else None
        out.append((k, f"{v['list'] / v['units']:.2f}", f"{net:.2f}", f"{cost:.2f}", pc(1 - v["net"] / v["list"]), pc(div(net - cost, net)),
                    pc(be) if be is not None else "sells below cost", m(v["net"] * ch * 4)))
    table(["Product", "List", "Real price", "Unit cost", "Given away", "Margin", f"Break-even volume change at {a.price:+.0f}%", "Extra profit a year, same volume"], out)


@cmd("margin", "Gross margin by product, and the cost trend")
def c_margin(a):
    rec, old = group(sales(last_months(3)), "product"), group(sales([k for k, _ in pnl_rows()[:3]]), "product")
    h("Gross margin by product: last 3 months vs first 3 months in the data")
    out = []
    for k, v in sorted(rec.items(), key=lambda x: -x[1]["margin"]):
        o = old.get(k)
        out.append((k, m(v["net"]), m(v["margin"]), pc(div(v["margin"], v["net"])), pc(div(o["margin"], o["net"])) if o else "-",
                    pc(div(v["cost"] / v["units"], o["cost"] / o["units"]) - 1) if o else "-"))
    table(["Product", "Sales", "Gross profit", "Margin now", "Margin before", "Unit cost change"], out)
    table(["Month", "Gross margin"], [(k, pc(div(x["gross_profit"], x["revenue"]))) for k, x in pnl_rows()])


def pvm(old, new):
    """Gross profit change split into volume, mix, price and cost. Adds up exactly when products match."""
    uo, un = sum(v["units"] for v in old.values()), sum(v["units"] for v in new.values())
    avg = sum(v["margin"] for v in old.values()) / uo
    vol, mix, price, cost = (un - uo) * avg, 0, 0, 0
    for k in set(old) | set(new):
        o, n = old.get(k), new.get(k)
        if o and n:
            po, co, pn, cn = o["net"] / o["units"], o["cost"] / o["units"], n["net"] / n["units"], n["cost"] / n["units"]
            mix += (n["units"] - o["units"] * un / uo) * (po - co)
            price += (pn - po) * n["units"]
            cost -= (cn - co) * n["units"]
        elif n:
            mix += n["margin"]
        else:
            mix -= o["margin"] * un / uo
    return vol, mix, price, cost


@cmd("mix", "Why gross profit moved: volume, mix, price, cost")
def c_mix(a):
    ms = [k for k, _ in pnl_rows()]
    o, n = group(sales(ms[:3]), "product"), group(sales(ms[-3:]), "product")
    v = pvm(o, n)
    a0, a1 = (sum(x["margin"] for x in g.values()) for g in (o, n))
    h(f"Gross profit bridge: {ms[0]} to {ms[2]} vs {ms[-3]} to {ms[-1]}")
    table(["Step", "Amount"], [("Before", m(a0)), ("Volume", m(v[0])), ("Product mix", m(v[1])), ("Price, discounts and customer mix", m(v[2])), ("Unit cost", m(v[3])), ("After", m(a1))])
    tu, tn = sum(x["units"] for x in n.values()), sum(x["net"] for x in n.values())
    table(["Product", "Share of units", "Share of sales"], [(k, pc(x["units"] / tu), pc(x["net"] / tn)) for k, x in sorted(n.items(), key=lambda x: -x[1]["net"])])


@cmd("discounts", "Discounts and rebates by customer")
def c_disc(a):
    h("Discounts and rebates, last 12 months")
    g = group(sales(last_months(12)), "customer")
    table(["Customer", "List value", "Discount", "Rebate", "Given away", "Net sales", "Gross margin"],
          [(k, m(v["list"]), m(v["disc"]), m(v["rebate"]), pc(1 - v["net"] / v["list"]), m(v["net"]), pc(div(v["margin"], v["net"])))
           for k, v in sorted(g.items(), key=lambda x: -(x[1]["disc"] + x[1]["rebate"]))])
    t = add(g.values())
    print(f"Total given away: {m(t['disc'] + t['rebate'])}. Each 1 point less is worth {m(t['list'] / 100)} a year.\n")


# ---------- 4 profitability ----------
@cmd("pnl", "P&L by month and last 12 months")
def c_pnl(a):
    p = pnl_rows()
    h("Profit and loss")
    ks = ["revenue", "gross_profit", *OPEX, "ebitda", "profit_before_tax", "net_profit"]
    t = add([x for _, x in p[-12:]])
    q = p[-4:]
    table(["Line", *(k for k, _ in q), "Last 12 months", "% of sales"], [(k.replace("_", " "), *(m(x[k]) for _, x in q), m(t[k]), pc(div(t[k], t["revenue"]))) for k in ks])


def by(key):
    def f(a):
        g = group(sales(last_months(12)), key)
        t = sum(v["net"] for v in g.values())
        h(f"By {key}, last 12 months")
        table([key.title(), "Units", "Net sales", "Share", "Gross profit", "Margin"], [(k, m(v["units"]), m(v["net"]), pc(v["net"] / t), m(v["margin"]), pc(div(v["margin"], v["net"])))
              for k, v in sorted(g.items(), key=lambda x: -x[1]["net"])])
    return f


for _k in ("product", "channel"):
    cmd(_k, f"Sales and gross profit by {_k}")(by(_k))


@cmd("customers", "Customer profit after the cost of serving them")
def c_cust(a):
    g, s = group(sales(last_months(12)), "customer"), {r["customer"]: r for r in load("customer-service")}
    miss = sorted(set(g) - set(s))
    h("Customer profit after cost to serve, last 12 months")
    rows = []
    for k, v in g.items():
        c = service_cost(s[k]) if k in s else 0
        rows.append((k, v["net"], v["margin"], c, v["margin"] - c))
    rows.sort(key=lambda r: -r[4])
    table(["Customer", "Net sales", "Gross profit", "Cost to serve", "Profit after serving", "% of sales"], [(r[0], *map(m, r[1:]), pc(div(r[4], r[1]))) for r in rows])
    if miss:
        print("No service data for: " + ", ".join(miss) + "\n")


@cmd("cost-to-serve", "Orders, delivery, support and returns cost by customer")
def c_cts(a):
    g, rows = group(sales(last_months(12)), "customer"), []
    for r in load("customer-service"):
        o, d, s, t = num(r["orders"]) * assume("cost_per_order"), num(r["deliveries"]) * assume("cost_per_delivery"), num(r["support_hours"]) * assume("cost_per_support_hour"), num(r["returns_value"])
        n = g[r["customer"]]["net"] if r["customer"] in g else 0
        rows.append((r["customer"], o, d, s, t, o + d + s + t, div(o + d + s + t, n), div(n, num(r["orders"]))))
    h("Cost to serve, last 12 months")
    table(["Customer", "Orders", "Delivery", "Support", "Returns", "Total", "% of sales", "Sales per order"], [(r[0], *map(m, r[1:6]), pc(r[6]), m(r[7])) for r in sorted(rows, key=lambda r: -r[6])])


# ---------- 5 close & reporting ----------
@cmd("close", "Month-end close: progress and blockers")
def c_close(a):
    t = load("close-tasks")
    st = {r["task"]: r["status"] for r in t}
    h("Month-end close")
    print(f"{sum(s == 'done' for s in st.values())} of {len(t)} tasks done.\n")
    table(["Day", "Task", "Owner", "Status", "Waiting for"], [(r["workday"], r["task"], r["owner"], r["status"], r["depends_on"] if r["depends_on"] and st.get(r["depends_on"]) != "done" else "") for r in t])


@cmd("kpis", "KPI scorecard: latest month, 3 months earlier, and budget")
def c_kpi(a):
    p, b, bs = pnl_rows(), dict(pnl_rows("budget")), {r["month"]: r for r in load("balance-sheet")}

    def k(mo):
        x, s = dict(p)[mo], bs[mo]
        return [m(x["revenue"]), pc(div(x["gross_profit"], x["revenue"])), pc(div(x["opex"], x["revenue"])), pc(div(x["ebitda"], x["revenue"])), m(x["net_profit"]), m(num(s["cash"])),
                f"{div(num(s['receivables']), x['revenue']) * 30:.0f}", f"{div(num(s['inventory']), x['cogs']) * 30:.0f}"]
    now, then = p[-1][0], p[-4][0]
    x = b.get(now)
    bud = [m(x["revenue"]), pc(div(x["gross_profit"], x["revenue"])), pc(div(x["opex"], x["revenue"])), pc(div(x["ebitda"], x["revenue"])), m(x["net_profit"]), m(assume("min_cash")) + " (buffer)", "-", "-"] if x else ["-"] * 8
    h("KPI scorecard")
    names = ["Revenue", "Gross margin", "Overheads % of sales", "EBITDA margin", "Net profit", "Cash", "Days to collect (30-day basis)", "Days of stock (30-day basis)"]
    table(["KPI", now, then, "Budget"], list(zip(names, k(now), k(then), bud)))


# ---------- 6 controls ----------
@cmd("controls", "Control tests, open issues and risk ranking")
def c_ctl(a):
    h("Controls")
    order = {"fail": 0, "not tested": 1, "pass": 2}
    table(["ID", "Area", "Control", "Key", "Last tested", "Result"], [(r["id"], r["area"], r["control"], r["key"], r["last_tested"] or "never", r["result"]) for r in sorted(load("controls"), key=lambda r: order.get(r["result"], 1))])
    h("Risks, by likelihood x impact")
    table(["ID", "Risk", "Score", "Owner", "Mitigation"], [(r["id"], r["risk"], m(num(r["likelihood_1_5"]) * num(r["impact_1_5"])), r["owner"], r["mitigation"]) for r in sorted(load("risks"), key=lambda r: -num(r["likelihood_1_5"]) * num(r["impact_1_5"]))])
    money = [(x, num(x["loss_if_happens"]) * num(x["likelihood_1_5"]) / 5, num(x["accepted_limit"])) for x in load("risks") if num(x.get("loss_if_happens"))]
    if money:
        h("Risks in money")
        table(["ID", "Loss if it happens", "Weighted loss", "Limit you accept", "Result"], [(x["id"], m(num(x["loss_if_happens"])), m(v), m(l), "ABOVE LIMIT" if v > l else "within limit") for x, v, l in sorted(money, key=lambda t: -t[1])])
        note("weighted loss = loss x likelihood score / 5. This is a rough ranking tool, not a statistical estimate.")
    d = asof()
    h(f"Issues at {d}")
    table(["ID", "Issue", "Severity", "Owner", "Due", "Status", "Days overdue"], [(r["id"], r["issue"], r["severity"], r["owner"], r["due_date"], r["status"], max(0, (d - day(r["due_date"])).days) if r["status"] != "closed" else "") for r in load("issues")])


def red_flags(tx, limit):
    out, seen = [], defaultdict(list)
    pay = [r for r in tx if num(r["amount"]) < 0]
    has_approvers = any((r.get("approved_by") or "").strip() for r in pay)
    for r in pay:
        amt, who = -num(r["amount"]), r.get("counterparty") or r["description"]
        seen[(who, r.get("reference") or r["description"], amt)].append(r)
        if day(r["date"]).weekday() >= 5:
            out.append(("Weekend payment", r))
        if limit * .95 <= amt < limit:
            out.append(("Just under the approval limit", r))
        if amt >= 10000 and amt % 1000 == 0:
            out.append(("Large round amount", r))
        if has_approvers:
            if amt >= limit and not (r["approved_by"] or "").strip():
                out.append(("Above the limit, no approver", r))
            if r["approved_by"] and r["approved_by"] == r.get("entered_by"):
                out.append(("Same person entered and approved", r))
    for rs in seen.values():
        out += [("Possible duplicate", r) for r in rs[1:]]
    return out


@cmd("fraud", "Red flags in payments: duplicates, limits, approvals, weekends")
def c_fraud(a):
    tx = load("transactions")
    f = red_flags(tx, assume("approval_limit"))
    h(f"Payment red flags ({len(tx)} transactions checked)")
    table(["Flag", "Date", "Payee", "Reference", "Amount"], [(n, r["date"], r.get("counterparty") or r["description"], r.get("reference") or "", f"{-num(r['amount']):,.2f}") for n, r in sorted(f, key=lambda x: (x[0], x[1]["date"]))])
    print("A flag is a question to ask, not proof of wrongdoing.\n")


# ---------- 7 tax ----------
@cmd("tax", "Tax estimate, effective rate and deadlines")
def c_tax(a):
    p = pnl_rows()
    yr, rate = p[-1][0][:4], assume("tax_rate_pct") / 100
    t = add([x for k, x in p if k[:4] == yr])
    free = assume("tax_free_profit", 0)
    est = max(0, t["profit_before_tax"] - free) * rate
    h(f"Tax estimate, {yr} to date")
    table(["Measure", "Value"], [("Profit before tax", m(t["profit_before_tax"])), ("Profit taxed at 0%", m(free)), (f"Tax at {pc(rate)} on the rest", m(est)), ("Tax booked in the P&L", m(t["tax"])), ("Booked above / below estimate", m(t["tax"] - est)),
          ("Effective rate booked", pc(div(t["tax"], t["profit_before_tax"])))])
    note("accounting profit is used as taxable profit; no adjustments or allowances are included.")
    d = asof()
    h("Deadlines")
    table(["Tax / filing", "Period", "Due", "Days left", "Estimate", "Status"], [(r["tax"], r["period"], r["due_date"], (day(r["due_date"]) - d).days if not r["status"].startswith("filed") else "", m(num(r["amount_estimate"])), r["status"]) for r in sorted(load("tax-calendar"), key=lambda r: r["due_date"])])


@cmd("transfer-pricing", "Intercompany mark-ups against the benchmark range")
def c_tp(a):
    h("Intercompany charges")
    out = []
    for r in load("intercompany"):
        c, k = num(r["annual_cost_base"]), num(r["annual_charge"])
        mk, lo, hi = div(k, c) - 1, num(r["benchmark_low_pct"]) / 100, num(r["benchmark_high_pct"]) / 100
        out.append((r["from_entity"], r["to_entity"], r["service"], m(c), m(k), pc(mk), f"{pc(lo)} to {pc(hi)}", "below range" if mk < lo - 1e-9 else "above range" if mk > hi + 1e-9 else "in range"))
    table(["From", "To", "Service", "Cost", "Charge", "Mark-up", "Benchmark", "Result"], out)


# ---------- 8 investment ----------
def projects():
    out = []
    for r in load("investments"):
        f = [num(v) for k, v in r.items() if k.startswith("year")]
        out.append((r["project"], r["type"], f, npv(assume("discount_rate_pct") / 100, f), irr(f), payback(f)))
    return out


@cmd("invest", "NPV, IRR, payback and the best set within the capital budget")
def c_inv(a):
    ps = projects()
    h(f"Projects at a {assume('discount_rate_pct'):.0f}% hurdle rate")
    table(["Project", "Type", "Cost", "NPV", "IRR", "Payback (years)", "NPV per 1 invested"], [(p[0], p[1], m(-p[2][0]), m(p[3]), pc(p[4]) if p[4] is not None else "-", f"{p[5]:.1f}" if p[5] is not None else "never", f"{div(p[3], -p[2][0]):.2f}")
          for p in sorted(ps, key=lambda p: -p[3])])
    cap, best = assume("capital_budget"), (0, [], 0)
    if len(ps) > 18:
        raise DataError("The best-set search handles up to 18 projects")
    for mask in range(1 << len(ps)):
        s = [p for i, p in enumerate(ps) if mask >> i & 1]
        c, v = sum(-p[2][0] for p in s), sum(p[3] for p in s)
        if c <= cap and v > best[0]:
            best = (v, [p[0] for p in s], c)
    print(f"Best set within {m(cap)}: {', '.join(best[1]) or 'none'} (cost {m(best[2])}, NPV {m(best[0])}).\n")
    print(f"Cash today is {m(cash_now())}. Check forecast13 before committing any of this.\n")


# ---------- 9 funding ----------
@cmd("debt", "Debt, cover ratios, covenants and refinancing (--rate %, --months n)")
def c_debt(a):
    ds, d = load("debt"), asof()
    t = add([x for _, x in pnl_rows()[-12:]])
    bal, svc = sum(num(r["balance"]) for r in ds), 12 * sum(num(r["monthly_payment"]) for r in ds)
    od = sum(num(r["balance"]) * num(r["rate_pct"]) / 100 for r in ds if not num(r["monthly_payment"]))
    dscr = div(t["ebitda"] - t["tax"], svc + od)
    h("Debt")
    table(["Lender", "Facility", "Balance", "Rate", "Payment / month", "Matures", "Months left"], [(r["lender"], r["facility"], m(num(r["balance"])), r["rate_pct"] + "%", m(num(r["monthly_payment"])), r["maturity"], round((day(r["maturity"]) - d).days / 30.4)) for r in ds])
    cov = max((num(r["min_dscr"]) for r in ds), default=0)
    table(["Measure", "Value"], [("Total debt", m(bal)), ("Net debt", m(bal - cash_now())), ("EBITDA, last 12 months", m(t["ebitda"])), ("Net debt / EBITDA", f"{div(bal - cash_now(), t['ebitda']):.1f}x"),
          ("Debt payments a year", m(svc + od)), ("Debt service cover", f"{dscr:.2f}x"), ("Covenant minimum", f"{cov:.2f}x" if cov else "none"), ("EBITDA can fall by, before a breach", m(t["ebitda"] - t["tax"] - cov * (svc + od)) if cov else "-"), ("Covenant", "-" if not cov else "OK" if dscr >= cov else "BREACH")])
    f = add([x for _, x in project(assume("revenue_growth_pct") / 100, last_gm(), assume("cost_inflation_pct") / 100)])
    fwd = div(f["ebitda"] - f["tax"], svc + od)
    table(["Next 12 months on the current plan", "Value"], [("Planned EBITDA", m(f["ebitda"])), ("Debt service cover", f"{fwd:.2f}x"), ("Covenant", "-" if not cov else "OK" if fwd >= cov else "BREACH EXPECTED"),
          ("EBITDA needed to stay above the minimum", m(cov * (svc + od) + f["tax"]) if cov else "-")])
    r, n = a.rate / 1200, a.months
    pay = bal * r / (1 - (1 + r) ** -n) if r else bal / n
    h(f"Refinance everything at {a.rate}% over {n} months")
    table(["Measure", "Now", "New"], [("Payments a year", m(svc + od), m(pay * 12)), ("Debt service cover", f"{dscr:.2f}x", f"{div(t['ebitda'] - t['tax'], pay * 12):.2f}x")])
    note("the new rate and term are inputs, not a lender's offer. Fees and early-repayment charges are not included. The overdraft counts interest only.")


@cmd("exit", "Illustrative value and what changes it")
def c_exit(a):
    t, x = add([v for _, v in pnl_rows()[-12:]]), assume("exit_multiple")
    nd = sum(num(r["balance"]) for r in load("debt")) - cash_now()
    h("Illustrative company value")
    table(["Multiple of EBITDA", "Company value", "Net debt", "Value to owners"], [(f"{k:.1f}x", m(k * t["ebitda"]), m(nd), m(k * t["ebitda"] - nd)) for k in (x - 1, x, x + 1)])
    g = group(sales(last_months(12)), "customer")
    top = sorted((v["net"] for v in g.values()), reverse=True)
    print(f"Each 10,000 of extra yearly EBITDA adds {m(10000 * x)}. Largest customer {pc(top[0] / sum(top))} of sales, top three {pc(sum(top[:3]) / sum(top))}.\n")
    note("the multiple comes from assumptions.csv. This is not a valuation.")


# ---------- 10 finance operations ----------
@cmd("automation", "Hours, cost and payback of automating each process")
def c_auto(a):
    rate, out = assume("hourly_cost"), []
    for r in load("processes"):
        hrs = num(r["volume_per_month"]) * num(r["minutes_each"]) / 60
        sv = hrs * num(r["automatable_pct"]) / 100
        out.append((r["process"], r["team"], hrs, sv, sv * rate * 12, num(r["one_off_cost"]), div(num(r["one_off_cost"]), sv * rate), num(r["volume_per_month"]) * num(r["error_rate_pct"]) / 100, r["systems"]))
    out.sort(key=lambda r: r[6])
    h("Automation case")
    table(["Process", "Team", "Hours / month", "Hours saved", "Saving / year", "One-off cost", "Payback (months)", "Errors / month", "Systems"], [(r[0], r[1], f"{r[2]:.0f}", f"{r[3]:.0f}", m(r[4]), m(r[5]), f"{r[6]:.1f}", f"{r[7]:.0f}", r[8]) for r in out])
    print(f"Total: {sum(r[3] for r in out):.0f} hours a month. This becomes cash only if hours are really removed or reused.\n")


@cmd("check", "Test that the data files agree with each other")
def c_check(a):
    p, b = pnl_rows(), load("balance-sheet")
    last, res = b[-1], []

    def t(n, x, y, tol=3):
        res.append((n, m(x), m(y), "OK" if abs(x - y) <= tol else "DOES NOT TIE"))
    t("Bank accounts = balance sheet cash", cash_now(), num(last["cash"]))
    t("Invoices owed = balance sheet receivables", sum(num(r["amount"]) for r in load("receivables")), num(last["receivables"]))
    t("Bills owed = balance sheet payables", sum(num(r["amount"]) for r in load("payables")), num(last["payables"]))
    t("Loan list = balance sheet debt", sum(num(r["balance"]) for r in load("debt")), num(last["debt"]))
    A = ["cash", "receivables", "inventory", "prepaid", "fixed_assets"]
    worst = max(b, key=lambda r: abs(2 * sum(num(r[k]) for k in A) - sum(num(v) for k, v in r.items() if k != "month")))
    t(f"Balance sheet balances (worst month {worst['month']})", sum(num(worst[k]) for k in A), sum(num(v) for k, v in worst.items() if k not in A + ["month"]))
    s = sales([k for k, _ in p])
    t("Sales file = P&L revenue", sum(r["net"] for r in s), sum(x["revenue"] for _, x in p), 12)
    t("Sales file = P&L cost of sales", sum(r["cost"] for r in s), sum(x["cogs"] for _, x in p), 12)
    h("Data check")
    table(["Test", "First", "Second", "Result"], res)
    return 0 if all(r[3] == "OK" for r in res) else 2


# ---------- 11 operating finance ----------
@cmd("credit", "Credit limits, overdue invoices, insurance and chase order")
def c_credit(a):
    d, lim, g = asof(), {r["customer"]: r for r in load("customer-credit")}, defaultdict(lambda: [0.0, 0.0, 0])
    for r in load("receivables"):
        v, late, x = num(r["amount"]), (d - day(r["due_date"])).days, g[r["customer"]]
        x[0] += v
        if late > 0:
            x[1] += v
            x[2] = max(x[2], late)
    out = []
    for k, (owed, over, late) in g.items():
        r = lim.get(k, {})
        L = num(r.get("credit_limit"))
        rev = r.get("last_reviewed") or ""
        fl = ["no limit"] if not L else ["over limit"] if owed > L else []
        fl += ["review out of date"] if not rev or (d - day(rev)).days > 365 else []
        fl += ["overdue 60+"] if late > 60 else []
        out.append((k, owed, L, max(0, owed - L) if L else owed, over, late, max(0, owed - num(r.get("insured_limit"))), ", ".join(fl)))
    h(f"Customer credit at {d}")
    table(["Customer", "Owed", "Limit", "Above limit", "Overdue", "Days late", "Not insured", "Flags"], [(r[0], m(r[1]), m(r[2]) if r[2] else "none", m(r[3]), m(r[4]), r[5], m(r[6]), r[7]) for r in sorted(out, key=lambda r: (-r[4], -r[3]))])
    T = sum(r[1] for r in out)
    print(f"Overdue {m(sum(r[4] for r in out))} ({pc(div(sum(r[4] for r in out), T))}). Without credit insurance {m(sum(r[6] for r in out))}.\n")


@cmd("suppliers", "Supplier spend, price rises, dependence and contracts")
def c_supp(a):
    rs, d = load("suppliers"), asof()
    T = sum(num(r["annual_spend"]) for r in rs)
    h("Suppliers")
    out = []
    for r in sorted(rs, key=lambda r: -num(r["annual_spend"])):
        s, p, fl = num(r["annual_spend"]), num(r["price_change_pct"]) / 100, []
        left = (day(r["contract_end"]) - d).days if r["contract_end"] else None
        fl += ["only source"] if r["second_source"] != "y" else []
        fl += ["no contract"] if left is None else ["contract ended"] if left < 0 else [f"contract ends in {left} days"] if left <= 90 else []
        fl += ["never reviewed"] if not r["last_reviewed"] else ["review out of date"] if (d - day(r["last_reviewed"])).days > 365 else []
        out.append((r["supplier"], r["category"], m(s), pc(s / T), pc(p), m(s - s / (1 + p)), r["currency"], ", ".join(fl)))
    table(["Supplier", "Buys", "Spend a year", "Share", "Price rise", "Up to, a year", "Currency", "Flags"], out)
    print(f"Total spend {m(T)}. Each 1% saved is worth {m(T / 100)} a year.\n")
    note("'Up to, a year' is the most the price rise can cost, if it applied to the whole year's spend.")


@cmd("people", "Payroll, planned hires and end-of-service estimate")
def c_people(a):
    rs, x = load("positions"), pnl_rows()
    now = [r for r in rs if r["status"] == "filled"]
    plan = [r for r in rs if r["status"] == "planned"]
    g = defaultdict(lambda: [0, 0.0])
    for r in now:
        g[r["department"]][0] += num(r["headcount"])
        g[r["department"]][1] += num(r["headcount"]) * num(r["monthly_cost_each"])
    T, H = sum(v[1] for v in g.values()), sum(v[0] for v in g.values())
    h("People cost")
    table(["Department", "People", "Cost a month", "Share"], [(k, m(v[0]), m(v[1]), pc(v[1] / T)) for k, v in sorted(g.items(), key=lambda t: -t[1][1])])
    l12 = add([v for _, v in x[-12:]])
    table(["Measure", "Value"], [("People", m(H)), ("Cost a month from the staff list", m(T)), ("Payroll in the latest P&L", m(x[-1][1]["payroll"])), ("Difference", m(T - x[-1][1]["payroll"])),
          ("Sales per person, 12 months", m(l12["revenue"] / H)), ("Payroll as % of sales", pc(l12["payroll"] / l12["revenue"]))])
    if plan:
        h("Planned hires")
        table(["Role", "People", "Start", "Cost a year", "Extra sales needed to pay for it"], [(r["role"], r["headcount"], r["start_month"], m(num(r["headcount"]) * num(r["monthly_cost_each"]) * 12), m(num(r["headcount"]) * num(r["monthly_cost_each"]) * 12 / last_gm())) for r in plan])
    e = 0
    for r in now:
        y, b = num(r["avg_years_service"]), num(r["avg_basic_salary"])
        if y >= 1:
            e += num(r["headcount"]) * min(b / 30 * (21 * min(y, 5) + 30 * max(0, y - 5)), b * 24)
    print(f"End-of-service estimate: {m(e)}.\n")
    note("UAE private-sector formula: 21 days of basic pay a year for 5 years, then 30 days, capped at 2 years' pay, using group averages. It excludes savings-scheme members and pensioned UAE and GCC nationals only if you leave them out of positions.csv.")


@cmd("stock", "Stock days, slow stock, reorder risk and count differences")
def c_stock(a):
    d, slow, out, prov = asof(), assume("slow_stock_days", 180), [], 0
    for r in load("stock"):
        u, c, s = num(r["units"]), num(r["unit_cost"]), num(r["monthly_units_sold"])
        cover = u / s * 30 if s else None
        fl = []
        if cover is None or cover > slow:
            keep = s / 30 * slow
            prov += (u - keep) * c
            fl.append(f"slow: {m((u - keep) * c)} above {slow:.0f} days")
        elif cover < num(r["lead_time_days"]):
            fl.append("may run out before new stock arrives")
        out.append((r["item"], m(u), m(u * c), f"{cover:.0f}" if cover is not None else "no sales", r["lead_time_days"], r["last_sale_date"], m(num(r["count_difference_units"]) * c), ", ".join(fl), u * c))
    h(f"Stock at {d}")
    table(["Item", "Units", "Value", "Days of stock", "Days to restock", "Last sale", "Count difference", "Flags"], [r[:8] for r in sorted(out, key=lambda r: -r[8])])
    T, B = sum(r[8] for r in out), num(load("balance-sheet")[-1]["inventory"])
    print(f"Stock list {m(T)}, balance sheet {m(B)}, difference {m(T - B)}. Slow stock to review for a write-down: {m(prov)}.\n")


@cmd("reconcile", "Balance sheet reconciliations: differences, gaps and reviews")
def c_rec(a):
    b = load("balance-sheet")[-1]
    y, mo = map(int, b["month"].split("-"))
    end = add_months(date(y, mo, 1), 1) - timedelta(1)
    keys, out, done = {k.replace("_", " "): num(v) for k, v in b.items() if k not in ("month", "equity")}, [], set()
    for r in load("reconciliations"):
        k = r["account"].lower()
        done.add(k)
        L, sup = num(r["ledger_balance"]), (r["support_balance"] or "").strip()
        fl = ["no support"] if not sup else []
        fl += ["does not tie"] if sup and abs(L - num(sup)) > 1 else []
        fl += ["ledger differs from balance sheet"] if k in keys and abs(keys[k] - L) > 1 else []
        fl += ["out of date"] if r["prepared_on"] and day(r["prepared_on"]) < end else []
        fl += ["not reviewed"] if not r["reviewed_by"] else []
        out.append((r["account"], m(L), m(num(sup)) if sup else "-", m(L - num(sup)) if sup else "-", r["support_source"], ", ".join(fl) or "OK"))
    out += [(k, m(v), "-", "-", "", "missing") for k, v in keys.items() if k not in done and v]
    h(f"Reconciliations for {b['month']}")
    table(["Account", "Ledger", "Support", "Difference", "Source", "Result"], out)
    print(f"{sum(r[5] == 'OK' for r in out)} of {len(out)} accounts are clean.\n")


# ---------- 12 risk & resilience ----------
@cmd("currency", "Currency and interest-rate exposure and shock test")
def c_fx(a):
    k, out, tot = assume("currency_shock_pct", 10) / 100, [], 0
    for r in load("currency-exposure"):
        x, peg = num(r["rate_to_base"]), r["pegged_to_base"] == "y"
        flow, bal = num(r["net_12m_flow"]) * x, (num(r["receivable"]) - num(r["payable"])) * x
        hit = 0 if peg else -abs((num(r["net_12m_flow"]) + (num(r["hedged_amount"]) if num(r["net_12m_flow"]) < 0 else -num(r["hedged_amount"]))) * x * k)
        tot += hit
        out.append((r["currency"], m(bal), m(flow), m(num(r["hedged_amount"]) * x), "pegged" if peg else m(hit)))
    h("Currency exposure, in your reporting currency")
    table(["Currency", "Owed to us less owed by us", "Net flow, 12 months", "Protected", f"Bad move of {k * 100:.0f}%"], out)
    e = add([v for _, v in pnl_rows()[-12:]])["ebitda"]
    print(f"If every unpegged currency moves the wrong way together: {m(tot)}, or {pc(div(-tot, e))} of last year's EBITDA.\n")
    s = assume("rate_shock_pct", 2)
    bal = sum(num(r["balance"]) for r in load("debt"))
    print(f"If interest rates rise {s:.0f} points on all {m(bal)} of debt: {m(-bal * s / 100)} a year.\n")
    note("net 12-month flow already includes today's balances. A peg can change; it is treated as fixed here. All debt is treated as floating rate: check the loan papers.")


@cmd("resilience", "Insurance gaps, backups and recovery plans")
def c_res(a):
    d = asof()
    h("Insurance")
    table(["Policy", "Insured", "Estimated need", "Gap", "Renewal", "Days left"], [(r["policy"], m(num(r["insured_amount"])), m(num(r["estimated_need"])), m(max(0, num(r["estimated_need"]) - num(r["insured_amount"]))), r["renewal_date"] or "none", (day(r["renewal_date"]) - d).days if r["renewal_date"] else "") for r in sorted(load("insurance"), key=lambda r: num(r["insured_amount"]) - num(r["estimated_need"]))])
    h("Continuity")
    table(["System or process", "Owner", "Longest stop allowed (days)", "Backup", "Restore tested", "Written plan", "Gaps"], [(r["system_or_process"], r["owner"], r["max_days_down"], r["backup"], r["last_restore_test"] or "never", r["plan_written"], sum([r["backup"] != "y", not r["last_restore_test"], r["plan_written"] != "y"])) for r in load("continuity")])


@cmd("screening", "Customer and supplier checks: sanctions, ownership, dates")
def c_screen(a):
    d, out = asof(), []
    for r in load("screening"):
        fl = [r["result"]] if r["result"] != "clear" else []
        fl += ["owner not known"] if r["owner_known"] != "y" else []
        fl += ["check out of date"] if r["last_screened"] and (d - day(r["last_screened"])).days > 365 else []
        fl += [f"{r['country_risk']} country risk"] if r["country_risk"] in ("high", "unknown") else []
        out.append((r["party"], r["type"], r["last_screened"] or "never", ", ".join(fl) or "OK", len(fl)))
    h("Party screening")
    table(["Party", "Type", "Last checked", "Result"], [r[:4] for r in sorted(out, key=lambda r: -r[4])])
    known = {r["party"] for r in load("screening")}
    miss = sorted(({r["customer"] for r in load("receivables")} | {r["supplier"] for r in load("payables")}) - known)
    print("On your ledgers but not in the screening list: " + (", ".join(miss) or "none") + ".\n")


@cmd("vat", "VAT return estimate, checks and deadline")
def c_vat(a):
    rows = load("vat")
    per = max(r["period_end"] for r in rows)
    rows = [r for r in rows if r["period_end"] == per]
    o, i = (sum(num(r["vat_amount"]) for r in rows if r["direction"] == x) for x in ("out", "in"))
    h(f"VAT for the period ending {per}")
    table(["Box", "Line", "Net", "VAT", "Checks"], [(r["box"], f"{r['description']} ({r['direction']})", m(num(r["net_amount"])), m(num(r["vat_amount"])), ", ".join((["VAT does not match the rate"] if abs(num(r["net_amount"]) * num(r["rate_pct"]) / 100 - num(r["vat_amount"])) > 1 else []) + (["no evidence on file"] if r["evidence"] != "y" else []))) for r in rows])
    table(["Measure", "Value"], [("VAT on sales", m(o)), ("VAT on purchases", m(i)), ("To pay" if o >= i else "To reclaim", m(abs(o - i))), ("Due, 28 days after the period", day(per) + timedelta(28))])
    s = sum(num(r["net_amount"]) for r in rows if r["direction"] == "out" and "reverse" not in r["description"].lower())
    y, mo = map(int, per[:7].split("-"))
    ms = [f"{k.year}-{k.month:02d}" for k in (add_months(date(y, mo, 1), -z) for z in range(3))]
    p = dict(pnl_rows())
    if all(k in p for k in ms):
        rv = sum(p[k]["revenue"] for k in ms)
        print(f"Sales in the return {m(s)}, sales in the P&L for the same 3 months {m(rv)}, to explain {m(rv - s)}.\n")
    note("a 3-month VAT period. Some purchase VAT, such as entertainment, may not be recoverable. Your tax agent decides.")


@cmd("emissions", "Greenhouse-gas estimate by source")
def c_em(a):
    rows = [(r, num(r["annual_quantity"]) * num(r["kg_co2e_per_unit"]) / 1000) for r in load("emissions")]
    T = sum(v for _, v in rows)
    h("Emissions, last 12 months")
    table(["Source", "Scope", "Quantity", "Tonnes CO2e", "Share", "Factor from"], [(r["source"], r["scope"], f"{m(num(r['annual_quantity']))} {r['unit']}", f"{v:,.1f}", pc(div(v, T)), r["factor_source"]) for r, v in sorted(rows, key=lambda x: -x[1])])
    print(f"Total {T:,.1f} tonnes, of which scope 1 and 2: {sum(v for r, v in rows if r['scope'] in '12'):,.1f}.\n")


# ---------- 13 assurance & deals ----------
@cmd("audit-ready", "External audit readiness: requests, owners, gaps and score")
def c_audit(a):
    d, g, pts = asof(), defaultdict(lambda: [0, 0.0]), {"ready": 1, "in progress": .5, "not started": 0}
    rows = load("audit-requests")
    for r in rows:
        if r["status"] not in pts:
            raise DataError(f"audit-requests.csv: status '{r['status']}' should be ready, in progress or not started")
        g[r["area"]][0] += 1
        g[r["area"]][1] += pts[r["status"]]
    h("External audit readiness")
    print(f"Document readiness: {pc(sum(v[1] for v in g.values()) / len(rows))} ({sum(r['status'] == 'ready' for r in rows)} of {len(rows)} ready).\n")
    table(["Area", "Documents", "Ready"], [(k, v[0], pc(v[1] / v[0])) for k, v in sorted(g.items(), key=lambda t: t[1][1] / t[1][0])])
    h("Still open, by date")
    table(["ID", "Document", "Owner", "Due", "Days left", "Status"], [(r["id"], r["document"], r["owner"], r["due_date"] or "no date", (day(r["due_date"]) - d).days if r["due_date"] else "", r["status"]) for r in sorted(rows, key=lambda r: r["due_date"]) if r["status"] != "ready"])
    t = add([x for _, x in pnl_rows()[-12:]])
    print(f"Planning materiality guide: 1% of sales is {m(t['revenue'] / 100)}, 5% of profit before tax is {m(max(0, t['profit_before_tax']) * .05)}. The auditor sets the real figure.\n")


@cmd("processes", "End-to-end process and control map with coverage")
def c_proc(a):
    rows, g = load("process-controls"), defaultdict(list)
    tests = {r["id"]: r["result"] for r in load("controls")} if any(r["control_id"] for r in rows) else {}
    ok = ("working", "partial", "not tested", "failing", "missing")
    for r in rows:
        if r["status"] not in ok:
            raise DataError(f"process-controls.csv: status '{r['status']}' should be one of {', '.join(ok)}")
        g[r["process"]].append(r["status"])
    h("Control coverage by process")
    table(["Process", "Steps", "Working", "Partial", "Not tested", "Failing", "Missing"], [(k, len(v), *(v.count(s) for s in ok)) for k, v in sorted(g.items(), key=lambda t: t[1].count("working") / len(t[1]))])
    al = [r["status"] for r in rows]
    print(f"{al.count('working')} of {len(al)} steps have a working control ({pc(al.count('working') / len(al))}).\n")
    h("Steps to fix")
    table(["ID", "Process", "Step", "Risk", "Control needed", "Owner", "Evidence", "Status"], [(r["id"], r["process"], r["step"], r["risk"], r["control"], r["owner"], r["evidence"], r["status"]) for s in ("failing", "missing", "not tested", "partial") for r in rows if r["status"] == s])
    want = {"pass": "working", "fail": "failing", "not tested": "not tested"}
    bad = [r["id"] for r in rows if r["control_id"] and want.get(tests.get(r["control_id"])) != r["status"]]
    print("Map and control tests disagree on: " + (", ".join(bad) or "none") + ".\n")


@cmd("audit-plan", "Internal audit plan ranked by control gaps")
def c_plan2(a):
    w, g = {"failing": 3, "missing": 3, "not tested": 2, "partial": 1, "working": 0}, defaultdict(lambda: [0, 0])
    for r in load("process-controls"):
        if r["status"] not in w:
            raise DataError(f"process-controls.csv: unknown status '{r['status']}'")
        g[r["process"]][0] += w[r["status"]]
        g[r["process"]][1] += 3
    h("Internal audit plan for the next 12 months")
    rk = sorted(g.items(), key=lambda t: (-t[1][0] / t[1][1], -t[1][0]))
    table(["Order", "Process", "Gap score", "Suggested quarter"], [(i, k, pc(v[0] / v[1]), f"Quarter {min(4, (i - 1) * 4 // len(rk) + 1)}") for i, (k, v) in enumerate(rk, 1)])
    note("gap score: failing or missing 3, not tested 2, partial 1, working 0, as a share of the worst possible. Adjust the order for money at stake.")


@cmd("forecast-accuracy", "How close past forecasts were to the result")
def c_acc(a):
    rows, g = [r for r in load("forecast-log") if (r["actual"] or "").strip()], defaultdict(list)
    h("Past forecasts against results")
    for r in rows:
        g[r["measure"]].append((num(r["forecast"]), num(r["actual"])))
    table(["Measure", "Period", "Forecast", "Actual", "Actual minus forecast", "%"], [(r["measure"], r["period"], m(num(r["forecast"])), m(num(r["actual"])), m(num(r["actual"]) - num(r["forecast"])), pc(div(num(r["actual"]) - num(r["forecast"]), num(r["forecast"])))) for r in rows])
    table(["Measure", "Average miss", "Bias"], [(k, pc(sum(abs(y - x) for x, y in v) / sum(abs(x) for x, _ in v)), "too optimistic" if all(y < x for x, y in v) else "too cautious" if all(y > x for x, y in v) else "mixed") for k, v in g.items()])


@cmd("ownership", "Ownership now and after new money (--raise n, --value n)")
def c_own(a):
    rows = [(r["holder"], num(r["shares"])) for r in load("shareholders")]
    T = sum(v for _, v in rows)
    t = add([v for _, v in pnl_rows()[-12:]])
    val = a.value or max(0, t["ebitda"] * assume("exit_multiple") - (sum(num(r["balance"]) for r in load("debt")) - cash_now()))
    if val <= 0:
        raise DataError("The value before new money is zero or less. Give one with --value")
    new = T * a.raise_ / val
    h(f"Ownership if {m(a.raise_)} is raised at a value of {m(val)} before the new money")
    table(["Holder", "Shares", "Now", "After"], [(k, m(v), pc(v / T), pc(v / (T + new))) for k, v in rows] + [("New investor", m(new), "-", pc(new / (T + new)))])
    note("the value uses the illustrative multiple unless you give one. This is not a valuation.")


def main(argv=None):
    global MODE
    ap = argparse.ArgumentParser(description="Finance calculator", epilog="Run 'list' to see all commands.")
    ap.add_argument("command", choices=["list", *COMMANDS])
    ap.add_argument("--data", choices=list(FOLDERS))
    ap.add_argument("--month")
    ap.add_argument("--ytd", action="store_true")
    ap.add_argument("--months", type=int, default=60)
    for k, d in dict(revenue=0, cost=0, margin=0, price=3, rate=7).items():
        ap.add_argument(f"--{k}", type=float, default=d)
    ap.add_argument("--late", type=int, default=0)
    ap.add_argument("--raise", dest="raise_", type=float, default=250000)
    ap.add_argument("--value", type=float, default=0)
    a = ap.parse_args(argv)
    if a.command == "list":
        for k, (_, t) in COMMANDS.items():
            print(f"{k:18}{t}")
        return 0
    f = BD / "ACTIVE-DATA.txt"
    MODE = a.data or (f.read_text().strip().lower() if f.exists() else "sample")
    if MODE not in FOLDERS:
        print(f"business-data/ACTIVE-DATA.txt must say 'sample' or 'real', found '{MODE}'", file=sys.stderr)
        return 1
    try:
        print("**SAMPLE DATA - invented company, not your numbers**\n" if MODE == "sample" else "Data: your files in business-data/finance/\n")
        return COMMANDS[a.command][0](a) or 0
    except DataError as e:
        print(f"CANNOT CALCULATE: {e}", file=sys.stderr)
        return 1
    except (KeyError, ValueError) as e:
        print(f"CANNOT CALCULATE: problem in a data file ({type(e).__name__}: {e}). Check column names, dates (YYYY-MM-DD) and numbers.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.stderr.close()
