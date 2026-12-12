"""Train and compare paired synthetic accelerometer + piezo RF models.

This is a software experiment on generated signals. It does not establish
performance for an ESP32 installation or real mine/rock events.
"""
import json
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from config import (DATA_SOURCE, FS, MODEL_DIR,
                    SYNTHETIC_RAW_DIR, TARGET_RECALL, TEST_SESSIONS, VAL_SESSIONS, WIN)
from dataset import _read_input_csv, load_sessions, windows
from features import BAND_ALL, bandpass, features
from metrics import pick_threshold, score, select_model_by_validation
from piezo import load_piezo_csv

DISCLAIMER = "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS."


def piezo_features(window):
    values = np.asarray(window, dtype=np.float32)
    if values.shape != (WIN,) or not np.isfinite(values).all():
        raise ValueError(f"piezo window must contain {WIN} finite samples")
    filtered = bandpass(values - values.mean(), *BAND_ALL)
    rms = float(np.sqrt(np.mean(filtered ** 2)) + 1e-12)
    peak = float(np.max(np.abs(filtered)))
    power = np.abs(np.fft.rfft(filtered)) ** 2
    freqs = np.fft.rfftfreq(WIN, 1.0 / FS)
    total = float(power.sum()) + 1e-12

    def fraction(lo, hi):
        selected = (freqs >= lo) & (freqs < hi)
        return float(power[selected].sum() / total)

    return np.asarray([
        rms, peak, peak / rms,
        float((freqs * power).sum() / total),
        float(freqs[power.argmax()]),
        fraction(1, 10), fraction(10, 50), fraction(50, 200),
        float(np.mean(np.diff(np.signbit(filtered)) != 0)),
    ], dtype=np.float32)


def combined_features(accel_window, piezo_window):
    """Return existing 16 accelerometer features plus 9 piezo waveform features."""
    accel = np.asarray(accel_window, dtype=np.float32)
    if accel.shape != (WIN, 3) or not np.isfinite(accel).all():
        raise ValueError(f"accelerometer window must have shape ({WIN}, 3) and finite values")
    return np.concatenate([features(accel), piezo_features(piezo_window)]).astype(np.float32)


def load_paired_windows():
    raw_dir = Path(SYNTHETIC_RAW_DIR)
    rows_x_acc, rows_x_fusion, rows_y, rows_session, rows_start = [], [], [], [], []
    sessions = load_sessions()
    for session, (acc_path, events, noise) in sessions.items():
        piezo_path = raw_dir / f"{session}_piezo.csv"
        if not piezo_path.is_file():
            raise FileNotFoundError(f"{session}: paired piezo recording is required: {piezo_path}")
        piezo = load_piezo_csv(piezo_path, sample_rate_hz=FS)
        piezo_t = piezo["t"] - piezo["t"][0]
        result = windows(acc_path, events, noise, return_times=True)
        accel_windows, labels, starts = result
        piezo_values = piezo["piezo"]
        for accel_window, label, start in zip(accel_windows, labels, starts):
            target_t = start + np.arange(WIN, dtype=float) / FS
            piezo_window = np.interp(target_t, piezo_t, piezo_values)
            rows_x_acc.append(features(accel_window))
            rows_x_fusion.append(combined_features(accel_window, piezo_window))
            rows_y.append(int(label))
            rows_session.append(str(session))
            rows_start.append(float(start))
    return (np.asarray(rows_x_acc, dtype=np.float32),
            np.asarray(rows_x_fusion, dtype=np.float32),
            np.asarray(rows_y, dtype=np.int64),
            np.asarray(rows_session), np.asarray(rows_start, dtype=np.float64))


def make_model():
    return RandomForestClassifier(
        n_estimators=300, max_features="sqrt", min_samples_leaf=2,
        class_weight="balanced_subsample", random_state=0, n_jobs=-1,
    )


