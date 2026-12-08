SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS.

# Assumptions and environment decisions

- Python 3.10–3.12 was absent at the initial check. Because the user explicitly requested Python 3.12 installation, Python 3.12.10 was installed with winget and `.venv312` was created for all final runs.
- TensorFlow 2.22.0 and the listed project dependencies installed successfully in `.venv312`. Installation and import output are recorded in `logs/install.log`.
- No field session recordings were present under `data/real/raw/`; `data/real/labels.csv` has only its header. The run uses `DATA_SOURCE = "synthetic"`; no synthetic data is placed in the real folder.
- The expanded synthetic fixture contains ten generated sensor/noise profiles, 60 labeled BREAK/CRACK/MOVEMENT events, and paired accelerometer/piezo CSVs. These are simulated signals, not real field or lab data.
- Invalid accelerometer files are skipped with a path-specific message if at least one valid session remains. Timestamps must be finite and strictly increasing. Value gaps shorter than 0.1 seconds are interpolated; longer gaps become SENSOR_FAULT windows.
- A frozen accelerometer means all three axes have zero variance over 30 seconds; a single steady axis is not considered a failed sensor.
- The real-data gate requires at least 6 sessions and 50 labeled breaks, with non-overlapping session-level TEST and VAL names in config. The synthetic smoke dataset has ten generated sessions; its validation split has 12 simulated labels. Splits remain grouped by session.
- A `--clean-outputs` run removes only known generated source reports/CSVs and the summary before rerunning; unrelated files under `outputs/` are preserved.
- No lab dataset files were present. No dataset is downloaded. A lab manifest is required before any raw lab columns or event picks are accepted.
- Oshima `.aew` event snippets are not treated as continuous waveforms; no conversion is verified.
- Piezo remains disabled because its ADC sample rate and spike threshold have not been documented. When enabled, files use the paired naming `<session>_piezo.csv` in the selected source's raw folder.
- `--synthetic-piezo-demo` temporarily enables the generated rate and threshold only for the synthetic fusion smoke run; the regular config remains disabled and no hardware settings are inferred.
- `WATCH_N = 3`, `ALERT_N = 5`, and the rolling interval is 10 minutes as conservative default count rules pending domain calibration.
- Model selection is declared before evaluation: highest validation recall; if candidates are within 0.02 recall points, fewer false alarms per noise hour; if still tied, prefer RF. TEST results are reported once and do not influence selection. For the CNN scratch-versus-lab-fine-tuned subchoice, an exact tie prefers scratch.
- The separate `.venv` is Python 3.13 and lacks TensorFlow; all requested checks use only `.venv312` (Python 3.12.10, TensorFlow 2.22.0).
- `SENSOR_MOUNTING` remains an explicit placeholder until the physical installation is recorded.
- The detector classifies activity; it is not proven to predict collapse. Binary models and JSON sidecars retain valid native formats, with source disclaimers stored in metadata rather than prepended to bytes or breaking JSON parsing.
- Every reported score is from synthetic smoke data only and is not an accuracy claim.
