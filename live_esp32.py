"""Read the project's 14-column ESP32 serial line and run live demo inference.

Expected field order: pitch,roll,yaw,linAx,linAy,linAz,ax,ay,az,gx,gy,gz,piezoVal,latestPeakFreq
The synthetic CNN consumes only linAx/linAy/linAz. Piezo is displayed as telemetry,
not as a trained feature or calibrated confirmation signal.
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


def parse_line(line: bytes):
    """Parse one ESP32 CSV row; return fields or None for boot/debug text."""
    try:
        values = np.asarray([float(value) for value in line.decode("ascii").strip().split(",")], dtype=float)
    except (UnicodeDecodeError, ValueError):
        return None
    if values.shape != (FIELD_COUNT,) or not np.isfinite(values).all():
        return None
    return values


def main():
    parser = argparse.ArgumentParser(description="Live ESP32 inference (synthetic model; experimental only).")
    parser.add_argument("--port", required=True, help="Serial port, e.g. COM5 or /dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=1_000_000)
    parser.add_argument("--serve", action="store_true", help="serve latest prediction to the Android app over LAN")
    parser.add_argument("--http-port", type=int, default=8080)
    args = parser.parse_args()
    if args.baud <= 0:
        parser.error("--baud must be positive")

    accel_samples = deque(maxlen=WIN)
    piezo_samples = deque(maxlen=WIN)
    arrivals = deque()
    since_prediction = 0
    malformed = 0
    print(f"Connected at {args.port}, {args.baud} baud. Expected stream: {FS} rows/s.")
    print("Uses linear acceleration columns 4–6 and piezoVal column 13 as model inputs.")
    print("latestPeakFreq is telemetry only. The fusion model is synthetic-trained and not for safety.")
    if args.serve:
        import uvicorn
        from api import app as api_module

        Thread(target=uvicorn.run, args=(api_module.app,),
               kwargs={"host": "0.0.0.0", "port": args.http_port, "log_level": "warning"},
               daemon=True).start()
        print(f"Live status API listening on port {args.http_port} (same Wi-Fi/LAN only).")
    try:
        with serial.Serial(args.port, args.baud, timeout=1) as device:
            device.reset_input_buffer()
            while True:
                row = parse_line(device.readline())
                now = time.monotonic()
                if row is None:
                    malformed += 1
                    continue
                accel_samples.append(row[3:6])
                piezo_samples.append(row[12])
                arrivals.append(now)
                while arrivals and now - arrivals[0] > RATE_CHECK_S:
                    arrivals.popleft()
                if len(accel_samples) < WIN:
                    continue
                since_prediction += 1
                hop = max(1, round(FS * HOP_S))
                if since_prediction < hop:
                    continue
                since_prediction = 0
                elapsed = arrivals[-1] - arrivals[0] if len(arrivals) > 1 else 0
                observed_rate = (len(arrivals) - 1) / elapsed if elapsed > 0 else 0
                if abs(observed_rate - FS) > FS * RATE_TOLERANCE:
                    print(f"WAIT: serial delivery rate about {observed_rate:.1f} rows/s; need ~{FS}. Check ESP32 sampling/output rate.")
                    continue

                result = predict_multimodal(np.asarray(accel_samples, dtype=np.float32),
                                            np.asarray(piezo_samples, dtype=np.float32))
                piezo_peak = float(row[12])
                peak_freq = float(row[13])
                result.update({"piezo_raw": piezo_peak,
                               "piezo_reported_peak_frequency": peak_freq,
                               "updated_at_unix_s": time.time()})
                if args.serve:
                    api_module.LATEST_LIVE_RESULT = result
                print(f"model=multimodal_synthetic_RF score={result['score']:.4f} threshold={result['threshold']:.4f} "
                      f"status={result['status']} piezoVal={piezo_peak:g} "
                      f"piezo_reported_peak_frequency={peak_freq:g} malformed_lines={malformed}")
    except KeyboardInterrupt:
        print("\nStopped.")
    except serial.SerialException as exc:
        raise SystemExit(f"Serial error: {exc}") from exc


if __name__ == "__main__":
    main()
