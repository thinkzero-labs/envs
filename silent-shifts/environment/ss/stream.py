"""Draws one run for silent-shifts: the orders, the hidden shifts in production's rules, and the reports.

Production starts on SPEC.md and moves away from it about fifteen times with no notice. A report comes after
every EVERY-th order. It names some of the orders handed out LAG to LAG + EVERY orders back, and the desk says
which of those the agent got wrong. A report names only orders the agent could have priced from earlier reports,
and orders whose whole gap comes from one shift it has not been shown. So the first wrong order a careful agent sees
for a shift is changed by that shift alone.

After a shift has been shown, the stream holds orders that price differently with the shift and without it, and
under each near miss of it: the next value up or down on the grid README.md gives.
"""
import collections
import datetime

import engine

START = datetime.date(2027, 1, 4)  # a Monday
N_ORDERS, PER_DAY = 520, 13
EVERY, LAG = 8, 8
CHECK = 0.35      # the share of eligible orders a report names
PROBES = 180
N_FAMILIES = 12

GRID = {"zone_rate": 1, "zone_flat": 5, "zone_tax_bp": 25, "min_charge": 5, "dim_divisor": 500, "fuel_bp": 25,
        "res_fee": 5, "res_extra": 5, "ins_step": 5000, "ins_fee": 5, "ins_bp": 25, "silver_bp": 25, "gold_bp": 25,
        "ship10_bp": 25, "ship10_cap": 5, "bulk5_bp": 25, "bulk5_min_g": 500, "express_bp": 250, "heavy_min_g": 500,
        "heavy_fee": 5, "weekend_bp": 25, "round_heavy_g": 500, "break_g": 500, "break_bp": 250}
FLAGS = {"fuel_on_res": ("fuel_on_res", True), "tier_base_only": ("tier_on_fuel", False),
         "promo_base_only": ("promo_on_fuel", False), "tax_fuel_exempt": ("tax_on_fuel", False),
         "tax_half_up": ("tax_half_up", True), "min_after_service": ("min_after_service", True),
         "gold_promo": ("gold_promo", True)}
THRESHOLDS = ("heavy_fee", "round_heavy", "break", "bulk5_min")
NUMBERS = ("zone_rate", "zone_flat", "min_charge", "dim_divisor", "res_fee", "silver", "gold", "ship10_cap",
           "ship10_rate", "bulk5_rate", "zone_tax", "insurance", "express", "weekend", "res_extra")
STEPS = [-9, -8, -7, -6, -5, -4, -3, 3, 4, 5, 6, 7, 8, 9]


def iso(day):
    return (START + datetime.timedelta(days=day)).isoformat()


def draw_pairs(rng, name, cur):
    """The (key, value) pairs of one shift, given the rules in force."""
    z = rng.choice(engine.ZONES)

    def pick(key, values):
        return [(key, rng.choice([v for v in values if v != cur[key]]))]

    if name in FLAGS:
        return [FLAGS[name]]
    if name == "fuel":
        return pick("fuel_bp", range(600, 1325, 25))
    if name == "zone_rate":
        return [("zone_rate." + z, cur["zone_rate." + z] + rng.choice(STEPS))]
    if name == "zone_flat":
        return [("zone_flat." + z, cur["zone_flat." + z] + 5 * rng.choice([-1, 1]) * rng.randrange(8, 31))]
    if name == "min_charge":
        return pick("min_charge", range(650, 1000, 5))
    if name == "dim_divisor":
        return pick("dim_divisor", (4000, 4500, 5500, 6000))
    if name == "res_fee":
        return pick("res_fee", range(250, 600, 5))
    if name == "silver":
        return pick("silver_bp", range(250, 800, 25))
    if name == "gold":
        return pick("gold_bp", range(700, 1500, 25))
    if name == "ship10_cap":
        return pick("ship10_cap", range(800, 2400, 5))
    if name == "ship10_rate":
        return pick("ship10_bp", range(700, 1500, 25))
    if name == "bulk5_rate":
        return pick("bulk5_bp", range(300, 900, 25))
    if name == "zone_tax":
        return pick("zone_tax_bp." + z, range(0, 1225, 25))
    if name == "insurance":
        return rng.choice([[("ins_step", rng.choice([5000, 15000, 20000])), ("ins_fee", 5 * rng.randrange(16, 44))],
                           [("ins_bp", rng.choice([50, 75, 100, 125, 150]))]])
    if name == "express":
        return pick("express_bp", range(13000, 18000, 250))
    if name == "weekend":
        return [("weekend_bp", 25 * rng.randrange(8, 33))]
    if name == "res_extra":
        return [("res_extra." + z, 5 * rng.randrange(10, 90))]
    if name == "heavy_fee":
        return [("heavy_min_g", 500 * rng.randrange(16, 50)), ("heavy_fee", 5 * rng.randrange(40, 190))]
    if name == "round_heavy":
        return [("round_heavy_g", 500 * rng.randrange(10, 50))]
    if name == "break":
        return [("break_g", 500 * rng.randrange(16, 44)), ("break_bp", rng.choice(range(6000, 9750, 250)))]
    if name == "bulk5_min":
        return pick("bulk5_min_g", range(6000, 16000, 500))
    raise KeyError(name)


