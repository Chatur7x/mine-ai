"""Verify the required Python/TensorFlow environment and record its versions."""
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
import sys

import tensorflow as tf


def main():
    if sys.version_info[:2] != (3, 12):
        raise SystemExit(f"Required Python 3.12 in .venv312; got {sys.version.split()[0]} from {sys.executable}")
    expected_prefix = Path(__file__).resolve().parent / ".venv312"
    if Path(sys.prefix).resolve() != expected_prefix.resolve():
        raise SystemExit(f"Run with {expected_prefix / 'Scripts' / 'python.exe'}; active environment is {sys.prefix}")

    packages = ("numpy", "pandas", "scipy", "scikit-learn", "joblib", "pytest", "openpyxl")
    lines = [
        "Solaris rock-activity detector environment verification",
        f"Recorded UTC: {datetime.now(timezone.utc).isoformat()}",
        f"Python: {sys.version.split()[0]}",
        f"Executable: {sys.executable}",
        f"Environment prefix: {sys.prefix}",
        f"TensorFlow: {tf.__version__} (imported successfully)",
    ]
    for package in packages:
        lines.append(f"{package}: {metadata.version(package)}")
    log_path = Path("logs/environment.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"Saved: {log_path}")


if __name__ == "__main__":
    main()
