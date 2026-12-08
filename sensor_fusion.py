"""Conservative two-sensor confirmation and sensor-health rules."""
import numpy as np


def sensor_fault_status(times, values, now_s, stream_start_s=0.0,
                        silence_s=30.0, flat_s=30.0, flat_tolerance=1e-9):
    """Return (fault, reason); stale or flat data can never be considered NORMAL."""
    times = np.asarray(times, dtype=float)
    values = np.asarray(values, dtype=float)
    if len(times) == 0:
        if now_s - stream_start_s >= silence_s:
            return True, f"silent for at least {silence_s:g} seconds"
        return False, "no samples yet, but silence limit not reached"
    if len(times) != len(values) or not np.isfinite(times).all() or not np.isfinite(values).all():
        return True, "invalid or non-finite sensor samples"
    if np.any(np.diff(times) <= 0):
        return True, "sensor timestamps are not increasing"
    if now_s - times[-1] >= silence_s:
        return True, f"no new sample for at least {silence_s:g} seconds"
    start = now_s - flat_s
    recent = (times >= start) & (times <= now_s)
    if np.any(recent):
        recent_times = times[recent]
        recent_values = values[recent]
        median_step = np.median(np.diff(times)) if len(times) > 1 else 0.0
        coverage = recent_times[-1] - recent_times[0] + median_step
        if coverage >= flat_s and np.ptp(recent_values) <= flat_tolerance:
            return True, f"flat for at least {flat_s:g} seconds"
    return False, "sensor is active"


def fuse_events(accel_times, piezo_times=None, *, piezo_enabled=False,
                accel_fault=False, piezo_fault=False, tolerance_s=0.5):
    """Fuse event times; a single sensor can only produce WATCH, never confirmation."""
    accel = np.sort(np.asarray(accel_times, dtype=float))
    piezo = np.sort(np.asarray([] if piezo_times is None else piezo_times, dtype=float))
    if accel_fault or (piezo_enabled and piezo_fault):
        faulty = []
        if accel_fault:
            faulty.append("accelerometer")
        if piezo_enabled and piezo_fault:
            faulty.append("piezo")
        event = {"status": "SENSOR_FAULT", "severity": "SENSOR_FAULT",
                 "time_s": None, "source": ",".join(faulty)}
        return {"status": "SENSOR_FAULT", "events": [event]}
    if not piezo_enabled:
        events = [{"status": "WATCH", "severity": "WATCH", "time_s": float(t),
                   "source": "accelerometer-only"} for t in accel]
        return {"status": "WATCH" if events else "NORMAL", "events": events}

    matched_piezo = set()
    events = []
    for t_accel in accel:
        candidates = [(abs(t_accel - t_piezo), index, t_piezo)
                      for index, t_piezo in enumerate(piezo) if index not in matched_piezo]
        candidates = [item for item in candidates if item[0] <= tolerance_s]
        if candidates:
            _distance, index, t_piezo = min(candidates)
            matched_piezo.add(index)
            events.append({"status": "CONFIRMED", "severity": "ALERT",
                           "time_s": float((t_accel + t_piezo) / 2),
                           "source": "accelerometer+piezo"})
        else:
            events.append({"status": "UNCONFIRMED", "severity": "WATCH",
                           "time_s": float(t_accel), "source": "accelerometer-only"})
    for index, t_piezo in enumerate(piezo):
        if index not in matched_piezo:
            events.append({"status": "UNCONFIRMED", "severity": "WATCH",
                           "time_s": float(t_piezo), "source": "piezo-only"})
    events.sort(key=lambda item: item["time_s"])
    overall = "ALERT" if any(item["status"] == "CONFIRMED" for item in events) else (
        "WATCH" if events else "NORMAL")
    return {"status": overall, "events": events}
