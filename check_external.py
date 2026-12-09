"""Inspect user-placed lab AE files and validate only declared layouts."""
import re
import struct
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import loadmat, whosmat

from config import LAB_DATASETS, LAB_EXCLUDED, LAB_RAW_DIR
from external.lab_loaders import load_dataset
from external.lab_windows import lab_windows


RATE_RE = re.compile(r"(sample\s*rate|sampling\s*(?:rate|frequency)|\bfs\b)[^\n\r]{0,40}?([0-9]+(?:\.[0-9]+)?)\s*(Hz|kHz|MHz)", re.I)
RATE_NAME_RE = re.compile(r"sample.?rate|sampling.?frequency|^fs(?:_hz)?$", re.I)


def _rate_in_text(text):
    found = []
    for match in RATE_RE.finditer(text):
        value = float(match.group(2))
        unit = match.group(3).lower()
        factor = {"hz": 1, "khz": 1_000, "mhz": 1_000_000}[unit]
        found.append(f"{value * factor:g} Hz ({match.group(0).strip()})")
    return sorted(set(found))


def inspect_file(path):
    path = Path(path)
    print(f"  FILE {path.name} | {path.stat().st_size} bytes")
    suffix = path.suffix.lower()
    if suffix in {".csv", ".txt", ".ps0", ".pad"}:
        raw = path.read_text(encoding="utf-8", errors="replace")
        lines = raw.splitlines()
        print(f"    text lines={len(lines)} preview={lines[:2]}")
        if suffix in {".csv", ".txt"}:
            try:
                frame = pd.read_csv(path, nrows=5, sep="," if suffix == ".csv" else None,
                                     engine="python")
                print(f"    columns={list(frame.columns)} sample_shape={frame.shape}")
                for column in frame.columns:
                    if RATE_NAME_RE.search(str(column)):
                        print(f"    sample-rate column {column!r} values={frame[column].tolist()}")
            except Exception as exc:
                print(f"    CSV parse: {type(exc).__name__}: {exc}")
        rates = _rate_in_text(raw[:100_000])
        print(f"    sample-rate text={rates or 'not found'}")
    elif suffix == ".npz":
        with np.load(path, allow_pickle=False) as archive:
            print(f"    arrays={[(key, archive[key].shape) for key in archive.files]}")
            for key in archive.files:
                if RATE_NAME_RE.search(key):
                    print(f"    sample-rate array {key!r} values={np.asarray(archive[key]).reshape(-1)[:5].tolist()}")
    elif suffix == ".mat":
        arrays = whosmat(path)
        print(f"    arrays={arrays}")
        rate_names = [name for name, _shape, _kind in arrays if RATE_NAME_RE.search(name)]
        if rate_names:
            mat = loadmat(path, variable_names=rate_names)
            for key in rate_names:
                print(f"    sample-rate array {key!r} values={np.asarray(mat[key]).reshape(-1)[:5].tolist()}")
    elif suffix in {".xlsx", ".xls"}:
        sheets = pd.read_excel(path, sheet_name=None, nrows=5)
        print(f"    sheets={[(name, list(frame.columns), frame.shape) for name, frame in sheets.items()]}")
        for name, frame in sheets.items():
            for column in frame.columns:
                if RATE_NAME_RE.search(str(column)):
                    print(f"    sample-rate sheet={name!r} column={column!r} values={frame[column].tolist()}")
    elif suffix == ".aew":
        content = path.read_bytes()
        if len(content) < 10:
            raise ValueError(f"{path}: AEW header is shorter than 10 bytes.")
        event, sensors, sample_count, sample_rate_mhz = struct.unpack_from("<ihhh", content)
        print(f"    AEW header event={event} sensors={sensors} samples={sample_count} sample_rate={sample_rate_mhz} MHz")
    else:
        try:
            preview = path.read_text(encoding="utf-8", errors="replace")[:180]
            print(f"    text preview={preview!r}")
        except OSError as exc:
            print(f"    preview unavailable: {exc}")


def inspect_dataset(name, folder):
    files = sorted(p for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else []
    if not files:
        if name in LAB_EXCLUDED:
            return "EXCLUDED", f"listed in LAB_EXCLUDED; no files in {folder}"
        return "MISSING", f"no files in {folder}"
    print(f"\n{name}: {len(files)} file(s)")
    for path in files:
        try:
            inspect_file(path)
        except Exception as exc:
            print(f"    UNREADABLE FILE {path.name}: {type(exc).__name__}: {exc}")
    if name in LAB_EXCLUDED:
        return "EXCLUDED", "listed in LAB_EXCLUDED"
    try:
        recording = load_dataset(name, folder)
        X, y, _sources = lab_windows(recording)
        positives = int(np.sum(y == 1))
        negatives = int(np.sum(y == 0))
        if positives == 0 or negatives == 0:
            return "UNREADABLE", f"mapped waveform has {positives} positive and {negatives} negative windows; both are needed"
        print(f"    mapped fs={recording['fs']:g} Hz, samples={len(recording['channel'])}, windows={len(y)}, positives={positives}, negatives={negatives}")
        return "READY", f"{positives} positive / {negatives} negative windows"
    except Exception as exc:
        return "UNREADABLE", f"{type(exc).__name__}: {exc}"


def main():
    root = Path(LAB_RAW_DIR)
    print(f"Inspecting manually placed lab data in {root.resolve()}")
    rows = []
    configured = list(dict.fromkeys([*LAB_DATASETS, *LAB_EXCLUDED]))
    for name in configured:
        status, detail = inspect_dataset(name, root / name)
        rows.append((name, status, detail))
    extras = sorted(p for p in root.iterdir() if p.is_dir() and p.name not in configured) if root.exists() else []
    for folder in extras:
        status, detail = inspect_dataset(folder.name, folder)
        if folder.name not in LAB_EXCLUDED:
            # Inventory-only folders are not automatically made training sources.
            # Preserve an accurate missing/inspection result without implying corruption.
            status, detail = "INSPECTION ONLY", "not configured for training; no loader is selected"
        rows.append((folder.name, status, detail))
    print("\nDATASET STATUS")
    for name, status, detail in rows:
        print(f"{name:18} {status:10} {detail}")
    return rows


if __name__ == "__main__":
    main()
