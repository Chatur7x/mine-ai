# 3-minute hackathon demo

Keep the synthetic banner visible. Say: “This is a software demo using generated data. It detects activity; it does not predict collapse, and these numbers are not accuracy claims.”

## 0:00–0:35 — What it does

- Show the project README and point out the accelerometer input (`t, ax, ay, az`) and optional piezo input (`t, piezo`).
- Explain that the app outputs a state, event, sensor status, and reason.
- Say piezo is disabled because the ADC sample rate and spike threshold are not yet measured.

## 0:35–1:15 — Run the offline pipeline

- In the project folder, activate `.venv312` and run `python run_all.py`.
- Show the final PASS/SKIPPED table and the synthetic report.
- Point out that validation chooses the model and TEST is reported afterward, once per model.
- Emphasize the warning if the validation set contains fewer than ten labeled breaks.

## 1:15–2:00 — Sensor fault behavior

- Run `python demo/run_demo.py` and show the flat-sensor / long-gap checks returning `SENSOR_FAULT`.
- Show the short-gap check being interpolated and malformed columns/timestamps producing named errors.
- Say an invalid or missing sensor is never described as NORMAL.

## 2:00–2:35 — Model and output report

- Open `outputs/synthetic_report.md`, `outputs/SUMMARY.md`, and `outputs/input_robustness.md`.
- Show the validation selection rule and model table separately from the one-time TEST table.
- Explain that synthetic sessions and tiny noise durations cannot support field-accuracy claims.

## 2:35–3:00 — Limits and what comes next

- Say: “This detects activity. It is not proven to predict collapse and does not replace geotechnical monitoring or emergency response.”
- Name the remaining needs: at least six real sessions, at least fifty labeled breaks, quiet/noise baselines, calibrated piezo hardware, and documented sensor mounting.
- Do not present synthetic results as field performance.
