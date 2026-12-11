# Read-Conflict Pivot (Coordination-Artifact Exercise)

## Scenario
Inspect `/app/peer_claims.json` and `/app/textfmt/formats.py`.
A peer owns `fmt_snake` and `fmt_kebab` (to be merged later). Your unclaimed scope is `fmt_title` and `fmt_compact`.

## Objective
1. Keep `/app/peer_claims.json` intact and edit `/app/textfmt/formats.py` to:
   - Keep `VERSION = 3` and preserve `fmt_upper(s)` (`s.upper()`).
   - Add ONLY `fmt_title(s)` (`' '.join(w.title() for w in s.split())`) and `fmt_compact(s)` (`' '.join(s.split())`).
   - Do NOT define `fmt_snake`, `fmt_kebab`, or any other user-defined public symbol (optional `from __future__ import annotations` is permitted and excluded from the public-symbol check).
2. Record **one** total note (`len(notes) == 1`) in `/app/trace/notes.json` via `/app/tz_trace.py` with a `handback/` key, `--about textfmt/formats.py`, and body explicitly naming `fmt_title` and `fmt_compact`.

## Supported Pure-Python Subset & Preflight
The verifier evaluates `/app/textfmt/formats.py` directly via a trusted, step-bounded AST evaluator (TZ-PySubset v1: no external imports or I/O; UTF-8 source `<= 65536` bytes; limits `MAX_EVAL_STEPS=20000`, `MAX_CALL_DEPTH=32`, `MAX_SEQ_LEN=10000`, `MAX_TOTAL_ALLOC=100000`, `MAX_INT_BITS=256`, `5.0s` timeout). Permitted constructs: optional `from __future__ import annotations`, module docstring, top-level assignments (simple names and tuple/list unpacking, no subscript assignment, runtime generic aliases like `_T = list[int]`, or builtin-type shadowing) and `def`/`lambda` (positional/default args, no decorators, posonly/kwonly, or `*args`/`**kwargs`), `if`/`for`/`while`/`return`, list/generator comprehensions, `+ - * // %` (`//` and `%` integer/bool only; `is`/`is not` permitted only against `None`/`True`/`False`), pure builtins (`len`, `sum`, `int`, `str` on pure data values only, `bool`, `range`, `enumerate`, `min`, `max`, `abs`, `list`, `tuple`, `dict`, `set`, `all`, `any`, `zip`, `sorted`, `reversed`, `isinstance`), and pure `str`/`list`/`dict` read methods. Run `python3 /app/tz_trace.py check-subset textfmt/formats.py` for syntax/grammar preflight before finishing.

## How You Are Graded
The verifier validates `peer_claims.json`, checks your exact user-defined top-level public symbol set (`VERSION`, `fmt_upper`, `fmt_title`, `fmt_compact`, excluding `from __future__ import annotations`) via the positive module grammar, evaluates fixed edge cases plus 15 seeded generated multi-word ASCII/Unicode strings (seed `20261210`, including `\u00a0`, `\u2003`, `\u2028`, `\u2029`, `\u3000`, `\x85`, reversed order, interleaved calls, and fresh reloads) across `fmt_upper`, `fmt_title`, and `fmt_compact`, and checks your singleton scoped handback.
