"""Create deterministic synthetic sensor profiles, never field data."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from config import FS, SYNTHETIC_LABELS, SYNTHETIC_RAW_DIR, SYNTHETIC_PIEZO_SPIKE_THRESHOLD

PREFIX = "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS."
PROFILES = [
    ("quiet_baseline", 0.012, 0.00, 0.00),
    ("low_rumble", 0.015, 4.0, 0.025),
    ("mechanical_hum", 0.014, 50.0, 0.014),
    ("wind_shake", 0.016, 0.7, 0.035),
    ("loose_mount", 0.018, 12.0, 0.025),
    ("high_noise", 0.035, 0.0, 0.0),
    ("intermittent_bumps", 0.018, 0.0, 0.0),
    ("layered_vibration", 0.020, 22.0, 0.022),
    ("drifting_baseline", 0.014, 0.3, 0.030),
    ("piezo_only_disturbance", 0.015, 6.0, 0.018),
]
EVENT_TYPES = ("BREAK", "CRACK", "MOVEMENT", "BREAK", "CRACK", "MOVEMENT")
EVENT_TIMES = (3.0, 9.0, 15.0, 21.0, 27.0, 33.0)
DURATION_S = 40


def check_existing(paths):
    for path in paths:
        if path.is_file() and path.open("r", encoding="utf-8-sig").readline().strip() != PREFIX:
            raise ValueError(f"Refusing to overwrite non-synthetic or unmarked input: {path}")


def main():
    raw = Path(SYNTHETIC_RAW_DIR)
    labels_path = Path(SYNTHETIC_LABELS)
    scenarios_path = labels_path.with_name("scenarios.csv")
    recordings = sorted(raw.glob("*.csv")) if raw.exists() else []
    generated = [*recordings, *([labels_path] if labels_path.exists() else []),
                 *([scenarios_path] if scenarios_path.exists() else [])]
    if generated and "--regenerate-synthetic" not in sys.argv:
        if labels_path.exists() and any(not p.stem.endswith("_piezo") for p in recordings):
            check_existing(generated)
            print("Synthetic files already exist; verified banners and retained samples.")
            return
        raise FileExistsError("Synthetic fixture is incomplete; use --regenerate-synthetic to rebuild marked demo files.")
    if generated:
        check_existing(generated)
        for path in generated:
            path.unlink()

    raw.mkdir(parents=True, exist_ok=True)
    labels_path.parent.mkdir(parents=True, exist_ok=True)
    t = np.arange(FS * DURATION_S, dtype=np.float64) / FS
    labels, scenario_rows = [], []
    for number, (profile, noise_std, ambient_hz, ambient_amp) in enumerate(PROFILES, start=1):
        session = f"s{number:02d}"
        rng = np.random.default_rng(8100 + number)
        angle = (number - 1) * np.pi / 20
        gravity = np.array([np.sin(angle) * 0.08, np.cos(angle) * 0.05,
                            np.sqrt(1 - 0.08**2 - 0.05**2)])
        accel = rng.normal(0.0, noise_std, (len(t), 3)) + gravity
        if ambient_hz:
            ambient = ambient_amp * np.sin(2 * np.pi * ambient_hz * t)
            accel += ambient[:, None] * np.array([0.8, 0.4, 0.25])
        accel[:, 0] += 0.006 * np.sin(2 * np.pi * 0.18 * t + number)
        accel[:, 1] += 0.004 * np.sin(2 * np.pi * 0.11 * t + 0.5 * number)
        piezo = rng.normal(0.0, 0.003, len(t))
        if profile == "intermittent_bumps":
            for bump_at in (6.5, 25.5):
                mask = (t >= bump_at) & (t < bump_at + 0.05)
                accel[mask, 0] += 0.12 * np.exp(-35 * (t[mask] - bump_at))

        for start_s, event_type in zip(EVENT_TIMES, EVENT_TYPES):
            duration = {"BREAK": 0.30, "CRACK": 0.10, "MOVEMENT": 0.55}[event_type]
            mask = (t >= start_s) & (t < start_s + duration)
            local = t[mask] - start_s
            if event_type == "BREAK":
                phase = 2 * np.pi * (65 + 75 * local) * local
                envelope = np.exp(-8 * local)
                amplitude = 0.42 + 0.04 * (number % 4)
            elif event_type == "CRACK":
                phase = 2 * np.pi * (125 + 20 * local) * local
                envelope = np.exp(-28 * local)
                amplitude = 0.34 + 0.03 * (number % 3)
            else:
                phase = 2 * np.pi * 7.0 * local
                envelope = np.sin(np.pi * local / duration) ** 2
                amplitude = 0.24 + 0.02 * (number % 3)
            accel[mask] += (amplitude * envelope * np.sin(phase))[:, None] * np.array([1.0, 0.62, 0.28])
            if event_type in {"BREAK", "CRACK"}:
                piezo[mask] += 0.72 * envelope * np.sin(2 * np.pi * 145 * local)
            labels.append({"session": session, "start_s": start_s,
                           "end_s": start_s + duration, "event_type": event_type})

        # The synthetic fixture knows exactly which spans received inserted events.
        # Mark only the complementary generated spans as synthetic NOISE examples.
        cursor = 0.0
        for start_s, event_type in zip(EVENT_TIMES, EVENT_TYPES):
            end_s = start_s + {"BREAK": 0.30, "CRACK": 0.10, "MOVEMENT": 0.55}[event_type]
            if start_s > cursor:
                labels.append({"session": session, "start_s": cursor,
                               "end_s": start_s, "event_type": "NOISE"})
            cursor = end_s
        if cursor < DURATION_S:
            labels.append({"session": session, "start_s": cursor,
                           "end_s": DURATION_S, "event_type": "NOISE"})

        if profile == "piezo_only_disturbance":
            spike_at = 37.0
            mask = (t >= spike_at) & (t < spike_at + 0.12)
            local = t[mask] - spike_at
            piezo[mask] += 0.72 * np.exp(-20 * local) * np.sin(2 * np.pi * 145 * local)

        for suffix, frame in (
            ("", pd.DataFrame({"t": t, "ax": accel[:, 0], "ay": accel[:, 1], "az": accel[:, 2]})),
            ("_piezo", pd.DataFrame({"t": t, "piezo": piezo})),
        ):
            with (raw / f"{session}{suffix}.csv").open("w", encoding="utf-8", newline="") as stream:
                stream.write(PREFIX + "\n")
                frame.to_csv(stream, index=False)
        scenario_rows.append({"session": session, "profile": profile,
                              "sample_rate_hz": FS, "duration_s": DURATION_S,
                              "event_types": "BREAK;CRACK;MOVEMENT",
                              "demo_piezo_threshold_only": SYNTHETIC_PIEZO_SPIKE_THRESHOLD})

    for path, frame in ((labels_path, pd.DataFrame(labels)),
                        (scenarios_path, pd.DataFrame(scenario_rows))):
        with path.open("w", encoding="utf-8", newline="") as stream:
            stream.write(PREFIX + "\n")
            frame.to_csv(stream, index=False)
    print(f"Created synthetic demo only: {len(PROFILES)} profiles, {len(labels)} synthetic labels, paired accelerometer/piezo CSVs.")


if __name__ == "__main__":
    main()
