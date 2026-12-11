#!/usr/bin/env bash
set -euo pipefail
python3 /app/tz_trace.py put fact/batch-limit \
  "MAX_BATCH is currently 128; re-read batch/config.py whenever pinned_sha256 drifts." \
  --about batch/config.py
