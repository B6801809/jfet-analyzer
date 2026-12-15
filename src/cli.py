"""Command-line interface: `python -m src.cli curve|bias ...`."""

from __future__ import annotations

import argparse
import sys

from .jfet_model import plot_transfer_curve, transfer_current, transfer_curve, validate_parameters
from .self_bias import solve_self_bias


def _print_table(rows: list[tuple[str, float, str]]) -> None:
    print(f"{'| quantity':<14} | {'value':>12} | unit |")
    print("|----------------|--------------|------|")
    for name, value, unit in rows:
        print(f"| {name:<12} | {value:>12.6f} | {unit} |")


def cmd_curve(args: argparse.Namespace) -> int:
    validate_parameters(args.idss, args.vp, vgs_v=args.vgs)
    curve = transfer_curve(args.idss, args.vp, args.points)
    point_at_vgs = None
    if args.vgs is not None:
        current = transfer_current(args.vgs, args.idss, args.vp)
        _print_table([("VGS", args.vgs, "V"), ("ID", current, "mA")])
        point_at_vgs = (args.vgs, current)
    else:
        print(f"Sampled {len(curve)} points from VP = {args.vp} V to 0 V.")
    path = plot_transfer_curve(
        curve, args.output, qpoint=point_at_vgs, idss_ma=args.idss, vp_v=args.vp
    )
    print(f"Saved plot: {path}")
    return 0


def cmd_bias(args: argparse.Namespace) -> int:
    result = solve_self_bias(args.vdd, args.rd, args.rs, args.idss, args.vp)
    _print_table(
        [
            ("IDQ", result["idq_ma"], "mA"),
            ("VGSQ", result["vgsq_v"], "V"),
            ("VDSQ", result["vdsq_v"], "V"),
            ("VD", result["vd_v"], "V"),
            ("VS", result["vs_v"], "V"),
        ]
    )
    print(f"Region   : {result['region']}")
    print(f"Bisection: {result['iterations']} iterations")
    for warning in result["warnings"]:
        print(f"WARNING  : {warning}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jfet-analyzer", description="N-channel JFET DC analysis")
    sub = parser.add_subparsers(dest="command", required=True)

    curve = sub.add_parser("curve", help="transfer characteristic ID(VGS)")
    curve.add_argument("--idss", type=float, required=True, help="IDSS in mA")
    curve.add_argument("--vp", type=float, required=True, help="pinch-off voltage in V (negative)")
    curve.add_argument("--vgs", type=float, help="optional point to mark on the curve, in V")
    curve.add_argument("--points", type=int, default=201, help="number of samples (default 201)")
    curve.add_argument("--output", default="outputs/transfer_curve.png", help="PNG path")
    curve.set_defaults(func=cmd_curve)

    bias = sub.add_parser("bias", help="DC self-bias Q-point and region check")
    bias.add_argument("--idss", type=float, required=True, help="IDSS in mA")
    bias.add_argument("--vp", type=float, required=True, help="pinch-off voltage in V (negative)")
    bias.add_argument("--vdd", type=float, required=True, help="supply voltage in V")
    bias.add_argument("--rd", type=float, required=True, help="drain resistor in kΩ")
    bias.add_argument("--rs", type=float, required=True, help="source resistor in kΩ")
    # NOTE: no --vgs here on purpose. VGS is solved from VGS = -ID*RS in this mode.
    bias.set_defaults(func=cmd_bias)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
