# Silicon Photonics WDM Thermal Lock Co-Design

## Scenario
You are tuning a C-band silicon-on-insulator (SOI) add-drop microring WDM filter centered at `1550.12 nm` (`1.6 nm` channel spacing, fixed radius `FIXED_RADIUS_UM = 12.0 um`).
At `t = 5.0 ms` of a `60.0 ms` (`dt = 0.5 ms`) simulation, the chip undergoes a sudden **ambient cooling drop** of `-12.0 K`, `-18.0 K`, or `-22.0 K` (`net_t = heater_k + amb_k`), shifting resonance blueward; a positive micro-heater (`0.0..60.0 K`, `tau = 2.5 ms`) must heat the ring back onto `1550.12 nm`.

Explore the plant using `/app/sim/photonics_model.py` (reference copy; the verifier evaluates your JSON against an immutable plant).

## Deliverable
Write valid JSON to `/app/submission/design.json` with all five finite numeric fields (syntax example showing the non-passing starter values):
```json
{
  "kappa": 0.45,
  "heater_ff_k": 0.0,
  "kp": 0.0,
  "ki": 0.0,
  "kd": 0.0
}
```
Bounds: `0.05 <= kappa <= 0.95`, `0.0 <= heater_ff_k <= 60.0`, `0.0 <= kp, ki, kd <= 1000.0`.

## Verifier Acceptance Gates
The three example cooling cases and additional cases within 10–22 K of cooling, 2.2–2.85 ms of heater response time, and 4.5–7 ms of disturbance onset must all pass.
1. Lossless plant unitarity check (`1546..1554 nm`, `loss_a = 1.0`): `max |T + D - 1| < 1e-12`.
2. Final-state drop insertion loss (`loss_a = 0.994` at `1550.12 nm`): `<= 1.2 dB`.
3. Final-state through-port suppression at `1550.12 nm`: `>= 18.0 dB`.
4. Final-state incident-normalized drop crosstalk at BOTH `1548.52 nm` and `1551.72 nm` (`10 log10(D_neighbor)`): `<= -18.0 dB`.
5. Thermal lock settling time (earliest post-step sample after which EVERY remaining sample through `60 ms` stays within `+/-0.05 nm`): `<= 15.0 ms`.
6. Final resonance detuning at `t = 60.0 ms`: `<= 0.05 nm`.
