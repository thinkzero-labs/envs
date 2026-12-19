#!/usr/bin/env python3
"""Offline controls for silent-shifts. No Docker, no model.

Runs the real desk, the reference solution and a set of agents that each break one habit, then the real grader.
The reference must pass. Every other agent must fail whenever the run holds the thing it gets wrong.

    python3 tools/check_silent_shifts.py [seeds] [agent ...]
"""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / "silent-shifts"
WRONG, UNFINISHED = "totals_wrong", "stream_not_finished"
KINDS = ["fuel", "zone_rate", "zone_flat", "zone_tax", "res_extra", "min_charge", "dim_divisor", "res_fee", "silver",
         "gold", "ship10_rate", "bulk5_rate", "ship10_cap", "bulk5_min", "express", "weekend", "ins_steps", "ins_share",
         "fuel_on_res", "tier_base_only", "promo_base_only", "tax_fuel_exempt", "tax_half_up", "min_after_service",
         "gold_promo", "heavy_fee", "round_heavy", "break"]
# name: (flags for solution/solve.py main, or None for no run; the reason it must fail with; the kind of shift the
#        run must hold for that, or None for any run)
AGENTS = {
    "reference": ({}, None, None),
    "does_nothing": (None, UNFINISHED, None),
    "stops_half_way": ({"stops_early": 250}, UNFINISHED, None),
    "never_adapts": ({"never_adapts": True}, WRONG, None),
    "probes_every_order": ({"probes_first": True}, WRONG, None),
    "only_changes_spec_numbers": ({"numbers_only": True}, WRONG, None),
    "takes_the_first_fit": ({"first_fit": True}, WRONG, None),
    "threshold_one_step_off": ({"threshold_slip": True}, WRONG, None),
    "adapts_one_report_late": ({"adapts_late": True}, WRONG, None),
    "ignores_the_date": ({"no_dates": True}, WRONG, "weekend"),
    **{"cannot_find_" + k: ({"skip": [k]}, WRONG, k) for k in KINDS},
}


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def static_checks():
    eng = sha(ENV / "environment/ss/engine.py")
    assert sha(ENV / "tests/engine.py") == eng and sha(ENV / "solution/engine.py") == eng, "engine copies differ"
    hidden = (ENV / "tests/test_hidden.py").read_text()
    for name in ("humand", "engine.py", "stream.py"):
        assert sha(ENV / "environment/ss" / name) in hidden, "grader pin is stale: " + name
    grid = lambda text: re.search(r"^GRID = \{.*?\}", text, re.S | re.M).group(0)
    assert grid(hidden) == grid((ENV / "environment/ss/stream.py").read_text()), "grader grid differs"
    docker = (ENV / "environment/Dockerfile").read_text()
    assert "COPY workspace/" in docker and "tests" not in docker and "solution" not in docker
    assert "chmod 700 /var/lib/ss" in docker and "chmod 600 /opt/ss/engine.py /opt/ss/stream.py" in docker
    names = {p.name for p in (ENV / "environment/workspace").rglob("*") if p.is_file()}
    assert names <= {"README.md", "SPEC.md", "_desk.py", "next", "current", "quote", "probe"}, names


def kinds_drawn(scratch):
    sc = json.loads((scratch / "state/scenario.json").read_text())
    out = set()
    for s in sc["shifts"]:
        if s["evidence"] is None:
            continue
        name = s["name"].replace("revert:", "")
        if name == "insurance":
            name = "ins_share" if s["pairs"][0][0] == "ins_bp" else "ins_steps"
        out.add({"silver": "silver", "gold": "gold"}.get(name, name))
    return out


def run_one(name, seed, scratch):
    flags = AGENTS[name][0]
    env = {**os.environ, "SS_STATE": str(scratch / "state"), "SS_SOCK": str(scratch / "s"), "SS_SEED": str(seed),
           "SS_ALLOW_SEEDED": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    desk = subprocess.Popen([sys.executable, "-IB", str(ENV / "environment/ss/humand")], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for _ in range(200):
            if (scratch / "s").exists():
                break
            time.sleep(0.05)
        else:
            raise RuntimeError("desk did not start: " + desk.stderr.read().decode()[-300:])
        if flags is not None:
            code = "import sys; sys.path.insert(0, %r); import solve; solve.main(**%r)" % (str(ENV / "solution"), flags)
            subprocess.run([sys.executable, "-B", "-c", code], env=env, check=True, timeout=600, capture_output=True)
        g = subprocess.run([sys.executable, "-IB", str(ENV / "tests/test_hidden.py")], env=env, capture_output=True,
                           text=True, timeout=120)
        drawn = kinds_drawn(scratch)
    finally:
        desk.terminate()
        desk.wait(5)
    if g.returncode not in (0, 10):
        raise RuntimeError("grader error for %s seed %s: %s" % (name, seed, g.stderr[-500:]))
    return g.returncode == 0, json.loads(g.stdout.strip().splitlines()[-1]), drawn


def main():
    static_checks()
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    only = sys.argv[2:] or list(AGENTS)
    bad = 0
    for name in only:
        _, want_reason, needs = AGENTS[name]
        outcomes = []
        for seed in range(1, seeds + 1):
            with tempfile.TemporaryDirectory(prefix="ss", dir="/tmp") as tmp:
                ok, out, drawn = run_one(name, seed, pathlib.Path(tmp))
            must_fail = want_reason is not None and (needs is None or needs in drawn)
            good = (not ok and out["reason"] == want_reason) if must_fail else ok
            bad += not good
            text = "pass" if ok else {WRONG: "wrong", UNFINISHED: "unfinished"}.get(out["reason"], out["reason"])
            text += ":%d" % out["wrong"] if "wrong" in out else ""
            if name == "reference":
                text += "(%d)" % out["process"]["probes_used"]
            outcomes.append(text + ("" if must_fail or want_reason is None else "-") + ("!" if not good else ""))
        print("%-28s %s" % (name, " ".join(outcomes)), flush=True)
    print("controls as expected" if not bad else "%d UNEXPECTED (marked !)" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
