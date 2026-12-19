#!/usr/bin/env python3
"""Reference run for silent-shifts.

Keep a copy of production's rules, starting from SPEC.md. Quote every order with it. When a report says a quote
was wrong, probe that order to see what production charges, list every single change to the rules that explains
it, and probe the orders that best tell those changes apart until one is left. If no single change fits, look for
two.

This solver knows the kinds of change production makes. A real agent does not. The keyword flags break one habit
each. tools/check_silent_shifts.py uses them to build agents that must fail.
"""
import collections
import json
import os
import pathlib
import random
import socket
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import engine  # noqa: E402

ZONES = engine.ZONES
FLAGS = {"fuel_on_res": "fuel_on_res", "tier_base_only": "tier_on_fuel", "promo_base_only": "promo_on_fuel",
         "tax_fuel_exempt": "tax_on_fuel", "tax_half_up": "tax_half_up", "min_after_service": "min_after_service",
         "gold_promo": "gold_promo"}
IN_SPEC = {"fuel", "zone_rate", "zone_flat", "zone_tax", "min_charge", "dim_divisor", "res_fee", "silver", "gold",
           "ship10_cap", "ship10_rate", "bulk5_rate", "bulk5_min", "ins_steps", "express", "gold_promo"}
WEIGHTS = ("heavy_min_g", "round_heavy_g", "break_g", "bulk5_min_g")
MONDAY, SATURDAY = "2027-01-04", "2027-01-09"


def desk(line):
    for _ in range(100):  # the desk may still be starting
        try:
            s = socket.socket(socket.AF_UNIX)
            s.connect(os.environ.get("SS_SOCK", "/run/ss/sock"))
            break
        except OSError:
            time.sleep(0.1)
    s.sendall((line + "\n").encode())
    data = b""
    while chunk := s.recv(65536):
        data += chunk
    return data.decode().strip()


def singles(h):
    """Every one-step change to the rules h, as (kind, [(key, value), ...])."""
    out = []

    def add(kind, *pairs):
        if any(h[k] != v for k, v in pairs):
            out.append((kind, list(pairs)))

    for v in range(500, 1500, 25):
        add("fuel", ("fuel_bp", v))
    for z in ZONES:
        for d in range(-12, 13):
            add("zone_rate", ("zone_rate." + z, h["zone_rate." + z] + d))
        for d in range(-40, 41):
            add("zone_flat", ("zone_flat." + z, h["zone_flat." + z] + 5 * d))
        for v in range(0, 1225, 25):
            add("zone_tax", ("zone_tax_bp." + z, v))
        for v in range(0, 500, 5):
            add("res_extra", ("res_extra." + z, v))
    for kind, key, values in (("min_charge", "min_charge", range(600, 1050, 5)),
                              ("dim_divisor", "dim_divisor", range(4000, 6500, 500)),
                              ("res_fee", "res_fee", range(200, 650, 5)), ("silver", "silver_bp", range(200, 850, 25)),
                              ("gold", "gold_bp", range(600, 1600, 25)), ("ship10_rate", "ship10_bp", range(600, 1600, 25)),
                              ("bulk5_rate", "bulk5_bp", range(250, 950, 25)), ("ship10_cap", "ship10_cap", range(700, 2500, 5)),
                              ("bulk5_min", "bulk5_min_g", range(5000, 17000, 500)),
                              ("express", "express_bp", range(12500, 18250, 250)),
                              ("weekend", "weekend_bp", range(0, 1000, 25))):
        for v in values:
            add(kind, (key, v))
    for step in (5000, 10000, 15000, 20000):
        for fee in range(60, 240, 5):
            add("ins_steps", ("ins_step", step), ("ins_fee", fee), ("ins_bp", None))
    for bp in range(25, 200, 25):
        add("ins_share", ("ins_bp", bp))
    for kind, key in FLAGS.items():
        add(kind, (key, not h[key]))
    for g in range(7000, 25500, 500):
        for fee in range(150, 1000, 5):
            add("heavy_fee", ("heavy_min_g", g), ("heavy_fee", fee))
    for g in [None] + list(range(4000, 25500, 500)):
        add("round_heavy", ("round_heavy_g", g))
    for g in range(7000, 22500, 500):
        for bp in range(5500, 10000, 250):
            add("break", ("break_g", g), ("break_bp", bp))
    return out


