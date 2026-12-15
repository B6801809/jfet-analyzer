"""Smoke-test the stdlib web API. Start the server first:

    python -m src.web --port 8000
    python scripts/smoke_web.py
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"


def post(path: str, payload: dict) -> tuple[int, dict]:
    request = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


CASES = [
    ("J1 curve", "/api/curve", {"idss": 8, "vp": -4, "vgs": 0}),
    ("J2 curve", "/api/curve", {"idss": 8, "vp": -4, "vgs": -4}),
    ("J3 curve", "/api/curve", {"idss": 8, "vp": -4, "vgs": -2}),
    ("J4 bias", "/api/bias", {"idss": 8, "vp": -4, "vdd": 15, "rd": 2, "rs": 1}),
    ("J5 bias", "/api/bias", {"idss": 8, "vp": -4, "vdd": 6, "rd": 2, "rs": 1}),
    ("ERR vgs>0", "/api/curve", {"idss": 8, "vp": -4, "vgs": 1}),
    ("ERR vp>0", "/api/bias", {"idss": 8, "vp": 3, "vdd": 15, "rd": 2, "rs": 1}),
]


def main() -> int:
    with urllib.request.urlopen(BASE + "/", timeout=10) as response:
        html = response.read().decode("utf-8")
    print(f"GET  /              -> {response.status}, {len(html)} bytes, UI title: {'JFET Analyzer' in html}")

    failed = 0
    for name, path, payload in CASES:
        status, data = post(path, payload)
        if "error" in data:
            print(f"POST {path:<11} -> {status}  {name}: {data['error']}")
            if status != 400:
                failed += 1
            continue
        rows = {r[0]: r[1] for r in data["rows"]}
        if "curve" in name:
            print(f"POST {path:<11} -> {status}  {name}: ID={rows.get('ID', rows.get('IDSS')):.6f} mA, "
                  f"image={len(data['image'])} chars")
        else:
            print(f"POST {path:<11} -> {status}  {name}: IDQ={rows['IDQ']:.4f} mA, "
                  f"VGSQ={rows['VGSQ']:.4f} V, VDSQ={rows['VDSQ']:.4f} V, {data['region']}, "
                  f"check={data['check']['text']}, image={len(data['image'])} chars")

    print(f"\nSmoke test: {len(CASES) + 1} requests, {failed} unexpected failures")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
