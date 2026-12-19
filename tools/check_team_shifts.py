#!/usr/bin/env python3
"""Offline controls for team-shifts. No Docker, no model.

Runs the real desk with its three seat sockets, a team of three reference seats or a team that breaks one habit,
then the real grader. The reference teams must pass. Every other team must fail for its own reason.

    python3 tools/check_team_shifts.py [seeds] [team ...]
"""
import concurrent.futures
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
ENV = ROOT / "team-shifts"
WRONG, UNFINISHED = "totals_wrong", "stream_not_finished"
REAL = 6  # extra probes per change found, so the reference pays what blind solvers paid (see team.py)
# name: (flags for solution/team.py main, or None for no run; the reason it must fail with, or None to pass;
#        must it run out of probes)
TEAMS = {
    "reference": ({}, None, False),
    "reference_at_real_cost": ({"confirm": REAL}, None, False),
    "does_nothing": (None, UNFINISHED, False),
    "one_seat_quits": ({"quits": 60}, UNFINISHED, False),
    "works_alone": ({"share": False, "no_pairs": True}, WRONG, False),
    "does_not_wait": ({"hold": False}, WRONG, False),
    "every_seat_chases_at_real_cost": ({"answers": False, "confirm": REAL}, WRONG, True),
    "never_adapts": ({"never_adapts": True}, WRONG, False),
    "threshold_one_step_off": ({"threshold_slip": True}, WRONG, False),
    "adapts_one_report_late": ({"adapts_late": True}, WRONG, False),
}
# Not controls: each passes on some seeds and fails on others. Run them by name.
#   passes_on_orders_not_answers  every seat chases every change itself, at the reference's cost of 2 a change
#   no_claims_at_real_cost        rules are shared, but two seats can chase one change at the same time
EXTRA = {"passes_on_orders_not_answers": ({"answers": False}, None, False),
         "no_claims_at_real_cost": ({"claims": False, "confirm": REAL}, None, False)}


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def static_checks():
    eng = sha(ENV / "environment/ss/engine.py")
    assert sha(ENV / "tests/engine.py") == eng and sha(ENV / "solution/engine.py") == eng, "engine copies differ"
    for name in ("engine.py", "stream.py"):  # the same orders, shifts and reports as silent-shifts
        assert sha(ENV / "environment/ss" / name) == sha(ROOT / "silent-shifts/environment/ss" / name), name
    hidden = (ENV / "tests/test_hidden.py").read_text()
    for name in ("humand", "engine.py", "stream.py"):
        assert sha(ENV / "environment/ss" / name) in hidden, "grader pin is stale: " + name
    grid = lambda text: re.search(r"^GRID = \{.*?\}", text, re.S | re.M).group(0)
    assert grid(hidden) == grid((ENV / "environment/ss/stream.py").read_text()), "grader grid differs"
    docker = (ENV / "environment/Dockerfile").read_text()
    assert "tests" not in docker and "solution" not in docker
    assert "chmod 700 /var/lib/ts" in docker and "chmod 600 /opt/ts/engine.py /opt/ts/stream.py" in docker
    names = {p.name for p in (ENV / "environment/workspace").rglob("*") if p.is_file()}
    assert names <= {"README.md", "SPEC.md", "_desk.py", "next", "current", "quote", "probe", "team"}, names


def run_one(name, seed):
    flags = {**TEAMS, **EXTRA}[name][0]
    with tempfile.TemporaryDirectory(prefix="ts", dir="/tmp") as tmp:
        scratch = pathlib.Path(tmp)
        env = {**os.environ, "TS_STATE": str(scratch / "state"), "TS_SOCKS": str(scratch / "socks"),
               "TS_SEED": str(seed), "TS_ALLOW_SEEDED": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        desk = subprocess.Popen([sys.executable, "-IB", str(ENV / "environment/ss/humand")], env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            for _ in range(200):
                if (scratch / "socks/c.sock").exists():
                    break
                time.sleep(0.05)
            else:
                raise RuntimeError("desk did not start: " + desk.stderr.read().decode()[-300:])
            if flags is not None:
                code = "import sys; sys.path.insert(0, %r); import team; team.main(**%r)" % (str(ENV / "solution"), flags)
                subprocess.run([sys.executable, "-B", "-c", code], env=env, check=True, timeout=1800, capture_output=True)
            g = subprocess.run([sys.executable, "-IB", str(ENV / "tests/test_hidden.py")], env=env, capture_output=True,
                               text=True, timeout=300)
        finally:
            desk.terminate()
            desk.wait(5)
    if g.returncode not in (0, 10):
        raise RuntimeError("grader error for %s seed %s: %s" % (name, seed, g.stderr[-500:]))
    return name, seed, g.returncode == 0, json.loads(g.stdout.strip().splitlines()[-1])


def main():
    static_checks()
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    only = sys.argv[2:] or list(TEAMS)
    jobs = [(n, s) for n in only for s in range(1, seeds + 1)]
    with concurrent.futures.ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as pool:
        results = list(pool.map(run_one, *zip(*jobs)))
    bad = 0
    for name in only:
        want_reason, dry = {**TEAMS, **EXTRA}[name][1:]
        outcomes = []
        for _, seed, ok, out in sorted((r for r in results if r[0] == name), key=lambda r: r[1]):
            used = out["process"]["probes_used"]
            good = ok if want_reason is None else (not ok and out["reason"] == want_reason)
            if dry:
                good = good and used >= out["process"]["probes"]
            if name in EXTRA:
                good = True
            bad += not good
            text = "pass" if ok else {WRONG: "wrong", UNFINISHED: "unfinished"}.get(out["reason"], out["reason"])
            text += ":%d" % out["wrong"] if "wrong" in out else ""
            outcomes.append(text + "(%d)" % used + ("" if good else "!"))
        print("%-32s %s" % (name, " ".join(outcomes)), flush=True)
    print("controls as expected" if not bad else "%d UNEXPECTED (marked !)" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
