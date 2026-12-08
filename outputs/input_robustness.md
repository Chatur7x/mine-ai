SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS.
# Synthetic input robustness checks

All inputs below are generated locally for software checks. They are not field data.

| Input | Expected behavior | Observed behavior | Result |
|---|---|---|:---:|
| missing accelerometer column | named error containing `missing required column az` | ValueError: missing required column az | PASS |
| non-numeric accelerometer sample | named error containing `column ax contains non-numeric values` | ValueError: column ax contains non-numeric values | PASS |
| decreasing timestamps | named error containing `strictly increasing timestamps` | ValueError: column t must contain at least two strictly increasing timestamps | PASS |
| empty accelerometer file | named error containing `file is empty` | ValueError: C:\Users\chatu\AppData\Local\Temp\solar-synthetic-inputs-wufqvcg6\synthetic-empty.csv: file is empty or has no CSV header | PASS |
| flat accelerometer for 30 seconds | SENSOR_FAULT, never NORMAL | 117 fault windows; NORMAL not emitted by input check | PASS |
| short sample gap under 0.1 seconds | interpolated; no SENSOR_FAULT | interpolation_verified=True; 0 fault windows | PASS |
| long sample gap over 0.1 seconds | SENSOR_FAULT, never NORMAL | 3 fault windows | PASS |
| piezo enabled without PIEZO_FS | named PIEZO_FS configuration error | ValueError: PIEZO_ENABLED is true but PIEZO_FS is unset; confirm the measured ADC sample rate. | PASS |
| piezo enabled without calibrated threshold | named threshold calibration error | ValueError: PIEZO_ENABLED is true but PIEZO_SPIKE_THRESHOLD is unset; calibrate it from sensor recordings. | PASS |

A malformed input is either rejected with a named error or classified as SENSOR_FAULT; it is never accepted as NORMAL.
