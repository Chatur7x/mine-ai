"""Only explicitly documented noise intervals may create negative windows."""
import numpy as np
import pandas as pd
import pytest

import dataset
from dataset import windows


def write_signal(path, seconds=32):
    t = np.arange(seconds * 1000) / 1000
    pd.DataFrame({"t": t, "ax": np.sin(t), "ay": np.cos(t), "az": np.sin(0.3 * t)}).to_csv(
        path, index=False
    )


def test_windows_without_noise_labels_do_not_create_negative_examples(tmp_path):
    path = tmp_path / "signal.csv"
    write_signal(path)
    _x, labels, starts = windows(
        path, [(15.0, 15.5)], noise_intervals=[], return_times=True
    )
    assert len(labels) > 0
    assert np.all(labels == 1)
    assert np.all((starts < 16.0) & (starts + 1.0 > 15.0))


def test_negative_windows_must_be_fully_inside_explicit_noise_spans(tmp_path):
    path = tmp_path / "signal.csv"
    write_signal(path)
    noise = [(0.0, 10.0), (20.0, 32.0)]
    _x, labels, starts = windows(
        path, [(15.0, 15.5)], noise_intervals=noise, return_times=True
    )
    negative_starts = starts[labels == 0]
    assert len(negative_starts) > 0
    assert all(any(left <= start and start + 1.0 <= right for left, right in noise)
               for start in negative_starts)


def test_overlapping_event_and_noise_annotations_are_rejected(tmp_path, monkeypatch):
    path = tmp_path / "labels.csv"
    pd.DataFrame([
        {"session": "s01", "start_s": 4.0, "end_s": 5.0, "event_type": "BREAK"},
        {"session": "s01", "start_s": 4.5, "end_s": 6.0, "event_type": "NOISE"},
    ]).to_csv(path, index=False)
    monkeypatch.setattr(dataset, "DATA_SOURCE", "synthetic")
    monkeypatch.setattr(dataset, "SYNTHETIC_LABELS", str(path))
    with pytest.raises(ValueError, match="EVENT and NOISE intervals overlap"):
        dataset.load_annotations()


def test_synthetic_disclaimer_line_does_not_replace_labels_header(tmp_path, monkeypatch):
    path = tmp_path / "labels.csv"
    path.write_text(
        "SYNTHETIC DEMO. No real field data. No accuracy claim.\n"
        "session,start_s,end_s,event_type\n"
        "s01,1,2,BREAK\n"
        "s01,0,1,NOISE\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(dataset, "DATA_SOURCE", "synthetic")
    monkeypatch.setattr(dataset, "SYNTHETIC_LABELS", str(path))
    events, noise = dataset.load_annotations()
    assert events == {"s01": [(1.0, 2.0)]}
    assert noise == {"s01": [(0.0, 1.0)]}
