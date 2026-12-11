"""Send one 1-second synthetic CSV window to the model-only HTTP API."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

RATE_HZ = 1000
WIN = 1000


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--csv", type=Path, default=Path("data/synthetic/raw/s09.csv"))
    parser.add_argument("--start-s", type=float, default=3.0)
    parser.add_argument("--token", help="identity token for a private cloud endpoint")
    args = parser.parse_args()
    with args.csv.open("r", encoding="utf-8-sig") as stream:
        first = stream.readline().strip()
    frame = pd.read_csv(args.csv, skiprows=1 if first.startswith("SYNTHETIC DEMO") else 0,
                        comment="#")
    required = {"t", "ax", "ay", "az"}
    if not required.issubset(frame.columns):
        raise ValueError(f"CSV must contain columns {sorted(required)}")
    frame = frame[list(sorted(required))]
    frame["t"] = pd.to_numeric(frame["t"], errors="raise")
    dt = np.diff(frame["t"].to_numpy(dtype=float))
    if len(dt) == 0 or not np.allclose(dt, 1 / RATE_HZ, rtol=0, atol=1e-8):
        raise ValueError("This demo client requires timestamps spaced at exactly 1000 Hz; it will not resample them.")
    end = args.start_s + 1.0
    window = frame[(frame.t >= args.start_s) & (frame.t < end)][["ax", "ay", "az"]]
    if len(window) != WIN:
        raise ValueError(f"Requested interval must contain exactly {WIN} samples; found {len(window)}")
    payload = json.dumps({"data_source": "synthetic", "sample_rate_hz": RATE_HZ,
                          "samples": window.to_numpy(dtype=float).tolist()}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if args.token:
        headers["Authorization"] = f"Bearer {args.token}"
    request = urllib.request.Request(
        args.url.rstrip("/") + "/v1/demo/predict", data=payload,
        headers=headers, method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            print(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"API returned HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')}") from exc


if __name__ == "__main__":
    main()
