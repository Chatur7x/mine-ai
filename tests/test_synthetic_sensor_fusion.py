"""Synthetic-only tests for disabled piezo input, fusion and sensor faults."""
import numpy as np
import pandas as pd
import pytest

import piezo
from sensor_fusion import fuse_events, sensor_fault_status


def test_synthetic_dual_sensor_events_within_half_second_confirm():
    fused = fuse_events([10.0], [10.4], piezo_enabled=True)
    assert fused["status"] == "ALERT"
    assert fused["events"][0]["status"] == "CONFIRMED"


def test_synthetic_piezo_only_spike_is_unconfirmed_watch_at_most():
    fused = fuse_events([], [5.0], piezo_enabled=True)
    assert fused["status"] == "WATCH"
    assert fused["events"][0]["status"] == "UNCONFIRMED"
    assert fused["events"][0]["severity"] == "WATCH"


def test_synthetic_sensor_silent_for_thirty_seconds_is_fault_not_normal():
    t = np.arange(0, 5, 1.0)
    values = np.arange(len(t), dtype=float)
    fault, _reason = sensor_fault_status(t, values, now_s=40)
    fused = fuse_events([], [], piezo_enabled=True, accel_fault=fault)
    assert fused["status"] == "SENSOR_FAULT"
    assert fused["status"] != "NORMAL"


def test_synthetic_sensor_fault_overrides_detected_activity():
    fused = fuse_events(
        [10.0], [10.1], piezo_enabled=True,
        accel_fault=True, piezo_fault=False,
    )
    assert fused["status"] == "SENSOR_FAULT"
    assert fused["events"][0]["severity"] == "SENSOR_FAULT"


def test_synthetic_sensor_flat_for_thirty_seconds_is_fault_not_normal():
    t = np.arange(0, 31, 1.0)
    values = np.ones_like(t)
    fault, reason = sensor_fault_status(t, values, now_s=30)
    assert fault
    assert "flat" in reason
    assert fuse_events([], [], accel_fault=fault)["status"] == "SENSOR_FAULT"


def test_synthetic_piezo_csv_requires_confirmed_configured_rate(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-piezo.csv"
    t = np.arange(0, 0.01, 0.001)
    pd.DataFrame({"t": t, "piezo": np.sin(2 * np.pi * 100 * t)}).to_csv(path, index=False)
    monkeypatch.setattr(piezo, "PIEZO_FS", None)
    with pytest.raises(ValueError, match="PIEZO_FS is unset"):
        piezo.load_piezo_csv(path)
    monkeypatch.setattr(piezo, "PIEZO_FS", 1000.0)
    loaded = piezo.load_piezo_csv(path)
    assert loaded["fs"] == 1000.0
    assert len(loaded["piezo"]) == len(t)
