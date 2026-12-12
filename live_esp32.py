"""Read the 14-column ESP32 CSV line and run the paired synthetic RF model.

Field order: pitch,roll,yaw,linAx,linAy,linAz,ax,ay,az,gx,gy,gz,piezoVal,latestPeakFreq.
"""
from __future__ import annotations

import argparse
from collections import deque
import json
import os
from pathlib import Path
from threading import Thread
import time
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest

import numpy as np
import serial

from config import FS, HOP_S, WIN
from train_multimodal import predict_multimodal

FIELD_COUNT = 14
RATE_CHECK_S = 2.0
RATE_TOLERANCE = 0.05
SUPABASE_POST_INTERVAL_S = 5.0
SUPABASE_DEFAULT_TABLE = "node1"
DISCLAIMER = "SYNTHETIC DEMO ONLY. Not field validated. Not for safety decisions."


def parse_line(line: bytes):
    """Parse one row; allow NaN only in the unused latestPeakFreq telemetry field."""
    try:
        values = np.asarray([float(value) for value in line.decode("ascii").strip().split(",")], dtype=float)
    except (UnicodeDecodeError, ValueError):
        return None
    if values.shape != (FIELD_COUNT,) or not np.isfinite(values[:13]).all():
        return None
    return values


def downsample_waveform(samples, max_points=120):
    """Reduce accel rows [ax, ay, az] to at most max_points evenly spaced rows."""
    rows = list(samples)
    if not rows:
        return {"ax": [], "ay": [], "az": []}
    if len(rows) > max_points:
        indices = np.linspace(0, len(rows) - 1, max_points).round().astype(int)
        rows = [rows[i] for i in indices]
    values = np.asarray(rows, dtype=float)[:, :3]
    return {
        "ax": [float(v) for v in values[:, 0]],
        "ay": [float(v) for v in values[:, 1]],
        "az": [float(v) for v in values[:, 2]],
    }


def health_status_code(score, threshold, event_like):
    """Map a prediction to the app status code: 1=OK, 2=Warning, 3=Critical.

    Display bands over the binary model output: Critical at score
    reaching 1.5x the model threshold, Warning when event-like.
    """
    if score is not None and threshold is not None and score >= threshold * 1.5:
        return 3
    return 2 if event_like else 1


def build_supabase_payload(row, status=1):
    """Map one ESP32 row onto the existing Supabase table columns.

    Column assignment: linAx->ax, linAy->ay, linAz->az, pitch->pitch,
    roll->roll, yaw->yaw, piezoRaw->piezo, status->status (1/2/3).
    Only these columns are sent, so the insert fails neither on unknown
    columns nor on NOT NULL columns that have database defaults
    (e.g. id/created_at).
    """
    if status not in (1, 2, 3):
        raise ValueError(f"status must be 1, 2 or 3, got {status!r}")
    return {
        "pitch": float(row[0]),
        "roll": float(row[1]),
        "yaw": float(row[2]),
        "ax": float(row[3]),    # linAx (linear acceleration X), not raw ax column 7
        "ay": float(row[4]),    # linAy
        "az": float(row[5]),    # linAz
        "piezo": float(row[12]),  # piezoVal / piezoRaw
        "status": int(status),
    }


def load_env_file(path=None):
    """Load KEY=VALUE pairs from a sibling .env file; real env vars win."""
    env_path = Path(path) if path else Path(__file__).with_name(".env")
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip("'\""))


def post_to_supabase(payload, *, url, key, table=SUPABASE_DEFAULT_TABLE, timeout=10):
    """POST one row to the Supabase REST API using only the standard library.

    Returns True on success. On failure the error is printed and False is
    returned, so a network/Supabase outage never stops the serial loop.
    """
    request = urlrequest.Request(
        f"{url.rstrip('/')}/rest/v1/{urlparse.quote(table, safe='')}",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Prefer": "return=minimal",
        },
    )
    try:
        with urlrequest.urlopen(request, timeout=timeout) as response:
            response.read()
    except (urlerror.URLError, TimeoutError, OSError) as exc:
        print(f"WARNING: Supabase post failed: {exc}", flush=True)
        return False
    return True


