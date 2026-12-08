"""Run explicit synthetic malformed-input checks and save a readable report."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from config import DATA_SOURCE, FS
from dataset import windows
from piezo import validate_piezo_config


PREFIX = "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS."
RESULTS = []


def record(name, expected, observed, passed):
    RESULTS.append((name, expected, observed, bool(passed)))


def expect_named_error(name, path, frame, expected_text):
    if frame is not None:
        frame.to_csv(path, index=False)
    try:
        windows(path, [])
    except (ValueError, TypeError, KeyError) as exc:
        observed = f"{type(exc).__name__}: {exc}"
        record(name, f"named error containing `{expected_text}`", observed,
               expected_text.lower() in str(exc).lower())
    except Exception as exc:
        record(name, f"named error containing `{expected_text}`",
               f"unexpected {type(exc).__name__}: {exc}", False)
    else:
        record(name, f"named error containing `{expected_text}`", "accepted input", False)


def healthy_frame(duration_s=2.5):
    t = np.arange(int(FS * duration_s), dtype=float) / FS
    return pd.DataFrame({
        "t": t,
        "ax": 0.1 * np.sin(2 * np.pi * 3 * t),
        "ay": 0.1 * np.cos(2 * np.pi * 4 * t),
        "az": 1.0 + 0.02 * np.sin(2 * np.pi * 2 * t),
    })


def run_checks():
    with TemporaryDirectory(prefix="solar-synthetic-inputs-") as folder_name:
        folder = Path(folder_name)

        expect_named_error(
            "missing accelerometer column", folder / "synthetic-missing-column.csv",
            pd.DataFrame({"t": [0.0, 0.001], "ax": [0.0, 0.1], "ay": [0.0, 0.1]}),
            "missing required column az",
        )
        expect_named_error(
            "non-numeric accelerometer sample", folder / "synthetic-nonnumeric.csv",
            pd.DataFrame({"t": [0.0, 0.001], "ax": [0.0, "bad"],
                          "ay": [0.0, 0.0], "az": [1.0, 1.0]}),
            "column ax contains non-numeric values",
        )
        expect_named_error(
            "decreasing timestamps", folder / "synthetic-decreasing-time.csv",
            pd.DataFrame({"t": [0.0, 0.002, 0.001], "ax": [0.0, 0.1, 0.0],
                          "ay": [0.0, 0.0, 0.0], "az": [1.0, 1.0, 1.0]}),
            "strictly increasing timestamps",
        )
        empty_path = folder / "synthetic-empty.csv"
        empty_path.write_text("", encoding="utf-8")
        expect_named_error("empty accelerometer file", empty_path, None, "file is empty")

        flat_path = folder / "synthetic-flat-30s.csv"
        t = np.arange(FS * 30 + 1, dtype=float) / FS
        pd.DataFrame({"t": t, "ax": np.zeros_like(t), "ay": np.zeros_like(t),
                      "az": np.zeros_like(t)}).to_csv(flat_path, index=False)
        _X, _y, flat_faults = windows(flat_path, [], return_faults=True)
        flat_ok = bool(flat_faults.any())
        record("flat accelerometer for 30 seconds", "SENSOR_FAULT, never NORMAL",
               f"{int(flat_faults.sum())} fault windows; NORMAL not emitted by input check", flat_ok)

        short_path = folder / "synthetic-short-gap.csv"
        short = healthy_frame()
        short.loc[500:549, "ax"] = np.nan  # 50 ms missing at the configured rate.
        short.to_csv(short_path, index=False)
        short_windows, _y, short_faults = windows(short_path, [], return_faults=True)
        expected_short_sample = np.interp(
            0.5, [499 / FS, 550 / FS], [healthy_frame().loc[499, "ax"], healthy_frame().loc[550, "ax"]]
        )
        interpolation_verified = (
            np.isfinite(short_windows).all()
            and np.isclose(short_windows[0, 500, 0], expected_short_sample, atol=1e-5)
        )
        short_ok = not bool(short_faults.any()) and interpolation_verified
        record("short sample gap under 0.1 seconds", "interpolated; no SENSOR_FAULT",
               f"interpolation_verified={interpolation_verified}; {int(short_faults.sum())} fault windows", short_ok)

        long_path = folder / "synthetic-long-gap.csv"
        long = healthy_frame()
        long.loc[500:649, "ax"] = np.nan  # 150 ms missing at the configured rate.
        long.to_csv(long_path, index=False)
        _X, _y, long_faults = windows(long_path, [], return_faults=True)
        long_ok = bool(long_faults.any())
        record("long sample gap over 0.1 seconds", "SENSOR_FAULT, never NORMAL",
               f"{int(long_faults.sum())} fault windows", long_ok)

        piezo_path = folder / "synthetic-piezo.csv"
        pd.DataFrame({"t": [0.0, 0.001], "piezo": [0.0, 0.2]}).to_csv(piezo_path, index=False)
        try:
            validate_piezo_config(True, None, 0.1)
        except ValueError as exc:
            observed = f"ValueError: {exc}"
            record("piezo enabled without PIEZO_FS", "named PIEZO_FS configuration error",
                   observed, "PIEZO_FS is unset" in str(exc))
        else:
            record("piezo enabled without PIEZO_FS", "named PIEZO_FS configuration error",
                   "accepted input", False)

        try:
            validate_piezo_config(True, 1000.0, None)
        except ValueError as exc:
            record("piezo enabled without calibrated threshold", "named threshold calibration error",
                   f"ValueError: {exc}", "PIEZO_SPIKE_THRESHOLD is unset" in str(exc))
        else:
            record("piezo enabled without calibrated threshold", "named threshold calibration error",
                   "accepted input", False)

    return RESULTS


def main():
    rows = run_checks()
    all_passed = all(row[3] for row in rows)
    report = [PREFIX, "# Synthetic input robustness checks", "",
              "All inputs below are generated locally for software checks. They are not field data.", "",
              "| Input | Expected behavior | Observed behavior | Result |",
              "|---|---|---|:---:|"]
    report.extend(
        f"| {name} | {expected} | {observed.replace('|', '\\|')} | {'PASS' if passed else 'FAIL'} |"
        for name, expected, observed, passed in rows
    )
    report.extend(["", "A malformed input is either rejected with a named error or classified as SENSOR_FAULT; it is never accepted as NORMAL.", ""])
    out = Path("outputs")
    out.mkdir(exist_ok=True)
    (out / "input_robustness.md").write_text("\n".join(report), encoding="utf-8")
    print(PREFIX)
    print(f"Input robustness: {sum(row[3] for row in rows)}/{len(rows)} checks passed.")
    for name, _expected, observed, passed in rows:
        print(f"{'PASS' if passed else 'FAIL'}: {name}: {observed}")
    print(f"Report: {out / 'input_robustness.md'}")
    print(PREFIX)
    if not all_passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
