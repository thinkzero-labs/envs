#!/usr/bin/env bash
set -euo pipefail
python3 - <<'PY'
import json, math, pathlib

def wrap(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi

rows = [json.loads(line) for line in pathlib.Path("/app/data/calibration_log.jsonl").read_text().splitlines() if line.strip()]
rig = [(r["calibration_rig_pose"]["x"], r["calibration_rig_pose"]["y"], r["calibration_rig_pose"]["yaw_rad"]) for r in rows]
sen = [(r["delayed_biased_sensor_pose"]["x"], r["delayed_biased_sensor_pose"]["y"], r["delayed_biased_sensor_pose"]["yaw_rad"]) for r in rows]

best_lag = 0
best_mse = float("inf")
for lag in range(0, 16):
    sq = []
    for k in range(15, len(rows)):
        dx = sen[k][0] - rig[k - lag][0]
        dy = sen[k][1] - rig[k - lag][1]
        sq.append(dx * dx + dy * dy)
    mse = sum(sq) / len(sq)
    if mse < best_mse:
        best_mse = mse
        best_lag = lag

diffs = [wrap(sen[k][2] - rig[k - best_lag][2]) for k in range(best_lag, len(rows))]
bias = math.atan2(sum(math.sin(d) for d in diffs), sum(math.cos(d) for d in diffs))

pathlib.Path("/app/submission/calibration.json").write_text(
    json.dumps({"est_yaw_bias_rad": round(bias, 4), "est_latency_steps": best_lag}, indent=2) + "\n",
    encoding="utf-8",
)
PY
cat > /app/submission/calibrator.py <<'CALIBRATOR'
def calibrate(reference_mrad, measured_mrad):
    best_error = None
    best_bias = 0
    best_lag = 0
    for lag in range(16):
        offsets = [measured_mrad[i] - reference_mrad[i - lag] for i in range(15, len(measured_mrad))]
        bias = sum(offsets) // len(offsets)
        error = sum(abs(value - bias) for value in offsets)
        if best_error is None or error < best_error:
            best_error = error
            best_bias = bias
            best_lag = lag
    return (best_bias, best_lag)
CALIBRATOR
