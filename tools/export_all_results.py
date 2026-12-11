"""Combine saved AIML evaluations and software test results into one CSV.

The project currently contains multiple synthetic snapshots. Each row carries
its source run and type so those results stay comparable only within a run.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "all_aiml_and_test_results.csv"
DISCLAIMER = "SYNTHETIC SOFTWARE CHECK ONLY; NOT FIELD ACCURACY"
FIELDS = [
    "disclaimer", "run_id", "result_type", "dataset", "model", "split",
    "threshold", "recall", "true_positive_windows", "positive_windows",
    "positive_window_runs_caught", "positive_window_runs", "breaks_caught",
    "break_count", "false_alarms", "noise_hours",
    "false_alarms_per_noise_hour", "selected", "test_sessions",
    "test_suite", "tests_passed", "tests_failed", "status", "scenario",
    "expected_behavior", "observed_behavior", "source_file",
]
rows: list[dict[str, object]] = []


def add(**values: object) -> None:
    rows.append({"disclaimer": DISCLAIMER, **{field: "" for field in FIELDS if field != "disclaimer"}, **values})


def csv_rows(path: Path) -> list[dict[str, str]]:
    """Read project result CSVs, which begin with disclaimer/comment lines."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    header_index = next((i for i, line in enumerate(lines) if line.startswith("model,")), None)
    if header_index is None:
        return []
    return list(csv.DictReader(lines[header_index:]))


def add_model_csv(path: Path, run_id: str, split: str) -> None:
    for result in csv_rows(path):
        add(
            run_id=run_id, result_type="model_evaluation", dataset="synthetic",
            model=result.get("model", ""), split=split,
            threshold=result.get("threshold", ""), recall=result.get("recall", ""),
            breaks_caught=result.get("breaks_caught", ""),
            break_count=result.get("break_count", ""),
            false_alarms_per_noise_hour=result.get("false_alarms_per_noise_hour", ""),
            selected=result.get("selected", ""), source_file=path.relative_to(ROOT).as_posix(),
        )


# Current 100-session synthetic run and its distinct small-session baseline.
add_model_csv(ROOT / "outputs/synthetic_results.csv", "current_100_session", "held_out_test")
add_model_csv(ROOT / "outputs_baseline_synthetic/synthetic_results.csv", "baseline_10_session", "held_out_test")

# Earlier pre-December-8 snapshot is a distinct evaluation, not a duplicate.
add_model_csv(ROOT / "outputs_before_2026-12-08/synthetic_results.csv", "historical_pre_2026_12_08", "held_out_test")

# RF test metric JSON is a separately saved run using test sessions s05-s06.
metric_path = ROOT / "models/synthetic_rf_test_metrics.json"
rf = json.loads(metric_path.read_text(encoding="utf-8"))
metrics = rf.get("metrics", {})
add(
    run_id="saved_rf_test_metrics", result_type="model_evaluation",
    dataset=rf.get("source", "synthetic").lower(), model="Random Forest",
    split="test", threshold=metrics.get("threshold", rf.get("threshold", "")),
    recall=metrics.get("recall", ""),
    true_positive_windows=metrics.get("true_positive_windows", ""),
    positive_windows=metrics.get("positive_windows", ""),
    positive_window_runs_caught=metrics.get("positive_window_runs_caught", ""),
    positive_window_runs=metrics.get("positive_window_runs", ""),
    breaks_caught=rf.get("breaks_caught", ""), break_count=rf.get("break_count", ""),
    false_alarms=metrics.get("false_alarms", ""), noise_hours=metrics.get("noise_hours", ""),
    false_alarms_per_noise_hour=metrics.get("false_alarms_per_noise_hour", ""),
    test_sessions=";".join(rf.get("test_sessions", [])), source_file=metric_path.relative_to(ROOT).as_posix(),
)

