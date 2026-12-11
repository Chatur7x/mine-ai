"""Train/evaluate the project pipeline on small, medium, and large synthetic sets.

All results are software checks on generated data, not mine-field accuracy.
"""
from __future__ import annotations

import csv
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def run_command(args: list[str], *, env: dict[str, str], log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8") as log:
        completed = subprocess.run(args, cwd=ROOT, env=env, stdout=log,
                                   stderr=subprocess.STDOUT, text=True, check=False)
    if completed.returncode:
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-5000:]
        raise RuntimeError(f"Command failed with exit code {completed.returncode}: {args}\n{tail}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true",
                        help="rerun training and evaluation even when results already exist")
    args = parser.parse_args()
    plans = [
        {"name": "small", "sessions": 10, "raw": "data/synthetic/raw",
         "labels": "data/synthetic/labels.csv", "val": "s07,s08", "test": "s09,s10"},
        {"name": "medium", "sessions": 50, "raw": "data/benchmarks/medium/raw",
         "labels": "data/benchmarks/medium/labels.csv",
         "val": ",".join(f"b{i:03d}" for i in range(31, 41)),
         "test": ",".join(f"b{i:03d}" for i in range(41, 51))},
        {"name": "large", "sessions": 100, "raw": "data/benchmarks/large/raw",
         "labels": "data/benchmarks/large/labels.csv",
         "val": ",".join(f"b{i:03d}" for i in range(61, 81)),
         "test": ",".join(f"b{i:03d}" for i in range(81, 101))},
    ]
    output_root = ROOT / "outputs" / "benchmarks"
    output_root.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for plan in plans:
        name = plan["name"]
        dataset_dir = ROOT / "data" / "benchmarks" / name
        if name != "small" and not dataset_dir.exists():
            run_command(
                [PYTHON, "tools/make_benchmark.py", "--sessions", str(plan["sessions"]),
                 "--output", str(dataset_dir)], env=os.environ.copy(),
                log_path=output_root / f"{name}_generation.log",
            )
        raw_dir = ROOT / plan["raw"]
        expected_files = plan["sessions"]
        actual_files = sum(1 for path in raw_dir.glob("*.csv") if not path.stem.endswith("_piezo"))
        if actual_files != expected_files or not (ROOT / plan["labels"]).is_file():
            raise RuntimeError(f"{name}: expected {expected_files} sessions and labels at {plan['labels']}; found {actual_files} CSVs")
        model_dir = ROOT / "models" / "benchmarks" / name
        model_dir.mkdir(parents=True, exist_ok=True)
        run_dir = output_root / name
        run_dir.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env.update({
            "MINE_AI_DATA_SOURCE": "synthetic",
            "MINE_AI_SYNTHETIC_RAW_DIR": plan["raw"],
            "MINE_AI_SYNTHETIC_LABELS": plan["labels"],
            "MINE_AI_MODEL_DIR": str(model_dir.relative_to(ROOT)),
            "MINE_AI_VAL_SESSIONS": plan["val"],
            "MINE_AI_TEST_SESSIONS": plan["test"],
        })
        results_path = run_dir / "synthetic_results.csv"
        if args.force or not results_path.is_file():
            print(f"Running {name} benchmark ({plan['sessions']} generated sessions)...", flush=True)
            run_command([PYTHON, "run_all.py", "--clean-outputs"], env=env,
                        log_path=run_dir / "run_all.log")
            for artifact in ROOT.joinpath("outputs").glob("synthetic_*"):
                if artifact.is_file():
                    shutil.copy2(artifact, run_dir / artifact.name)
            for artifact_name in ("SUMMARY.md", "input_robustness.md"):
                artifact = ROOT / "outputs" / artifact_name
                if artifact.is_file():
                    shutil.copy2(artifact, run_dir / artifact.name)
        else:
            print(f"Using completed {name} benchmark outputs.", flush=True)
        # The first line is the visible synthetic disclaimer; the second is a
        # comment. Skip the disclaimer before letting pandas read the CSV header.
        results = pd.read_csv(results_path, comment="#", skiprows=1)
        for result in results.to_dict(orient="records"):
            rows.append({
                "disclaimer": "SYNTHETIC SOFTWARE CHECK ONLY; NOT FIELD ACCURACY",
                "dataset": name,
                "sessions_total": plan["sessions"],
                "validation_sessions": plan["val"],
                "test_sessions": plan["test"],
                **result,
            })
        print(f"Finished {name}; artifacts saved to {run_dir.relative_to(ROOT)}", flush=True)

    summary_csv = output_root / "benchmark_summary.csv"
    with summary_csv.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    note = (
        "SYNTHETIC SOFTWARE CHECK ONLY. These generated datasets do not represent mine recordings, "
        "sensor calibration, real noise, or field accuracy.\n"
        "Sizes: small=10 sessions, medium=50 sessions, large=100 sessions.\n"
        "Each dataset uses isolated validation and test sessions. Threshold/model selection uses validation only; "
        "held-out test sessions are evaluated after selection.\n"
        "Per-run logs and outputs are in this directory; models are in models/benchmarks/.\n"
    )
    (output_root / "README.txt").write_text(note, encoding="utf-8")
    print(f"Benchmark table: {summary_csv.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
