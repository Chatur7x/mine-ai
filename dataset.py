"""Load sessions, flag bad windows, and make session-isolated windows."""
from pathlib import Path

import numpy as np
import pandas as pd

from config import (DATA_SOURCE, FS, HOP_S, LABELS, RAW_DIR,
                    SYNTHETIC_LABELS, SYNTHETIC_RAW_DIR, WIN)
from features import resample_uniform
from sensor_fusion import sensor_fault_status

CSV_ERROR = "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS."


def _read_input_csv(path):
    path = Path(path)
    with path.open("r", encoding="utf-8-sig") as stream:
        first_line = stream.readline().strip()
    skip = 1 if first_line.startswith("SYNTHETIC DEMO") else 0
    try:
        return pd.read_csv(path, comment="#", skiprows=skip)
    except pd.errors.EmptyDataError as exc:
        raise ValueError(f"{path}: file is empty or has no CSV header") from exc


def load_labels():
    """Return event intervals only; NOISE intervals are never counted as events."""
    events, _noise = load_annotations()
    return events


def load_annotations():
    """Load explicit EVENT and NOISE intervals, keeping unknown time unlabeled."""
    path = Path(SYNTHETIC_LABELS if DATA_SOURCE == "synthetic" else LABELS)
    if not path.is_file():
        raise FileNotFoundError(f"Labels file not found: {path}. Create it with columns session,start_s,end_s.")
    df = _read_input_csv(path)
    required = {"session", "start_s", "end_s"}
    if not required.issubset(df.columns):
        missing = sorted(required - set(df.columns))
        raise ValueError(f"{path}: missing label column(s) {missing}")
    for col in ("start_s", "end_s"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any():
            raise ValueError(f"{path}: column {col} contains non-numeric or missing values")
    if (df["end_s"] <= df["start_s"]).any():
        raise ValueError(f"{path}: column end_s must be greater than start_s")
    if "event_type" not in df.columns:
        df["event_type"] = "EVENT"
    df["event_type"] = df["event_type"].fillna("").astype(str).str.strip().str.upper()
    invalid = ~df["event_type"].isin({"EVENT", "NOISE", "BREAK", "CRACK", "MOVEMENT"})
    if invalid.any():
        values = sorted(set(df.loc[invalid, "event_type"]))
        raise ValueError(f"{path}: unsupported event_type value(s) {values}; use EVENT, documented event names, or NOISE")
    df["interval_type"] = np.where(df["event_type"].eq("NOISE"), "noise", "event")
    events, noise = {}, {}
    for session, group in df.groupby("session"):
        event_rows = group[group["interval_type"] == "event"]
        noise_rows = group[group["interval_type"] == "noise"]
        event_intervals = list(zip(event_rows.start_s.astype(float), event_rows.end_s.astype(float)))
        noise_intervals = list(zip(noise_rows.start_s.astype(float), noise_rows.end_s.astype(float)))
        for event_start, event_end in event_intervals:
            if any(noise_start < event_end and noise_end > event_start
                   for noise_start, noise_end in noise_intervals):
                raise ValueError(f"{path}: EVENT and NOISE intervals overlap for session {session!r}")
        events[str(session)] = event_intervals
        noise[str(session)] = noise_intervals
    return events, noise


def load_sessions():
    if DATA_SOURCE not in {"real", "synthetic"}:
        raise ValueError("DATA_SOURCE must be either 'real' or 'synthetic'.")
    raw_dir = Path(SYNTHETIC_RAW_DIR if DATA_SOURCE == "synthetic" else RAW_DIR)
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Raw data folder not found: {raw_dir}. Add <session>.csv recordings.")
    events, noise = load_annotations()
    paths = sorted(path for path in raw_dir.glob("*.csv") if not path.stem.endswith("_piezo"))
    if not paths:
        raise FileNotFoundError(f"No session CSV files found in {raw_dir}.")
    valid, failures = {}, []
    for path in paths:
        try:
            # Validate each session independently so one malformed file does not hide usable files.
            windows(path, events.get(path.stem, []), noise.get(path.stem, []))
            valid[path.stem] = (path, events.get(path.stem, []), noise.get(path.stem, []))
        except (ValueError, TypeError, KeyError) as exc:
            message = f"{path}: {exc}"
            failures.append(message)
            print(f"SESSION SKIPPED: {message}")
    if not valid:
        detail = "; ".join(failures) if failures else "no usable session CSV files"
        raise ValueError(f"No valid sessions found in {raw_dir}: {detail}")
    return valid


def _parse_accelerometer(path):
    df = _read_input_csv(path)
    required = ("t", "ax", "ay", "az")
    for col in required:
        if col not in df.columns:
            raise ValueError(f"missing required column {col}")
    if df.empty:
        raise ValueError("file has a header but no data rows")
    for col in required:
        original = df[col]
        numeric = pd.to_numeric(original, errors="coerce")
        malformed = original.notna() & numeric.isna()
        if malformed.any():
            raise ValueError(f"column {col} contains non-numeric values")
        df[col] = numeric
    t = df["t"].to_numpy(dtype=float)
    if not np.isfinite(t).all():
        raise ValueError("column t contains NaN, infinite, or non-numeric values")
    if len(t) < 2 or np.any(np.diff(t) <= 0):
        raise ValueError("column t must contain at least two strictly increasing timestamps")
    return t, df[["ax", "ay", "az"]].to_numpy(dtype=float)


def windows(path, events, noise_intervals=None, return_times=False, return_faults=False):
    t, values = _parse_accelerometer(path)
    source_dt = float(np.median(np.diff(t)))
    if source_dt <= 0:
        raise ValueError("column t has a non-positive sample interval")
    # Interpolate only short missing-value runs; longer runs remain faulted.
    interpolated = pd.DataFrame(values).interpolate(method="linear", limit_area="inside")
    filled = interpolated.to_numpy(dtype=float)
    missing = ~np.isfinite(values)
    long_missing = np.zeros(len(t), dtype=bool)
    for axis in range(values.shape[1]):
        indices = np.flatnonzero(missing[:, axis])
        if not len(indices):
            continue
        groups = np.split(indices, np.where(np.diff(indices) != 1)[0] + 1)
        for group in groups:
            duration = (len(group) + 1) * source_dt
            if duration >= 0.1:
                long_missing[group] = True
            elif not np.isfinite(filled[group, axis]).all():
                long_missing[group] = True
    still_bad = ~np.isfinite(filled)
    if still_bad.any():
        # Keep fault samples numerically safe for feature extraction; the fault mask is preserved.
        for axis in range(filled.shape[1]):
            finite = np.isfinite(filled[:, axis])
            if not finite.any():
                long_missing[:] = True
                filled[:, axis] = 0.0
            else:
                filled[~finite, axis] = np.interp(t[~finite], t[finite], filled[finite, axis])
                long_missing |= ~finite
    origin = t[0]
    relative_t = t - origin
    # A timestamp gap >=0.1s marks its reconstructed interval as a fault.
    time_gap = np.diff(relative_t) >= 0.1
    data = resample_uniform(relative_t, filled)
    hop = int(HOP_S * FS)
    X, y, starts, faults = [], [], [], []
    source_indices = np.searchsorted(relative_t, np.arange(len(data)) / FS, side="left")
    source_indices = np.clip(source_indices, 0, len(relative_t) - 1)
    sample_fault = long_missing[source_indices]
    gap_fault = np.zeros(len(data), dtype=bool)
    grid_times = np.arange(len(data)) / FS
    for idx in np.flatnonzero(time_gap):
        gap_fault |= (grid_times >= relative_t[idx]) & (grid_times < relative_t[idx + 1])
    sample_fault |= gap_fault
    flat_fault = np.zeros(len(data), dtype=bool)
    chunk = int(30 * FS)
    if len(data) >= chunk:
        for left in range(0, len(data) - chunk + 1, max(1, int(HOP_S * FS))):
            right = left + chunk
            if np.all(np.ptp(data[left:right], axis=0) <= 1e-9):
                flat_fault[left:right] = True
    sample_fault |= flat_fault
    for start in range(0, len(data) - WIN + 1, hop):
        start_s, end_s = start / FS, (start + WIN) / FS
        positive = any(es < end_s and ee > start_s for es, ee in events)
        covered_by_noise = (noise_intervals is None or any(
            ns <= start_s and ne >= end_s for ns, ne in noise_intervals
        ))
        if not positive and not covered_by_noise:
            continue
        end = start + WIN
        x_window = data[start:end].copy()
        fault = bool(np.any(sample_fault[start:end]))
        fault |= sensor_fault_status(np.arange(WIN) / FS, x_window[:, 0], WIN / FS)[0]
        X.append(x_window)
        y.append(int(positive))
        starts.append(start_s)
        faults.append(fault)
    if not X:
        raise ValueError("recording is too short to make one full analysis window")
    result = [np.asarray(X, dtype=np.float32), np.asarray(y, dtype=np.int64)]
    if return_times:
        result.append(np.asarray(starts, dtype=np.float64))
    if return_faults:
        result.append(np.asarray(faults, dtype=bool))
    return tuple(result)


def build_all(return_times=False, return_faults=False):
    xs, ys, groups, all_starts, all_faults = [], [], [], [], []
    for session, (path, events, noise) in load_sessions().items():
        window_result = windows(path, events, noise,
                                return_times=return_times, return_faults=return_faults)
        X, y = window_result[:2]
        if len(y) == 0:
            raise ValueError(f"Session {session} in {path} is too short to make a full window.")
        xs.append(X)
        ys.append(y)
        groups.extend([session] * len(y))
        offset = 2
        if return_times:
            all_starts.append(window_result[offset]); offset += 1
        if return_faults:
            all_faults.append(window_result[offset])
    result = [np.concatenate(xs), np.concatenate(ys), np.asarray(groups)]
    if return_times:
        result.append(np.concatenate(all_starts))
    if return_faults:
        result.append(np.concatenate(all_faults))
    return tuple(result)
