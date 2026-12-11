"""Read the 14-column ESP32 CSV line and run the paired synthetic RF model.

Field order: pitch,roll,yaw,linAx,linAy,linAz,ax,ay,az,gx,gy,gz,piezoVal,latestPeakFreq.
"""
from __future__ import annotations

import argparse
from collections import deque
from threading import Thread
import time

import numpy as np
import serial

from config import FS, HOP_S, WIN
from train_multimodal import predict_multimodal

FIELD_COUNT = 14
RATE_CHECK_S = 2.0
RATE_TOLERANCE = 0.05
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


def main():
    parser = argparse.ArgumentParser(description="Live ESP32 inference (synthetic model; experimental only).")
    parser.add_argument("--port", required=True, help="Serial port, e.g. COM7 or /dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=1_000_000)
    parser.add_argument("--serve", action="store_true", help="serve latest prediction to the Android app over LAN")
    parser.add_argument("--http-port", type=int, default=8080)
    args = parser.parse_args()
    if args.baud <= 0 or args.http_port <= 0:
        parser.error("--baud and --http-port must be positive")

    accel_samples = deque(maxlen=WIN)
    piezo_samples = deque(maxlen=WIN)
    arrivals = deque()
    live_state = {"latest": None}
    since_prediction = valid_total = malformed = empty_reads = nonempty_total = 0
    last_status = last_rate_warning = time.monotonic()
    last_live_print = last_status

    print(f"Connected at {args.port}, {args.baud} baud. Expected stream: {FS} rows/s.")
    print("Inputs: linear acceleration columns 4–6 and piezoVal column 13; latestPeakFreq is telemetry only.")
    print("The paired model was trained on synthetic signals; live results are unvalidated and not for safety.")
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
            return live_state["latest"]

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
                piezo_value = float(row[12])
                result.update({"piezo_raw": piezo_value,
                               "piezo_reported_peak_frequency": peak_frequency,
                               "linear_acceleration": [float(value) for value in row[3:6]],
                               "buffer_count": len(accel_samples),
                               "serial_delivery_rate_hz": observed_rate,
                               "updated_at_unix_s": time.time()})
                if args.serve:
                    live_state["latest"] = result
                print(f"model=multimodal_synthetic_RF score={result['score']:.4f} threshold={result['threshold']:.4f} "
                      f"status={result['status']} piezoVal={piezo_value:g} "
                      f"piezo_reported_peak_frequency={row[13]:g} malformed_lines={malformed}")
    except KeyboardInterrupt:
        print("\nStopped.")
    except serial.SerialException as exc:
        raise SystemExit(f"Serial error: {exc}") from exc


if __name__ == "__main__":
    main()