def main():
    load_env_file()
    parser = argparse.ArgumentParser(description="Live ESP32 inference (synthetic model; experimental only).")
    parser.add_argument("--port", required=True, help="Serial port, e.g. COM7 or /dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=1_000_000)
    parser.add_argument("--serve", action="store_true", help="serve latest prediction to the Android app over LAN")
    parser.add_argument("--http-port", type=int, default=8080)
    parser.add_argument("--supabase", action="store_true",
                        help="POST the latest sensor reading to Supabase every --supabase-interval seconds "
                             "(needs SUPABASE_URL and SUPABASE_ANON_KEY env vars, or a sibling .env file)")
    parser.add_argument("--supabase-interval", type=float, default=SUPABASE_POST_INTERVAL_S,
                        help="seconds between Supabase posts (default: 5)")
    parser.add_argument("--supabase-table", default=os.environ.get("SUPABASE_TABLE", SUPABASE_DEFAULT_TABLE),
                        help="Supabase table to insert into (default: node1)")
    args = parser.parse_args()
    if args.baud <= 0 or args.http_port <= 0:
        parser.error("--baud and --http-port must be positive")
    if args.supabase_interval <= 0:
        parser.error("--supabase-interval must be positive")
    supabase_url = os.environ.get("SUPABASE_URL", "").strip()
    supabase_key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    if args.supabase and not (supabase_url and supabase_key):
        parser.error("--supabase needs SUPABASE_URL and SUPABASE_ANON_KEY env vars set, or a sibling .env file")

    accel_samples = deque(maxlen=WIN)
    piezo_samples = deque(maxlen=WIN)
    arrivals = deque()
    live_state = {"latest": None}
    last_health_status = 1
    last_supabase_post = None
    since_prediction = valid_total = malformed = empty_reads = nonempty_total = 0
    last_status = last_rate_warning = time.monotonic()
    last_live_print = last_status

    print(f"Connected at {args.port}, {args.baud} baud. Expected stream: {FS} rows/s.")
    print("Inputs: linear acceleration columns 4–6 and piezoVal column 13; latestPeakFreq is telemetry only.")
    from train_multimodal import _load_deployed_model
    _active_model, active_metadata = _load_deployed_model()
    print(f"Active model: {active_metadata.get('active_model_version', 'synthetic_multimodal_rf')} "
          f"(source={active_metadata.get('source', 'UNKNOWN')}, synthetic only).")
    print("The paired model was trained on synthetic signals; live results are unvalidated and not for safety.")
    if args.supabase:
        print(f"Supabase: posting latest reading to '{args.supabase_table}' at {supabase_url} "
              f"every {args.supabase_interval:g}s.")
    if args.serve:
        import uvicorn
        from fastapi import FastAPI

        live_app = FastAPI(title="Synthetic live sensor demo")

        @live_app.get("/v1/live/latest")
        def live_latest():
            if live_state["latest"] is None:
                return {"status": "WAITING", "score": None, "threshold": None,
                        "piezo_raw": None, "piezo_reported_peak_frequency": None,
                        "data_source": "SYNTHETIC", "disclaimer": DISCLAIMER}
            return {**live_state["latest"],
                    "waveform": downsample_waveform(accel_samples)}

        Thread(target=uvicorn.run, args=(live_app,),
               kwargs={"host": "0.0.0.0", "port": args.http_port, "log_level": "warning"},
               daemon=True).start()
        print(f"Live status API listening on port {args.http_port} (same Wi-Fi/LAN only).")

    try:
        with serial.Serial(args.port, args.baud, timeout=1) as device:
            device.reset_input_buffer()
            while True:
                raw_line = device.readline()
                now = time.monotonic()
                if not raw_line:
                    empty_reads += 1
                    row = None
                else:
                    nonempty_total += 1
                    row = parse_line(raw_line)
                    if row is None:
                        malformed += 1
                    else:
                        valid_total += 1
                        accel_samples.append(row[3:6])
                        piezo_samples.append(row[12])
                        arrivals.append(now)

                while arrivals and now - arrivals[0] > RATE_CHECK_S:
                    arrivals.popleft()

                if now - last_status >= RATE_CHECK_S:
                    elapsed = arrivals[-1] - arrivals[0] if len(arrivals) > 1 else 0.0
                    observed = (len(arrivals) - 1) / elapsed if elapsed > 0 else 0.0
                    if valid_total == 0:
                        print(f"WAITING: no valid rows; nonempty={nonempty_total}, malformed={malformed}, empty timeouts={empty_reads}. Check ESP32 output, 1,000,000 baud, and its 14-number CSV format.")
                    elif len(accel_samples) < WIN:
                        print(f"WAITING: buffer {len(accel_samples)}/{WIN}; serial delivery about {observed:.1f} rows/s; malformed={malformed}.")
                    elif abs(observed - FS) > FS * RATE_TOLERANCE:
                        print(f"WAITING: serial delivery about {observed:.1f} rows/s; model expects about {FS}. Check the ESP32 sampling/output rate.")
                    elif malformed:
                        print(f"Serial status: valid={valid_total}, malformed={malformed}, empty timeouts={empty_reads}; rate about {observed:.1f} rows/s.")
                    last_status = now

                if row is None:
                    continue
                elapsed = arrivals[-1] - arrivals[0] if len(arrivals) > 1 else 0.0
                observed_rate = (len(arrivals) - 1) / elapsed if elapsed > 0 else 0.0
                peak_frequency = float(row[13]) if np.isfinite(row[13]) else None
                if args.supabase and (last_supabase_post is None
                                       or now - last_supabase_post >= args.supabase_interval):
                    # Post in a thread so a slow network never stalls serial reads at FS rows/s.
                    payload = build_supabase_payload(row, status=last_health_status)
                    Thread(target=post_to_supabase,
                           kwargs={"payload": payload, "url": supabase_url, "key": supabase_key,
                                   "table": args.supabase_table},
                           daemon=True).start()
                    last_supabase_post = now
                if args.serve:
                    live_state["latest"] = {
                        "status": "COLLECTING" if len(accel_samples) < WIN else "RATE_TOO_LOW",
                        "score": None, "threshold": None, "data_source": "SYNTHETIC",
                        "linear_acceleration": [float(value) for value in row[3:6]],
                        "piezo_raw": float(row[12]),
                        "piezo_reported_peak_frequency": peak_frequency,
                        "buffer_count": len(accel_samples),
                        "serial_delivery_rate_hz": observed_rate,
                        "updated_at_unix_s": time.time(),
                        "disclaimer": DISCLAIMER,
                    }
                if now - last_live_print >= 1.0:
                    print(f"LIVE: linA=({row[3]:g},{row[4]:g},{row[5]:g}) "
                          f"piezoVal={row[12]:g} peakFreq={peak_frequency if peak_frequency is not None else 'NaN'} "
                          f"buffer={len(accel_samples)}/{WIN} delivery_rate~{observed_rate:.1f} rows/s")
                    last_live_print = now
                if len(accel_samples) < WIN:
                    continue
                since_prediction += 1
                hop = max(1, round(FS * HOP_S))
                if since_prediction < hop:
                    continue
                since_prediction = 0

                if abs(observed_rate - FS) > FS * RATE_TOLERANCE:
                    if now - last_rate_warning >= RATE_CHECK_S:
                        print(f"WAITING: serial delivery about {observed_rate:.1f} rows/s; model expects about {FS}.")
                        last_rate_warning = now
                    continue

                result = predict_multimodal(np.asarray(accel_samples, dtype=np.float32),
                                            np.asarray(piezo_samples, dtype=np.float32))
                last_health_status = health_status_code(
                    result.get("score"), result.get("threshold"),
                    bool(result.get("event_like")))
                piezo_value = float(row[12])
                result.update({"piezo_raw": piezo_value,
                               "piezo_reported_peak_frequency": peak_frequency,
                               "linear_acceleration": [float(value) for value in row[3:6]],
                               "buffer_count": len(accel_samples),
                               "serial_delivery_rate_hz": observed_rate,
                               "updated_at_unix_s": time.time()})
                if args.serve:
                    live_state["latest"] = result
                print(f"model={result['model']} score={result['score']:.4f} threshold={result['threshold']:.4f} "
                      f"status={result['status']} piezoVal={piezo_value:g} "
                      f"piezo_reported_peak_frequency={row[13]:g} malformed_lines={malformed}")
    except KeyboardInterrupt:
        print("\nStopped.")
    except serial.SerialException as exc:
        raise SystemExit(f"Serial error: {exc}") from exc


if __name__ == "__main__":
    main()
