SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS.
# Summary

## TEST results (held-out)

| Model | Threshold | Recall | Breaks caught | False alarms/noise hour | Selected |
|---|---:|---:|---:|---:|:---:|
| CNN from scratch (float) | 0.942 | 0.867 | 12/12 | 0.000 | yes |
| CNN from scratch (int8) | 0.949 | 0.867 | 12/12 | 0.000 | no |
| Model 1 RF | 0.586 | 0.900 | 12/12 | 0.000 | no |

## Model selection

Choose the model with the highest validation recall. If candidates are within 0.02 recall points of the best, choose fewer false alarms per noise hour. If still tied, prefer Model 1 RF. TEST results are not used for selection.

Validation labeled breaks: 12. Validation has 12 labeled breaks.

| Model | Validation threshold | Validation recall | Breaks caught | False alarms/noise hour | Selected |
|---|---:|---:|---:|---:|:---:|
| Model 1 RF | 0.586 | 0.900 | 12/12 | 240.000 | no |
| CNN from scratch (float) | 0.942 | 0.900 | 12/12 | 0.000 | yes |
| CNN from scratch (int8) | 0.949 | 0.900 | 12/12 | 0.000 | no |

## Verified

- Environment setup used Python 3.12.10 in `.venv312`; PASS: TensorFlow 2.22.0 imported.
- Synthetic-only input checks, tests, field-data checks, RF and CNN training, and int8 export passed via `run_all.py`.
- Lab folders were inspected; there are no READY lab datasets in this workspace.
- Test results were evaluated once by `run_offline.py` for each available trained model.
- TEST results were evaluated once for RF, CNN float, and CNN int8; final selection used validation recall and false alarms only.
- Outputs: `synthetic_results.csv`, `synthetic_alerts.csv`, `synthetic_tilt.csv`, `synthetic_windows.csv`, `synthetic_report.md`, and `input_robustness.md`.

## Not verified

- Synthetic results are not accuracy claims, and no real field recordings are present.
- CNN thresholds, model selection, and RF threshold were determined on validation sessions; TEST results were not used for selection.
- No real field data was available for this run.
- Real piezo ADC/sample-rate and spike calibration are not verified; synthetic piezo tests do not validate hardware.

The detector identifies activity and is not proven to predict collapse.


## Final status

- environment: PASS — 3.12.10 in .venv312
- verify_environment.py: PASS — completed
- make_synthetic: PASS — synthetic files present
- check_external.py: PASS — completed
- lab pretraining: SKIPPED — no READY dataset
- py_compile: PASS — completed
- check_input_robustness.py: PASS — completed
- check_data.py: PASS — completed
- pytest: PASS — completed
- train_rf.py: PASS — completed
- TensorFlow import: PASS — 2.22.0
- train_cnn.py: PASS — completed
- run_offline.py: PASS — completed
- demo/run_demo.py: PASS — synthetic session and bad-input walkthrough completed