# Validation metrics recorded in model training metadata are reported separately
# from held-out test results and from later offline evaluation snapshots.
cnn_path = ROOT / "models/cnn_training_meta.json"
cnn = json.loads(cnn_path.read_text(encoding="utf-8"))
for variant, details in cnn.get("versions", {}).items():
    m = details.get("validation", {})
    add(
        run_id="saved_cnn_training_metadata", result_type="model_evaluation",
        dataset=cnn.get("source", "synthetic").lower(), model=f"CNN {variant}",
        split="validation", threshold=m.get("threshold", details.get("threshold", "")),
        recall=m.get("recall", ""), true_positive_windows=m.get("true_positive_windows", ""),
        positive_windows=m.get("positive_windows", ""),
        positive_window_runs_caught=m.get("positive_window_runs_caught", ""),
        positive_window_runs=m.get("positive_window_runs", ""),
        false_alarms=m.get("false_alarms", ""), noise_hours=m.get("noise_hours", ""),
        false_alarms_per_noise_hour=m.get("false_alarms_per_noise_hour", ""),
        test_sessions=";".join(cnn.get("split_sessions", {}).get("test", [])),
        source_file=cnn_path.relative_to(ROOT).as_posix(),
    )

int8_path = ROOT / "models/synthetic_model2_meta.json"
int8 = json.loads(int8_path.read_text(encoding="utf-8"))
m = int8.get("int8_validation", {})
add(
    run_id="saved_cnn_int8_metadata", result_type="model_evaluation",
    dataset=int8.get("source", "synthetic").lower(), model="CNN int8",
    split="validation", threshold=m.get("threshold", int8.get("threshold", "")),
    recall=m.get("recall", ""), true_positive_windows=m.get("true_positive_windows", ""),
    positive_windows=m.get("positive_windows", ""),
    positive_window_runs_caught=m.get("positive_window_runs_caught", ""),
    positive_window_runs=m.get("positive_window_runs", ""),
    false_alarms=m.get("false_alarms", ""), noise_hours=m.get("noise_hours", ""),
    false_alarms_per_noise_hour=m.get("false_alarms_per_noise_hour", ""),
    source_file=int8_path.relative_to(ROOT).as_posix(),
)

# Test suites: include distinct snapshots but skip repeated archived copies.
for log_rel, run_id in [
    ("outputs/final_pytest.log", "current"),
    ("outputs_baseline_synthetic/run_2026-12-09/final_pytest.log", "baseline_2026_12_09"),
]:
    path = ROOT / log_rel
    content = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"(\d+) passed(?:,\s*(\d+) failed)?", content)
    if match:
        add(
            run_id=run_id, result_type="test_suite", dataset="synthetic",
            test_suite="pytest", tests_passed=match.group(1),
            tests_failed=match.group(2) or "0", status="PASS",
            source_file=path.relative_to(ROOT).as_posix(),
        )

# Robustness behavior cases from the current documented run.
robust_path = ROOT / "outputs/input_robustness.md"
for line in robust_path.read_text(encoding="utf-8").splitlines():
    if not line.startswith("|") or "---" in line or "Input |" in line:
        continue
    cells = [part.strip() for part in line.strip().strip("|").split("|")]
    if len(cells) == 4:
        add(
            run_id="current", result_type="input_robustness", dataset="synthetic",
            scenario=cells[0], expected_behavior=cells[1], observed_behavior=cells[2],
            status=cells[3], source_file=robust_path.relative_to(ROOT).as_posix(),
        )

# Make the unavailable real-world and external-data result explicit.
add(
    run_id="current", result_type="data_availability", dataset="field_and_public",
    status="UNAVAILABLE", scenario="Real field and requested public-data evaluation",
    observed_behavior="No real field recordings/labels and no external dataset files; no field or public held-out score exists.",
    source_file="outputs/training_report.md",
)

with OUTPUT.open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)

print(f"Wrote {len(rows)} rows to {OUTPUT}")
