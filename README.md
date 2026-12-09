SYNTHETIC DEMO. No real field data. No accuracy claim.

# mine_ai

Laptop-only rock activity detector prototype for accelerometer and optional piezo CSV input. No real field data was available for the current run. Synthetic results are software checks, not accuracy claims; the system detects activity and is not proven to predict collapse.

## Exact run order

From this folder in PowerShell, activate `.venv312`, then run the lab check and full pipeline:

```powershell
.\.venv312\Scripts\Activate.ps1
python check_external.py
python run_all.py --clean-outputs
python demo/run_demo.py
```

To create the environment on a new laptop, install Python 3.12, run `py -3.12 -m venv .venv312`, activate it, then install dependencies from `requirements.txt`.

`python make_synthetic.py --regenerate-synthetic` creates ten clearly labeled sensor/noise profiles with paired accelerometer and piezo CSVs. `python run_all.py --clean-outputs --synthetic-piezo-demo` temporarily enables generated piezo settings for the fusion smoke test; they are not hardware calibration. It trains the supported RF and CNN float/int8 variants and evaluates TEST once. Run `python demo/run_demo.py` to show one synthetic session and malformed-input checks. All generated data remains synthetic, not real or lab data.

## Add real data

Place each accelerometer session at `data/real/raw/<session>.csv` with columns `t,ax,ay,az`; `t` is seconds and strictly increasing. Add labels to `data/real/labels.csv` with columns `session,start_s,end_s`. Set `DATA_SOURCE = "real"` in `config.py` and set `TEST_SESSIONS` and `VAL_SESSIONS` to whole session names. The real-data gate requires at least 6 sessions and 50 labeled breaks. TEST and VAL session names must be explicit and must not overlap. Invalid files are reported by filename and skipped if another valid session is available. Short value gaps under 0.1 seconds are interpolated; longer gaps and 30-second frozen streams produce SENSOR_FAULT windows.

Model selection uses validation only. The predeclared rule is in `config.py`: highest recall wins; candidates within `MODEL_RECALL_TIE_TOLERANCE = 0.02` are compared by false alarms per noise hour; an exact tie prefers Random Forest. TEST scores do not alter selection. A warning is emitted when validation has fewer than 10 labeled breaks.

## Enable piezo

Piezo is disabled by default. Confirm the ADC sample rate from acquisition metadata and set `PIEZO_FS`; calibrate `PIEZO_SPIKE_THRESHOLD` from recordings; then set `PIEZO_ENABLED = True`. For each accelerometer session, place its piezo recording at `data/real/raw/<session>_piezo.csv` with columns `t,piezo`, increasing timestamps, and a measured rate within 5% of `PIEZO_FS`. The batch runner pairs these files to their accelerometer session. Missing or unhealthy piezo input yields SENSOR_FAULT, never NORMAL.

## Lab data and limitations

Lab files are not downloaded. Provide an inspected `lab_manifest.csv` before a lab source can be READY; unknown layouts are not guessed. Update `SENSOR_MOUNTING` from the physical installation before interpreting tilt results.

Sensor faults override all activity classifications. Accelerometer-only break-like windows are WATCH; event counts can raise them to ALERT. A confirmed dual-sensor event requires spikes within 0.5 seconds. Piezo-only activity is at most WATCH. See [ASSUMPTIONS.md](ASSUMPTIONS.md) for decisions and limitations.
