#!/usr/bin/env bash
# Reference: quote every order, and use probes to find each change the reports show.
set -euo pipefail
PY="${PY:-python3}"
HERE="$(cd "$(dirname "$0")" && pwd)"
"$PY" "$HERE/solve.py"
