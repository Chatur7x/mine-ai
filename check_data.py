"""Validate the configured field dataset and session split before training."""
import numpy as np

from config import DATA_SOURCE, LAB_DATASETS, TEST_SESSIONS, VAL_SESSIONS
from dataset import build_all
from dataset import load_labels


def main():
    X, y, groups, faults = build_all(return_faults=True)
    required_test = set(TEST_SESSIONS)
    required_val = set(VAL_SESSIONS)
    missing = (required_test | required_val) - set(groups)
    if missing:
        raise ValueError(f"Configured validation/test sessions are missing: {sorted(missing)}")
    if required_test & required_val:
        raise ValueError("Validation and test sessions overlap.")
    train_mask = ~(np.isin(groups, TEST_SESSIONS) | np.isin(groups, VAL_SESSIONS))
    val_mask = np.isin(groups, VAL_SESSIONS)
    test_mask = np.isin(groups, TEST_SESSIONS)
    for name, mask in (("train", train_mask), ("validation", val_mask), ("test", test_mask)):
        if not mask.any():
            raise ValueError(f"No windows in {name} split.")
        print(f"{name}: sessions={sorted(set(groups[mask]))}, windows={int(mask.sum())}, "
              f"positive={int(y[mask].sum())}, negative={int(np.sum(y[mask] == 0))}")
    if len(np.unique(y[train_mask])) < 2:
        raise ValueError("Field training sessions need both positive and negative windows.")
    if not y[val_mask].any():
        raise ValueError("Field validation sessions need positive windows for threshold selection.")
    labels = load_labels()
    total_breaks = sum(len(labels.get(str(session), [])) for session in set(groups))
    if DATA_SOURCE == "real":
        if len(set(groups)) < 6 or total_breaks < 50:
            raise ValueError(
                f"Real dataset has {len(set(groups))} sessions and {total_breaks} labeled breaks; "
                "at least 6 sessions and 50 breaks are required."
            )
        if not required_test or not required_val:
            raise ValueError("Real data must have explicitly named TEST_SESSIONS and VAL_SESSIONS in config.py.")
    elif total_breaks < 10:
        raise ValueError(f"Dataset contains {total_breaks} labeled breaks; at least 10 are required for the synthetic smoke run.")
    lab_prefixes = tuple(f"{name}:" for name in LAB_DATASETS)
    if any(str(group).startswith(lab_prefixes) for group in groups):
        raise AssertionError("Lab source tags leaked into the field session groups.")
    print(f"Field data check passed: {DATA_SOURCE.upper()}, {len(set(groups))} sessions, X shape={X.shape}.")
    print(f"Sensor-fault windows: {int(faults.sum())} (faults will not be reported NORMAL).")
    print(f"Total labeled breaks: {total_breaks}.")


if __name__ == "__main__":
    main()
