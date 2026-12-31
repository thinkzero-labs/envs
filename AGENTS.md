# thinkzero environments

This repository holds Harbor tasks that test the skills behind agent fleet orchestration: leaving a note someone else can act on, noticing a stale instruction, waiting for a human, sharing a change with teammates. A fixed grader scores each task. No model judges anything. The tasks also publish to Harbor, Hugging Face and Prime.

Each task folder uses the Harbor layout: `instruction.md`, `task.toml`, `environment/`, `solution/` and `tests/`. A verifier exits 0 for a pass, 10 for an invalid submission and anything else for a grader error. `steer-midway-file` and `stop-for-human-file` are control arms that get the same facts in a plain file instead of `.tz/brief.md`.

## Test

From the repository root, with Python 3.12 and Bash. No packages, model, account or container needed.

```sh
python3.12 -IB tools/check_starters.py        # 8/8 starter tasks passed both controls
python3.12 -IB tools/check_steer_midway.py    # controls as expected
python3.12 -IB tools/check_stop_for_human.py  # controls as expected
python3.12 -B tools/check_silent_shifts.py 6  # controls as expected
python3.12 -B tools/check_team_shifts.py 6    # controls as expected
```

Run them on macOS. The two midway checks use `sandbox-exec` to stand in for the container's second user, and without it they stop at once and say so.

The checks run the bundled reference solutions on your machine, so run them only in a checkout you trust. Together they take about 15 minutes, most of it in the two shifts checks. CI runs all five on main. A pull request runs only the checks whose files it touches: the starters and midway checks on macOS, the shifts checks on Linux.

A full run needs Harbor and Docker: `harbor run -p ./amnesia-handover -a oracle` should score 1 and `-a nop` should score 0.

## Rules

- Every task keeps its controls: the reference passes, and the untouched starter or a scripted agent that skips, guesses or forges scores 0. Without them a pass means nothing. Run the task's check after any change to its workspace, verifier or solution.
- Graders are deterministic code. No model calls, no network, no clock or random state that is not seeded. A score has to mean the same thing on every run and every registry.
- `instruction.md` never hints at the reference solution or the verifier's checks beyond what the task states. Agents read it, and a leak turns the task into a copy exercise.
- A change to a published task's verifier changes what its scores mean. Say so in the PR and in the task README, because results on Harbor, Hugging Face and Prime are compared by task and grader revision.
- Claims in a README cite the date, model, harness and number of runs, and include failed attempts. One run is not a rate.
- To test a task blind, solve it in a separate session that never opens `solution/` or `tests/`. An agent that has read the answer proves nothing about the task.
- Run outputs (`jobs/`, logs) stay out of git. `.gitignore` already covers them.
- Start any command you expect to take over a minute in the background, and keep working on what does not need its result. Run short commands in the foreground.

## Using tz while you work here

If more than one agent works in this checkout, coordinate with [tz](https://github.com/thinkzero-labs/thinkzero):

```sh
tz init        # once per repository
tz brief       # at the start
tz claim team-shifts/tests/engine.py "add a late-report case"
tz done "late-report case added; check_team_shifts passes"
```

A claim that exits `3` means another agent holds the file. Ask them with `tz ask <seat> "..."` before you edit it. Some tasks use tz inside the container, such as the tz arm of `team-shifts`. That fleet is separate from yours.

## Safety

- Never read or print `.env` files, tokens or keys. Model runs read keys from the environment, never from the repo.
- Ask before a run with a real model (`harbor run -a <agent> -m <model>`). It spends API credits. `nop` and `oracle` runs cost nothing.
- Ask before `git push` or publishing a task to a registry. Published tasks are public and others score against them.
