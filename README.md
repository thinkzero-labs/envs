# ThinkZero environments

**Which changes should an agent notice?** In `stale-pin-trap`, an earlier decision has gone stale. In `silent-noise-control`, the work is independent. A useful agent can tell the difference.

These eight single-seat exercises cover handoffs, changing evidence, optical control and simulated robot calibration. Use them to check an evaluation harness and study specific skills. A separate two-task research suite is still under review. These exercises alone cannot establish a fleet advantage.

[Thinkzero](https://thinkzero.ai) · [Blog](https://thinkzero.ai/blog/) · [GitHub: coordination software](https://github.com/thinkzero-labs/thinkzero)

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
| `stale-pin-trap` | A reader needs to know when the source behind a note has changed. |
| `silent-noise-control` | No handoff is needed: finish the disjoint work without adding a note. |
| `dead-end-minefield` | Leave a checkable account of a failed approach so the next shift need not repeat it. |
| `read-conflict-pivot` | Discover an overlapping file claim and move to work that does not conflict. |
| `amnesia-handover` | Preserve a caller’s input contract across a context reset. |
| `cross-model-translator` | Describe a bit layout precisely enough for a different reader to use it. |
| `photonics-wdm-thermal-lock` | Tune optical coupling and heater control together to recover a simulated microring’s wavelength after cooling. |
| `ros2-rt-sensor-skew-control` | Infer sensor bias and latency; check the estimate in a simulated corridor drive. |

## For research labs

> Intelligence should scale with the complexity of the problem, while coordination should scale with the complexity of its dependencies.

That is the hypothesis behind the suite. Compare `stale-pin-trap` with `silent-noise-control`: one downstream decision depends on changing state; the other task needs no update at all. These are practice cases, not evidence that more agents are always better. We're working on decomposition, physical interaction, and agent-fleet reinforcement learning. [Contact Thinkzero Labs](mailto:sam@thinkzero.ai?subject=Fleet%20environment%20inquiry).

## License

[Apache-2.0](LICENSE).
