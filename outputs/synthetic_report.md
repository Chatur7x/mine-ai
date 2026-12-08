SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS.
# SYNTHETIC evaluation report

No real field data was available for this run.

## Install status

PASS: TensorFlow 2.22.0 imported.
Python: 3.12.10 in project `.venv312`.

## Lab datasets

- oshima: MISSING — no files in data\external\oshima
- stanford: MISSING — no files in data\external\stanford
- lbnl: MISSING — no files in data\external\lbnl
- rock_impact_4tu: EXCLUDED — listed in LAB_EXCLUDED; no files in data\external\rock_impact_4tu
- ucl: EXCLUDED — listed in LAB_EXCLUDED; no files in data\external\ucl
- purdue: EXCLUDED — listed in LAB_EXCLUDED; no files in data\external\purdue

## Field sessions

- train `s01`: 6 labeled breaks, 0.0021 noise hours
- train `s02`: 6 labeled breaks, 0.0021 noise hours
- train `s03`: 6 labeled breaks, 0.0021 noise hours
- train `s04`: 6 labeled breaks, 0.0021 noise hours
- train `s05`: 6 labeled breaks, 0.0021 noise hours
- train `s06`: 6 labeled breaks, 0.0021 noise hours
- validation `s07`: 6 labeled breaks, 0.0021 noise hours
- validation `s08`: 6 labeled breaks, 0.0021 noise hours
- test `s09`: 6 labeled breaks, 0.0021 noise hours
- test `s10`: 6 labeled breaks, 0.0021 noise hours

## TEST results (held-out, evaluated once)

| Model | Threshold | Recall | Breaks caught | False alarms/noise hour | Selected |
|---|---:|---:|---:|---:|:---:|
| CNN from scratch (float) | 0.942 | 0.867 | 12/12 | 0.000 | yes |
| CNN from scratch (int8) | 0.949 | 0.867 | 12/12 | 0.000 | no |
| Model 1 RF | 0.586 | 0.900 | 12/12 | 0.000 | no |

## Model selection (validation only)

Choose the model with the highest validation recall. If candidates are within 0.02 recall points of the best, choose fewer false alarms per noise hour. If still tied, prefer Model 1 RF. TEST results are not used for selection.

Validation labeled breaks: 12. Validation has 12 labeled breaks.

| Model | Validation threshold | Validation recall | Breaks caught | False alarms/noise hour | Selected |
|---|---:|---:|---:|---:|:---:|
| Model 1 RF | 0.586 | 0.900 | 12/12 | 240.000 | no |
| CNN from scratch (float) | 0.942 | 0.900 | 12/12 | 0.000 | yes |
| CNN from scratch (int8) | 0.949 | 0.900 | 12/12 | 0.000 | no |

## Sensor setup

- Sensor mounting: UNSPECIFIED
- Accelerometer sample rate: 1000 Hz
- Data source: SYNTHETIC
- Piezo status: Synthetic piezo smoke mode; generated rate=1000 Hz and demo threshold=0.25. Not hardware calibration.
- Selected/fallback model: CNN from scratch (float)

## Limitations

- The model detects an activity early-warning signal; it is not proven to predict collapse.
- Synthetic results are software demonstrations, not accuracy or field-performance claims.
- Lab pretraining uses different sensors, much higher sample rates that are downsampled, and laboratory rock.
- Field TEST results cover only the listed recorded sessions.
- Real piezo ADC and sample rate are unconfirmed; synthetic piezo settings are only a software smoke test, not hardware calibration.
- Fusion requires both sensor events within 0.5 s for CONFIRMED. Piezo-only spikes are UNCONFIRMED and WATCH at most. A sensor silent or flat for 30 s is SENSOR_FAULT, never NORMAL.
