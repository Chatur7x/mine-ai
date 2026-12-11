"""Generate deterministic, synthetic-only benchmark sessions of a chosen size."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DISCLAIMER = "SYNTHETIC DEMO. No real field data. No accuracy claim."
DURATION_S = 40
PROFILES = (
    ("quiet_baseline", 0.012, 0.00, 0.000),
    ("low_rumble", 0.015, 4.0, 0.025),
    ("machine_hum", 0.014, 50.0, 0.014),
    ("wind_shake", 0.016, 0.7, 0.035),
    ("loose_mount", 0.018, 12.0, 0.025),
    ("high_noise", 0.035, 0.0, 0.000),
    ("intermittent_bumps", 0.018, 0.0, 0.000),
    ("layered_vibration", 0.020, 22.0, 0.022),
    ("baseline_drift", 0.014, 0.3, 0.030),
    ("low_frequency_rumble", 0.015, 6.0, 0.018),
)
EVENTS = ((3.0, "BREAK", 0.30), (9.0, "CRACK", 0.10),
          (15.0, "MOVEMENT", 0.55), (21.0, "BREAK", 0.30),
          (27.0, "CRACK", 0.10), (33.0, "MOVEMENT", 0.55))


def generate(output: Path, sessions: int, seed: int = 3817) -> dict:
    if sessions < 10:
        raise ValueError("Use at least 10 sessions so train, validation, and test splits are possible.")
    output = output.resolve()
    raw = output / "raw"
    labels_path = output / "labels.csv"
    scenarios_path = output / "scenarios.csv"
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Refusing to overwrite a non-empty benchmark folder: {output}")
    raw.mkdir(parents=True, exist_ok=True)
    labels: list[dict] = []
    scenarios: list[dict] = []
    rate = 1000
    t = np.arange(rate * DURATION_S, dtype=np.float64) / rate

    for index in range(1, sessions + 1):
        session = f"b{index:03d}"
        profile, noise_std, ambient_hz, ambient_amp = PROFILES[(index - 1) % len(PROFILES)]
        rng = np.random.default_rng(seed + index)
        angle = (index % 20) * np.pi / 100
        gravity = np.array([np.sin(angle) * 0.08, np.cos(angle) * 0.05,
                            np.sqrt(1 - 0.08**2 - 0.05**2)])
        accel = rng.normal(0.0, noise_std, (len(t), 3)) + gravity
        if ambient_hz:
            ambient = ambient_amp * np.sin(2 * np.pi * ambient_hz * t)
            accel += ambient[:, None] * np.array([0.8, 0.4, 0.25])
        accel[:, 0] += 0.006 * np.sin(2 * np.pi * 0.18 * t + index)
        accel[:, 1] += 0.004 * np.sin(2 * np.pi * 0.11 * t + 0.5 * index)

        cursor = 0.0
        for start, kind, duration in EVENTS:
            mask = (t >= start) & (t < start + duration)
            local = t[mask] - start
            if kind == "BREAK":
                phase = 2 * np.pi * (65 + 75 * local) * local
                envelope = np.exp(-8 * local)
                amplitude = 0.42 + 0.04 * (index % 4)
            elif kind == "CRACK":
                phase = 2 * np.pi * (125 + 20 * local) * local
                envelope = np.exp(-28 * local)
                amplitude = 0.34 + 0.03 * (index % 3)
            else:
                phase = 2 * np.pi * 7.0 * local
                envelope = np.sin(np.pi * local / duration) ** 2
                amplitude = 0.24 + 0.02 * (index % 3)
            accel[mask] += (amplitude * envelope * np.sin(phase))[:, None] * np.array([1.0, 0.62, 0.28])
            labels.append({"session": session, "start_s": start, "end_s": start + duration,
                           "event_type": kind})
            if start > cursor:
                labels.append({"session": session, "start_s": cursor, "end_s": start,
                               "event_type": "NOISE"})
            cursor = start + duration
        if cursor < DURATION_S:
            labels.append({"session": session, "start_s": cursor, "end_s": DURATION_S,
                           "event_type": "NOISE"})

        if profile == "intermittent_bumps":
            for bump_at in (6.5, 25.5):
                mask = (t >= bump_at) & (t < bump_at + 0.05)
                accel[mask, 0] += 0.12 * np.exp(-35 * (t[mask] - bump_at))

        with (raw / f"{session}.csv").open("w", encoding="utf-8", newline="") as stream:
            stream.write(DISCLAIMER + "\n")
            pd.DataFrame({"t": t, "ax": accel[:, 0], "ay": accel[:, 1],
                          "az": accel[:, 2]}).to_csv(stream, index=False)
        scenarios.append({"session": session, "profile": profile, "sample_rate_hz": rate,
                          "duration_s": DURATION_S, "events_per_session": len(EVENTS),
                          "data_source": "synthetic"})

    for path, frame in ((labels_path, pd.DataFrame(labels)),
                        (scenarios_path, pd.DataFrame(scenarios))):
        with path.open("w", encoding="utf-8", newline="") as stream:
            stream.write(DISCLAIMER + "\n")
            frame.to_csv(stream, index=False)
    return {"sessions": sessions, "events": sessions * len(EVENTS),
            "noise_intervals": sum(row["event_type"] == "NOISE" for row in labels),
            "duration_s_per_session": DURATION_S, "output": str(output)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sessions", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=3817)
    args = parser.parse_args()
    print(generate(args.output, args.sessions, args.seed))


if __name__ == "__main__":
    main()