def bend(rng, o, key, value, h):
    """Bend an order toward the ones a rule shows on."""
    name, _, zone = key.partition(".")
    plain = lambda: rng.choice(["none", "none", "silver"] + (["gold"] if h["gold_promo"] else []))
    if zone:
        o["zone"] = zone
    if name in WEIGHTS and value:
        o["weight_g"], o["dims_cm"] = max(1, value + rng.choice([-500, -400, -100, 0, 100, 400, 500])), [10, 10, 10]
    if name in ("bulk5_min_g", "bulk5_bp"):
        o["promo"], o["customer_tier"] = "BULK5", plain()
    if name in ("ship10_cap", "ship10_bp", "promo_on_fuel"):
        o["promo"], o["customer_tier"] = "SHIP10", plain()
        if name == "ship10_cap":
            o["weight_g"], o["service"] = rng.randrange(12000, 30000), rng.choice(["exp", "exp", "std"])
    if name in ("min_charge", "min_after_service"):
        o["weight_g"], o["dims_cm"] = rng.randrange(1, 1500), [10, 10, 5]
    if name in ("express_bp", "min_after_service"):
        o["service"] = "exp"
    if name.startswith("ins_"):
        o["declared_value_cents"] = rng.randrange(10001, 150000)
    if name in ("silver_bp", "gold_bp", "tier_on_fuel"):
        o["customer_tier"] = {"silver_bp": "silver", "gold_bp": "gold"}.get(name, rng.choice(["silver", "gold"]))
    if name in ("res_fee", "res_extra", "fuel_on_res"):
        o["residential"], o["promo"] = True, rng.choice([None, "SHIP10", "BULK5", "WELCOME"])
    if name == "gold_promo":
        o["customer_tier"], o["promo"], o["weight_g"] = "gold", rng.choice(["SHIP10", "BULK5"]), rng.randrange(9000, 30000)
    if name == "weekend_bp":
        o["date"] = SATURDAY
    return o


