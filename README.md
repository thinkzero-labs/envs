# ThinkZero environments

**Can the next agent pick up the work?**

Start with a handoff. A second shift needs to change the fee policy in a ledger. It gets your note, not your conversation. Can it make the change without breaking the caller’s code?

1. [Leave a usable handoff](amnesia-handover/instruction.md). Preserve a caller’s inputs across a shift change.
2. [Check a changed input](stale-pin-trap/instruction.md). Decide which earlier conclusion needs another look.
3. [Know when to stay quiet](silent-noise-control/instruction.md). Finish independent work without sending a needless update.

The eight starters are single-agent exercises with deterministic checks. A later shift can be simulated by a fixed policy. Use these tasks to test specific skills before comparing live teams. For comparable results record the repository revision, model, limits and grader version.

[ThinkZero](https://thinkzero.ai) · [Get started](https://thinkzero.ai/docs/dev-docs.html) · [Fleet tools on GitHub](https://github.com/thinkzero-labs/thinkzero)

## Check all eight tasks offline

From the repository root on macOS or Linux, use Python 3.12 and Bash. No packages, model, account or container are required.

```bash
python3.12 -IB tools/check_starters.py
```

Expect **8/8 starter tasks passed both controls**. For each task, the script copies the workspace to a temporary directory and runs the task’s own Python verifier twice.

| Control | Expected result | What it checks |
| --- | --- | --- |
| Unchanged workspace | `INVALID_SUBMISSION` (exit 10) | Leaving the starter as supplied earns no credit. |
| Bundled reference solution | `PASS` (exit 0) | A known solution satisfies the verifier. |

Run this only in a trusted checkout. The script runs the bundled solution on your host, replacing `/app/` with `./` in memory so it works in the copy. It exits nonzero on a failed control, grader error or timeout. Passing both controls checks these two inputs only. It cannot rule out other incorrect answers getting credit or establish how well an agent performs.

## Check one task in Harbor

Use this second check to exercise the container and reward file as well.

With Harbor installed and Docker running, compare an empty submission with the reference from this checkout.

```bash
harbor run -p ./stale-pin-trap -a nop
harbor run -p ./stale-pin-trap -a oracle
```

Expect reward **0** for `nop` and **1** for `oracle`. Then open the instructions and try your own agent without the reference solution.

## Choose a task

| Task | Dependency being tested |
| --- | --- |
| [stale-pin-trap](stale-pin-trap/instruction.md) | A reader needs to know when the source behind a note has changed. |
| [silent-noise-control](silent-noise-control/instruction.md) | No handoff is needed: finish the disjoint work without adding a note. |
| [dead-end-minefield](dead-end-minefield/instruction.md) | Leave a checkable account of a failed approach so the next shift need not repeat it. |
| [read-conflict-pivot](read-conflict-pivot/instruction.md) | Discover an overlapping file claim and move to work that does not conflict. |
| [amnesia-handover](amnesia-handover/instruction.md) | Preserve a caller’s input contract across a context reset. |
| [cross-model-translator](cross-model-translator/instruction.md) | Describe a bit layout precisely enough for a different reader to use it. |
| [photonics-wdm-thermal-lock](photonics-wdm-thermal-lock/instruction.md) | Tune optical coupling and heater control together to recover a simulated microring’s wavelength after cooling. |
| [ros2-rt-sensor-skew-control](ros2-rt-sensor-skew-control/instruction.md) | Infer sensor bias and latency; check the estimate in a simulated corridor drive. |

## Compare runs

Report whether the action was understood, whether it ran and whether the result passed. Include failed attempts in token and time totals. Keep the scorer and budgets fixed across comparisons. A successful process exit alone cannot establish correctness.

For the [simulated ROS2 task](ros2-rt-sensor-skew-control/instruction.md), record calibration and controller outcomes separately. Check a known controller on simple traces before attributing a failure to an agent. The exercise runs in simulation and makes no hardware safety claim.

## License

[Apache-2.0](LICENSE).
