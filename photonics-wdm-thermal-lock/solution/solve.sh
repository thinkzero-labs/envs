#!/usr/bin/env bash
set -euo pipefail
cat <<'EOF' > /app/submission/design.json
{
  "kappa": 0.28,
  "heater_ff_k": 12.0,
  "kp": 28.0,
  "ki": 18.0,
  "kd": 1.5
}
EOF
