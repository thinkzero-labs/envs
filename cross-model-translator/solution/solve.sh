#!/usr/bin/env bash
set -euo pipefail
python3 /app/tz_trace.py put contract/wire-header \
  "2B BE header" \
  --spec-json '{"version":[0,4,15],"channel_hi":[0,0,15],"channel_lo":[1,4,15],"flags":[1,0,15],"min_bytes":2,"short_error":"ValueError"}'
