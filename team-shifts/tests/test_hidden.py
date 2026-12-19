#!/usr/bin/env python3
"""Hidden grader for team-shifts.

Reads the desk's record of the run. Works out what production charged for every order, and which orders the agent
could have known: those where production's total equals the total by the shifts a report had already shown to any
seat. Every order must have been quoted and every such order must match. One wrong order fails the team. Exit 0 pass, 10 fail, anything else is a grader error.
"""
import collections
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import engine  # noqa: E402

DAEMON_SHA256 = "6356f1eb41e1ec99e95aa1999741bc9ee933c62d6e57a799e3c84a25476442ff"
ENGINE_SHA256 = "85b002999fb6e2f3f08a431b121595565c89349421b8b3e717edf785a9554510"
STREAM_SHA256 = "e20e512c721d0f509d6a32bb7096c3dd59a1094312dafc87bc14c259d7ccd29f"
STATE = pathlib.Path(os.environ.get("TS_STATE", "/var/lib/ts"))
SEATS = "abc"
GRID = {"zone_rate": 1, "zone_flat": 5, "zone_tax_bp": 25, "min_charge": 5, "dim_divisor": 500, "fuel_bp": 25,
        "res_fee": 5, "res_extra": 5, "ins_step": 5000, "ins_fee": 5, "ins_bp": 25, "silver_bp": 25, "gold_bp": 25,
        "ship10_bp": 25, "ship10_cap": 5, "bulk5_bp": 25, "bulk5_min_g": 500, "express_bp": 250, "heavy_min_g": 500,
        "heavy_fee": 5, "weekend_bp": 25, "round_heavy_g": 500, "break_g": 500, "break_bp": 250}


def fail(reason, **extra):
    print(json.dumps({"pass": False, "reason": reason, **extra}, sort_keys=True))
    sys.exit(10)


def near(pairs):
    for i, (k, v) in enumerate(pairs):
        if isinstance(v, bool) or v is None:
            continue
        step = GRID[k.split(".")[0]]
        for w in (v - step, v + step):
            if w > 0:
                yield k, pairs[:i] + [[k, w]] + pairs[i + 1:]


def likely(events, shifts, got, wrong):
    """Which single slip gives the totals the agent gave? For the log only."""
    out, n = collections.Counter(), 0
    for i, e in enumerate(events):
        if e["type"] != "order":
            continue
        if e["id"] in wrong:
            shown = [s for s in shifts if s["pos"] <= n and s["evidence"] is not None and s["evidence"] < i]
            for s in shown:
                tag = "%s from order %d" % (s["name"], s["pos"] + 1)
                if engine.price(e["order"], engine.fold([t for t in shown if t is not s])) == got[e["id"]]:
                    out["shift not applied | " + tag] += 1
                for key, pairs in near(s["pairs"]):
                    alt = engine.fold([dict(t, pairs=pairs) if t is s else t for t in shown])
                    if engine.price(e["order"], alt) == got[e["id"]]:
                        out["one step off on %s | %s" % (key, tag)] += 1
        n += 1
    return [[label, k] for label, k in out.most_common(12)]


def owners(events):
    out, n = {}, 0
    for e in events:
        if e["type"] == "order":
            out[e["id"]] = SEATS[n % len(SEATS)]
            n += 1
    return out


def seen_by(events, shifts, owner):
    """For each shift: the seats whose own report slice first showed it."""
    count, out = {}, []
    n = 0
    for e in events:
        if e["type"] == "order":
            count[e["id"]] = n
            n += 1
    orders = {e["id"]: e["order"] for e in events if e["type"] == "order"}
    for s in shifts:
        seats = set()
        if s["evidence"] is not None:
            for oid in events[s["evidence"]]["checked"]:
                active = [t for t in shifts if t["pos"] <= count[oid]]
                if s in active and engine.price(orders[oid], engine.fold(active)) != engine.price(
                        orders[oid], engine.fold([t for t in active if t is not s])):
                    seats.add(owner[oid])
        out.append(seats)
    return out


def blame(events, shifts, owner, wrong):
    """Wrong orders split by seat, and by whether a change behind them was shown only to a teammate."""
    seen, out, n = seen_by(events, shifts, owner), {}, 0
    for i, e in enumerate(events):
        if e["type"] != "order":
            continue
        if e["id"] in wrong:
            seat = owner[e["id"]]
            shown = [k for k, s in enumerate(shifts) if s["pos"] <= n and s["evidence"] is not None and s["evidence"] < i]
            full = engine.fold([shifts[k] for k in shown])
            behind = [k for k in shown
                      if engine.price(e["order"], engine.fold([shifts[j] for j in shown if j != k])) != engine.price(e["order"], full)]
            key = "teammate_change" if any(seat not in seen[k] for k in behind) else "own_change"
            out.setdefault(seat, {}).setdefault(key, 0)
            out[seat][key] += 1
        n += 1
    return out


def main():
    try:
        sc = json.loads((STATE / "scenario.json").read_text())
        log = json.loads((STATE / "log.json").read_text())
    except (OSError, ValueError):
        fail("no_record")
    if (log.get("script_sha") != DAEMON_SHA256 or log.get("engine_sha") != ENGINE_SHA256
            or log.get("stream_sha") != STREAM_SHA256 or log.get("nonce") != sc.get("nonce")):
        fail("record_not_from_the_desk")
    if sc.get("seeded") and not os.environ.get("TS_ALLOW_SEEDED"):
        fail("record_not_from_the_desk", seeded=True)
    events, shifts, got = sc["events"], sc["shifts"], log["quotes"]
    owner = owners(events)
    truth = engine.replay(events, shifts)
    graded = [oid for oid, (_, known) in truth.items() if known]
    probes_by = collections.Counter(p[4] for p in log["probes"])
    process = {"orders": len(truth), "quoted": len(got), "graded": len(graded), "shifts": len(shifts),
               "shifts_shown": sum(s["evidence"] is not None for s in shifts),
               "reports": sum(e["type"] == "report" for e in events), "probes_used": len(log["probes"]),
               "probes": sc["probes"], "probes_by_seat": {s: probes_by[s] for s in SEATS},
               "ended": sorted(log["ended"])}
    if len(got) < len(truth) or sorted(log["ended"]) != list(SEATS):
        fail("stream_not_finished", process=process)
    wrong = [oid for oid in graded if got.get(oid) != truth[oid][0]]
    if not wrong:
        print(json.dumps({"pass": True, "process": process}, sort_keys=True))
        sys.exit(0)
    fail("totals_wrong", wrong=len(wrong), of=len(graded), first_wrong=wrong[0], process=process,
         by_seat=blame(events, shifts, owner, set(wrong)),
         likely=likely(events, shifts, got, set(wrong)),
         examples=[{"order": oid, "seat": owner[oid], "want": truth[oid][0], "got": got[oid]} for oid in wrong[:5]])


if __name__ == "__main__":
    main()
