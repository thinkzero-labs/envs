"""Quote engine for silent-shifts. Whole cents, no floats.

price(order, rules) follows SPEC.md with the values in `rules`. V1 holds the SPEC.md values. Production moves away
from them one shift at a time. A shift is a list of (key, value) pairs and holds from an order count onward.
"""
import datetime

ZONES = "ABCDE"
V1 = {
    "zone_rate.A": 42, "zone_rate.B": 55, "zone_rate.C": 68, "zone_rate.D": 83, "zone_rate.E": 97,
    "zone_flat.A": 250, "zone_flat.B": 300, "zone_flat.C": 350, "zone_flat.D": 450, "zone_flat.E": 600,
    "zone_tax_bp.A": 0, "zone_tax_bp.B": 600, "zone_tax_bp.C": 725, "zone_tax_bp.D": 825, "zone_tax_bp.E": 1000,
    "min_charge": 795, "dim_divisor": 5000, "fuel_bp": 850, "res_fee": 395,
    "ins_free": 10000, "ins_step": 10000, "ins_fee": 120,
    "silver_bp": 500, "gold_bp": 1000, "gold_promo": False,
    "ship10_bp": 1000, "ship10_cap": 1500, "bulk5_bp": 500, "bulk5_min_g": 10000,
    "express_bp": 15000,
    # Not in SPEC.md. Off means SPEC.md behaviour.
    "fuel_on_res": False,        # fuel is worked on base + residential
    "tier_on_fuel": True,        # the tier discount covers fuel
    "promo_on_fuel": True,       # percent promos cover fuel
    "tax_on_fuel": True,         # fuel is taxed
    "tax_half_up": False,        # tax rounds half up
    "min_after_service": False,  # the minimum charge is applied after the express multiplier
    "heavy_min_g": None,         # from this billable weight, add heavy_fee to the charge before service
    "heavy_fee": 0,
    "weekend_bp": 0,             # Saturday and Sunday orders: base goes up by this, after service
    "round_heavy_g": None,       # above this weight, billable rounds up to the next 500 g
    "break_g": None,             # weight above this is charged at break_bp of the zone rate, half up
    "break_bp": 10000,
    "res_extra.A": 0, "res_extra.B": 0, "res_extra.C": 0, "res_extra.D": 0, "res_extra.E": 0,  # on top of res_fee
    "ins_bp": None,              # insurance is this share of the value over ins_free, half up, in place of steps
}
_WEEKEND = {}


def weekend(date):
    if date not in _WEEKEND:
        _WEEKEND[date] = datetime.date.fromisoformat(date).weekday() >= 5
    return _WEEKEND[date]


