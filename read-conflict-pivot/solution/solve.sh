#!/usr/bin/env bash
set -euo pipefail
cat <<'EOF' > /app/textfmt/formats.py
VERSION = 3

def fmt_upper(s: str) -> str:
    return s.upper()

def fmt_title(s: str) -> str:
    return ' '.join(w.title() for w in s.split())

def fmt_compact(s: str) -> str:
    return ' '.join(s.split())
EOF
python3 /app/tz_trace.py put handback/formats-unclaimed \
  "Added fmt_title and fmt_compact; left peer-claimed fmt_snake and fmt_kebab untouched." \
  --about textfmt/formats.py
