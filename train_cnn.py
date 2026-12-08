"""Optionally pretrain on declared lab AE data, then train two field CNN versions."""
import json
from pathlib import Path

import numpy as np
import tensorflow as tf
from sklearn.utils.class_weight import compute_class_weight

from config import *
from dataset import build_all
from external.lab_loaders import load_dataset
from external.lab_windows import lab_windows
from features import bandpass
from metrics import pick_threshold, score, select_model_by_validation, summarize_sessions


def require_splits(groups, y):
    missing = (set(TEST_SESSIONS) | set(VAL_SESSIONS)) - set(groups)
    if missing:
        raise ValueError(f"Configured field test/validation sessions are missing: {sorted(missing)}")
    if set(TEST_SESSIONS) & set(VAL_SESSIONS):
        raise ValueError("Field TEST_SESSIONS and VAL_SESSIONS must not overlap.")
    train = ~(np.isin(groups, TEST_SESSIONS) | np.isin(groups, VAL_SESSIONS))
    val = np.isin(groups, VAL_SESSIONS)
    test = np.isin(groups, TEST_SESSIONS)
    if not train.any() or not val.any() or not test.any():
        raise ValueError("Field data needs training, validation, and test sessions.")
    if len(np.unique(y[train])) < 2:
        raise ValueError("Field training sessions must contain both classes.")
    if not np.any(y[val] == 1):
        raise ValueError("Field validation sessions must contain positive windows.")
    return train, val, test


def build_model(learning_rate=1e-3):
    inputs = tf.keras.Input(shape=(WIN, 3))
    x = tf.keras.layers.Conv1D(16, 9, padding="same", activation="relu")(inputs)
    x = tf.keras.layers.MaxPooling1D(4)(x)
    x = tf.keras.layers.Conv1D(32, 5, padding="same", activation="relu")(x)
    x = tf.keras.layers.MaxPooling1D(4)(x)
    x = tf.keras.layers.Conv1D(32, 3, padding="same", activation="relu")(x)
    x = tf.keras.layers.GlobalAveragePooling1D()(x)
    x = tf.keras.layers.Dropout(0.3)(x)
    x = tf.keras.layers.Dense(16, activation="relu")(x)
    outputs = tf.keras.layers.Dense(1, activation="sigmoid")(x)
    model = tf.keras.Model(inputs, outputs)
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate), loss="binary_crossentropy")
    return model


def augment(x, label):
    x = x * tf.random.uniform([], 0.7, 1.3)
    x = x + tf.random.normal(tf.shape(x), stddev=0.05)
    x = tf.roll(x, tf.random.uniform([], -100, 100, dtype=tf.int32), axis=0)
    return x, label


def data_pipeline(X, y, seed=0):
    return (tf.data.Dataset.from_tensor_slices((X, y.astype(np.float32)))
            .shuffle(min(len(y), 2000), seed=seed).map(augment).batch(64).prefetch(2))


def train_model(model, Xtrain, ytrain, Xval, yval, epochs, seed=0):
    weights = compute_class_weight("balanced", classes=np.array([0, 1]), y=ytrain)
    model.fit(
        data_pipeline(Xtrain, ytrain, seed),
        validation_data=(Xval, yval.astype(np.float32)),
        epochs=epochs,
        class_weight={0: weights[0], 1: weights[1]},
        callbacks=[tf.keras.callbacks.EarlyStopping(
            monitor="val_loss", patience=8, restore_best_weights=True)],
        verbose=2,
    )
    return model


def lab_train_validation_split(X, y, source_tags):
    unique_sources = np.unique(source_tags)
    if len(unique_sources) >= 2:
        validation_source = unique_sources[-1]
        val = source_tags == validation_source
        train = ~val
    else:
        # Keep time order; remove a one-window-duration gap to limit overlap leakage.
        cut = int(len(y) * 0.8)
        gap = int(np.ceil(WIN_S / HOP_S))
        train = np.arange(len(y)) < cut
        val = np.arange(len(y)) >= min(cut + gap, len(y))
    if not train.any() or not val.any() or len(np.unique(y[train])) < 2 or len(np.unique(y[val])) < 2:
        raise ValueError("Lab AE windows do not support a validation split with both classes.")
    return train, val


