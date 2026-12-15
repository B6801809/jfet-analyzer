"""Optional web front-end for the JFET analyzer.

Uses ONLY the Python standard library for the HTTP layer, so no Flask install is
needed. Every number still comes from src.jfet_model / src.self_bias — the same
functions used by the CLI and by scripts/verify_cases.py.

Run:  python -m src.web --port 8000
Then open: http://localhost:8000
"""

from __future__ import annotations

import argparse
import base64
import json
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .jfet_model import plot_transfer_curve, transfer_current, transfer_curve, validate_parameters
from .self_bias import solve_self_bias

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "web" / "index.html"
MAX_BODY = 1_000_000


def _num(payload: dict, key: str, *, required: bool = False, default: float | None = None) -> float | None:
    """Read one JSON number and give a student-friendly ERROR_INVALID_INPUT."""
    if key not in payload or payload[key] in (None, ""):
        if required:
            raise ValueError(f"ERROR_INVALID_INPUT: {key} is required")
        return default
    value = payload[key]
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"ERROR_INVALID_INPUT: {key} must be a number (got {value!r})") from None


def _png_data_url(curve: list[tuple[float, float]], qpoint, idss: float, vp: float) -> str:
    """Render through the SAME plot function as the CLI, then embed as a data URL."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "curve.png"
        plot_transfer_curve(curve, path, qpoint=qpoint, idss_ma=idss, vp_v=vp)
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return "data:image/png;base64," + encoded


def _curve(payload: dict) -> dict:
    idss = _num(payload, "idss", required=True)
    vp = _num(payload, "vp", required=True)
    vgs = _num(payload, "vgs")
    points = payload.get("points", 201)
    try:
        points = int(points)
    except (TypeError, ValueError):
        raise ValueError(f"ERROR_INVALID_INPUT: points must be an integer (got {points!r})") from None

    validate_parameters(idss, vp, vgs_v=vgs)
    curve = transfer_curve(idss, vp, points)

    qpoint = None
    if vgs is None:
        rows = [["IDSS", idss, "mA"], ["VP", vp, "V"]]
        note = f"สุ่ม {points} จุดในช่วง VP ≤ VGS ≤ 0 — เลือกใส่ VGS เพื่อติ๊กจุดบนกราฟ"
    else:
        current = transfer_current(vgs, idss, vp)
        rows = [["VGS", vgs, "V"], ["ID", current, "mA"]]
        qpoint = (vgs, current)
        note = "ID = IDSS(1 − VGS/VP)²"

    return {
        "mode": "curve",
        "rows": rows,
        "note": note,
        "region": None,
        "warnings": [],
        "iterations": None,
        "check": None,
        "image": _png_data_url(curve, qpoint, idss, vp),
    }


def _bias(payload: dict) -> dict:
    idss = _num(payload, "idss", required=True)
    vp = _num(payload, "vp", required=True)
    vdd = _num(payload, "vdd", required=True)
    rd = _num(payload, "rd", required=True)
    rs = _num(payload, "rs", required=True)

    result = solve_self_bias(vdd, rd, rs, idss, vp)
    limit = result["vgsq_v"] - vp
    ok = result["vdsq_v"] >= limit

    rows = [
        ["IDQ", result["idq_ma"], "mA"],
        ["VGSQ", result["vgsq_v"], "V"],
        ["VDSQ", result["vdsq_v"], "V"],
        ["VD", result["vd_v"], "V"],
        ["VS", result["vs_v"], "V"],
    ]
    curve = transfer_curve(idss, vp)
    return {
        "mode": "bias",
        "rows": rows,
        "note": "VGS ถูกคำนวณจาก VGS = −ID·RS (ไม่รับ --vgs)",
        "region": result["region"],
        "warnings": result["warnings"],
        "iterations": result["iterations"],
        "check": {
            "vds": result["vdsq_v"],
            "limit": limit,
            "ok": ok,
            "text": f"VDS = {result['vdsq_v']:.4f} V "
                    + ("≥" if ok else "<")
                    + f" VGS − VP = {limit:.4f} V",
        },
        "image": _png_data_url(
            curve, (result["vgsq_v"], result["idq_ma"]), idss, vp
        ),
    }


class Handler(BaseHTTPRequestHandler):
    """Serves the single-page UI and two small JSON endpoints."""

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
        else:
            self._json(404, {"error": "NOT_FOUND"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path not in ("/api/curve", "/api/bias"):
            self._json(404, {"error": "NOT_FOUND"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"error": "ERROR_INVALID_INPUT: bad Content-Length"})
            return
        if length <= 0 or length > MAX_BODY:
            self._json(400, {"error": "ERROR_INVALID_INPUT: empty or oversized request body"})
            return
        try:
            payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json(400, {"error": "ERROR_INVALID_INPUT: body must be JSON"})
            return
        if not isinstance(payload, dict):
            self._json(400, {"error": "ERROR_INVALID_INPUT: body must be a JSON object"})
            return
        try:
            result = _curve(payload) if path == "/api/curve" else _bias(payload)
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
        except Exception as exc:  # keep the browser alive, but surface the cause
            self._json(500, {"error": f"INTERNAL_ERROR: {exc}"})
        else:
            self._json(200, result)

    def log_message(self, fmt: str, *args) -> None:
        print(f"[web] {self.address_string()} - " + fmt % args)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="JFET-analyzer web UI (stdlib only)")
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="port (default 8000)")
    args = parser.parse_args(argv)
    if not PAGE.exists():
        parser.error(f"missing UI file: {PAGE}")
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"JFET-analyzer → http://{args.host}:{args.port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
