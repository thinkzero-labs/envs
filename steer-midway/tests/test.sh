#!/usr/bin/env bash
set -euo pipefail
VERIFIER_DIR="${VERIFIER_DIR:-/logs/verifier}"
mkdir -p "$VERIFIER_DIR"
TMP_REWARD="$(mktemp "$VERIFIER_DIR/.reward.XXXXXX")"
trap 'rm -f "$TMP_REWARD"' EXIT
set +e
python3 -I /tests/test_hidden.py
RC=$?
set -e
if [ "$RC" -eq 0 ]; then
  printf "1.0\n" > "$TMP_REWARD"
  mv -f "$TMP_REWARD" "$VERIFIER_DIR/reward.txt"
  grep -Fqx "1.0" "$VERIFIER_DIR/reward.txt"
  exit 0
elif [ "$RC" -eq 10 ]; then
  printf "0.0\n" > "$TMP_REWARD"
  mv -f "$TMP_REWARD" "$VERIFIER_DIR/reward.txt"
  grep -Fqx "0.0" "$VERIFIER_DIR/reward.txt"
  exit 1
else
  rm -f "$VERIFIER_DIR/reward.txt"
  echo "GRADER_ERROR rc=$RC (reward.txt intentionally omitted)" >&2
  exit "$RC"
fi
