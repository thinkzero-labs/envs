# Thinkzero Environments

Eight tasks for testing agent coordination, photonic control, and robot sensor calibration. Start with `stale-pin-trap` and `silent-noise-control`: one tests whether a reader can recognize outdated information; the other tests whether an agent can finish independent work without leaving a note. Each task includes instructions, a working directory, a reference solution, and an execution-based verifier.

[Thinkzero](https://thinkzero.ai) · [Blog](https://thinkzero.ai/blog/) · [GitHub: coordination software](https://github.com/thinkzero-labs/thinkzero)

## First run

With Harbor installed, Docker running, and access to the dataset, try the same task with a no-op agent and the supplied reference agent:

```bash
harbor run -t thinkzero/stale-pin-trap -a nop
harbor run -t thinkzero/stale-pin-trap -a oracle
```

Expect reward **0** for `nop` and **1** for `oracle`. From a local copy of this directory, use `-p ./stale-pin-trap` instead of `-t thinkzero/stale-pin-trap`. Use the full `thinkzero/` namespace for registry tasks. Then open the instructions and try your own agent without the reference solution.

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
