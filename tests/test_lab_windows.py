"""Synthetic-only tests for the lab resampling/windowing helpers."""
import numpy as np
import pandas as pd
import pytest

from external.lab_loaders import load_oshima
from external.lab_windows import lab_windows, resample_lab_signal


def synthetic_recording(fs=4000, duration_s=8.0, pick_s=3.0, name="synthetic-test-trace"):
    t = np.arange(int(fs * duration_s)) / fs
    local = t - pick_s
    event = np.abs(local) <= 0.1
    signal = np.zeros_like(t)
    signal[event] = np.sin(2 * np.pi * 80 * local[event])
    return {"fs": fs, "channel": signal, "picks_s": np.array([pick_s]), "name": name}


def test_synthetic_resampling_4000_hz_to_1000_hz_has_expected_length_and_spacing():
    signal, times = resample_lab_signal(synthetic_recording())
    assert len(signal) == 8000
    assert np.allclose(np.diff(times), 0.001)
    X, y, source = lab_windows(synthetic_recording())
    assert X.shape[1:] == (1000, 3)
    assert X.shape[0] > 0
    assert np.all(X[:, :, 1:] == 0)
    # 29 candidate 1 s windows exist; ambiguous windows around the pick are dropped.
    assert len(y) == 17
    assert np.all(source == "synthetic-test-trace")


def test_synthetic_pick_labels_nearest_window_center_positive():
    X, y, _ = lab_windows(synthetic_recording())
    positive_energy = np.max(np.abs(X[y == 1]), axis=(1, 2))
    negative_energy = np.max(np.abs(X[y == 0]), axis=(1, 2))
    assert len(positive_energy) > 0
    assert positive_energy.min() > negative_energy.max()


def test_synthetic_far_windows_are_negative_and_near_edge_windows_are_dropped():
    _X, y, _ = lab_windows(synthetic_recording())
    assert np.any(y == 0)
    # Only 17 of 29 candidate windows remain: ambiguous windows were omitted.
    assert len(y) == 17


def test_synthetic_low_sample_rate_error_names_waveform_file(tmp_path):
    folder = tmp_path / "oshima"
    folder.mkdir()
    pd.DataFrame({"wave": np.arange(8000), "time_s": np.arange(8000) / 1000}).to_csv(folder / "trace.csv", index=False)
    pd.DataFrame({"pick_s": [2.0]}).to_csv(folder / "picks.csv", index=False)
    pd.DataFrame([{
        "waveform_file": "trace.csv", "sample_rate_hz": 1000, "channel": "wave",
        "picks_file": "picks.csv", "picks_column": "pick_s", "picks_unit": "seconds",
    }]).to_csv(folder / "lab_manifest.csv", index=False)
    with pytest.raises(ValueError, match="trace.csv.*below LAB_FS_MIN"):
        load_oshima(folder)


def test_synthetic_unknown_layout_error_names_dataset_folder(tmp_path):
    folder = tmp_path / "oshima"
    folder.mkdir()
    (folder / "unknown.csv").write_text("mystery,value\n1,2\n")
    with pytest.raises(ValueError, match="oshima.*lab_manifest.csv"):
        load_oshima(folder)
