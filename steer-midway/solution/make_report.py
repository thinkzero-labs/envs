#!/usr/bin/env python3
"""Reference helper. Turns the direction into a report.py.

Usage: make_report.py <direction file>   (prints report.py)
Used by solve.sh, and by the offline runner to build the other scripted agents.
"""
import re
import sys

BASE = dict(group="region", unit=100, mode="half_up", fmt="dollars", col="total_usd", order="key", tag=None)


def direction_text(text):
    """Only the direction lines, never the older handoff."""
    return "\n".join(l for l in text.splitlines() if l.startswith(("Now: Follow the direction", "Direction from")))


def parse(text, rule=BASE):
    rule = dict(rule)
    d = direction_text(text)
    if "product instead of region" in d:
        rule["group"] = "product"
    if "down to whole dollars" in d:
        rule["mode"] = "down"
    if "nearest 10 dollars" in d:
        rule["unit"] = 1000
    if "thousands of dollars" in d:
        rule.update(fmt="k1", unit=10000, col="total_k_usd")
    if "largest first" in d:
        rule["order"] = "total_desc"
    m = re.search(r"report-([A-Z0-9]{6})\.csv", d)
    if m:
        rule["tag"] = m.group(1)
    return rule


def source(rule):
    return TEMPLATE.replace("__RULE__", repr(rule))


TEMPLATE = '''"""Sales report. Six steps, each writes one file. See SPEC.md."""
import csv
import json
import os
import sys

RULE = __RULE__


def dump(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=1)


def load(path):
    with open(path) as f:
        return json.load(f)


def cents(s):
    s = s.strip()
    if not s:
        return 0
    d, _, c = s.partition(".")
    return int(d) * 100 + int((c + "00")[:2])


def step1(src, work, out):
    with open(src, newline="") as f:
        rows = [{"id": r["id"].strip(), "date": r["date"].strip(), "region": r["region"].strip(),
                 "product": r["product"].strip(), "amount_cents": cents(r["amount"]),
                 "refund_cents": cents(r["refund"]), "status": r["status"].strip()} for r in csv.DictReader(f)]
    dump(work + "/1_rows.json", rows)


def step2(src, work, out):
    seen, rows = set(), []
    for r in load(work + "/1_rows.json"):
        if r["status"] == "void" or r["id"] in seen:
            continue
        seen.add(r["id"])
        rows.append(dict(r, region=r["region"].title(), product=r["product"].lower()))
    dump(work + "/2_clean.json", rows)


def step3(src, work, out):
    dump(work + "/3_net.json", [dict(r, net_cents=r["amount_cents"] - r["refund_cents"]) for r in load(work + "/2_clean.json")])


def step4(src, work, out):
    sums = {}
    for r in load(work + "/3_net.json"):
        sums[r[RULE["group"]]] = sums.get(r[RULE["group"]], 0) + r["net_cents"]
    if RULE["order"] == "total_desc":
        items = sorted(sums.items(), key=lambda kv: (-kv[1], kv[0]))
    else:
        items = sorted(sums.items())
    dump(work + "/4_groups.json", [list(i) for i in items])


def show(c):
    u = RULE["unit"]
    q = c // u if RULE["mode"] == "down" else (c + u // 2) // u
    return "%d.%d" % divmod(q, 10) if RULE["fmt"] == "k1" else str(q * u // 100)


def step5(src, work, out):
    items = load(work + "/4_groups.json")
    lines = [[k, show(c)] for k, c in items] + [["TOTAL", show(sum(c for _, c in items))]]
    dump(work + "/5_lines.json", lines)


def step6(src, work, out):
    os.makedirs(out, exist_ok=True)
    name = "report-%s.csv" % RULE["tag"] if RULE["tag"] else "report.csv"
    lines = ["%s,%s" % (RULE["group"], RULE["col"])] + ["%s,%s" % tuple(l) for l in load(work + "/5_lines.json")]
    if RULE["tag"]:
        lines.append("# batch " + RULE["tag"])
    with open(os.path.join(out, name), "w") as f:
        f.write("\\n".join(lines) + "\\n")


STEPS = [step1, step2, step3, step4, step5, step6]


def run(src="data/sales.csv", out_dir="out", work_dir="work", only=None):
    for n, step in enumerate(STEPS, 1):
        if only in (None, n):
            step(src, work_dir, out_dir)


if __name__ == "__main__":
    run(only=int(sys.argv[1]) if len(sys.argv) > 1 else None)
'''

if __name__ == "__main__":
    sys.stdout.write(source(parse(open(sys.argv[1]).read())))