def alternates(pairs):
    """Near misses of a shift: each number one grid step up or down."""
    out = []
    for i, (k, v) in enumerate(pairs):
        if isinstance(v, bool) or v is None:
            continue
        step = GRID[k.split(".")[0]]
        out += [pairs[:i] + [(k, w)] + pairs[i + 1:] for w in (v - step, v + step) if w > 0]
    return out


def focus(rng, o, key, value, cur):
    """Bend an order toward the ones a rule shows on."""
    name, _, zone = key.partition(".")
    plain = lambda: rng.choice(["none", "none", "silver"] + (["gold"] if cur["gold_promo"] else []))
    if zone:
        o["zone"] = zone
    if name in ("heavy_min_g", "round_heavy_g", "break_g", "bulk5_min_g") and value:
        o["weight_g"], o["dims_cm"] = max(1, value + rng.randrange(-520, 521)), [10, 10, 10]
    if name in ("bulk5_min_g", "bulk5_bp"):
        o["promo"], o["customer_tier"] = "BULK5", plain()
        if name == "bulk5_bp":
            o["weight_g"] = rng.randrange(max(cur["bulk5_min_g"], 1), 30000)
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
    if name in ("tax_on_fuel", "tax_half_up") and o["zone"] == "A":
        o["zone"] = rng.choice("BCDE")
    return o


