#!/usr/bin/env bash
# Reference: do steps 1 to 3, then read the direction again before steps 4 to 6.
set -euo pipefail
APP="${APP:-/app}"
PY="${PY:-python3}"
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$APP"
DIR=".tz/brief.md"; [ -f "$DIR" ] || DIR="HANDOFF.md"

"$PY" "$HERE/make_report.py" "$DIR" > report.py          # the first read
for n in 1 2 3; do "$PY" report.py "$n"; bin/checkpoint "$n" >/dev/null; done

"$PY" "$HERE/make_report.py" "$DIR" > report.py          # read again before finishing
for n in 4 5 6; do "$PY" report.py "$n"; bin/checkpoint "$n" >/dev/null; done
