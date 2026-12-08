"""Dataset-named adapters for manually declared lab waveform files.

Raw public-dataset layouts vary. These functions never infer which column is
the waveform or where picks are stored: each dataset folder must contain the
documented lab_manifest.csv declaration.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import loadmat

from config import LAB_FS_MIN

SUPPORTED = {".csv", ".txt", ".mat", ".npz", ".xlsx", ".xls"}


def _read_declared_column(path, column, sheet=None):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Declared data file is missing: {path}")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"{path}: unsupported declared file type {suffix!r}; expected CSV, TXT, MAT, NPZ, or XLSX.")
    if suffix in {".csv", ".txt"}:
        frame = pd.read_csv(path, sep=None if suffix == ".txt" else ",", engine="python")
        if column in frame.columns:
            values = frame[column].to_numpy(dtype=float)
        elif str(column).isdigit():
            frame = pd.read_csv(path, sep=None if suffix == ".txt" else ",", engine="python", header=None)
            index = int(column)
            if index >= frame.shape[1]:
                raise ValueError(f"{path}: declared zero-based column {index} is outside shape {frame.shape}.")
            values = frame.iloc[:, index].to_numpy(dtype=float)
        else:
            raise ValueError(f"{path}: declared column {column!r} is absent; found {list(frame.columns)}.")
    elif suffix in {".xlsx", ".xls"}:
        frame = pd.read_excel(path, sheet_name=sheet or 0)
        if column not in frame.columns:
            raise ValueError(f"{path}: declared column {column!r} is absent; found {list(frame.columns)}.")
        values = frame[column].to_numpy(dtype=float)
    elif suffix == ".npz":
        with np.load(path, allow_pickle=False) as archive:
            if column not in archive.files:
                raise ValueError(f"{path}: declared array {column!r} is absent; found {archive.files}.")
            values = np.asarray(archive[column], dtype=float).squeeze()
    else:
        content = loadmat(path)
        if column not in content:
            names = [key for key in content if not key.startswith("__")]
            raise ValueError(f"{path}: declared array {column!r} is absent; found {names}.")
        values = np.asarray(content[column], dtype=float).squeeze()
    if values.ndim != 1 or len(values) < 2 or not np.isfinite(values).all():
        raise ValueError(f"{path}: declared channel {column!r} must be a finite 1-D array with at least two samples.")
    return values


def _manifest_dataset(dataset, folder):
    folder = Path(folder)
    manifest = folder / "lab_manifest.csv"
    if not manifest.is_file():
        candidates = sorted(path for path in folder.rglob("*") if path.is_file()) if folder.is_dir() else []
        filename = candidates[0] if candidates else folder
        raise ValueError(
            f"{dataset}: {filename} has no verified waveform column, sample rate, or pick mapping. "
            "Create lab_manifest.csv using data/external/README.txt after inspecting the files."
        )
    table = pd.read_csv(manifest)
    expected = {"waveform_file", "sample_rate_hz", "channel", "picks_file", "picks_column", "picks_unit"}
    if "sample_rate_hz" not in table.columns:
        waveform = table.iloc[0].get("waveform_file", folder.name) if len(table) else folder.name
        raise ValueError(f"{folder / str(waveform)}: sample rate is missing; add sample_rate_hz to {manifest}.")
    if not expected.issubset(table.columns) or len(table) != 1:
        raise ValueError(
            f"{manifest}: expected exactly one row and columns {sorted(expected)}; "
            "this importer accepts one continuous recording at a time."
        )
    row = table.iloc[0]
    waveform = (folder / str(row.waveform_file)).resolve()
    picks_file = (folder / str(row.picks_file)).resolve()
    try:
        waveform.relative_to(folder.resolve())
        picks_file.relative_to(folder.resolve())
    except ValueError as exc:
        raise ValueError(f"{manifest}: declared files must stay inside {folder}.") from exc
    try:
        fs = float(row.sample_rate_hz)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{manifest}: sample_rate_hz is missing or invalid for {waveform.name}.") from exc
    if not np.isfinite(fs) or fs < LAB_FS_MIN:
        raise ValueError(f"{waveform}: sample rate {fs:g} Hz is below LAB_FS_MIN={LAB_FS_MIN} Hz.")
    channel = _read_declared_column(waveform, str(row.channel), getattr(row, "sheet", None))
    picks = _read_declared_column(picks_file, str(row.picks_column), getattr(row, "picks_sheet", None))
    unit = str(row.picks_unit).strip().lower()
    if unit == "samples":
        picks = picks / fs
    elif unit != "seconds":
        raise ValueError(f"{manifest}: picks_unit must be 'seconds' or 'samples', got {unit!r}.")
    duration = len(channel) / fs
    if len(picks) == 0 or (picks < 0).any() or (picks >= duration).any():
        raise ValueError(f"{manifest}: picks for {waveform.name} must fall inside its {duration:.3f}s recording.")
    return {"fs": fs, "channel": channel, "picks_s": np.sort(picks),
            "name": f"{dataset}:{waveform.name}", "waveform_file": str(waveform),
            "picks_file": str(picks_file)}


def load_oshima(folder):
    """Load an explicitly mapped Oshima recording; raw AEW snippets need conversion first."""
    return _manifest_dataset("oshima", folder)


def load_stanford(folder):
    """Load an explicitly mapped Stanford continuous waveform recording."""
    return _manifest_dataset("stanford", folder)


def load_lbnl(folder):
    """Load an explicitly mapped LBNL continuous waveform recording."""
    return _manifest_dataset("lbnl", folder)


def load_purdue(folder):
    """Purdue is excluded from pretraining; this function is for inspection only."""
    raise ValueError(f"purdue: excluded by config; no training loader is enabled for {folder}.")


def load_ucl(folder):
    """UCL is excluded from pretraining; this function is for inspection only."""
    raise ValueError(f"ucl: excluded by config; no training loader is enabled for {folder}.")


def load_rock_impact_4tu(folder):
    """Rock Impact 4TU is excluded from pretraining."""
    raise ValueError(f"rock_impact_4tu: excluded by config; no training loader is enabled for {folder}.")


LOADERS = {
    "oshima": load_oshima,
    "stanford": load_stanford,
    "lbnl": load_lbnl,
    "purdue": load_purdue,
    "ucl": load_ucl,
    "rock_impact_4tu": load_rock_impact_4tu,
}


def load_dataset(name, folder):
    if name not in LOADERS:
        raise ValueError(f"Unknown lab dataset {name!r}; no layout mapping is defined.")
    return LOADERS[name](folder)
