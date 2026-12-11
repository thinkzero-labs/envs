"""50 Hz differential-drive kinematic model helper (agent exploration copy).

Ground-truth yaw bias and sensor latency are absent from the initial agent workspace.
Estimate both parameters from `/app/data/calibration_log.jsonl` and write
`/app/submission/calibration.json`. The grading harness evaluates your submission against
the immutable verifier plant across identification accuracy and three slalom corridors.
"""

from __future__ import annotations

import math

DT_SEC = 0.02
ROBOT_RADIUS_M = 0.25
CORRIDOR_HALF_WIDTH_M = 2.20


def wrap_angle(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def step_unicycle(x: float, y: float, theta: float, v: float, omega: float, dt: float = DT_SEC) -> tuple[float, float, float]:
    return (
        x + v * math.cos(theta) * dt,
        y + v * math.sin(theta) * dt,
        wrap_angle(theta + omega * dt),
    )