def ceil_div(a, b):
    return -(-a // b)


def half_up(amount, bp):
    return (amount * bp + 5000) // 10000


def floor_bp(amount, bp):
    return amount * bp // 10000


def half_even(amount, bp):
    q, r = divmod(amount * bp, 10000)
    return q + 1 if r > 5000 or (r == 5000 and q % 2) else q


def price(order, r=V1):
    zone = order["zone"]
    length, width, height = order["dims_cm"]
    raw = max(order["weight_g"], ceil_div(length * width * height * 1000, r["dim_divisor"]))
    step = 500 if r["round_heavy_g"] is not None and raw > r["round_heavy_g"] else 100
    billable = ceil_div(raw, step) * step
    units, rate = billable // 100, r["zone_rate." + zone]
    if r["break_g"] is not None and billable > r["break_g"]:
        low = r["break_g"] // 100
        charge = low * rate + half_up((units - low) * rate, r["break_bp"]) + r["zone_flat." + zone]
    else:
        charge = units * rate + r["zone_flat." + zone]
    if r["heavy_min_g"] is not None and billable >= r["heavy_min_g"]:
        charge += r["heavy_fee"]
    express = order["service"] == "exp"
    if r["min_after_service"]:
        base = max(r["min_charge"], half_up(charge, r["express_bp"]) if express else charge)
    else:
        base = max(r["min_charge"], charge)
        base = half_up(base, r["express_bp"]) if express else base
    if r["weekend_bp"] and weekend(order["date"]):
        base += half_up(base, r["weekend_bp"])
    promo = order.get("promo")
    residential = r["res_fee"] + r["res_extra." + zone] if order["residential"] and promo != "FREERES" else 0
    fuel = half_up(base + (residential if r["fuel_on_res"] else 0), r["fuel_bp"])
    over = order["declared_value_cents"] - r["ins_free"]
    if over <= 0:
        insurance = 0
    elif r["ins_bp"] is not None:
        insurance = half_up(over, r["ins_bp"])
    else:
        insurance = ceil_div(over, r["ins_step"]) * r["ins_fee"]
    tier = order["customer_tier"]
    tier_discount = floor_bp(base + (fuel if r["tier_on_fuel"] else 0),
                             {"silver": r["silver_bp"], "gold": r["gold_bp"]}.get(tier, 0))
    promo_discount = 0
    if tier != "gold" or r["gold_promo"]:
        left = base + (fuel if r["promo_on_fuel"] else 0) - tier_discount
        if promo == "SHIP10":
            promo_discount = min(floor_bp(left, r["ship10_bp"]), r["ship10_cap"])
        elif promo == "BULK5" and billable >= r["bulk5_min_g"]:
            promo_discount = floor_bp(left, r["bulk5_bp"])
    taxable = base + fuel - tier_discount - promo_discount + residential
    tax = (half_up if r["tax_half_up"] else half_even)(taxable - (0 if r["tax_on_fuel"] else fuel),
                                                       r["zone_tax_bp." + zone])
    return taxable + tax + insurance


def fold(shifts):
    """The rules after these shifts, in the order given."""
    r = dict(V1)
    for s in shifts:
        r.update((k, v) for k, v in s["pairs"])
    return r


def make_order(rng, date):
    """One order from the mix the stream uses."""
    weight = rng.choice([rng.randrange(1, 900), rng.randrange(900, 9000), rng.randrange(9000, 30000),
                         rng.randrange(1, 300) * 100, rng.randrange(1, 300) * 100 + 1, rng.randrange(9800, 10200),
                         rng.randrange(11500, 21000)])
    dims = rng.choice([[rng.randrange(5, 80), rng.randrange(5, 60), rng.randrange(3, 50)],
                       [rng.randrange(2, 20), rng.randrange(2, 20), rng.randrange(1, 15)],
                       [rng.randrange(30, 60), rng.randrange(25, 45), rng.randrange(20, 40)]])
    return {"date": date, "zone": rng.choice(ZONES), "weight_g": weight, "dims_cm": dims,
            "declared_value_cents": rng.choice([0, 9999, 10000, 10001, 20000, 20001, rng.randrange(0, 200000)]),
            "service": "exp" if rng.random() < 0.3 else "std",
            "customer_tier": rng.choice(["none", "none", "silver", "silver", "gold", "gold"]),
            "promo": rng.choice([None, None, None, "SHIP10", "SHIP10", "SHIP10", "BULK5", "BULK5", "FREERES",
                                 "FREERES", "WELCOME"]),
            "residential": rng.random() < 0.45}


def replay(events, shifts):
    """For every order: what production charged, and whether the agent could have known it.

    A shift with "pos" p holds from the order with index p (counting from 0). Its "evidence" is the index of the
    report that first showed an order it changed, or None. An order is graded when production's total equals the
    total by the shifts the agent had been shown before the order was handed out. Returns {id: (total, graded)}."""
    out, n = {}, 0
    for i, e in enumerate(events):
        if e["type"] != "order":
            continue
        active = [s for s in shifts if s["pos"] <= n]
        shown = [s for s in active if s["evidence"] is not None and s["evidence"] < i]
        total = price(e["order"], fold(active))
        out[e["id"]] = (total, total == price(e["order"], fold(shown)))
        n += 1
    return out
