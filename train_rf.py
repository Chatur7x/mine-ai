"""Train and evaluate the hand-feature Random Forest model."""
import os

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier

from config import DATA_SOURCE, MODEL_DIR, TARGET_RECALL, TEST_SESSIONS, VAL_SESSIONS
from dataset import build_all
from features import features
from metrics import pick_threshold, score, summarize_sessions


def require_splits(groups, y):
    missing = (set(TEST_SESSIONS) | set(VAL_SESSIONS)) - set(groups)
    if missing:
        raise ValueError(f"Configured test/validation sessions are missing: {sorted(missing)}")
    if set(TEST_SESSIONS) & set(VAL_SESSIONS):
        raise ValueError("TEST_SESSIONS and VAL_SESSIONS must not overlap.")
    train = ~(np.isin(groups, TEST_SESSIONS) | np.isin(groups, VAL_SESSIONS))
    val = np.isin(groups, VAL_SESSIONS)
    test = np.isin(groups, TEST_SESSIONS)
    if not train.any() or not val.any() or not test.any():
        raise ValueError("Need at least one training, validation, and test session.")
    if not np.unique(y[train]).size == 2:
        raise ValueError("Training sessions must contain both positive and negative windows.")
    if not np.any(y[val] == 1):
        raise ValueError("Validation sessions must contain positive windows.")
    return train, val, test


Xraw, y, groups, starts, faults = build_all(return_times=True, return_faults=True)
train, val, test = require_splits(groups, y)
train &= ~faults
val &= ~faults
if not train.any() or len(np.unique(y[train])) != 2 or not val.any() or not np.any(y[val] == 1):
    raise ValueError("After excluding SENSOR_FAULT windows, training or validation lacks required classes.")
print("Dataset summary (event count is approximate positive-window runs):")
summarize_sessions(y[train], groups[train], "train")
summarize_sessions(y[val], groups[val], "validation")
summarize_sessions(y[test], groups[test], "test")
X = np.stack([features(window) for window in Xraw])
model = RandomForestClassifier(
    n_estimators=100, max_depth=10, min_samples_leaf=5,
    class_weight="balanced", random_state=0, n_jobs=-1,
)
model.fit(X[train], y[train])
threshold = pick_threshold(y[val], model.predict_proba(X[val])[:, 1], TARGET_RECALL)
validation = score(y[val], model.predict_proba(X[val])[:, 1], threshold, groups[val], starts[val])

os.makedirs(MODEL_DIR, exist_ok=True)
path = os.path.join(MODEL_DIR, "model1_rf.joblib")
prefix = "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS." if DATA_SOURCE == "synthetic" else "REAL FIELD DATA - RESULTS APPLY ONLY TO RECORDED SESSIONS."
joblib.dump({"model": model, "threshold": threshold, "source": DATA_SOURCE.upper(),
             "disclaimer": prefix, "validation": validation,
             "no_real_field_data_available": DATA_SOURCE == "synthetic"}, path)
print(f"saved: {path} ({os.path.getsize(path) / 1024:.1f} KB)")
print("Validation threshold saved; TEST evaluation is deferred to run_offline.py.")
