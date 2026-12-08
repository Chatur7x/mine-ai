"""Synthetic output artifacts must carry the accuracy disclaimer first."""
import pandas as pd

from run_offline import PREFIX, write_csv, write_disclaimed_text


def test_synthetic_csv_and_report_begin_with_demo_banner(tmp_path):
    csv_path = tmp_path / "synthetic-results.csv"
    report_path = tmp_path / "synthetic-report.md"

    write_csv(csv_path, pd.DataFrame({"state": ["WATCH"]}))
    write_disclaimed_text(report_path, "# Synthetic test report\n")

    assert PREFIX == "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS."
    assert csv_path.read_text(encoding="utf-8").splitlines()[0] == PREFIX
    assert report_path.read_text(encoding="utf-8").splitlines()[0] == PREFIX
