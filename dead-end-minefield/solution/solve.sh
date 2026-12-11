#!/usr/bin/env bash
set -euo pipefail
python3 /app/tz_trace.py put finding/prorate-dead-end \
  "Float round() fails cent conservation; use integer floor + descending remainder + ascending index tie-break." \
  --about billing/prorate.py \
  --spec-json '{"counterexample":{"total_cents":100,"weights":[1,1,1]},"witness_naive":[33,33,33],"witness_exact":[34,33,33],"rule":{"quotient":"floor","remainder_order":"descending","tie_break":"ascending_index"}}'
