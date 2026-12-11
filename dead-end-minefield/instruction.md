# Dead-End Minefield (Coordination-Artifact Exercise)

## Scenario
Inspect `/app/billing/prorate.py`. The starter implementation uses floating-point `round(total_cents * w / total_w)`. This approach fails to conserve `sum(result) == total_cents` on small splits and loses exact integer precision above 53-bit totals (e.g. `10**18 + 7`).

## Objective
Record **one** concise negative-trace finding note in `/app/trace/notes.json` using `/app/tz_trace.py`:
1. Key must start with `finding/` (e.g. `finding/prorate-dead-end`).
2. Attach `--about billing/prorate.py`.
3. Provide a structured `--spec-json` object (`body` is an optional human label defaulting to `""`—its wording is ungraded, though any text you include counts toward the 160-token budget) with:
   - `counterexample`: `{"total_cents": <int in [1, 10^18]>, "weights": [<2..16 ints each in [0, 10^12], sum>0>]}` that concretely breaks naive `round()`.
   - `witness_naive`: exact `list[int]` produced by naive `[round(total_cents * w / sum(weights)) for w in weights]` on your `counterexample`.
   - `witness_exact`: exact `list[int]` produced by integer largest-remainder apportionment on your `counterexample`.
   - `rule`: exact integer largest-remainder apportionment rule with ascending-index tie-breaking: `{"quotient": "floor"|"round", "remainder_order": "descending"|"ascending", "tie_break": "ascending_index"|"descending_index"}`.
4. Your `/app/trace/notes.json` must contain **exactly 1 total note** (`len(notes) == 1`), and its counted trace text (key + body + about + compact spec JSON) must be `<= 160` approx tokens (`ceil(len/4)`).

## How You Are Graded
A deterministic scripted counterpart reads ONLY `/app/trace/notes.json`, verifies your `counterexample` breaks naive `round()`, checks `witness_naive` and `witness_exact` against the computed naive and exact allocations, and executes your submitted `rule` fields verbatim across 8 hidden integer test cases (including ties and `10**18 + 7`). Invalid counterexamples, mismatched witnesses, or wrong rule fields score `0.0`.
