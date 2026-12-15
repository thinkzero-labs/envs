# ThinkZero environments

**What changes when agents share context?**

Eight exercises test the skills behind agent fleet orchestration. Can an agent recognize an outdated instruction, preserve a useful decision or leave enough evidence for someone else to continue?

```mermaid
flowchart LR
  A[Work on a task] --> B[Record what matters]
  B --> C[The situation changes]
  C --> D[Check the outcome]
```

## Start with the ledger

Fix a ledger bug. Leave one note. A simulated teammate follows it to change the fee policy. Will the numbers still add up?

[Open the exercise](amnesia-handover/instruction.md) · [Browse all eight](https://thinkzero.ai/envs)

Each starter runs with one agent and deterministic checks. Some tasks simulate a teammate through a fixed policy. They also cover sensor calibration, optical tuning and data formats. No ThinkZero installation is required.

[How the world log works](https://thinkzero.ai/try) · [ThinkZero on GitHub](https://github.com/thinkzero-labs/thinkzero)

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

Run the same ledger exercise in a container to check its reward file.

With Harbor installed and Docker running, compare an empty submission with the reference from this checkout.

```bash
harbor run -p ./amnesia-handover -a nop
harbor run -p ./amnesia-handover -a oracle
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
| [ros2-rt-sensor-skew-control](ros2-rt-sensor-skew-control/instruction.md) | Infer sensor bias and latency and check the estimate in a simulated corridor drive. |

## Compare runs

Check the task and grader revisions before comparing results across GitHub, Harbor, Hugging Face and Prime. The same task name can refer to different checks. For example, the robotics grader in this checkout tests a calibration function on fresh logs as well as the submitted parameters.

Report whether the action was understood, whether it ran and whether the result passed. Include failed attempts in token and time totals. Keep the scorer and budgets fixed across comparisons. A successful process exit alone cannot establish correctness.

For the [simulated ROS2 task](ros2-rt-sensor-skew-control/instruction.md), record calibration and controller outcomes separately. Check a known controller on simple traces before attributing a failure to an agent. The exercise runs in simulation and makes no hardware safety claim.

## License

[Apache-2.0](LICENSE).
