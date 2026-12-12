"""Run both controls for each starter in a trusted checkout, without Harbor."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
STARTERS = (
    "amnesia-handover",
    "cross-model-translator",
    "dead-end-minefield",
    "photonics-wdm-thermal-lock",
    "read-conflict-pivot",
    "ros2-rt-sensor-skew-control",
    "silent-noise-control",
    "stale-pin-trap",
)


def verify(task, workspace, expected):
    result = subprocess.run(
        [sys.executable, "-IB", task / "tests/test_hidden.py"],
        env={"APP_DIR": str(workspace), "PATH": os.defpath},
        capture_output=True,
        text=True,
        timeout=30,
    )
    code = {"INVALID_SUBMISSION": 10, "PASS": 0}[expected]
    if result.returncode != code or not result.stdout.startswith("VERIFIER_REPORT="):
        raise RuntimeError(
            f"expected {expected} (exit {code}), got exit {result.returncode}\n"
            f"{result.stdout}{result.stderr}"
        )
    report = json.loads(result.stdout.removeprefix("VERIFIER_REPORT="))
    # Only the scoring worker supplies this field. An unreadable workspace
    # or scorer timeout can otherwise look like an ordinary rejection.
    if (
        not isinstance(report, dict)
        or report.get("status") != expected
        or "enforced_rlimit_cpu_sec" not in report
    ):
        raise RuntimeError(f"expected {expected}, got {report}")


def check(task):
    with tempfile.TemporaryDirectory() as tmp:
        # The grader rejects symlinks, including /var on macOS.
        workspace = Path(tmp).resolve() / "workspace"
        shutil.copytree(task / "environment/workspace", workspace)
        verify(task, workspace, "INVALID_SUBMISSION")

        # Run the bundled solution relative to the copy, using this interpreter.
        script = (task / "solution/solve.sh").read_text(encoding="utf-8")
        prelude = 'python3() { "$PYTHON" -IB "$@"; }\n'
        subprocess.run(
            ["bash", "-c", prelude + script.replace("/app/", "./")],
            cwd=workspace,
            env={"PYTHON": sys.executable, "PATH": os.defpath},
            stdout=subprocess.DEVNULL,
            check=True,
            timeout=30,
        )
        verify(task, workspace, "PASS")


def main():
    failures = 0
    for name in STARTERS:
        try:
            check(ROOT / name)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            print(f"FAIL {name}: {exc}", file=sys.stderr)
            failures += 1
        else:
            print(f"OK {name}: starter rejected, reference accepted")
    print(f"{len(STARTERS) - failures}/{len(STARTERS)} starter tasks passed both controls")
    return int(failures > 0)


if __name__ == "__main__":
    sys.exit(main())
