"""Generate hard synthetic paired-sensor data and validate/test live-compatible RFs.

HARD and EXTREME are controlled synthetic stress scenarios, not field data.
This experiment retains the project's binary event-like vs noise target and the
same 25-feature (accelerometer + piezo) contract used by live_esp32.py.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, balanced_accuracy_score, classification_report, confusion_matrix

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA = ROOT / "data" / "synthetic_stress"
OUT = ROOT / "outputs" / "synthetic_stress"
LATEST_MODEL = ROOT / "models" / "synthetic_multimodal_rf.joblib"
LATEST_META = ROOT / "models" / "synthetic_multimodal_meta.json"
VERSION_MODEL = ROOT / "models" / "synthetic_stress" / "hard_extreme_fusion_rf.joblib"
VERSION_META = ROOT / "models" / "synthetic_stress" / "hard_extreme_fusion_meta.json"
BACKUP_MODEL = ROOT / "models" / "synthetic_multimodal_rf_pre_stress.joblib"
BACKUP_META = ROOT / "models" / "synthetic_multimodal_meta_pre_stress.json"
DISCLAIMER = "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS."
PREVIOUS_DISCLAIMER = "SYNTHETIC DEMO. No real field data. No accuracy claim."
FS = 1000
DURATION = 25
N_PER_DIFFICULTY = 24
TRAIN_IDS = range(1, 15)
VAL_IDS = range(15, 20)
TEST_IDS = range(20, 25)
EVENT_TIMES = (3.0, 7.5, 12.0, 16.5, 21.0)
EVENT_TYPES = ("BREAK", "CRACK", "MOVEMENT", "BREAK", "CRACK")


def _write_csv(path: Path, frame: pd.DataFrame) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write(DISCLAIMER + "\n")
        frame.to_csv(stream, index=False)


def generate(*, regenerate: bool = False) -> None:
    raw = DATA / "raw"
    expected = {f"{prefix}{i:02d}{suffix}.csv"
                for prefix in ("h", "x") for i in range(1, N_PER_DIFFICULTY + 1)
                for suffix in ("", "_piezo")}
    if raw.exists() and any(raw.iterdir()):
        if not regenerate:
            raise FileExistsError(f"Dataset exists at {raw}; use --regenerate to rebuild marked synthetic files.")
        found = {p.name for p in raw.iterdir() if p.is_file()}
        if found != expected:
            raise ValueError(f"Refusing to overwrite unexpected files: expected {len(expected)}, found {len(found)}")
        for path in [*raw.iterdir(), DATA / "labels.csv", DATA / "scenarios.csv"]:
            if path.exists() and path.is_file() and path.open("r", encoding="utf-8-sig").readline().strip() not in {DISCLAIMER, PREVIOUS_DISCLAIMER}:
                raise ValueError(f"Refusing to overwrite non-synthetic or unmarked file: {path}")
        for path in raw.iterdir():
            path.unlink()
        (DATA / "labels.csv").unlink(missing_ok=True)
        (DATA / "scenarios.csv").unlink(missing_ok=True)
    raw.mkdir(parents=True, exist_ok=True)

    labels: list[dict] = []
    scenarios: list[dict] = []
    t = np.arange(FS * DURATION, dtype=np.float64) / FS
    for difficulty, prefix in (("HARD", "h"), ("EXTREME", "x")):
        for sid in range(1, N_PER_DIFFICULTY + 1):
            rng = np.random.default_rng((41_000 if difficulty == "HARD" else 83_000) + sid)
            session = f"{prefix}{sid:02d}"
            extreme = difficulty == "EXTREME"
            base_sigma = rng.uniform(0.018, 0.055) if not extreme else rng.uniform(0.05, 0.14)
            piezo_sigma = rng.uniform(0.002, 0.018) if not extreme else rng.uniform(0.012, 0.06)
            accel = rng.normal(0, base_sigma, (len(t), 3))
            piezo = rng.normal(0, piezo_sigma, len(t))
            orientation = rng.uniform(-0.35, 0.35, size=3)
            orientation[2] += np.sqrt(max(0.3, 1.0 - np.sum(orientation[:2] ** 2)))
            gain = rng.uniform(0.65, 1.35, size=3) if not extreme else rng.uniform(0.35, 1.8, size=3)
            accel = accel * gain + orientation

            # Nuisance combinations deliberately resemble some event features.
            tones = rng.choice([3.5, 7.0, 12.0, 19.0, 43.0, 58.0], size=2, replace=False)
            tone_scale = rng.uniform(0.025, 0.09) if not extreme else rng.uniform(0.06, 0.20)
            for axis in range(3):
                for freq in tones:
                    accel[:, axis] += tone_scale * rng.uniform(0.2, 1.0) * np.sin(2 * np.pi * freq * t + rng.uniform(0, 6.28))
            drift_amp = rng.uniform(0.0, 0.025) if not extreme else rng.uniform(0.015, 0.10)
            accel += drift_amp * np.sin(2 * np.pi * rng.uniform(0.05, 0.25) * t)[:, None]

            # Hard negatives: impacts, loose-mount bursts, and piezo-only spikes.
            nuisance_count = int(rng.integers(5, 13) if not extreme else rng.integers(12, 30))
            for _ in range(nuisance_count):
                at = int(rng.integers(FS, len(t) - 250))
                length = int(rng.integers(20, 180))
                end = min(len(t), at + length)
                tau = np.arange(end - at) / FS
                amplitude = rng.uniform(0.06, 0.42) if not extreme else rng.uniform(0.12, 0.85)
                frequency = rng.uniform(30, 200)
                burst = amplitude * np.exp(-rng.uniform(8, 45) * tau) * np.sin(2 * np.pi * frequency * tau)
                accel[at:end] += burst[:, None] * rng.uniform([0.2, 0.15, 0.1], [1.0, 0.8, 0.6])
                if rng.random() < (0.5 if not extreme else 0.8):
                    piezo[at:end] += rng.uniform(0.05, 0.5) * np.exp(-rng.uniform(10, 50) * tau) * np.sin(2 * np.pi * rng.uniform(70, 240) * tau)

            # Extreme sessions include occasional clipping and common-mode noise.
            if extreme:
                common = rng.normal(0, rng.uniform(0.02, 0.10), len(t))
                accel += common[:, None] * rng.uniform(0.5, 1.5, 3)
                clip = rng.uniform(0.7, 1.4)
                accel = np.clip(accel, -clip, clip)
                piezo = np.clip(piezo, -rng.uniform(0.25, 0.8), rng.uniform(0.25, 0.8))

            event_rows = []
            cursor = 0.0
            for at, kind in zip(EVENT_TIMES, EVENT_TYPES):
                duration = {"BREAK": rng.uniform(0.16, 0.42),
                            "CRACK": rng.uniform(0.055, 0.14),
                            "MOVEMENT": rng.uniform(0.28, 0.65)}[kind]
                mask = (t >= at) & (t < at + duration)
                local = t[mask] - at
                attenuation = rng.uniform(0.5, 1.1) if not extreme else rng.uniform(0.18, 0.75)
                if kind == "BREAK":
                    phase = 2 * np.pi * (rng.uniform(45, 100) + rng.uniform(50, 120) * local) * local
                    envelope = np.exp(-rng.uniform(5, 18) * local)
                elif kind == "CRACK":
                    phase = 2 * np.pi * rng.uniform(100, 210) * local
                    envelope = np.exp(-rng.uniform(18, 48) * local)
                else:
                    phase = 2 * np.pi * rng.uniform(5, 16) * local
                    envelope = np.sin(np.pi * local / duration) ** 2
                event = attenuation * envelope * np.sin(phase)
                accel[mask] += event[:, None] * rng.uniform([0.35, 0.18, 0.08], [1.0, 0.8, 0.5])
                piezo_gain = rng.uniform(0.08, 0.55) if not extreme else rng.uniform(0.0, 0.28)
                # Some extreme events have weak piezo response; do not synthesize missing values.
                if extreme and rng.random() < 0.25:
                    piezo_gain *= 0.05
                piezo[mask] += piezo_gain * envelope * np.sin(2 * np.pi * rng.uniform(90, 220) * local)
                event_rows.append({"session": session, "start_s": at, "end_s": at + duration,
                                   "event_type": kind, "difficulty": difficulty})
                if at > cursor:
                    labels.append({"session": session, "start_s": cursor, "end_s": at,
                                   "event_type": "NOISE", "difficulty": difficulty})
                labels.append(event_rows[-1])
                cursor = at + duration
            if cursor < DURATION:
                labels.append({"session": session, "start_s": cursor, "end_s": DURATION,
                               "event_type": "NOISE", "difficulty": difficulty})

            # Same CSV schema as project raw data; piezo is a paired file per session.
            _write_csv(raw / f"{session}.csv", pd.DataFrame({
                "t": t, "ax": accel[:, 0], "ay": accel[:, 1], "az": accel[:, 2]}))
            _write_csv(raw / f"{session}_piezo.csv", pd.DataFrame({"t": t, "piezo": piezo}))
            scenarios.append({"session": session, "difficulty": difficulty,
                              "source": "synthetic", "sample_rate_hz": FS,
                              "duration_s": DURATION,
                              "accelerometer_units": "arbitrary synthetic units",
                              "piezo_units": "arbitrary synthetic units",
                              "event_count": len(event_rows),
                              "nuisance_bursts": nuisance_count,
                              "noise_std_accel": base_sigma,
                              "noise_std_piezo": piezo_sigma,
                              "orientation_and_gain_variation": True,
                              "clipping_enabled": bool(extreme)})

    _write_csv(DATA / "labels.csv", pd.DataFrame(labels))
    _write_csv(DATA / "scenarios.csv", pd.DataFrame(scenarios))
    print(f"Generated HARD and EXTREME synthetic sets: {len(scenarios)} paired sessions, "
          f"{len(labels)} event/noise intervals, {DURATION}s each.")


def _set_training_environment() -> None:
    # config.py reads these values at import time; keep them scoped to this process.
    val = [*(f"h{i:02d}" for i in range(15, 20)), *(f"x{i:02d}" for i in range(15, 20))]
    test = [*(f"h{i:02d}" for i in range(20, 25)), *(f"x{i:02d}" for i in range(20, 25))]
    os.environ.update({
        "MINE_AI_DATA_SOURCE": "synthetic",
        "MINE_AI_SYNTHETIC_RAW_DIR": "data/synthetic_stress/raw",
        "MINE_AI_SYNTHETIC_LABELS": "data/synthetic_stress/labels.csv",
        "MINE_AI_MODEL_DIR": "models/synthetic_stress",
        "MINE_AI_VAL_SESSIONS": ",".join(val),
        "MINE_AI_TEST_SESSIONS": ",".join(test),
    })


def _masks(groups: np.ndarray):
    train = np.isin(groups, [*(f"h{i:02d}" for i in TRAIN_IDS), *(f"x{i:02d}" for i in TRAIN_IDS)])
    val = np.isin(groups, [*(f"h{i:02d}" for i in VAL_IDS), *(f"x{i:02d}" for i in VAL_IDS)])
    hard_test = np.isin(groups, [f"h{i:02d}" for i in TEST_IDS])
    extreme_test = np.isin(groups, [f"x{i:02d}" for i in TEST_IDS])
    test = hard_test | extreme_test
    assert train.any() and val.any() and hard_test.any() and extreme_test.any()
    assert not np.any(train & val) and not np.any(train & test) and not np.any(val & test)
    return train, val, hard_test, extreme_test


def _evaluate(model, threshold, X, y, groups, starts, mask):
    from metrics import score
    probabilities = model.predict_proba(X[mask])[:, 1]
    metrics = score(y[mask], probabilities, threshold, groups[mask], starts[mask])
    metrics["accuracy"] = float(accuracy_score(y[mask], probabilities >= threshold))
    metrics["balanced_accuracy"] = float(balanced_accuracy_score(y[mask], probabilities >= threshold))
    metrics["confusion_matrix_rows_true_cols_pred"] = confusion_matrix(
        y[mask], probabilities >= threshold, labels=[0, 1]).tolist()
    metrics["classification_report"] = classification_report(
        y[mask], probabilities >= threshold, labels=[0, 1],
        target_names=["NOISE", "EVENT"], output_dict=True, zero_division=0)
    return metrics


def train_and_test() -> None:
    _set_training_environment()
    from config import MODEL_DIR, TARGET_RECALL, VAL_SESSIONS, TEST_SESSIONS
    from metrics import pick_threshold, score, select_model_by_validation
    from train_multimodal import load_paired_windows, make_model

    X_acc, X_fusion, y, groups, starts = load_paired_windows()
    train, val, hard_test, extreme_test = _masks(groups)
    test = hard_test | extreme_test
    assert set(np.unique(y[train])) == {0, 1}
    assert set(np.unique(y[val])) == {0, 1}
    assert set(np.unique(y[hard_test])) == {0, 1}
    assert set(np.unique(y[extreme_test])) == {0, 1}
    assert not set(groups[train]) & (set(groups[val]) | set(groups[test]))

    if not LATEST_MODEL.is_file() or not LATEST_META.is_file():
        raise FileNotFoundError("Current live-compatible synthetic multimodal model/metadata is missing; refusing a blind replacement.")
    baseline = joblib.load(LATEST_MODEL)
    old_meta = json.loads(LATEST_META.read_text(encoding="utf-8"))
    if old_meta.get("source") != "SYNTHETIC" or old_meta.get("input_features", {}).get("accelerometer_plus_piezo") != 25:
        raise ValueError("The current model is not the expected synthetic 25-feature paired-sensor artifact.")

    candidate = make_model()
    candidate.fit(X_fusion[train], y[train])
    baseline_val_prob = baseline.predict_proba(X_fusion[val])[:, 1]
    candidate_val_prob = candidate.predict_proba(X_fusion[val])[:, 1]
    baseline_threshold = pick_threshold(y[val], baseline_val_prob, TARGET_RECALL)
    candidate_threshold = pick_threshold(y[val], candidate_val_prob, TARGET_RECALL)
    baseline_val = score(y[val], baseline_val_prob, baseline_threshold, groups[val], starts[val])
    candidate_val = score(y[val], candidate_val_prob, candidate_threshold, groups[val], starts[val])
    selection = select_model_by_validation(
        [("current_model", baseline_val), ("hard_extreme_candidate", candidate_val)],
        preferred_on_tie="hard_extreme_candidate")

    # Each model is tested once on each untouched difficulty split after validation selection.
    test_results = {}
    for name, model, threshold in (("current_model", baseline, baseline_threshold),
                                   ("hard_extreme_candidate", candidate, candidate_threshold)):
        test_results[name] = {
            "hard": _evaluate(model, threshold, X_fusion, y, groups, starts, hard_test),
            "extreme": _evaluate(model, threshold, X_fusion, y, groups, starts, extreme_test),
        }

    report = {
        "disclaimer": DISCLAIMER,
        "source": "SYNTHETIC ONLY",
        "target": "binary EVENT-like vs documented synthetic NOISE",
        "feature_contract": "same 16 accelerometer + 9 piezo features as live paired RF; arbitrary synthetic units",
        "difficulty_definitions": {
            "HARD": "mixed nuisance tones and burst transients, including machine-like rumble, loose-mount-like motion, and piezo-only spikes",
            "EXTREME": "higher noise, stronger mixtures, randomized axis gain/orientation, baseline drift, nuisance bursts, clipping, attenuated events, and occasional weak piezo response",
        },
        "recordings": 48,
        "sessions_per_difficulty": N_PER_DIFFICULTY,
        "duration_seconds_per_session": DURATION,
        "generated_sample_rate_hz": FS,
        "window_rows": int(len(y)),
        "split_sessions": {
            "train": sorted(set(groups[train])), "validation": sorted(set(groups[val])),
            "hard_test": sorted(set(groups[hard_test])), "extreme_test": sorted(set(groups[extreme_test])),
        },
        "split_window_counts": {"train": int(train.sum()), "validation": int(val.sum()),
                                "hard_test": int(hard_test.sum()), "extreme_test": int(extreme_test.sum())},
        "validation": {"current_model": {"threshold": baseline_threshold, **baseline_val},
                       "hard_extreme_candidate": {"threshold": candidate_threshold, **candidate_val}},
        "selected_by_validation": selection,
        "test_evaluated_once_after_selection": test_results,
        "field_accuracy_claim": False,
        "limitations": [
            "All signals, class intervals, and challenge distortions are generated; they are not field measurements.",
            "The new dataset cannot establish MPU6050 units, piezo ADC calibration, real noise rates, or mine safety performance.",
            "The live model remains binary event-like scoring; WARNING/CRITICAL severity is not inferred by this model.",
        ],
    }

    stress_model_dir = ROOT / "models" / "synthetic_stress"
    stress_model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(candidate, stress_model_dir / "hard_extreme_fusion_rf.joblib")
    (stress_model_dir / "hard_extreme_fusion_meta.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "stress_test_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    pd.DataFrame([
        {"candidate": name, "split": split, "threshold": report["validation"][name]["threshold"],
         "recall": result[split]["recall"], "accuracy": result[split]["accuracy"],
         "balanced_accuracy": result[split]["balanced_accuracy"],
         "false_alarms_per_noise_hour": result[split]["false_alarms_per_noise_hour"],
         "true_positive_windows": result[split]["true_positive_windows"],
         "positive_windows": result[split]["positive_windows"]}
        for name, result in test_results.items() for split in ("hard", "extreme")
    ]).to_csv(OUT / "heldout_stress_results.csv", index=False)

    updated = selection == "hard_extreme_candidate"
    if updated:
        # Keep one recoverable copy of the prior artifact before promoting the selected version.
        prior_model = ROOT / "models" / "synthetic_multimodal_rf_pre_stress.joblib"
        prior_meta = ROOT / "models" / "synthetic_multimodal_meta_pre_stress.json"
        if not prior_model.exists():
            shutil.copy2(LATEST_MODEL, prior_model)
        if not prior_meta.exists():
            shutil.copy2(LATEST_META, prior_meta)
        joblib.dump(candidate, LATEST_MODEL)
        promoted_meta = dict(old_meta)
        promoted_meta.update({
            "disclaimer": "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS.",
            "source": "SYNTHETIC",
            "synthetic_sample_rate_hz": FS,
            "piezo_units": "arbitrary generated signal units; ESP32 ADC conversion is unverified",
            "paired_sessions": len(set(groups[train]) | set(groups[val]) | set(groups[test])),
            "window_counts": {"train": int(train.sum()), "validation": int(val.sum()), "test": int(test.sum())},
            "split_sessions": {"train": report["split_sessions"]["train"],
                               "validation": report["split_sessions"]["validation"],
                               "test": sorted(set(groups[test]))},
            "selected_by_validation": "accelerometer_plus_piezo",
            "deployed_model": "accelerometer_plus_piezo RF; HARD+EXTREME synthetic stress training",
            "validation": {"accelerometer_plus_piezo": {"threshold": candidate_threshold, **candidate_val}},
            "test": {"hard": test_results["hard_extreme_candidate"]["hard"],
                     "extreme": test_results["hard_extreme_candidate"]["extreme"]},
            "stress_report": "outputs/synthetic_stress/stress_test_report.json",
        })
        LATEST_META.write_text(json.dumps(promoted_meta, indent=2), encoding="utf-8")
    report["promoted_to_live_compatible_artifact"] = updated
    report["promotion_reason"] = f"Validation-only selection chose {selection}; held-out results were not used for promotion."
    (OUT / "stress_test_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (OUT / "README.txt").write_text(
        "SYNTHETIC DEMO. No real field data. No accuracy claim.\n"
        "Two paired-sensor stress datasets are stored in data/synthetic_stress/raw with event/noise intervals in labels.csv.\n"
        "HARD and EXTREME each contain 24 separate sessions of 25 seconds, 1000 synthetic samples/second.\n"
        "Splits per difficulty: h/x01-h/x14 train; h/x15-h/x19 validation; h/x20-h/x24 held-out test.\n"
        "The model selection rule uses validation recall then false alarms per noise hour. Each held-out set is scored once.\n"
        "Run: .venv312\\Scripts\\python.exe tools\\stress_multimodal.py generate\n"
        "Rebuild generated files: .venv312\\Scripts\\python.exe tools\\stress_multimodal.py generate --regenerate\n"
        "Train and evaluate: .venv312\\Scripts\\python.exe tools\\stress_multimodal.py train\n"
        "Explicitly make the stress-trained candidate active: .venv312\\Scripts\\python.exe tools\\stress_multimodal.py promote\n"
        "Read stress_test_report.json for metrics. All units and outcomes are synthetic and not safety evidence.\n",
        encoding="utf-8")
    print(f"Validation selection: {selection}; current recall={baseline_val['recall']:.3f}, candidate recall={candidate_val['recall']:.3f}.")
    print(f"HARD held-out: current recall={test_results['current_model']['hard']['recall']:.3f}, "
          f"candidate recall={test_results['hard_extreme_candidate']['hard']['recall']:.3f}, "
          f"candidate false alarms/noise-hour={test_results['hard_extreme_candidate']['hard']['false_alarms_per_noise_hour']:.2f}.")
    print(f"EXTREME held-out: current recall={test_results['current_model']['extreme']['recall']:.3f}, "
          f"candidate recall={test_results['hard_extreme_candidate']['extreme']['recall']:.3f}, "
          f"candidate false alarms/noise-hour={test_results['hard_extreme_candidate']['extreme']['false_alarms_per_noise_hour']:.2f}.")
    print(f"Promoted selected model to the live-compatible synthetic artifact: {updated}.")
    print("SYNTHETIC ONLY; not field validation or a safety result.")


def promote_latest() -> None:
    """Make the separately trained stress candidate the live runner's active artifact."""
    if not VERSION_MODEL.is_file() or not VERSION_META.is_file():
        raise FileNotFoundError("Train the HARD+EXTREME candidate first; its model artifact is missing.")
    if not LATEST_MODEL.is_file() or not LATEST_META.is_file():
        raise FileNotFoundError("The current live-compatible model pair is incomplete.")
    report_path = OUT / "stress_test_report.json"
    if not report_path.is_file():
        raise FileNotFoundError(f"Stress report not found: {report_path}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    candidate_meta = json.loads(VERSION_META.read_text(encoding="utf-8"))
    if report.get("source") != "SYNTHETIC ONLY" or candidate_meta.get("source") != "SYNTHETIC ONLY":
        raise ValueError("Refusing to promote an artifact without its synthetic-only provenance.")
    if report.get("feature_contract", "").find("16 accelerometer + 9 piezo") < 0:
        raise ValueError("Candidate feature contract does not match the paired live runner.")
    if report.get("selected_by_validation") != "current_model":
        raise ValueError("This explicit promotion path is reserved for the candidate previously rejected by validation.")

    current_meta = json.loads(LATEST_META.read_text(encoding="utf-8"))
    if current_meta.get("input_features", {}).get("accelerometer_plus_piezo") != 25:
        raise ValueError("Current live model metadata does not confirm the 25-feature paired input contract.")
    if not BACKUP_MODEL.exists():
        shutil.copy2(LATEST_MODEL, BACKUP_MODEL)
    if not BACKUP_META.exists():
        shutil.copy2(LATEST_META, BACKUP_META)

    threshold = float(report["validation"]["hard_extreme_candidate"]["threshold"])
    val_metrics = report["validation"]["hard_extreme_candidate"]
    candidate = joblib.load(VERSION_MODEL)
    if getattr(candidate, "n_features_in_", None) != 25 or set(getattr(candidate, "classes_", [])) != {0, 1}:
        raise ValueError("Candidate is not a binary 25-feature model compatible with live inference.")

    promoted_meta = dict(current_meta)
    promoted_meta.update({
        "disclaimer": "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS.",
        "source": "SYNTHETIC",
        "synthetic_sample_rate_hz": FS,
        "piezo_units": "arbitrary generated signal units; ESP32 ADC conversion is unverified",
        "paired_sessions": int(report["recordings"]),
        "window_counts": {
            "train": report["split_window_counts"]["train"],
            "validation": report["split_window_counts"]["validation"],
            "test": report["split_window_counts"]["hard_test"] + report["split_window_counts"]["extreme_test"],
        },
        "split_sessions": {
            "train": report["split_sessions"]["train"],
            "validation": report["split_sessions"]["validation"],
            "test": sorted(report["split_sessions"]["hard_test"] + report["split_sessions"]["extreme_test"]),
        },
        "selected_by_validation": "accelerometer_plus_piezo",
        "deployed_model": "HARD+EXTREME synthetic paired RF; explicitly promoted by user request",
        "active_model_version": "synthetic_multimodal_hard_extreme_rf",
        "validation": {"accelerometer_plus_piezo": {"threshold": threshold, **val_metrics}},
        "test": report["test_evaluated_once_after_selection"]["hard_extreme_candidate"],
        "promotion_note": (
            "User requested this newer artifact as active. Before promotion, validation selected the prior model "
            "because it had fewer false alarms. The candidate had very high false alarms on the synthetic EXTREME holdout."
        ),
        "stress_report": "outputs/synthetic_stress/stress_test_report.json",
        "rollback_model": "models/synthetic_multimodal_rf_pre_stress.joblib",
    })

    # Replace both active files only after all compatibility/provenance checks pass.
    temp_model = LATEST_MODEL.with_suffix(".joblib.tmp")
    temp_meta = LATEST_META.with_suffix(".json.tmp")
    joblib.dump(candidate, temp_model)
    temp_meta.write_text(json.dumps(promoted_meta, indent=2), encoding="utf-8")
    temp_model.replace(LATEST_MODEL)
    temp_meta.replace(LATEST_META)
    report["promoted_to_live_compatible_artifact"] = True
    report["promotion_reason"] = promoted_meta["promotion_note"]
    report["active_model_version"] = "synthetic_multimodal_hard_extreme_rf"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Active live runner model: {LATEST_MODEL.relative_to(ROOT)}")
    print(f"Active threshold from validation: {threshold:.6f}")
    print(f"Prior artifact backup: {BACKUP_MODEL.relative_to(ROOT)}")
    print("This is a synthetic demo model, not field validated or suitable for safety decisions.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("generate", "train", "promote"))
    parser.add_argument("--regenerate", action="store_true",
                        help="rebuild only marked synthetic files in this experiment's data folder")
    args = parser.parse_args()
    if args.action == "generate":
        generate(regenerate=args.regenerate)
    elif args.action == "train":
        train_and_test()
    else:
        promote_latest()