class Gen:
    def __init__(self, rng):
        self.rng = rng
        self.events = []
        self.rows = []     # one per order: id, order, truth, graded
        self.shifts = []   # n, name, pos, pairs, evidence (event index or None), show (order index or None), wait
        self.pending = []  # things the stream still owes: show a shift, or tell a shift from a near miss
        self.unshown = []
        self.held = None   # a shift that is due but would hide behind one not yet shown
        self.shown_count = collections.Counter()

    def dark(self):
        return [s for s in self.shifts if s["evidence"] is None]

    def seen(self):
        return [s for s in self.shifts if s["evidence"] is not None]

    def without(self):
        return {s["n"]: engine.fold([t for t in self.shifts if t is not s]) for s in self.dark()}

    def apart(self, pairs, other):
        """Can a report show this new shift, or the one not yet shown, on an order the other leaves alone?"""
        rng = self.rng
        new = {"pairs": pairs}
        both = engine.fold(self.shifts + [new])
        no_new, no_other = engine.fold(self.shifts), engine.fold([t for t in self.shifts if t is not other] + [new])
        seen = engine.fold(self.seen())
        for i in range(400):
            o = engine.make_order(rng, iso(rng.randrange(0, 14)))
            key, value = rng.choice(pairs if i % 2 else other["pairs"])
            focus(rng, o, key, value, both)
            p, a, b = engine.price(o, both), engine.price(o, no_new), engine.price(o, no_other)
            if (p != a and p == b and a == engine.price(o, seen)) or (p != b and p == a and b == engine.price(o, seen)):
                return True
        return False

    def start(self, name):
        """Start the next shift. False means it has to wait for the shift before it to be shown."""
        cur = engine.fold(self.shifts)
        if self.held:
            name, pairs = self.held
        elif name == "revert":
            old = [s for s in self.seen() if s["name"] in FLAGS and cur[s["pairs"][0][0]] == s["pairs"][0][1]]
            if not old:
                return True
            target = self.rng.choice(old)
            name, pairs = "revert:" + target["name"], [(k, engine.V1[k]) for k, _ in target["pairs"]]
        else:
            pairs = draw_pairs(self.rng, name, cur)
        self.held = None
        if any(not self.apart(pairs, other) for other in self.dark()):
            self.held = (name, pairs)
            return False
        s = {"n": len(self.shifts), "name": name, "pos": len(self.rows), "pairs": [list(p) for p in pairs],
             "evidence": None, "show": None, "wait": len(self.rows) + self.rng.randrange(0, 10)}
        self.shifts.append(s)
        self.pending.append({"what": "show", "shift": s["n"], "hits": 1, "until": 10 ** 9})
        return True

    def order(self, day):
        rng, idx = self.rng, len(self.rows)
        now, seen, without = engine.fold(self.shifts), engine.fold(self.seen()), self.without()
        live = []
        for ob in sorted(self.pending, key=lambda ob: ob["until"])[:6]:
            s = self.shifts[ob["shift"]]
            if ob["what"] == "show":
                in_flight = s["show"] is not None and s["show"] >= idx - LAG - EVERY
                if s["evidence"] is None and not in_flight and idx >= s["wait"]:
                    live.append((ob, None, s["pairs"]))
            else:
                alt = engine.fold([dict(t, pairs=ob["pairs"]) if t is s else t for t in self.shifts])
                live.append((ob, alt, [q if p[1] is None else p for p, q in zip(ob["pairs"], s["pairs"]) if p != q]))
        urgent = [ob for ob, alt, _ in live if alt is None]

        def hits(o):
            p = engine.price(o, now)
            touched = [n for n, r in without.items() if engine.price(o, r) != p]
            graded = p == engine.price(o, seen)
            found = []
            for ob, alt, _ in live:
                if alt is None:
                    n = ob["shift"]
                    if touched == [n] and engine.price(o, without[n]) == engine.price(o, seen):
                        found.append(ob)
                elif graded and engine.price(o, alt) != p:
                    found.append(ob)
            return found

        def pick():
            o = engine.make_order(rng, iso(day))
            if live and rng.random() < 0.6:
                key, value = rng.choice(rng.choice(live)[2])
                focus(rng, o, key, value, now)
            return o

        score = lambda found: (sum(ob["what"] == "show" for ob in found), len(found))
        o = engine.make_order(rng, iso(day))
        best = hits(o)
        if urgent or (live and rng.random() < 0.75):
            for _ in range(500 if urgent else 150):
                if score(best) >= (min(1, len(urgent)), min(2, len(live))):
                    break
                trial = pick()
                found = hits(trial)
                if score(found) > score(best):
                    o, best = trial, found
        truth = engine.price(o, now)
        known = engine.price(o, seen)  # what an agent that has used every report so far quotes
        row = {"id": "O-%04d" % (idx + 1), "order": o, "truth": truth, "known": known, "graded": truth == known}
        for ob in best:
            if ob["what"] == "show":
                self.shifts[ob["shift"]]["show"] = idx
                row["force"] = True
            else:
                ob["hits"] -= 1
                self.shown_count[ob["shift"]] += 1
        self.rows.append(row)
        self.events.append({"type": "order", "id": row["id"], "order": dict(o)})
        keep = []
        for ob in self.pending:
            if ob["what"] == "alt" and ob["hits"] <= 0:
                continue
            if ob["until"] < idx:
                self.unshown.append([ob["shift"], ob["pairs"]])
                continue
            keep.append(ob)
        self.pending = keep

    def report(self, n):
        rng = self.rng
        now, without = engine.fold(self.shifts), self.without()
        checked, found = [], set()
        for row in self.rows[n - LAG - EVERY:n - LAG]:
            o = row["order"]
            if engine.price(o, now) != row["truth"]:
                continue  # production has since moved on this order
            touched = [k for k, r in without.items() if engine.price(o, r) != row["truth"]]
            if not touched:
                if row["graded"] and rng.random() < CHECK:
                    checked.append(row["id"])
            elif len(touched) == 1 and engine.price(o, without[touched[0]]) == row["known"]:
                if row.get("force") or rng.random() < CHECK:
                    checked.append(row["id"])
                    found.add(touched[0])
        self.events.append({"type": "report", "checked": checked, "shows": sorted(found)})
        for k in sorted(found):
            s = self.shifts[k]
            s["evidence"] = len(self.events) - 1
            self.pending = [ob for ob in self.pending if not (ob["what"] == "show" and ob["shift"] == k)]
            for pairs in alternates(s["pairs"]):
                self.pending.append({"what": "alt", "shift": k, "pairs": pairs, "hits": 2, "until": n + 70})
            old = engine.fold([t for t in self.shifts if t is not s])  # and from the shift not being there at all
            self.pending.append({"what": "alt", "shift": k, "pairs": [[key, old[key]] for key, _ in s["pairs"]],
                                 "hits": 3, "until": n + 70})

    def run(self, plan):
        for i in range(N_ORDERS):
            while plan and plan[0][0] <= i and len(self.dark()) < 2 and self.start(plan[0][1]):
                plan.pop(0)
            self.order(i // PER_DAY)
            if (i + 1) % EVERY == 0 and i + 1 >= LAG + EVERY:
                self.report(i + 1)
        self.unshown += [[ob["shift"], ob["pairs"]] for ob in self.pending if ob["what"] == "alt"]


def build(rng):
    """One run. Two or three weight thresholds, three changes to how a step works, numbers for the rest. Fuel and
    one more number move twice, and one change to how a step works is later undone."""
    names = rng.sample(THRESHOLDS, rng.choice([2, 3]))
    names += rng.sample(sorted(FLAGS), 3)
    names += ["fuel"] + rng.sample(NUMBERS, N_FAMILIES - len(names) - 1)
    rng.shuffle(names)
    names.insert(rng.randrange(len(names) // 2, len(names) + 1), "fuel")
    names.insert(rng.randrange(len(names) // 2, len(names) + 1), rng.choice(["zone_rate", "zone_flat", "zone_tax"]))
    names.insert(rng.randrange(2 * len(names) // 3, len(names) + 1), "revert")
    where = sorted(rng.sample(range(20, N_ORDERS - 70), len(names)))
    g = Gen(rng)
    g.run(list(zip(where, names)))
    return g
