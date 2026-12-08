"""Summarize one synthetic detector session and rerun malformed-input checks."""
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from check_input_robustness import run_checks  # noqa: E402
from config import DATA_SOURCE, TEST_SESSIONS  # noqa: E402


PREFIX = "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS."


def main():
    print(f"DATA SOURCE: {DATA_SOURCE.upper()}")
    print(PREFIX)
    if DATA_SOURCE != "synthetic":
        raise SystemExit("The bundled demo requires DATA_SOURCE='synthetic'.")
    windows_path = ROOT / "outputs" / "synthetic_windows.csv"
    if not windows_path.is_file():
        raise SystemExit("Run `python run_all.py` first; synthetic_windows.csv is missing.")
    with windows_path.open("r", encoding="utf-8-sig") as stream:
        banner = stream.readline().strip()
    if banner != PREFIX:
        raise SystemExit("Refusing to show detector results without the synthetic disclaimer banner.")
    frame = pd.read_csv(windows_path, skiprows=1, comment="#")
    test_sessions = set(TEST_SESSIONS)
    session = sorted(test_sessions)[0]
    one_session = frame[frame["session"].astype(str) == session]
    if one_session.empty:
        raise SystemExit(f"No detector windows found for configured test session {session}.")
    print(f"Detector output for synthetic TEST session {session}:")
    for state, count in one_session["state"].value_counts().sort_index().items():
        print(f"  {state}: {int(count)} windows")
    print(f"  Total windows: {len(one_session)}")

    checks = run_checks()
    passed = sum(row[3] for row in checks)
    print(f"Synthetic malformed-input examples: {passed}/{len(checks)} passed")
    for name, _expected, observed, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'} {name}: {observed}")
    print(f"Read the full report: {ROOT / 'outputs' / 'synthetic_report.md'}")
    if passed == len(checks):
        summary_path = ROOT / "outputs" / "SUMMARY.md"
        summary = summary_path.read_text(encoding="utf-8")
        if "demo/run_demo.py: PASS" not in summary:
            marker = "- run_offline.py: PASS — completed"
            if marker in summary:
                summary = summary.replace(marker, marker + "\n- demo/run_demo.py: PASS — synthetic session and bad-input walkthrough completed")
            summary = summary.replace(
                "`synthetic_windows.csv`, and `synthetic_report.md`.",
                "`synthetic_windows.csv`, `synthetic_report.md`, and `input_robustness.md`.",
            )
            summary_path.write_text(summary, encoding="utf-8")
    print(PREFIX)
    print(f"DATA SOURCE: {DATA_SOURCE.upper()}")
    if passed != len(checks):
        raise SystemExit("One or more synthetic demo input checks failed.")


if __name__ == "__main__":
    main()
