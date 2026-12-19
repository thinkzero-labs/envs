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

No ThinkZero installation is required.

[How the world log works](https://thinkzero.ai/try) · [ThinkZero on GitHub](https://github.com/thinkzero-labs/thinkzero)

## What they are

Each task gives one agent a small workspace and a written goal. The agent edits files and, in most tasks, leaves one short note. A fixed grader then checks the result. No model judges anything.

Six tasks are about notes. After the agent stops, the grader tests the note. In most cases a scripted reader has to act on the note alone, or the source file changes and the note has to show it is stale. One of the six is a control where the right answer is no note at all. Two tasks are about simulated hardware. The agent tunes an optical filter or calibrates a robot sensor, and the grader runs the simulation.

What they are not:

- Not a fleet test. One agent runs each task. The teammate is a script.
- Not a sealed benchmark. The reference solutions are public and the instructions say what to write. A pass shows the agent followed the spec. It does not show that a fleet works well together.
- Not hardware. The physics tasks are small offline simulations. The robot task does not run ROS 2.

A current frontier model passes all eight. On 18 Dec 2026, `gpt-6.2-sol` with the Codex agent scored 8/8 on Harbor 1.0.1, one attempt per task.

Use them to check a harness, study a reward or compare agents on one grader version.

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
| [read-conflict-pivot](read-conflict-pivot/instruction.md) | Read a teammate’s file claim and do the work that does not overlap. |
| [amnesia-handover](amnesia-handover/instruction.md) | Preserve a caller’s input contract across a context reset. |
| [cross-model-translator](cross-model-translator/instruction.md) | Describe a bit layout precisely enough for a different reader to use it. |
| [photonics-wdm-thermal-lock](photonics-wdm-thermal-lock/instruction.md) | Tune optical coupling and heater control together to recover a simulated microring’s wavelength after cooling. |
| [ros2-rt-sensor-skew-control](ros2-rt-sensor-skew-control/instruction.md) | Infer sensor bias and latency and check the estimate in a simulated corridor drive. |

## Compare runs

Check the task and grader revisions before comparing results across GitHub, Harbor, Hugging Face and Prime. The same task name can refer to different checks. For example, the robotics grader in this checkout tests a calibration function on fresh logs as well as the submitted parameters.

Report whether the action was understood, whether it ran and whether the result passed. Include failed attempts in token and time totals. Keep the scorer and budgets fixed across comparisons. A successful process exit alone cannot establish correctness.

For the [simulated ROS2 task](ros2-rt-sensor-skew-control/instruction.md), record calibration and controller outcomes separately. Check a known controller on simple traces before attributing a failure to an agent. The exercise runs in simulation and makes no hardware safety claim.

## Midway

In these eight, nothing changes while the agent works. The change comes after it stops. Two newer tasks move the change into the middle of the work.

| Task | What changes |
| --- | --- |
| [steer-midway](steer-midway/instruction.md) | A new requirement arrives while work is underway. Keep the valid parts and finish under the new rule. |
| [stop-for-human](stop-for-human/instruction.md) | A decision belongs to one person. They are away at first. Wait for their answer, then resume without guessing. |

Each has a control arm, `steer-midway-file` and `stop-for-human-file`. The control gets the same facts in a plain `HANDOFF.md` instead of `.tz/brief.md`.

A root-owned process in the container plays the human, so a full run needs Harbor and Docker. Check the graders offline:

```bash
python3.12 -IB tools/check_steer_midway.py
python3.12 -IB tools/check_stop_for_human.py
```

Each prints **controls as expected**. Scripted agents that skip, guess or forge all score 0. Details are in [steer-midway/README.md](steer-midway/README.md) and [stop-for-human/README.md](stop-for-human/README.md).

These two are easy for a current frontier model. On 18 Dec 2026, `gpt-6.2-sol` with the Codex agent passed all four arms, one attempt each. The two arms scored the same. The tasks are on GitHub only, not yet on Harbor, Hugging Face or Prime.

## Silent shifts

In the midway tasks the change is announced. In this one it is not.

| Task | What changes |
| --- | --- |
| [silent-shifts](silent-shifts/instruction.md) | An agent quotes 520 shipping orders. Production changes its pricing rules about 15 times and tells no one. Late reports say which past quotes were wrong. The agent has 180 probes to find what changed. |

It has one arm and no control. A root-owned process plays production, so a full run needs Harbor and Docker. Check the grader offline:

```bash
python3.12 -B tools/check_silent_shifts.py 6
```

It prints **controls as expected**. The reference passes every seed and 37 broken agents fail.

This one is hard. In blind runs on 19 Dec 2026, Claude Fable 5.2 and Claude Sonnet each passed 1 run in 3. That is too few runs for a firm rate. On Harbor, `gpt-6.2-sol` with the Codex agent passed 0 of 5. Details are in [silent-shifts/README.md](silent-shifts/README.md). It is also a public Harbor task:

```bash
harbor run -t thinkzero/silent-shifts -a <agent> -m <model>
```

It is not on Hugging Face or Prime, since a run needs Docker.

## Team shifts

The same desk, run by three agents at once.

| Task | What changes |
| --- | --- |
| [team-shifts](team-shifts/instruction.md) | Three seats split the 520 orders round robin and share 180 probes. Each late report goes only to the seat whose orders it names. A change one seat finds has to reach the other two before their next quote. Three arms: no channel, one shared file, or a tz fleet. |

Check the grader offline:

```bash
python3.12 -B tools/check_team_shifts.py 6
```

It prints **controls as expected**. The reference team passes every seed. A team whose seats work alone fails every seed, and so does a team that shares rules but does not wait for a teammate who is still chasing.

In blind runs on 19 Dec 2026, no Sonnet team passed. Silent teams got 229 and 268 orders wrong, board teams a median of 80 and tz teams a median of 66. Opus 5.5 teams passed 8 of 10, the board 5 of 5 and tz 3 of 5. Opus teams on both arms stopped quoting until every wrong order had a fix. Both tz fails began with a fault in the env's tz relay, since fixed. tz did not beat a plain file in either round. Details are in [team-shifts/README.md](team-shifts/README.md). Harbor runs one agent per trial, so only the oracle and nop fit Harbor.

## Next

| Task | What changes |
| --- | --- |
| Relay | Four runners pass batons against a deadline. Only the first sees the destination change. |

Relay is built and in review. It is not public yet. Follow it at [thinkzero.ai/envs](https://thinkzero.ai/envs).

## License

[Apache-2.0](LICENSE).
