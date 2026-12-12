"""Generate and evaluate a synthetic 3-class accelerometer+piezo experiment.

This isolated experiment does not modify the project's binary demo models and
cannot establish field accuracy. Generated labels are NORMAL, WARNING, CRITICAL.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, classification_report, confusion_matrix

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import FS, WIN
from features import features
from train_multimodal import piezo_features

DATA = ROOT / "data" / "synthetic_severity"
OUT = ROOT / "outputs" / "synthetic_severity"
MODELS = ROOT / "models" / "synthetic_severity"
DISCLAIMER = "SYNTHETIC DEMO. No real field data. No accuracy claim."
CLASSES = ("NORMAL", "WARNING", "CRITICAL")
N_SESSIONS = 16
WINDOWS_PER_SESSION = 120
SPLITS = {"train": range(1, 11), "validation": range(11, 14), "test": range(14, 17)}


def generate(*, regenerate: bool = False) -> None:
    raw = DATA / "raw"
    if raw.exists() and any(raw.glob("*.csv")):
        if not regenerate:
            raise FileExistsError(f"Synthetic dataset already exists: {raw}; pass --regenerate to rebuild marked synthetic files.")
        expected = {f"s{i:02d}.csv" for i in range(1, N_SESSIONS + 1)}
        existing = {p.name for p in raw.glob("*.csv")}
        if existing != expected:
            raise ValueError(f"Refusing to regenerate: expected only {sorted(expected)}, found {sorted(existing)}")
        for path in [*raw.glob("*.csv"), DATA / "labels.csv", DATA / "scenarios.csv"]:
            if path.exists() and path.open("r", encoding="utf-8-sig").readline().strip() != DISCLAIMER:
                raise ValueError(f"Refusing to overwrite file without the synthetic disclaimer: {path}")
        for path in raw.glob("*.csv"):
            path.unlink()
        for path in (DATA / "labels.csv", DATA / "scenarios.csv"):
            path.unlink(missing_ok=True)
    raw.mkdir(parents=True, exist_ok=True)
    annotations = []
    scenario_rows = []
    for sid in range(1, N_SESSIONS + 1):
        rng = np.random.default_rng(912_000 + sid)
        n = WINDOWS_PER_SESSION * WIN
        t = np.arange(n, dtype=np.float64) / FS
        accel_noise = rng.uniform(0.008, 0.025)
        piezo_noise = rng.uniform(0.001, 0.008)
        axes = rng.normal(0, accel_noise, (n, 3))
        piezo = rng.normal(0, piezo_noise, n)
        angle = rng.uniform(-0.15, 0.15)
        axes += np.array([angle, -angle / 2, np.sqrt(max(0.8, 1 - 1.25 * angle**2))])
        ambient_hz = rng.choice([0.7, 4.0, 12.0, 22.0, 50.0])
        ambient_amp = rng.uniform(0.004, 0.025)
        axes += (ambient_amp * np.sin(2 * np.pi * ambient_hz * t))[:, None] * np.array([0.8, 0.4, 0.25])
        scenario_rows.append({"session": f"s{sid:02d}", "source": "synthetic",
                              "sample_rate_hz": FS, "duration_s": WINDOWS_PER_SESSION,
                              "windows": WINDOWS_PER_SESSION,
                              "accelerometer_units": "arbitrary synthetic units",
                              "piezo_units": "arbitrary synthetic units",
                              "ambient_frequency_hz": float(ambient_hz),
                              "ambient_amplitude": float(ambient_amp),
                              "accelerometer_noise_std": float(accel_noise),
                              "piezo_noise_std": float(piezo_noise),
                              "class_set": ";".join(CLASSES)})

        # Each held-out session contains all classes, in a randomized order.
        states = np.tile(np.asarray(CLASSES), WINDOWS_PER_SESSION // len(CLASSES))
        rng.shuffle(states)
        patterns = []
        for w, state in enumerate(states):
            lo, hi = w * WIN, (w + 1) * WIN
            local = np.arange(WIN, dtype=float) / FS
            if state == "WARNING":
                pattern = rng.choice(["rumble", "loose_mount", "intermittent_bump"])
                patterns.append(pattern)
                if pattern == "rumble":
                    freq = rng.uniform(3.0, 18.0)
                    amp = rng.uniform(0.035, 0.16)
                    env = rng.uniform(0.65, 1.0) + 0.15 * np.sin(2 * np.pi * rng.uniform(0.5, 2.0) * local)
                    wave = amp * env * np.sin(2 * np.pi * freq * local + rng.uniform(0, 6.28))
                    axes[lo:hi] += wave[:, None] * rng.uniform([0.3, 0.2, 0.1], [1.0, 0.8, 0.5])
                elif pattern == "loose_mount":
                    freq = rng.uniform(8.0, 24.0)
                    carrier = np.sin(2 * np.pi * freq * local + rng.uniform(0, 6.28))
                    modulation = 0.45 + 0.55 * np.sin(2 * np.pi * rng.uniform(0.5, 3.0) * local) ** 2
                    axes[lo:hi] += (rng.uniform(0.025, 0.11) * carrier * modulation)[:, None] * np.array([1.0, 0.35, 0.2])
                else:
                    axes[lo:hi] += rng.normal(0, rng.uniform(0.025, 0.07), (WIN, 3))
                    for _ in range(int(rng.integers(2, 7))):
                        at = int(rng.integers(20, WIN - 35))
                        length = int(rng.integers(8, 35))
                        end = min(WIN, at + length)
                        axes[lo + at:lo + end, 0] += rng.uniform(0.04, 0.15) * np.exp(-18 * np.arange(end - at) / FS)
                if pattern == "loose_mount" and rng.random() < 0.5:
                    piezo[lo:hi] += rng.uniform(0.01, 0.08) * np.sin(2 * np.pi * rng.uniform(25, 100) * local)
                elif pattern == "rumble" and rng.random() < 0.65:
                    piezo[lo:hi] += rng.uniform(0.005, 0.06) * np.sin(2 * np.pi * rng.uniform(25, 100) * local)
                elif pattern == "intermittent_bump":
                    for _ in range(int(rng.integers(1, 4))):
                        at = int(rng.integers(20, WIN - 50))
                        length = int(rng.integers(8, 50))
                        end = min(WIN, at + length)
                        piezo[lo + at:lo + end] += rng.uniform(0.01, 0.08) * np.exp(-22 * np.arange(end - at) / FS)
            elif state == "CRITICAL":
                pattern = rng.choice(["crack_burst", "impact_cluster", "mixed_sensor_burst"])
                patterns.append(pattern)
                # Randomized short impact/crack-like bursts with paired piezo energy.
                count = int(rng.integers(1, 4)) if pattern == "crack_burst" else int(rng.integers(2, 6))
                for _ in range(count):
                    at = int(rng.integers(30, WIN - 120))
                    length = int(rng.integers(35, 140))
                    end = min(WIN, at + length)
                    tau = np.arange(end - at) / FS
                    carrier = rng.uniform(65, 190)
                    envelope = np.exp(-rng.uniform(10, 40) * tau)
                    impulse = rng.uniform(0.3, 1.0) * envelope * np.sin(2 * np.pi * carrier * tau)
                    axes[lo + at:lo + end] += impulse[:, None] * rng.uniform([0.5, 0.25, 0.1], [1.2, 0.9, 0.6])
                    piezo_scale = rng.uniform(0.15, 0.9) if pattern != "mixed_sensor_burst" or rng.random() < 0.6 else 0.02
                    piezo[lo + at:lo + end] += piezo_scale * envelope * np.sin(2 * np.pi * rng.uniform(90, 220) * tau)
            else:
                patterns.append(rng.choice(["quiet", "machine_hum", "wind_like", "broadband_noise"]))
            annotations.append({"session": f"s{sid:02d}", "start_s": float(w),
                               "end_s": float(w + 1), "class": str(state),
                               "generated_pattern": str(patterns[-1])})
        frame = pd.DataFrame({"t": t, "ax": axes[:, 0], "ay": axes[:, 1], "az": axes[:, 2], "piezo": piezo})
        with (raw / f"s{sid:02d}.csv").open("w", encoding="utf-8", newline="") as stream:
            stream.write(DISCLAIMER + "\n")
            frame.to_csv(stream, index=False)
    with (DATA / "labels.csv").open("w", encoding="utf-8", newline="") as stream:
        stream.write(DISCLAIMER + "\n")
        pd.DataFrame(annotations).to_csv(stream, index=False)
    with (DATA / "scenarios.csv").open("w", encoding="utf-8", newline="") as stream:
        stream.write(DISCLAIMER + "\n")
        pd.DataFrame(scenario_rows).to_csv(stream, index=False)
    print(f"Generated {N_SESSIONS} synthetic paired sensor files ({N_SESSIONS * WINDOWS_PER_SESSION} labeled windows).")


def load_data():
    raw = DATA / "raw"
    labels_df = pd.read_csv(DATA / "labels.csv", skiprows=1)
    rows, targets, groups = [], [], []
    for session in sorted(labels_df.session.unique()):
        frame = pd.read_csv(raw / f"{session}.csv", skiprows=1)
        for row in labels_df[labels_df.session == session].itertuples(index=False):
            start = int(round(row.start_s * FS))
            accel = frame.loc[start:start + WIN - 1, ["ax", "ay", "az"]].to_numpy(np.float32)
            piezo = frame.loc[start:start + WIN - 1, "piezo"].to_numpy(np.float32)
            if accel.shape != (WIN, 3) or piezo.shape != (WIN,):
                raise ValueError(f"badly shaped window for {session} at {row.start_s}")
            rows.append(np.r_[features(accel), piezo_features(piezo)])
            targets.append(row[3])
            groups.append(session)
    return np.asarray(rows, np.float32), np.asarray(targets), np.asarray(groups)


def train() -> None:
    X, y, groups = load_data()
    split_masks = {name: np.isin(groups, [f"s{i:02d}" for i in nums]) for name, nums in SPLITS.items()}
    assert all(mask.any() for mask in split_masks.values())
    assert not np.any(split_masks["train"] & split_masks["validation"])
    assert not np.any(split_masks["train"] & split_masks["test"])
    assert not np.any(split_masks["validation"] & split_masks["test"])
    assert all(set(y[mask]) == set(CLASSES) for mask in split_masks.values())
    assert not set(groups[split_masks["train"]]) & (set(groups[split_masks["validation"]]) | set(groups[split_masks["test"]]))

    models = {
        "random_forest": RandomForestClassifier(n_estimators=400, min_samples_leaf=2,
            class_weight="balanced", max_features="sqrt", random_state=42, n_jobs=-1),
        "extra_trees": ExtraTreesClassifier(n_estimators=400, min_samples_leaf=2,
            class_weight="balanced", max_features="sqrt", random_state=42, n_jobs=-1),
    }
    for model in models.values():
        model.fit(X[split_masks["train"]], y[split_masks["train"]])
    val_scores = {name: balanced_accuracy_score(y[split_masks["validation"]], model.predict(X[split_masks["validation"]]))
                  for name, model in models.items()}
    selected = max(val_scores, key=val_scores.get)
    test_mask = split_masks["test"]
    # Holdout is evaluated once after selection on validation only.
    pred = models[selected].predict(X[test_mask])
    report = classification_report(y[test_mask], pred, labels=list(CLASSES), output_dict=True, zero_division=0)
    result = {
        "disclaimer": DISCLAIMER,
        "source": "SYNTHETIC ONLY",
        "data_files": N_SESSIONS,
        "recording_duration_seconds_per_file": WINDOWS_PER_SESSION,
        "generated_sample_rate_hz": FS,
        "generated_rows_per_file": WINDOWS_PER_SESSION * WIN,
        "labeled_windows": int(len(y)),
        "classes": list(CLASSES),
        "split_sessions": {k: sorted(set(groups[m])) for k, m in split_masks.items()},
        "split_window_counts": {k: int(m.sum()) for k, m in split_masks.items()},
        "validation_balanced_accuracy": {k: float(v) for k, v in val_scores.items()},
        "selected_by_validation": selected,
        "test_accuracy": float(accuracy_score(y[test_mask], pred)),
        "test_balanced_accuracy": float(balanced_accuracy_score(y[test_mask], pred)),
        "test_classification_report": report,
        "test_confusion_matrix_rows_true_cols_pred": confusion_matrix(y[test_mask], pred, labels=list(CLASSES)).tolist(),
        "test_class_order": list(CLASSES),
        "field_accuracy_claim": False,
        "note": "Synthetic labels are generated signal scenarios, not verified mine events or field recordings.",
    }
    MODELS.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, model in models.items():
        joblib.dump(model, MODELS / f"synthetic_severity_{name}.joblib")
    joblib.dump(models[selected], MODELS / "synthetic_severity_rf.joblib")
    (MODELS / "synthetic_severity_meta.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (OUT / "synthetic_severity_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    pd.DataFrame([{"model": name, "validation_balanced_accuracy": val_scores[name],
                   "selected_by_validation": name == selected} for name in models]).to_csv(OUT / "validation_comparison.csv", index=False)
    pd.DataFrame({"true_class": y[test_mask], "predicted_class": pred}).to_csv(OUT / "heldout_test_predictions.csv", index=False)
    (OUT / "README.txt").write_text(
        "SYNTHETIC DEMO. No real field data. No accuracy claim.\n"
        "This isolated three-class experiment uses generated paired accelerometer and piezo waveforms.\n"
        "Classes NORMAL/WARNING/CRITICAL are simulator labels, not mine-event ground truth.\n"
        "NORMAL includes generated baseline/noise variants; WARNING includes rumble, loose-mount, and bump patterns;\n"
        "CRITICAL includes generated crack-burst, impact-cluster, and mixed-sensor patterns.\n"
        "Both sensor channels use arbitrary synthetic units, not calibrated MPU6050 or piezo units.\n"
        f"Data: {N_SESSIONS} session CSVs, {WINDOWS_PER_SESSION} seconds each, {FS} generated rows/s, "
        f"{N_SESSIONS * WINDOWS_PER_SESSION} labeled one-second windows.\n"
        "Split: s01-s10 train; s11-s13 validation; s14-s16 held-out test. Sessions do not overlap.\n"
        "Both Random Forest and Extra Trees were trained. Validation balanced accuracy selected the model;\n"
        "the held-out test was scored once after selection. See synthetic_severity_report.json.\n"
        "Rebuild: .venv312\\Scripts\\python.exe tools\\synthetic_severity_experiment.py generate --regenerate\n"
        "Train/evaluate: .venv312\\Scripts\\python.exe tools\\synthetic_severity_experiment.py train\n",
        encoding="utf-8",
    )
    print(f"Selected on validation: {selected}; validation balanced accuracy={val_scores[selected]:.3f}")
    print(f"Held-out synthetic test: accuracy={result['test_accuracy']:.3f}; balanced accuracy={result['test_balanced_accuracy']:.3f}")
    print("Per-class held-out metrics:")
    for cls in CLASSES:
        row = report[cls]
        print(f"  {cls}: precision={row['precision']:.3f}, recall={row['recall']:.3f}, f1={row['f1-score']:.3f}, support={int(row['support'])}")
    print("SYNTHETIC ONLY. This does not establish real-world detection accuracy.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("generate", "train"))
    parser.add_argument("--regenerate", action="store_true",
                        help="rebuild existing files only after verifying every file's synthetic disclaimer")
    args = parser.parse_args()
    generate(regenerate=args.regenerate) if args.action == "generate" else train()