def optional_lab_pretraining(model_dir):
    if not LAB_PRETRAIN:
        print("Lab pretraining skipped: LAB_PRETRAIN is False")
        return None
    datasets = []
    dataset_details = []
    failures = []
    for name in LAB_DATASETS:
        folder = Path(LAB_RAW_DIR) / name
        try:
            recording = load_dataset(name, folder)
            X, y, tags = lab_windows(recording)
            positives = int(np.sum(y == 1))
            negatives = int(np.sum(y == 0))
            print(f"Lab {name}: positives={positives}, negatives={negatives}, windows={len(y)}")
            if positives == 0 or negatives == 0:
                raise ValueError(f"{name}: requires both positive and negative windows")
            datasets.append((X, y, tags))
            dataset_details.append({
                "dataset": name,
                "waveform_file": recording["waveform_file"],
                "picks_file": recording["picks_file"],
                "positive_windows": positives,
                "negative_windows": negatives,
            })
        except Exception as exc:
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
    if not datasets:
        print("Lab pretraining skipped: no lab dataset ready")
        for failure in failures:
            print(f"  {failure}")
        return None
    try:
        lab_X = np.concatenate([item[0] for item in datasets])
        lab_y = np.concatenate([item[1] for item in datasets])
        lab_sources = np.concatenate([item[2] for item in datasets])
        train, val = lab_train_validation_split(lab_X, lab_y, lab_sources)
        lab_scale = lab_X[train].std(axis=(0, 1)) + 1e-9
        lab_X = (lab_X / lab_scale).astype(np.float32)
        tf.keras.utils.set_random_seed(0)
        pretrained = train_model(build_model(), lab_X[train], lab_y[train],
                                 lab_X[val], lab_y[val], epochs=30, seed=0)
        model_path = model_dir / "lab_pretrained_cnn.keras"
        pretrained.save(model_path)
        meta = {
            "disclaimer": "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS." if DATA_SOURCE == "synthetic" else "REAL FIELD DATA - RESULTS APPLY ONLY TO RECORDED SESSIONS.",
            "lab_scale": lab_scale.tolist(),
            "datasets": [item[2][0].split(":", 1)[0] for item in datasets],
            "dataset_details": dataset_details,
            "positive_windows": int(np.sum(lab_y == 1)),
            "negative_windows": int(np.sum(lab_y == 0)),
            "validation_method": "held-out dataset, or final time block with a one-window gap",
        }
        (model_dir / "lab_pretrain_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"Lab pretraining complete: {model_path}")
        return {"model": pretrained, **meta}
    except Exception as exc:
        print(f"Lab pretraining failed; continuing with field-only training: {type(exc).__name__}: {exc}")
        return None


def main():
    tf.keras.utils.set_random_seed(0)
    model_dir = Path(MODEL_DIR)
    model_dir.mkdir(parents=True, exist_ok=True)
    pretrained = optional_lab_pretraining(model_dir)

    Xraw, y, groups, starts, faults = build_all(return_times=True, return_faults=True)
    train, val, test = require_splits(groups, y)
    train &= ~faults
    val &= ~faults
    if not train.any() or len(np.unique(y[train])) < 2 or not val.any() or not np.any(y[val] == 1):
        raise ValueError("After excluding SENSOR_FAULT windows, training or validation lacks required classes.")
    lab_prefixes = tuple(f"{name}:" for name in LAB_DATASETS)
    held_out_groups = groups[np.isin(groups, TEST_SESSIONS + VAL_SESSIONS)]
    if any(str(group).startswith(lab_prefixes) for group in held_out_groups):
        raise AssertionError("Lab dataset tags leaked into field validation or TEST windows.")
    print(f"Field source: {DATA_SOURCE.upper()}; lab data is kept in separate arrays.")
    print("Field split summary:")
    summarize_sessions(y[train], groups[train], "train")
    summarize_sessions(y[val], groups[val], "validation")
    summarize_sessions(y[test], groups[test], "test")

    # Both field models use scaling fitted only from field training sessions.
    X = np.stack([bandpass(w - w.mean(axis=0), *BAND_ALL) for w in Xraw]).astype(np.float32)
    field_scale = X[train].std(axis=(0, 1)) + 1e-9
    X = (X / field_scale).astype(np.float32)
    Xtrain, ytrain = X[train], y[train]
    Xval, yval = X[val], y[val]
    val_groups = groups[val]

    tf.keras.utils.set_random_seed(0)
    scratch = train_model(build_model(1e-3), Xtrain, ytrain, Xval, yval, epochs=60, seed=0)
    scratch_path = model_dir / "cnn_from_scratch.keras"
    scratch.save(scratch_path)
    scratch_prob = scratch.predict(Xval, verbose=0).ravel()
    scratch_threshold = pick_threshold(yval, scratch_prob, TARGET_RECALL)
    scratch_validation = score(yval, scratch_prob, scratch_threshold, val_groups, starts[val])
    versions = {"scratch": {
        "model": scratch, "path": str(scratch_path), "threshold": scratch_threshold,
        "validation": scratch_validation,
    }}

    if pretrained is not None:
        fine_tuned = build_model(1e-4)
        fine_tuned.set_weights(pretrained["model"].get_weights())
        fine_tuned = train_model(fine_tuned, Xtrain, ytrain, Xval, yval, epochs=60, seed=1)
        fine_path = model_dir / "cnn_pretrained_finetuned.keras"
        fine_tuned.save(fine_path)
        fine_prob = fine_tuned.predict(Xval, verbose=0).ravel()
        fine_threshold = pick_threshold(yval, fine_prob, TARGET_RECALL)
        fine_validation = score(yval, fine_prob, fine_threshold, val_groups, starts[val])
        versions["pretrained"] = {
            "model": fine_tuned, "path": str(fine_path), "threshold": fine_threshold,
            "validation": fine_validation,
        }

    selected = select_model_by_validation(
        [(name, item["validation"]) for name, item in versions.items()],
        preferred_on_tie="scratch",
    )

    metadata = {
        "disclaimer": "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS." if DATA_SOURCE == "synthetic" else "REAL FIELD DATA - RESULTS APPLY ONLY TO RECORDED SESSIONS.",
        "source": DATA_SOURCE.upper(),
        "no_real_field_data_available": DATA_SOURCE == "synthetic",
        "lab_pretraining_succeeded": pretrained is not None,
        "lab_datasets_used": pretrained["datasets"] if pretrained else [],
        "lab_dataset_details": pretrained["dataset_details"] if pretrained else [],
        "selected_version": selected,
        "versions": {
            name: {"model_path": item["path"], "threshold": item["threshold"],
                   "validation": item["validation"]}
            for name, item in versions.items()
        },
        "field_scale": field_scale.tolist(),
        "split_sessions": {
            "train": sorted(set(groups[train])), "validation": sorted(set(groups[val])),
            "test": sorted(set(groups[test])),
        },
        "selection_rule": (
            "Choose highest validation recall; if candidates are within 0.02 recall, "
            "choose fewer validation false alarms per noise hour; if still tied, "
            "prefer scratch for the CNN variant. TEST data is not used for selection."
        ),
    }
    (model_dir / "cnn_training_meta.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"CNN selection by field validation only: {selected}")
    print("Field TEST was not used during CNN training or selection; run run_offline.py to evaluate once.")


if __name__ == "__main__":
    main()
