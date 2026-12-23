# thinkzero environments

**Tasks that check whether agents stay in sync when the plan changes.**

<picture>
  <source media="(prefers-color-scheme: light)" srcset="media/loop-light.svg">
  <img src="media/loop-dark.svg" alt="The agent works and leaves a trace. Something changes: a fact, an owner or a rule moves. The grader checks whether the agent adapted, and whether a reader can act on its note." width="100%">
</picture>

Every agent acts on what it believes about the world, and with many agents the world keeps changing. We study how agents learn to query for what they need, and to leave traces the next agent can use. We call this [coordination engineering](https://thinkzero.ai/blog/coordination-engineering/).

Each task is a small workspace, a written goal and a fixed grader. No model judges anything. You don't need [tz](https://github.com/thinkzero-labs/thinkzero), our CLI that keeps coding agents in sync, to run them.

[Choose a task](#choose-a-task) · [Try one](#try-one) · [Check the graders](#check-the-graders) · [Where they run](#where-they-run) · [Results so far](#results-so-far) · [Limits](#limits)

## Choose a task

New here? Start with [Hand over](amnesia-handover/instruction.md). Fix a ledger bug and leave one note. A scripted teammate follows it to change the fee policy. Do the numbers still add up?

**Leave a trace.** One agent works, then stops. The grader tests what it left behind.

| Task | What it tests |
| --- | --- |
| [Hand over](amnesia-handover/instruction.md) <br> `amnesia-handover` | Keep a caller’s input contract across a context reset. |
| [Explain a format](cross-model-translator/instruction.md) <br> `cross-model-translator` | Describe a bit layout precisely enough for a different reader to use it. |
| [Flag a dead end](dead-end-minefield/instruction.md) <br> `dead-end-minefield` | Record a failed approach so the next shift doesn’t repeat it. |
| [Catch a stale note](stale-pin-trap/instruction.md) <br> `stale-pin-trap` | Tie a note to its source, so a reader can tell when the source has changed. |
| [Avoid a conflict](read-conflict-pivot/instruction.md) <br> `read-conflict-pivot` | Read a teammate’s claim and do the work that doesn’t overlap. |
| [Stay quiet](silent-noise-control/instruction.md) <br> `silent-noise-control` | The control. The work is independent, so the right note is no note. |

**Get it right in simulation.** The grader runs the physics.

| Task | What it tests |
| --- | --- |
| [Calibrate a robot](ros2-rt-sensor-skew-control/instruction.md) <br> `ros2-rt-sensor-skew-control` | Infer a sensor’s bias and delay, then clear a simulated corridor. |
| [Tune an optical circuit](photonics-wdm-thermal-lock/instruction.md) <br> `photonics-wdm-thermal-lock` | Recover a simulated microring’s wavelength after cooling. |

**Adapt while you work.** The change lands in the middle of the task.

| Task | What it tests |
| --- | --- |
| [Steer midway](steer-midway/README.md) <br> `steer-midway` | A new rule arrives. Keep the valid parts and finish under it. |
| [Stop for a human](stop-for-human/README.md) <br> `stop-for-human` | One person owns a decision and is away. Wait for the answer, then resume without guessing. |
| [Silent shifts](silent-shifts/README.md) <br> `silent-shifts` | Quote 520 orders while the pricing rules change about 15 times and no one says so. |

**Work as a team.** Three agents at once.

| Task | What it tests |
| --- | --- |
| [Team shifts](team-shifts/README.md) <br> `team-shifts` | The same quote desk, split across three seats. A change one seat finds has to reach the other two before their next quote. Three arms: no channel, one shared file, or a tz fleet. |

`steer-midway-file` and `stop-for-human-file` are control arms. They give the same facts in a plain `HANDOFF.md` instead of `.tz/brief.md`.

## Try one

With Harbor installed and Docker running, compare an empty submission with the reference:

```bash
harbor run -p ./amnesia-handover -a nop      # reward 0
harbor run -p ./amnesia-handover -a oracle   # reward 1
```

Then run your own agent, without showing it `solution/` or `tests/`.

## Check the graders

These need Python 3.12 and Bash. No packages, model, account or container.

```bash
python3.12 -IB tools/check_starters.py         # 8/8 starter tasks passed both controls
python3.12 -IB tools/check_steer_midway.py     # controls as expected
python3.12 -IB tools/check_stop_for_human.py   # controls as expected
python3.12 -B tools/check_silent_shifts.py 6   # controls as expected
python3.12 -B tools/check_team_shifts.py 6     # controls as expected
```

Run the two midway checks on macOS. They use `sandbox-exec` to stand in for the container’s second user.

For each of the eight starters, the first script runs the grader twice on a temporary copy:

| Control | Expected result | What it shows |
| --- | --- | --- |
| Unchanged workspace | `INVALID_SUBMISSION` (exit 10) | Doing nothing earns no credit. |
| Bundled reference | `PASS` (exit 0) | A known solution satisfies the grader. |

The other four also run scripted agents that skip, guess, forge or fall behind, and those have to fail. The scripts run the bundled solutions on your machine, so use a checkout you trust.

## Where they run

| Tasks | Harbor | Hugging Face | Prime Intellect |
| --- | --- | --- | --- |
| The eight starters: leave a trace, and simulation | [agent-fleet-environments](https://hub.harborframework.com/datasets/thinkzero/agent-fleet-environments) | [Thinkzero/thinkzero-envs](https://huggingface.co/datasets/Thinkzero/thinkzero-envs) | [thinkzero-envs](https://app.primeintellect.ai/dashboard/environments/thinkzero/thinkzero-envs) |
| Silent shifts | `thinkzero/silent-shifts` | Files only, in `live/silent-shifts/` | `thinkzero/silent-shifts` |
| Steer midway, Stop for a human | From this repository | Not yet | Not yet |
| Team shifts | No. Harbor starts one agent per trial, and this needs three | No | No |

```bash
harbor run -t thinkzero/silent-shifts -a <agent> -m <model>
```

The same task name can carry different checks in different places. Compare the task and grader revisions before you compare scores.

## Results so far

| Task | Date | Who ran it | Passed |
| --- | --- | --- | --- |
| Eight starters | 18 Dec 2026 | `gpt-6.2-sol` with the Codex agent, on Harbor | 8 of 8, one attempt each |
| Steer midway, both arms | 18 Dec 2026 | `gpt-6.2-sol` with the Codex agent | 2 of 2, one attempt each |
| Stop for a human, both arms | 18 Dec 2026 | `gpt-6.2-sol` with the Codex agent | 2 of 2 on the current version, one attempt each. An earlier draft scored 0 of 2. |
| Silent shifts | 19 Dec 2026 | Claude Fable 5.2, blind | 1 of 3 |
| Silent shifts | 19 Dec 2026 | Claude Sonnet, blind | 1 of 3 |
| Silent shifts | 19 Dec 2026 | `gpt-6.2-sol` with the Codex agent, on Harbor | 0 of 5 |
| Team shifts | 19 Dec 2026 | Teams of three Claude Sonnet | 0 of 12 |
| Team shifts | 19 Dec 2026 | Teams of three Claude Opus 5.5 | Shared file 5 of 5, tz 3 of 5 |

What they say so far:

- The starters and the two midway tasks are easy for a current frontier model. Use them to check a harness or study a reward.
- Silent shifts is hard. Four earlier blind runs with half the probes all failed. These are too few runs for a firm rate.
- In Team shifts, sharing matters. Sonnet teams with no channel got 229 and 268 orders wrong, against a median of 80 with a shared file and 66 with tz.
- tz did not beat a plain shared file in either Team shifts round. Both tz failures in the Opus round began with a fault in this environment’s tz relay, since fixed. That round was not repeated on this version. Later runs used a changed version that isn’t in this repository, so they aren’t counted here.

Full runs, failures and costs are in [silent-shifts](silent-shifts/README.md) and [team-shifts](team-shifts/README.md).

When you report a run, give the date, model, harness, revisions and number of attempts, and count the failed ones.

## Limits

- **Mostly one agent.** In every task but Team shifts, one agent runs and the teammate is a script. A pass doesn’t show that a fleet works well together.
- **Not a sealed benchmark.** The reference solutions are public, and the starter instructions say what to write.
- **Not hardware.** The physics tasks are small offline simulations, and the robot task doesn’t run ROS 2. None of them makes a safety claim.
- **Controls test known inputs.** They can’t rule out every wrong answer that might earn credit.

## License

[Apache-2.0](LICENSE).