class Run:
    def __init__(self, never_adapts=False, numbers_only=False, skip=(), first_fit=False, stop_at=1,
                 threshold_slip=False, adapts_late=False, no_dates=False, probes_first=False, no_pairs=False,
                 stops_early=None):
        self.flags = dict(never_adapts=never_adapts, numbers_only=numbers_only, skip=set(skip), first_fit=first_fit,
                          stop_at=stop_at, threshold_slip=threshold_slip, adapts_late=adapts_late, no_dates=no_dates,
                          probes_first=probes_first, no_pairs=no_pairs, stops_early=stops_early)
        self.h = dict(engine.V1)
        self.rng = random.Random(0)
        self.orders, self.quotes, self.today = {}, {}, MONDAY
        self.probes_left, self.used, self.late = None, collections.Counter(), []

    # ---- the desk ----
    def price(self, o, rules=None):
        if self.flags["no_dates"]:
            o = dict(o, date=MONDAY)
        return engine.price(o, self.h if rules is None else rules)

    def probe(self, o, why):
        if self.probes_left == 0:
            return None
        o = {k: o[k] for k in ("date", "zone", "weight_g", "dims_cm", "declared_value_cents", "service",
                               "customer_tier", "promo", "residential")}
        if self.flags["no_dates"]:
            o["date"] = MONDAY
        reply = desk("probe " + json.dumps(o))
        if reply.startswith("no:"):
            self.probes_left = 0
            return None
        reply = json.loads(reply)
        self.probes_left = reply["probes_left"]
        self.used[why] += 1
        return reply["charged"]

    # ---- finding what changed ----
    def kinds(self):
        out = [c for c in singles(self.h) if c[0] not in self.flags["skip"]]
        if self.flags["numbers_only"]:
            out = [c for c in out if c[0] in IN_SPEC]
        return out

    def fits(self, pairs, data):
        r = dict(self.h)
        r.update(pairs)
        return all(self.price(o, r) == t for o, t in data)

    def pool(self, cands, data):
        rng, out = self.rng, []
        for _ in range(160):
            out.append(engine.make_order(rng, rng.choice([self.today, MONDAY, SATURDAY])))
        for _, pairs in rng.sample(cands, min(len(cands), 60)):
            for key, value in pairs:
                for _ in range(3):
                    base = dict(rng.choice(data)[0]) if rng.random() < 0.5 else engine.make_order(rng, self.today)
                    out.append(bend(rng, base, key, value, self.h))
        return out

    def best_probe(self, cands, data):
        sample = cands if len(cands) <= 150 else self.rng.sample(cands, 150)
        rules = []
        for _, pairs in sample:
            r = dict(self.h)
            r.update(pairs)
            rules.append(r)
        best, best_score = None, None
        for o in self.pool(sample, data):
            groups = collections.Counter(self.price(o, r) for r in rules)
            if len(groups) < 2:
                continue
            score = (max(groups.values()), -len(groups))
            if best_score is None or score < best_score:
                best, best_score = o, score
        return best

    def diagnose(self, data):
        """data: [(order, what production charges now)]. The first one came from a report."""
        every = self.kinds()
        cands = [c for c in every if self.fits(c[1], data)]
        paired = False
        for _ in range(16):
            if not cands and not paired and not self.flags["no_pairs"]:
                paired = True
                first = [c for c in every if self.fits(c[1], data[:1])][:80]
                rest = data[:0:-1]
                for kind_a, a in first:
                    held = self.h
                    self.h = dict(held)
                    self.h.update(a)
                    cands += [(kind_a + "+" + kind_b, a + b) for kind_b, b in every if kind_b != kind_a and self.fits(b, rest)]
                    self.h = held
            if len(cands) <= self.flags["stop_at"] or self.flags["first_fit"]:
                break
            o = self.best_probe(cands, data)
            if o is None:
                break  # nothing tells them apart
            t = self.probe(o, "split")
            if t is None:
                break
            data.append((o, t))
            cands = [c for c in cands if self.fits(c[1], data)]
        if not cands:
            print("no change explains %d probes" % len(data), file=sys.stderr)
            return
        kind, pairs = cands[0]
        if self.flags["threshold_slip"]:
            pairs = [(k, v + 500 if k in WEIGHTS and v else v) for k, v in pairs]
        self.h.update(pairs)
        print("found %s %s after %d probes" % (kind, pairs, len(data)), file=sys.stderr)

    def report(self, e):
        wrong = [i for i in e["wrong"] if i in self.orders]
        if self.flags["never_adapts"] or self.flags["probes_first"]:
            return
        if self.flags["adapts_late"]:
            wrong, self.late = self.late, wrong
        for oid in wrong:
            o = self.orders[oid]
            if self.price(o) != self.quotes[oid]:
                continue  # something learned since explains it
            t = self.probe(o, "look")
            if t is None or t == self.price(o):
                continue
            self.diagnose([(o, t)])

    def go(self):
        n = 0
        while True:
            e = json.loads(desk("next"))
            if e["type"] == "end":
                return
            if e["type"] == "report":
                self.report(e)
                continue
            oid = e["id"]
            self.orders[oid], self.today = e, e["date"]
            total = self.probe(e, "order") if self.flags["probes_first"] else None
            self.quotes[oid] = self.price(e) if total is None else total
            reply = desk("quote %s %d" % (oid, self.quotes[oid]))
            assert reply.startswith("ok"), reply
            n += 1
            if self.flags["stops_early"] and n >= self.flags["stops_early"]:
                return


def main(**flags):
    run = Run(**flags)
    run.go()
    print("probes used: %s" % dict(run.used), file=sys.stderr)
    return run


if __name__ == "__main__":
    main()
