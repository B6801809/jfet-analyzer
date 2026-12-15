"""N-channel JFET DC transfer model (Shockley).

Canonical units: ID in mA, VGS/VP in V, resistance in kΩ.
mA × kΩ = V, so no unit conversion is needed inside the model.
"""

from __future__ import annotations

import math
from pathlib import Path

IDSS_MAX_MA = 100.0
VDD_MAX_V = 100.0
R_MAX_KOHM = 1000.0
VP_MIN_V = -50.0


def _finite(name: str, value: float) -> None:
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"ERROR_INVALID_INPUT: {name} must be a finite number (got {value!r})")


def validate_parameters(
    idss_ma: float,
    vp_v: float,
    *,
    vdd_v: float | None = None,
    rd_kohm: float | None = None,
    rs_kohm: float | None = None,
    vgs_v: float | None = None,
) -> None:
    """Reject out-of-range inputs before any calculation. Raises ValueError."""
    _finite("idss", idss_ma)
    _finite("vp", vp_v)
    if not 0 < idss_ma <= IDSS_MAX_MA:
        raise ValueError(
            f"ERROR_INVALID_INPUT: idss = {idss_ma} mA is outside 0 < IDSS <= {IDSS_MAX_MA} mA"
        )
    if not VP_MIN_V <= vp_v < 0:
        raise ValueError(
            f"ERROR_INVALID_INPUT: vp = {vp_v} V is outside {VP_MIN_V} <= VP < 0 V (N-channel only)"
        )
    if vdd_v is not None:
        _finite("vdd", vdd_v)
        if not 0 < vdd_v <= VDD_MAX_V:
            raise ValueError(f"ERROR_INVALID_INPUT: vdd = {vdd_v} V is outside 0 < VDD <= {VDD_MAX_V} V")
    if rd_kohm is not None:
        _finite("rd", rd_kohm)
        if not 0 <= rd_kohm <= R_MAX_KOHM:
            raise ValueError(f"ERROR_INVALID_INPUT: rd = {rd_kohm} kΩ is outside 0 <= RD <= {R_MAX_KOHM} kΩ")
    if rs_kohm is not None:
        _finite("rs", rs_kohm)
        if not 0 < rs_kohm <= R_MAX_KOHM:
            raise ValueError(f"ERROR_INVALID_INPUT: rs = {rs_kohm} kΩ is outside 0 < RS <= {R_MAX_KOHM} kΩ")
    if vgs_v is not None:
        _finite("vgs", vgs_v)
        if vgs_v > 0:
            raise ValueError(
                f"ERROR_INVALID_INPUT: vgs = {vgs_v} V > 0 V is outside the Shockley model used in this lab"
            )


def transfer_current(vgs_v: float, idss_ma: float, vp_v: float) -> float:
    """ID (mA) at a given VGS. Cutoff for VGS <= VP; error for VGS > 0."""
    validate_parameters(idss_ma, vp_v, vgs_v=vgs_v)
    if vgs_v <= vp_v:
        return 0.0
    return idss_ma * (1.0 - vgs_v / vp_v) ** 2


def transfer_curve(idss_ma: float, vp_v: float, n_points: int = 201) -> list[tuple[float, float]]:
    """Sample the transfer curve from VP to 0 V inclusive."""
    validate_parameters(idss_ma, vp_v)
    if n_points < 2:
        raise ValueError(f"ERROR_INVALID_INPUT: n_points must be >= 2 (got {n_points})")
    points: list[tuple[float, float]] = []
    for i in range(n_points):
        vgs = vp_v + (-vp_v) * i / (n_points - 1)
        points.append((vgs, transfer_current(vgs, idss_ma, vp_v)))
    return points


def plot_transfer_curve(
    curve: list[tuple[float, float]],
    path: str | Path,
    *,
    qpoint: tuple[float, float] | None = None,
    idss_ma: float | None = None,
    vp_v: float | None = None,
) -> Path:
    """Save ID (mA) vs VGS (V) with labelled axes and an optional Q-point marker."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    vgs_values = [p[0] for p in curve]
    id_values = [p[1] for p in curve]

    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    ax.plot(vgs_values, id_values, color="#07766e", lw=2.4, label="Shockley model")
    if qpoint is not None:
        q_vgs, q_id = qpoint
        ax.plot(q_vgs, q_id, marker="o", color="#a65a2c", markersize=8, label="Q-point")
        ax.annotate(
            f"Q ({q_vgs:.2f} V, {q_id:.2f} mA)",
            (q_vgs, q_id),
            textcoords="offset points",
            xytext=(10, -18),
            color="#815025",
        )
    title = "N-channel JFET transfer characteristic"
    if idss_ma is not None and vp_v is not None:
        title += f"  |  IDSS = {idss_ma:g} mA, VP = {vp_v:g} V"
    ax.set_title(title)
    ax.set_xlabel("VGS (V)")
    ax.set_ylabel("ID (mA)")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper left")
    fig.tight_layout()

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out
