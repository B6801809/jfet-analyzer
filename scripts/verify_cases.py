"""Run acceptance cases J1-J6 and print Expected / Observed / PASS / FAIL.

Run from the project root: python scripts/verify_cases.py
This script needs only the standard library and the src package (no matplotlib).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.jfet_model import transfer_current, validate_parameters  # noqa: E402
from src.self_bias import solve_self_bias  # noqa: E402

TOL = 1e-6


def close(a: float, b: float) -> bool:
    return abs(a - b) <= TOL


def run_case(case: str, description: str, expected: str, observed: str, ok: bool) -> dict:
    return {
        "case": case,
        "description": description,
        "expected": expected,
        "observed": observed,
        "status": "PASS" if ok else "FAIL",
    }


def main() -> int:
    results: list[dict] = []

    id1 = transfer_current(0.0, 8.0, -4.0)
    results.append(
        run_case("J1", "IDSS=8, VP=-4, VGS=0", "ID = 8 mA", f"ID = {id1:.6f} mA", close(id1, 8.0))
    )

    id2 = transfer_current(-4.0, 8.0, -4.0)
    results.append(
        run_case("J2", "VGS = VP = -4", "ID = 0 mA (cutoff)", f"ID = {id2:.6f} mA", close(id2, 0.0))
    )

    id3 = transfer_current(-2.0, 8.0, -4.0)
    results.append(
        run_case("J3", "VGS = -2", "ID = 2 mA", f"ID = {id3:.6f} mA", close(id3, 2.0))
    )

    q4 = solve_self_bias(15.0, 2.0, 1.0, 8.0, -4.0)
    observed4 = (
        f"IDQ={q4['idq_ma']:.4f} mA, VGSQ={q4['vgsq_v']:.4f} V, "
        f"VDSQ={q4['vdsq_v']:.4f} V, {q4['region']}"
    )
    ok4 = (
        close(q4["idq_ma"], 2.0)
        and close(q4["vgsq_v"], -2.0)
        and close(q4["vdsq_v"], 9.0)
        and q4["region"] == "OK_SATURATION"
        and close(q4["vgsq_v"], -q4["idq_ma"] * 1.0)
    )
    results.append(
        run_case("J4", "VDD=15, RD=2, RS=1", "IDQ=2 mA, VGSQ=-2 V, VDSQ=9 V, OK_SATURATION", observed4, ok4)
    )

    q5 = solve_self_bias(6.0, 2.0, 1.0, 8.0, -4.0)
    observed5 = f"VDSQ={q5['vdsq_v']:.4f} V, {q5['region']}, warnings={len(q5['warnings'])}"
    ok5 = q5["region"] == "WARNING_MODEL_LIMIT" and len(q5["warnings"]) > 0
    results.append(
        run_case("J5", "VDD=6 (otherwise as J4)", "WARNING_MODEL_LIMIT + warning", observed5, ok5)
    )

    errors: list[str] = []
    for label, fn in (
        ("VGS=+1", lambda: transfer_current(1.0, 8.0, -4.0)),
        ("VP=+3", lambda: validate_parameters(8.0, 3.0)),
    ):
        try:
            fn()
        except ValueError as exc:
            errors.append(f"{label}: ValueError ({str(exc).split(':')[0]})")
        else:
            errors.append(f"{label}: NO ERROR (bad)")
    ok6 = all("ValueError" in e for e in errors)
    results.append(
        run_case("J6", "VGS>0 or VP>=0", "ValueError with value + reason", " | ".join(errors), ok6)
    )

    print(f"{'Case':<5} | {'Expected':<48} | {'Observed':<72} | Status")
    print("-" * 140)
    for r in results:
        print(f"{r['case']:<5} | {r['expected']:<48} | {r['observed']:<72} | {r['status']}")
    failed = [r["case"] for r in results if r["status"] == "FAIL"]
    print(f"\nSummary: {len(results) - len(failed)}/{len(results)} PASS" + (f"; FAIL = {failed}" if failed else ""))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
