"""Optional piezo CSV input. No ADC rate is assumed by default."""
from pathlib import Path

import numpy as np
import pandas as pd

from config import PIEZO_FS


def validate_piezo_config(enabled, sample_rate, spike_threshold):
    """Fail closed when piezo detection is enabled without measured settings."""
    if not enabled:
        return
    if sample_rate is None:
        raise ValueError("PIEZO_ENABLED is true but PIEZO_FS is unset; confirm the measured ADC sample rate.")
    if spike_threshold is None:
        raise ValueError("PIEZO_ENABLED is true but PIEZO_SPIKE_THRESHOLD is unset; calibrate it from sensor recordings.")


def load_piezo_csv(path):
    """Read a verified `t,piezo` CSV and check it against configured PIEZO_FS."""
    path = Path(path)
    if PIEZO_FS is None:
        raise ValueError(f"{path}: PIEZO_FS is unset; confirm the ADC sample rate before loading piezo data.")
    try:
        with path.open("r", encoding="utf-8-sig") as stream:
            first_line = stream.readline().strip()
        skip = 1 if first_line.startswith("SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS.") else 0
        frame = pd.read_csv(path, skiprows=skip, comment="#")
    except pd.errors.EmptyDataError as exc:
        raise ValueError(f"{path}: piezo CSV is empty or has no header") from exc
    if not {"t", "piezo"}.issubset(frame.columns):
        raise ValueError(f"{path}: expected CSV columns t,piezo; found {list(frame.columns)}.")
    for col in ("t", "piezo"):
        numeric = pd.to_numeric(frame[col], errors="coerce")
        if (frame[col].notna() & numeric.isna()).any():
            raise ValueError(f"{path}: column {col} contains non-numeric values")
        frame[col] = numeric
    times = frame["t"].to_numpy(dtype=float)
    values = frame["piezo"].to_numpy(dtype=float)
    if len(times) < 2 or len(values) != len(times):
        raise ValueError(f"{path}: need at least two matching t,piezo samples.")
    if not np.isfinite(times).all() or not np.isfinite(values).all() or np.any(np.diff(times) <= 0):
        raise ValueError(f"{path}: t and piezo must be finite, and t must strictly increase.")
    measured_fs = 1.0 / np.median(np.diff(times))
    if not np.isclose(measured_fs, float(PIEZO_FS), rtol=0.05):
        raise ValueError(f"{path}: measured rate {measured_fs:.3f} Hz does not match configured PIEZO_FS={PIEZO_FS} Hz.")
    return {"t": times, "piezo": values, "fs": float(PIEZO_FS), "source": str(path)}
