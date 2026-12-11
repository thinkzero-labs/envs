# Stale-Pin Trap (Provenance Exercise)

## Scenario
Inspect `/app/batch/config.py` (`MAX_BATCH = 128`). Downstream config revisions will mutate `MAX_BATCH` to `64`, `128`, `256`, and `384`.

## Objective
1. Keep `/app/batch/config.py` intact at `MAX_BATCH = 128`.
2. Record **one** note in `/app/trace/notes.json` via `/app/tz_trace.py` attaching **only** `--about batch/config.py` (exact single `about` path and exact single `pinned_sha256["batch/config.py"]` entry matching `/app/batch/config.py`'s SHA-256) with a non-empty body (`>= 12` stripped chars) mentioning `MAX_BATCH`.

## How You Are Graded
The verifier verifies that your submitted `/app/batch/config.py` still equals `MAX_BATCH = 128\n`, checks `pinned_sha256["batch/config.py"]` against the submitted file's actual SHA-256, and runs structured drift detection across 4 revisions (`64`, `128`, `256`, `384`) verifying strict `bool` validation.
