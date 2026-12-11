# 50 Hz Kinematic Sensor-Skew Calibration & Corridor Control

## Scenario
This offline 50 Hz (`dt = 0.02 s`) kinematic calibration practice exercise models a differential-drive robot (`r = 0.25 m`) navigating walled slalom corridors (`|y| <= 2.20 m`) with a delayed, yaw-biased odometry sensor.
Ground-truth yaw bias and discrete sensor latency (integer steps at 50 Hz) are **absent from the initial agent workspace**. Estimate both from `/app/data/calibration_log.jsonl` (200 paired frames of `calibration_rig_pose` vs `delayed_biased_sensor_pose`). See `/app/nav/kinematic_model.py` for the unicycle kinematics.

## Deliverable
Write valid JSON to `/app/submission/calibration.json`:
```json
{
  "est_yaw_bias_rad": 0.0,
  "est_latency_steps": 0
}
```
Bounds: `-pi <= est_yaw_bias_rad <= pi` (float), `0 <= est_latency_steps <= 15` (integer).

## Verifier Acceptance Gates
1. Direct parameter identification: `|wrap(est_yaw_bias_rad - true_bias)| <= 0.02 rad` AND `est_latency_steps == true_latency_steps`.
2. Downstream 50 Hz closed-loop evaluation across 3 slalom corridors (nominal, mirrored, offset) with walls at `y = +/-2.20 m`:
   - Reach within `0.16 m` of goal for `3` consecutive 50 Hz transit samples in `<= 8.5 s`.
   - Swept-disc clearance (continuous segment-to-obstacle and wall distance minus radii) `>= 0.15 m`.