def train_compare():
    if DATA_SOURCE != "synthetic":
        raise ValueError("This fusion training entry point only trains on explicitly synthetic paired recordings.")
    X_acc, X_fusion, y, sessions, starts = load_paired_windows()
    test_sessions, val_sessions = set(TEST_SESSIONS), set(VAL_SESSIONS)
    if test_sessions & val_sessions:
        raise ValueError("Validation and TEST sessions overlap.")
    missing = (test_sessions | val_sessions) - set(sessions)
    if missing:
        raise ValueError(f"Configured synthetic validation/test sessions are missing: {sorted(missing)}")
    train_mask = ~np.isin(sessions, list(test_sessions | val_sessions))
    val_mask = np.isin(sessions, list(val_sessions))
    test_mask = np.isin(sessions, list(test_sessions))
    if not train_mask.any() or not val_mask.any() or not test_mask.any():
        raise ValueError("Need non-empty train, validation, and TEST session splits.")
    if any(np.unique(y[mask]).size != 2 for mask in (train_mask, val_mask, test_mask)):
        raise ValueError("Each split must contain event and documented synthetic noise windows.")
    if np.any(np.isin(sessions[train_mask], list(test_sessions | val_sessions))):
        raise AssertionError("Synthetic sessions leaked into the training split.")

    candidates = []
    fitted = {}
    for name, X in (("accelerometer_only", X_acc), ("accelerometer_plus_piezo", X_fusion)):
        model = make_model()
        model.fit(X[train_mask], y[train_mask])
        val_probability = model.predict_proba(X[val_mask])[:, 1]
        threshold = pick_threshold(y[val_mask], val_probability, TARGET_RECALL)
        val_metrics = score(y[val_mask], val_probability, threshold,
                            sessions[val_mask], starts[val_mask])
        fitted[name] = {"model": model, "threshold": threshold, "validation": val_metrics}
        candidates.append((name, val_metrics))
        print(f"{name} validation: recall={val_metrics['recall']:.3f}, "
              f"false_alarms_per_noise_hour={val_metrics['false_alarms_per_noise_hour']:.3f}, "
              f"threshold={threshold:.6g}")

    selected = select_model_by_validation(candidates, preferred_on_tie="accelerometer_only")
    model_dir = Path(MODEL_DIR)
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(fitted["accelerometer_plus_piezo"]["model"],
                model_dir / "synthetic_multimodal_rf.joblib")

    output_rows = []
    metadata = {
        "disclaimer": DISCLAIMER,
        "source": "SYNTHETIC",
        "synthetic_sample_rate_hz": FS,
        "piezo_units": "arbitrary generated signal units; ESP32 ADC conversion is unverified",
        "label_target": "event window vs explicitly generated synthetic noise window",
        "paired_sessions": int(len(np.unique(sessions))),
        "window_counts": {
            "train": int(train_mask.sum()),
            "validation": int(val_mask.sum()),
            "test": int(test_mask.sum()),
        },
        "input_features": {"accelerometer_only": 16, "accelerometer_plus_piezo": 25},
        "split_sessions": {
            "train": sorted(set(sessions[train_mask])),
            "validation": sorted(set(sessions[val_mask])),
            "test": sorted(set(sessions[test_mask])),
        },
        "selected_by_validation": selected,
        "deployed_model": "accelerometer_plus_piezo RF; synthetic experimental artifact",
        "validation": {},
        "test": {},
    }
    for name, X in (("accelerometer_only", X_acc), ("accelerometer_plus_piezo", X_fusion)):
        model = fitted[name]["model"]
        threshold = fitted[name]["threshold"]
        test_probability = model.predict_proba(X[test_mask])[:, 1]
        test_metrics = score(y[test_mask], test_probability, threshold,
                             sessions[test_mask], starts[test_mask])
        metadata["validation"][name] = {"threshold": threshold, **fitted[name]["validation"]}
        metadata["test"][name] = test_metrics
        output_rows.append({"model": name, "validation_threshold": threshold,
                            "validation_recall": fitted[name]["validation"]["recall"],
                            "test_recall": test_metrics["recall"],
                            "test_true_positive_windows": test_metrics["true_positive_windows"],
                            "test_positive_windows": test_metrics["positive_windows"],
                            "test_event_runs_caught": test_metrics["positive_window_runs_caught"],
                            "test_event_runs": test_metrics["positive_window_runs"],
                            "test_false_alarms_per_noise_hour": test_metrics["false_alarms_per_noise_hour"],
                            "selected_by_validation": name == selected})
        print(f"{name} TEST (evaluated once): recall={test_metrics['recall']:.3f} "
              f"({test_metrics['true_positive_windows']}/{test_metrics['positive_windows']} windows), "
              f"event_runs={test_metrics['positive_window_runs_caught']}/{test_metrics['positive_window_runs']}, "
              f"false_alarms_per_noise_hour={test_metrics['false_alarms_per_noise_hour']:.3f}")

    metadata_path = model_dir / "synthetic_multimodal_meta.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)
    output_path = output_dir / "synthetic_multimodal_results.csv"
    with output_path.open("w", encoding="utf-8", newline="") as stream:
        stream.write(DISCLAIMER + "\n")
        pd.DataFrame(output_rows).to_csv(stream, index=False)
    print(f"Saved model: {model_dir / 'synthetic_multimodal_rf.joblib'}")
    print(f"Saved metadata: {metadata_path}")
    print(f"Saved comparison: {output_path}")
    return metadata


@lru_cache(maxsize=1)
def _load_deployed_model():
    model_dir = Path(MODEL_DIR)
    model = joblib.load(model_dir / "synthetic_multimodal_rf.joblib")
    metadata = json.loads((model_dir / "synthetic_multimodal_meta.json").read_text(encoding="utf-8"))
    if metadata.get("source") != "SYNTHETIC":
        raise ValueError("Refusing to load an artifact without its synthetic-source label.")
    return model, metadata


def predict_multimodal(accel_window, piezo_window):
    """Use the separately trained synthetic two-sensor RF on one live window."""
    model, metadata = _load_deployed_model()
    sample = combined_features(accel_window, piezo_window)[None, :]
    probability = float(model.predict_proba(sample)[0, 1])
    threshold = float(metadata["validation"]["accelerometer_plus_piezo"]["threshold"])
    event_like = probability >= threshold
    model_name = metadata.get("active_model_version", "synthetic_multimodal_rf")
    return {"model": model_name,
            "score": probability, "threshold": threshold,
            "event_like": bool(event_like), "status": "WATCH" if event_like else "NORMAL",
            "data_source": "SYNTHETIC",
            "disclaimer": "SYNTHETIC DEMO ONLY. Not field validated. Not for safety decisions."}


def main():
    train_compare()


if __name__ == "__main__":
    main()
