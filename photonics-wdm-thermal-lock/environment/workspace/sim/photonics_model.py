"""Reference 1D C-band silicon microring WDM & thermal model (agent exploration copy).

Note: The grading harness evaluates `/app/submission/design.json` against an immutable copy of this
exact physics model (edits to this file do not alter scoring).
"""

from __future__ import annotations

import cmath
import math

FIXED_RADIUS_UM = 12.0
TARGET_WAVELENGTH_NM = 1550.12
CHANNEL_SPACING_NM = 1.6
N_EFF_0 = 2.42
DN_DT = 1.86e-4
LOSS_A = 0.994
TAU_MS = 2.5
DT_MS = 0.5
STEP_TIME_MS = 5.0
N_STEPS = 120
AMBIENT_COOLING_STEPS_K = (-12.0, -18.0, -22.0)

L_NM = 2.0 * math.pi * FIXED_RADIUS_UM * 1e3
M_MODE = round(N_EFF_0 * L_NM / TARGET_WAVELENGTH_NM)
EXACT_DL_DT = (L_NM * DN_DT) / M_MODE


def ring_spectrum_point(wl_nm: float, kappa: float, delta_t_k: float, loss_a: float = LOSS_A) -> tuple[float, float]:
    """Return (T_through, D_drop) at wavelength `wl_nm` for fixed radius 12.0 um."""
    t_self = math.sqrt(max(1.0 - kappa * kappa, 1e-12))
    n_eff = N_EFF_0 + DN_DT * delta_t_k
    phi = 2.0 * math.pi * n_eff * L_NM / wl_nm
    ej = cmath.exp(1j * phi)
    denom = 1.0 - (t_self * t_self) * loss_a * ej
    et = (t_self - t_self * loss_a * ej) / denom
    ed = -(kappa * kappa) * math.sqrt(loss_a) * cmath.exp(0.5j * phi) / denom
    return abs(et) ** 2, abs(ed) ** 2


def resonance_offset_nm(delta_t_k: float) -> float:
    n_eff = N_EFF_0 + DN_DT * delta_t_k
    return (n_eff * L_NM / M_MODE) - TARGET_WAVELENGTH_NM


def equilibrium_heater_k() -> float:
    return max(0.0, -resonance_offset_nm(0.0) / EXACT_DL_DT)


def simulate_cooling_step(
    kappa: float, heater_ff_k: float, kp: float, ki: float, kd: float, ambient_cooling_step_k: float
) -> dict:
    """Simulate a negative ambient cooling step at t=5.0 ms (chip cools; micro-heater heats back to lock)."""
    t_eq = equilibrium_heater_k()
    step_idx = int(STEP_TIME_MS / DT_MS)
    heater_k = t_eq
    integ = 0.0
    prev_err = 0.0
    err_hist = []
    for step in range(N_STEPS):
        amb = float(ambient_cooling_step_k) if step >= step_idx else 0.0
        net_t = heater_k + amb
        e_nm = -resonance_offset_nm(net_t)
        err_hist.append(e_nm)
        if step >= step_idx:
            integ = max(-40.0, min(40.0, integ + e_nm * DT_MS))
            deriv = (e_nm - prev_err) / DT_MS
            prev_err = e_nm
            u_raw = t_eq + heater_ff_k + kp * e_nm + ki * integ + kd * deriv
        else:
            prev_err = e_nm
            u_raw = t_eq
        cmd = max(0.0, min(60.0, u_raw))
        heater_k = heater_k + (DT_MS / TAU_MS) * (cmd - heater_k)

    final_net_t = heater_k + float(ambient_cooling_step_k)
    final_err_nm = abs(resonance_offset_nm(final_net_t))
    err_hist.append(-resonance_offset_nm(final_net_t))
    post_errs = [abs(e) for e in err_hist[step_idx:]]
    settling_ms = None
    for k in range(len(post_errs)):
        if all(e <= 0.05 for e in post_errs[k:]):
            settling_ms = k * DT_MS
            break

    _, d_lo = ring_spectrum_point(TARGET_WAVELENGTH_NM - CHANNEL_SPACING_NM, kappa, final_net_t)
    t_c, d_c = ring_spectrum_point(TARGET_WAVELENGTH_NM, kappa, final_net_t)
    _, d_hi = ring_spectrum_point(TARGET_WAVELENGTH_NM + CHANNEL_SPACING_NM, kappa, final_net_t)
    return {
        "il_db": -10.0 * math.log10(max(d_c, 1e-12)),
        "through_suppression_db": -10.0 * math.log10(max(t_c, 1e-12)),
        "worst_xtalk_db": max(10.0 * math.log10(max(d_lo, 1e-12)), 10.0 * math.log10(max(d_hi, 1e-12))),
        "settling_ms": settling_ms,
        "final_err_nm": final_err_nm,
    }
