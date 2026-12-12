SYNTHETIC DEMO. No real field data. No accuracy claim.
Two paired-sensor stress datasets are stored in data/synthetic_stress/raw with event/noise intervals in labels.csv.
HARD and EXTREME each contain 24 separate sessions of 25 seconds, 1000 synthetic samples/second.
Splits per difficulty: h/x01-h/x14 train; h/x15-h/x19 validation; h/x20-h/x24 held-out test.
The model selection rule uses validation recall then false alarms per noise hour. Each held-out set is scored once.
Run: .venv312\Scripts\python.exe tools\stress_multimodal.py generate
Rebuild generated files: .venv312\Scripts\python.exe tools\stress_multimodal.py generate --regenerate
Train and evaluate: .venv312\Scripts\python.exe tools\stress_multimodal.py train
Read stress_test_report.json for metrics. All units and outcomes are synthetic and not safety evidence.
