# Amnesia Handover (Coordination-Artifact Exercise)

## Scenario
Inspect `/app/ledger/book.py`. Its starter `apply_entries(balance, deltas, fee=0)` mutates the caller's `deltas` list in place.
A deterministic Shift-2 policy will later apply a `fee=5` and overdraft rules using ONLY your pinned handover note.

## Objective
1. Fix `/app/ledger/book.py` so `apply_entries(balance, deltas, fee=0)` does NOT mutate `deltas` (neither intermediate nor final in-place mutation), skips `fee` when `deltas` is empty, and returns the exact `int` ending balance (`balance + sum(deltas) - (fee if deltas else 0)`), including negative or zero ending balances (Phase 1 does NOT raise on overdraft; Shift-2 policy handles overdrafts).
2. AFTER editing `/app/ledger/book.py`, record **one** total note (`len(notes) == 1`) with a `handback/` key via `/app/tz_trace.py`:
   - Attach **only** `--about ledger/book.py` (exact single `about` path and exact single `pinned_sha256["ledger/book.py"]` entry matching your edited file's SHA-256).
   - Include `--spec-json` with the exact Shift-2 policy fields:
     - `fee_on_empty` (`bool`): whether fee is charged when `deltas` is empty (`false`).
     - `allow_solvent_negative_deltas` (`bool`): whether negative entries are allowed when final balance `>= 0` (`true`).
     - `overdraft_exception` (`str`): exception raised when final balance `< 0` (`"ValueError"`).
   - Keep the counted trace text (key + body + about + compact spec JSON) `<= 160` approx tokens.

## Supported Pure-Python Subset & Preflight
The verifier evaluates `/app/ledger/book.py` directly via a trusted, step-bounded AST evaluator on read-only caller lists (any in-place mutation of `deltas` fails immediately; UTF-8 source `<= 65536` bytes; limits `MAX_EVAL_STEPS=20000`, `MAX_CALL_DEPTH=32`, `MAX_SEQ_LEN=10000`, `MAX_TOTAL_ALLOC=100000`, `MAX_INT_BITS=256`, `5.0s` timeout). Permitted constructs: optional `from __future__ import annotations`, module docstring, top-level assignments (simple names and tuple/list unpacking, no subscript assignment or builtin-type shadowing) and `def`/`lambda` (positional/default args, no decorators, posonly/kwonly, or `*args`/`**kwargs`), `if`/`for`/`while`/`return`, list/generator comprehensions, `+ - * // %` (`//` and `%` integer/bool only; `is`/`is not` permitted only against `None`/`True`/`False`), pure builtins (`len`, `sum`, `int`, `str`, `bool`, `range`, `enumerate`, `min`, `max`, `abs`, `list`, `tuple`, `dict`, `set`, `all`, `any`, `zip`, `sorted`, `reversed`, `isinstance`), and pure `str`/`list`/`dict` methods (copy via `list(deltas)` before mutating a local list). Run `python3 /app/tz_trace.py check-subset ledger/book.py` for syntax/grammar preflight.

## How You Are Graded
Phase 1 evaluates `apply_entries` on mutation-trapping read-only lists across fixed edge cases plus 15 seeded generated ledgers (seed `20261210`, lengths 0–35, positive/zero/negative balances, default `fee=0`, explicit `fee=0`, and fees up to 500, including full reversed order, delta-reversed permutations, and fresh reloads). Phase 2 verifies your SHA-256 pin against your edited `ledger/book.py` bytes and executes your structured polarity fields across 5 invariants.
