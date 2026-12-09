"""The manual mine-data folders remain inspectable without enabling training."""
from pathlib import Path

from check_external import inspect_dataset


def test_empty_jaguars_and_elk_creek_are_missing_not_unreadable():
    root = Path(__file__).resolve().parents[1] / "data" / "external"
    for name in ("jaguars", "elk_creek"):
        status, detail = inspect_dataset(name, root / name)
        assert status == "MISSING"
        assert "no files" in detail
