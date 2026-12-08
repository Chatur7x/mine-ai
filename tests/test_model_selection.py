"""Synthetic validation-only tests for the predeclared model tie-break rule."""
from metrics import select_model_by_validation


def metric(recall, false_alarms_per_noise_hour):
    return {
        "recall": recall,
        "false_alarms_per_noise_hour": false_alarms_per_noise_hour,
    }


def test_synthetic_recall_within_two_points_uses_fewer_validation_false_alarms():
    candidates = [
        ("Model 1 RF", metric(0.90, 12.0)),
        ("CNN int8", metric(0.89, 3.0)),
    ]
    assert select_model_by_validation(candidates) == "CNN int8"


def test_synthetic_recall_more_than_two_points_apart_wins_before_false_alarms():
    candidates = [
        ("Model 1 RF", metric(0.95, 30.0)),
        ("CNN int8", metric(0.92, 0.0)),
    ]
    assert select_model_by_validation(candidates) == "Model 1 RF"


def test_synthetic_exact_validation_tie_prefers_random_forest():
    candidates = [
        ("CNN int8", metric(0.90, 2.0)),
        ("Model 1 RF", metric(0.90, 2.0)),
    ]
    assert select_model_by_validation(candidates) == "Model 1 RF"


def test_synthetic_exact_two_point_recall_boundary_is_a_tie():
    candidates = [
        ("Model 1 RF", metric(0.92, 9.0)),
        ("CNN int8", metric(0.90, 1.0)),
    ]
    assert select_model_by_validation(candidates) == "CNN int8"
