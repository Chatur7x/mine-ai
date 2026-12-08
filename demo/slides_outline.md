# Hackathon slides — six-slide outline

1. **The problem** — Rock activity can change before a response team sees it. The prototype monitors measured vibration; it is not a collapse predictor.
2. **What the detector reads** — MPU6050-style accelerometer CSV input; optional piezo input after ADC and sampling calibration.
3. **How the pipeline works** — Validate timestamps and sensor health, build windows, train RF/CNN, set thresholds on validation sessions, then report held-out TEST once.
4. **What the demo shows** — Clearly labeled synthetic events, WATCH/CONFIRMED rules, and SENSOR_FAULT for missing, flat, or invalid data.
5. **Honest results** — Current data source is SYNTHETIC. Software checks pass; synthetic metrics are not accuracy claims. No real field validation has been completed.
6. **What is needed next** — Six or more real sessions, fifty or more labeled breaks, quiet and noise baselines, calibrated piezo sample rate/threshold, verified mounting, and field review.
