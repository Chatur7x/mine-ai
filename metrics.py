"""Validation threshold selection and held-out session reporting."""
import numpy as np

from config import HOP_S, MODEL_RECALL_TIE_TOLERANCE


def select_model_by_validation(candidates, tie_tolerance=MODEL_RECALL_TIE_TOLERANCE,
                               preferred_on_tie="Model 1 RF"):
    """Select from validation recall, then false alarms, with a stable tie-break.

    Candidates are `(name, metrics)` pairs. A candidate within `tie_tolerance`
    recall points of the best is in the tie group. Missing/noisy false-alarm
    rates rank last; an exact tie prefers RF (or the supplied CNN baseline).
    """
    if not candidates:
        raise ValueError("At least one validation candidate is required.")
    if tie_tolerance < 0:
        raise ValueError("tie_tolerance cannot be negative.")
    usable = []
    for name, metrics in candidates:
        try:
            recall = float(metrics["recall"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{name}: validation recall is missing or invalid.") from exc
        if not np.isfinite(recall) or not 0 <= recall <= 1:
            raise ValueError(f"{name}: validation recall must be finite and in [0, 1].")
        false_alarms = metrics.get("false_alarms_per_noise_hour", float("inf"))
        try:
            false_alarms = float(false_alarms)
        except (TypeError, ValueError):
            false_alarms = float("inf")
        if not np.isfinite(false_alarms) or false_alarms < 0:
            false_alarms = float("inf")
        usable.append((name, recall, false_alarms))

    best_recall = max(item[1] for item in usable)
    tied = [item for item in usable if best_recall - item[1] <= tie_tolerance + 1e-12]
    fewest_false_alarms = min(item[2] for item in tied)
    tied = [item for item in tied if np.isclose(item[2], fewest_false_alarms,
                                                rtol=1e-9, atol=1e-12)]
    for name, _recall, _false_alarms in tied:
        if name == preferred_on_tie:
            return name
    return tied[0][0]


def runs(mask):
    mask = np.asarray(mask, dtype=bool)
    return int(np.sum(np.diff(np.r_[False, mask].astype(int)) == 1))


def pick_threshold(y, probabilities, target):
    """Choose the highest observed score threshold meeting validation recall."""
    y = np.asarray(y, dtype=bool)
    probabilities = np.asarray(probabilities, dtype=float)
    if not 0 < target <= 1:
        raise ValueError("Target recall must be greater than 0 and at most 1.")
    if not y.any():
        raise ValueError("Validation sessions contain no positive windows; cannot choose a recall threshold.")
    best = None
    for threshold in np.unique(probabilities)[::-1]:
        pred = probabilities >= threshold
        recall = np.sum(pred & y) / np.sum(y)
        if recall >= target:
            best = float(threshold)
            break
    if best is None:
        raise ValueError(f"No validation threshold reached target recall {target:.2f}.")
    return best


def summarize_sessions(y, groups, split_name):
    """Print dataset size and rough event/background totals for a split."""
    y = np.asarray(y, dtype=bool)
    groups = np.asarray(groups)
    event_runs = 0
    noise_hours = 0.0
    for group in np.unique(groups):
        mask = groups == group
        labels = y[mask]
        event_runs += runs(labels & ~np.r_[False, labels[:-1]])
        noise_hours += np.sum(~labels) * HOP_S / 3600
    print(f"{split_name}: {len(np.unique(groups))} sessions, ~{event_runs} positive-window runs, "
          f"{noise_hours:.4f} noise hours")


def _alarm_runs(mask, starts=None):
    mask = np.asarray(mask, dtype=bool)
    if starts is None:
        return runs(mask)
    starts = np.asarray(starts, dtype=float)
    alarms = 0
    active = False
    for index, is_alarm in enumerate(mask):
        if not is_alarm:
            active = False
            continue
        separated = index == 0 or starts[index] - starts[index - 1] > HOP_S * 1.5
        if not active or separated:
            alarms += 1
        active = True
    return alarms


def score(y, probabilities, threshold, groups, starts=None):
    y = np.asarray(y, dtype=bool)
    groups = np.asarray(groups)
    starts = None if starts is None else np.asarray(starts, dtype=float)
    pred = np.asarray(probabilities) >= threshold
    tp, fn = int(np.sum(pred & y)), int(np.sum(~pred & y))
    recall = tp / max(tp + fn, 1)
    false_alarms, noise_hours = 0, 0.0
    positive_runs, caught_runs = 0, 0
    for group in np.unique(groups):
        mask = groups == group
        # Positive-window runs are a window-based approximation of event counts.
        event_starts = np.flatnonzero(y[mask] & ~np.r_[False, y[mask][:-1]])
        positive_runs += len(event_starts)
        for start in event_starts:
            end = start + 1
            while end < np.sum(mask) and y[mask][end]:
                end += 1
            caught_runs += int(np.any(pred[mask][start:end]))
        noise = mask & ~y
        noise_hours += np.sum(noise) * HOP_S / 3600
        group_starts = starts[mask] if starts is not None else None
        false_alarms += _alarm_runs(pred[noise], group_starts[~y[mask]] if group_starts is not None else None)
    far = false_alarms / noise_hours if noise_hours else float("nan")
    return {
        "threshold": float(threshold), "recall": float(recall),
        "true_positive_windows": tp, "positive_windows": tp + fn,
        "positive_window_runs": positive_runs, "positive_window_runs_caught": caught_runs,
        "false_alarms": false_alarms, "noise_hours": float(noise_hours),
        "false_alarms_per_noise_hour": float(far),
    }


def report(name, y, probabilities, threshold, groups, starts=None):
    result = score(y, probabilities, threshold, groups, starts)
    print(f"\n=== {name} ===")
    print(f"threshold: {result['threshold']:.3f}")
    print(f"window recall: {result['recall']:.3f} "
          f"({result['true_positive_windows']}/{result['positive_windows']} positive windows)")
    print(f"positive-window runs caught: {result['positive_window_runs_caught']}/{result['positive_window_runs']}")
    print(f"false alarms per noise hour: {result['false_alarms_per_noise_hour']:.3f} "
          f"({result['false_alarms']} alarms / {result['noise_hours']:.4f} h)")
    return result
