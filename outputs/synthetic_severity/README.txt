SYNTHETIC DEMO. No real field data. No accuracy claim.
This isolated three-class experiment uses generated paired accelerometer and piezo waveforms.
Classes NORMAL/WARNING/CRITICAL are simulator labels, not mine-event ground truth.
NORMAL includes generated baseline/noise variants; WARNING includes rumble, loose-mount, and bump patterns;
CRITICAL includes generated crack-burst, impact-cluster, and mixed-sensor patterns.
Both sensor channels use arbitrary synthetic units, not calibrated MPU6050 or piezo units.
Data: 16 session CSVs, 120 seconds each, 1000 generated rows/s, 1920 labeled one-second windows.
Split: s01-s10 train; s11-s13 validation; s14-s16 held-out test. Sessions do not overlap.
Both Random Forest and Extra Trees were trained. Validation balanced accuracy selected the model;
the held-out test was scored once after selection. See synthetic_severity_report.json.
Rebuild: .venv312\Scripts\python.exe tools\synthetic_severity_experiment.py generate
Train/evaluate: .venv312\Scripts\python.exe tools\synthetic_severity_experiment.py train
