"""DC self-bias Q-point solver for an N-channel JFET.

Gate is grounded and IG ≈ 0, therefore VGS = -ID·RS.
Canonical units: mA, kΩ, V.
"""

from __future__ import annotations

from .jfet_model import transfer_current, validate_parameters

DEFAULT_TOL = 1e-9
DEFAULT_MAX_ITER = 200
_EPS = 1e-9


def _residual(vgs_v: float, idss_ma: float, vp_v: float, rs_kohm: float) -> float:
    """f(VGS) = ID(VGS) + VGS/RS = 0  <=>  VGS = -ID·RS."""
    return transfer_current(vgs_v, idss_ma, vp_v) + vgs_v / rs_kohm


def check_region(vds_v: float, vgs_v: float, vp_v: float, idq_ma: float) -> tuple[str, list[str]]:
    """Return (region, warnings). Do not report success when the model is invalid."""
    warnings: list[str] = []
    if idq_ma <= _EPS:
        return "WARNING_CUTOFF", ["IDQ is approximately 0 mA: JFET is at cutoff, not in saturation."]

    saturation_limit = vgs_v - vp_v  # >= 0 inside the valid VGS range
    if vds_v + _EPS < saturation_limit:
        warnings.append(
            f"VDS = {vds_v:.4f} V < VGS - VP = {saturation_limit:.4f} V: "
            "Shockley saturation model is NOT applicable (device is outside pinch-off)."
        )
        return "WARNING_MODEL_LIMIT", warnings
    return "OK_SATURATION", warnings


def solve_self_bias(
    vdd_v: float,
    rd_kohm: float,
    rs_kohm: float,
    idss_ma: float,
    vp_v: float,
    *,
    tol: float = DEFAULT_TOL,
    max_iter: int = DEFAULT_MAX_ITER,
) -> dict:
    """Solve the physical root in [VP, 0] by bisection and check the operating region.

    f(VGS) = IDSS(1 - VGS/VP)^2 + VGS/RS is strictly increasing on [VP, 0],
    with f(VP) = VP/RS < 0 and f(0) = IDSS > 0, so the root is unique.
    """
    validate_parameters(idss_ma, vp_v, vdd_v=vdd_v, rd_kohm=rd_kohm, rs_kohm=rs_kohm)
    if tol <= 0:
        raise ValueError(f"ERROR_INVALID_INPUT: tol must be > 0 (got {tol})")
    if max_iter < 1:
        raise ValueError(f"ERROR_INVALID_INPUT: max_iter must be >= 1 (got {max_iter})")

    low, high = vp_v, 0.0
    f_low = _residual(low, idss_ma, vp_v, rs_kohm)
    f_high = _residual(high, idss_ma, vp_v, rs_kohm)
    if f_low > 0 or f_high < 0:
        raise RuntimeError("Bisection bracket invalid: f(VP) must be <= 0 and f(0) >= 0")

    iterations = 0
    for _ in range(max_iter):
        if high - low <= tol:
            break
        mid = (low + high) / 2.0
        if _residual(mid, idss_ma, vp_v, rs_kohm) > 0:
            high = mid
        else:
            low = mid
        iterations += 1

    vgsq = (low + high) / 2.0
    idq = transfer_current(vgsq, idss_ma, vp_v)
    vs = idq * rs_kohm
    vd = vdd_v - idq * rd_kohm
    vds = vd - vs
    if abs(vds) < 1e-7:  # bisection tolerance can leave a tiny negative residual
        vds = 0.0
    region, warnings = check_region(vds, vgsq, vp_v, idq)

    return {
        "idq_ma": idq,
        "vgsq_v": vgsq,
        "vdsq_v": vds,
        "vd_v": vd,
        "vs_v": vs,
        "region": region,
        "warnings": warnings,
        "iterations": iterations,
    }
