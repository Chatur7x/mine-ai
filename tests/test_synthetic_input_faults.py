"""Synthetic checks for malformed inputs, short gaps, and fault windows."""
import numpy as np
import pandas as pd
import pytest

from dataset import windows


def write_signal(path, n=32000):
    t = np.arange(n) / 1000
    pd.DataFrame({"t": t, "ax": np.sin(t), "ay": np.cos(t), "az": np.ones(n)}).to_csv(path, index=False)


def test_synthetic_missing_accelerometer_column_is_named(tmp_path):
    path = tmp_path / "synthetic-missing-column.csv"
    pd.DataFrame({"t": [0, 1], "ax": [0, 1], "ay": [0, 1]}).to_csv(path, index=False)
    with pytest.raises(ValueError, match="missing required column az"):
        windows(path, [])


def test_synthetic_empty_input_is_named(tmp_path):
    path = tmp_path / "synthetic-empty.csv"
    path.write_text("")
    with pytest.raises(ValueError, match="file is empty"):
        windows(path, [])


def test_synthetic_non_numeric_sample_is_a_named_error(tmp_path):
    path = tmp_path / "synthetic-nonnumeric.csv"
    pd.DataFrame({"t": [0.0, 0.001], "ax": [0.0, "bad"],
                  "ay": [0.0, 0.0], "az": [1.0, 1.0]}).to_csv(path, index=False)
    with pytest.raises(ValueError, match="column ax contains non-numeric values"):
        windows(path, [])


def test_synthetic_decreasing_timestamps_are_a_named_error(tmp_path):
    path = tmp_path / "synthetic-decreasing-time.csv"
    pd.DataFrame({"t": [0.0, 0.002, 0.001], "ax": [0.0, 0.1, 0.0],
                  "ay": [0.0, 0.0, 0.0], "az": [1.0, 1.0, 1.0]}).to_csv(path, index=False)
    with pytest.raises(ValueError, match="strictly increasing timestamps"):
        windows(path, [])


def test_synthetic_short_nan_gap_is_interpolated(tmp_path):
    path = tmp_path / "synthetic-short-gap.csv"
    write_signal(path)
    frame = pd.read_csv(path)
    frame.loc[100:104, "ax"] = np.nan
    frame.to_csv(path, index=False)
    X, _y, faults = windows(path, [], return_faults=True)
    assert not faults.any()
    assert np.isfinite(X).all()
    expected = np.interp(
        0.1,
        [99 / 1000, 105 / 1000],
        [np.sin(99 / 1000), np.sin(105 / 1000)],
    )
    assert X[0, 100, 0] == pytest.approx(expected, abs=1e-5)


def test_synthetic_long_nan_gap_is_sensor_fault(tmp_path):
    path = tmp_path / "synthetic-long-gap.csv"
    write_signal(path)
    frame = pd.read_csv(path)
    frame.loc[100:250, "ax"] = np.nan
    frame.to_csv(path, index=False)
    _X, _y, faults = windows(path, [], return_faults=True)
    assert faults.any()


def test_synthetic_flat_thirty_seconds_is_fault(tmp_path):
    path = tmp_path / "synthetic-flat.csv"
    write_signal(path, n=32000)
    frame = pd.read_csv(path)
    frame.loc[1000:31000, ["ax", "ay", "az"]] = 0.0
    frame.to_csv(path, index=False)
    _X, _y, faults = windows(path, [], return_faults=True)
    assert faults.any()
