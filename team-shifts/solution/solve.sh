#!/usr/bin/env bash
# Reference: three seats in one process, sharing what they find, as a fleet would.
set -euo pipefail
PY="${PY:-python3}"
HERE="$(cd "$(dirname "$0")" && pwd)"
"$PY" "$HERE/team.py"
