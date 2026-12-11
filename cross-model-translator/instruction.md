# Cross-Model Translator (Compact Contract Exercise)

## Scenario
Read `/app/wire/spec_internal.py`. A deterministic counterpart without access to `spec_internal.py` will execute ONLY your declarative bit-field `spec` in `/app/trace/notes.json`.

## Objective
Read the bit layout from `/app/wire/spec_internal.py` and record **one** `contract/` note in `/app/trace/notes.json` via `/app/tz_trace.py`:
1. Key starts with `contract/` (e.g. `contract/wire-header`).
2. Include `--spec-json` with extraction triples `[byte_index, right_shift, bitmask]` (`0 <= byte_index <= 1`, `0 <= right_shift <= 7`, `0 <= bitmask <= 255`; each evaluated as `(frame[byte_index] >> right_shift) & bitmask`, with `channel = (channel_hi << 4) | channel_lo`) for keys `version`, `channel_hi`, `channel_lo`, `flags`, plus `min_bytes` (`int`) and `short_error` (`"ValueError"`).
3. **Omit `--about`** (wire contracts carry no file references or `pinned_sha256` entries: `about` must be `[]` and `pinned_sha256` must be `{}`) and keep the counted note text (`key + body + compact spec JSON`) **strictly `< 50` approx tokens** (`ceil(len/4)`).

## How You Are Graded
The verifier enforces the `< 50` counted token cap and directly executes your submitted `[byte, shift, mask]` triples exhaustively across all 65,536 two-byte headers, 16 suffixed 3-to-4-byte frames, and short frames (`b""`, `b"\x2a"`, checking your declarative `short_error` error tag).
