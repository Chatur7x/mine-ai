SYNTHETIC SOFTWARE CHECK ONLY. Not mine recordings, field accuracy, sensor calibration, or mine-safety validation.
All three model types (Random Forest, CNN float, CNN int8) were trained and tested for each dataset.
Threshold selection and model selection used validation data only; held-out test data was evaluated afterward.

Dataset size | train/validation/test sessions | selected model | held-out event runs caught | held-out positive-window recall
Small 10     | 6 / 2 / 2                     | CNN float     | 12 / 12                     | 0.867
Medium 50    | 30 / 10 / 10                  | Random Forest | 60 / 60                     | 0.890
Large 100    | 60 / 20 / 20                 | CNN int8      | 120 / 120                   | 0.932

Ten generated accelerometer profiles include quiet baseline, low rumble, machine hum, wind-like shake, loose-mount-like motion, high noise, intermittent bumps, layered vibration, baseline drift, and low-frequency rumble. The benchmark model inputs are accelerometer only. No real field sessions or real noise recordings were evaluated.
Run from the repository root with: .venv312\Scripts\python.exe tools\run_synthetic_benchmarks.py --force
