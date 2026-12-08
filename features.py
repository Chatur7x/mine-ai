"""Signal preparation and hand-built features for each accelerometer window."""
import numpy as np
from scipy.signal import butter, filtfilt
from scipy.stats import kurtosis

from config import BAND_ALL, BAND_HIGH, BAND_LOW, BAND_MID, FS


def resample_uniform(t, data, fs=FS):
    """Interpolate timestamps (seconds, relative to start) onto a uniform grid."""
    t = np.asarray(t, dtype=float)
    data = np.asarray(data, dtype=float)
    if len(t) < 2 or data.ndim != 2 or len(t) != len(data):
        raise ValueError("Need at least two timestamps and matching 2D sensor data.")
    if not np.all(np.isfinite(t)) or not np.all(np.isfinite(data)):
        raise ValueError("Timestamps and sensor values must be finite.")
    if np.any(np.diff(t) <= 0):
        raise ValueError("Timestamps must be strictly increasing.")
    grid = np.arange(t[0], t[-1], 1.0 / fs)
    if len(grid) < 2:
        raise ValueError("Recording is too short to resample.")
    return np.column_stack([np.interp(grid, t, data[:, i]) for i in range(data.shape[1])])


def bandpass(x, lo, hi):
    """Fourth-order Butterworth band-pass, applied without phase shift."""
    nyquist = FS / 2
    if not 0 < lo < hi < nyquist:
        raise ValueError(f"Band edges must be between 0 and Nyquist ({nyquist:g} Hz).")
    b, a = butter(4, [lo / nyquist, hi / nyquist], btype="band")
    return filtfilt(b, a, x, axis=0)


def _band_energy(freqs, power, band):
    mask = (freqs >= band[0]) & (freqs < band[1])
    return power[mask].sum()


def tilt_angles(win):
    """Approximate gravity direction from the mean raw window, in degrees."""
    g = np.asarray(win).mean(axis=0)
    return np.degrees(np.arctan2(g[0], g[2])), np.degrees(np.arctan2(g[1], g[2]))


def features(win):
    """Return 16 listed features: amplitude, spectrum, per-axis RMS, and tilt."""
    win = np.asarray(win, dtype=float)
    if win.ndim != 2 or win.shape[1] != 3:
        raise ValueError("A window must have shape (samples, 3).")
    tilt_xz, tilt_yz = tilt_angles(win)
    filtered = bandpass(win - win.mean(axis=0), *BAND_ALL)
    magnitude = np.sqrt(np.square(filtered).sum(axis=1))
    rms = np.sqrt(np.mean(magnitude ** 2)) + 1e-9
    peak = magnitude.max()

    power = np.abs(np.fft.rfft(magnitude)) ** 2
    freqs = np.fft.rfftfreq(len(magnitude), 1.0 / FS)
    total = power.sum() + 1e-12
    e_low = _band_energy(freqs, power, BAND_LOW) / total
    e_mid = _band_energy(freqs, power, BAND_MID) / total
    e_high = _band_energy(freqs, power, BAND_HIGH) / total
    centroid = (freqs * power).sum() / total
    dominant = freqs[power.argmax()]
    crossings = np.sum(np.diff(np.signbit(magnitude - magnitude.mean())))
    axis_rms = np.sqrt(np.mean(filtered ** 2, axis=0))
    shape = float(kurtosis(magnitude))
    if not np.isfinite(shape):
        shape = 0.0
    return np.concatenate([
        [peak, rms, peak / rms, shape, crossings, centroid, dominant,
         e_low, e_mid, e_high, e_high / (e_low + 1e-9)],
        axis_rms,
        [tilt_xz, tilt_yz],
    ]).astype(np.float32)
