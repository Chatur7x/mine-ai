"""Convert one declared lab recording to field-shaped, source-tagged windows."""
from fractions import Fraction

import numpy as np
from scipy.signal import butter, filtfilt, resample_poly

from config import FS, HOP_S, LAB_EVENT_HALF_S, LAB_NEG_GAP_S, WIN


def resample_lab_signal(recording):
    """Low-pass and resample a declared signal; return values and uniform times."""
    fs = float(recording["fs"])
    channel = np.asarray(recording["channel"], dtype=np.float64)
    name = str(recording["name"])
    if fs <= 2 * 200 or channel.ndim != 1 or not len(channel):
        raise ValueError(f"{name}: need a 1-D signal and sample rate above 400 Hz for the 200 Hz low-pass.")
    b, a = butter(4, 200 / (fs / 2), btype="low")
    filtered = filtfilt(b, a, channel)
    ratio = Fraction(FS / fs).limit_denominator(100_000)
    data = resample_poly(filtered, ratio.numerator, ratio.denominator)
    return data, np.arange(len(data), dtype=np.float64) / FS


def lab_windows(recording):
    """Return (windows, labels, source_tags) without mixing lab and field arrays."""
    fs = float(recording["fs"])
    picks = np.asarray(recording["picks_s"], dtype=np.float64)
    name = str(recording["name"])
    data, times = resample_lab_signal(recording)
    hop = int(HOP_S * FS)
    windows, labels = [], []
    for start in range(0, len(data) - WIN + 1, hop):
        center_s = times[start] + WIN / (2 * FS)
        distance = np.abs(picks - center_s)
        if np.any(distance <= LAB_EVENT_HALF_S):
            label = 1
        elif np.all(distance >= LAB_NEG_GAP_S):
            label = 0
        else:
            continue
        x = np.zeros((WIN, 3), dtype=np.float32)
        x[:, 0] = data[start:start + WIN]
        windows.append(x)
        labels.append(label)
    if not windows:
        raise ValueError(f"{name}: no complete 1-second windows after resampling to {FS} Hz.")
    X = np.asarray(windows, dtype=np.float32)
    y = np.asarray(labels, dtype=np.int64)
    return X, y, np.full(len(y), name, dtype=object)
