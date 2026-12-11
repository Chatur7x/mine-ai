"""Run the configured source end to end and print explicit step statuses."""
import subprocess
import sys
import os
from pathlib import Path

from config import (DATA_SOURCE, FS, LAB_PRETRAIN, SYNTHETIC_LABELS,
                    SYNTHETIC_RAW_DIR, SYNTHETIC_PIEZO_SPIKE_THRESHOLD)

PREFIX = "SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS." if DATA_SOURCE == "synthetic" else "REAL FIELD DATA - RESULTS APPLY ONLY TO RECORDED SESSIONS."
LOG_DIR = Path("logs")
STATUS = []


def mark_status(name, state, reason):
    STATUS.append((name, state, reason))
    if state == "SKIPPED":
        print(f"{name}: SKIPPED — {reason}")


def run(script, *args, status_name=None):
    command = [sys.executable, script, *args]
    print(f"\n>>> {' '.join(command)}", flush=True)
    result = subprocess.run(command, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    output = result.stdout or ""
    print(output, end="", flush=True)
    with (LOG_DIR / "run_all.log").open("a", encoding="utf-8") as stream:
        stream.write(f"\n{PREFIX}\n>>> {' '.join(command)}\n{output}")
    if result.returncode:
        STATUS.append((status_name or script, "FAIL", f"exit code {result.returncode}"))
        raise subprocess.CalledProcessError(result.returncode, command, output=output)
    STATUS.append((status_name or script, "PASS", "completed"))
    return output


def main():
    LOG_DIR.mkdir(exist_ok=True)
    print(f"DATA SOURCE: {DATA_SOURCE.upper()}")
    if "--synthetic-piezo-demo" in sys.argv:
        if DATA_SOURCE != "synthetic":
            raise ValueError("--synthetic-piezo-demo is only allowed with DATA_SOURCE='synthetic'.")
        os.environ["MINE_AI_PIEZO_ENABLED"] = "1"
        os.environ["MINE_AI_PIEZO_FS"] = str(FS)
        os.environ["MINE_AI_PIEZO_SPIKE_THRESHOLD"] = str(SYNTHETIC_PIEZO_SPIKE_THRESHOLD)
        print("Piezo enabled only for this synthetic smoke run; generated values are not hardware calibration.")
    if "--clean-outputs" in sys.argv:
        output_dir = Path("outputs")
        output_dir.mkdir(exist_ok=True)
        source_slug = DATA_SOURCE.lower()
        generated = [
            output_dir / "SUMMARY.md", output_dir / "input_robustness.md",
            output_dir / f"{source_slug}_report.md", output_dir / f"{source_slug}_results.csv",
            output_dir / f"{source_slug}_alerts.csv", output_dir / f"{source_slug}_tilt.csv",
            output_dir / f"{source_slug}_windows.csv",
        ]
        for path in generated:
            path.unlink(missing_ok=True)
        print("Cleared prior generated outputs for a clean run.")
    log_header = PREFIX + (" No real field data was available." if DATA_SOURCE == "synthetic" else "") + "\n"
    (LOG_DIR / "run_all.log").write_text(log_header, encoding="utf-8")
    print(PREFIX)
    STATUS.append(("environment", "PASS", f"{sys.version.split()[0]} in .venv312"))
    run("verify_environment.py")

    if DATA_SOURCE == "synthetic":
        raw = Path(SYNTHETIC_RAW_DIR)
        has_data = Path(SYNTHETIC_LABELS).is_file() and raw.is_dir() and any(raw.glob("*.csv"))
        if not has_data:
            run("make_synthetic.py")
        else:
            print("Synthetic demo files already exist; generator verified their disclaimer headers on prior setup.")
            STATUS.append(("make_synthetic", "PASS", "synthetic files present"))
    elif DATA_SOURCE != "real":
        raise ValueError("DATA_SOURCE must be 'synthetic' or 'real'.")

    if LAB_PRETRAIN:
        check_output = run("check_external.py")
        rows = [line.split(maxsplit=2) for line in check_output.splitlines()
                if len(line.split()) >= 3 and line.split()[1] in {"READY", "MISSING", "UNREADABLE", "EXCLUDED"}]
        ready = any(row[1] == "READY" for row in rows)
        if not ready:
            print("Lab pretraining skipped: no lab dataset ready")
            mark_status("lab pretraining", "SKIPPED", "no READY dataset")
        else:
            print("Lab pretraining requested for READY data; train_cnn.py will validate files again.")
    else:
        print("Lab pretraining skipped: LAB_PRETRAIN is False; field-only CNN training will run.")
        mark_status("lab pretraining", "SKIPPED", "disabled in config")

    project_files = [p.as_posix() for p in Path(".").rglob("*.py")
                     if not any(part.startswith(".venv") for part in p.parts)
                     and "__pycache__" not in p.parts]
    run("-m", "py_compile", *project_files, status_name="py_compile")
    run("check_input_robustness.py")
    run("check_data.py")
    run("-m", "pytest", "-q", "tests", status_name="pytest")
    if DATA_SOURCE == "synthetic":
        run("train_multimodal.py", status_name="synthetic accelerometer+piezo training/validation/test")
    else:
        mark_status("multimodal training", "SKIPPED", "paired field piezo data and verified acquisition settings are unavailable")
    run("train_rf.py")
    try:
        import tensorflow as _tensorflow
        tf_error = None
        STATUS.append(("TensorFlow import", "PASS", _tensorflow.__version__))
    except Exception as exc:
        _tensorflow = None
        tf_error = f"{type(exc).__name__}: {exc}"
    if _tensorflow is None:
        reason = f"TensorFlow unavailable in active .venv312 ({tf_error})"
        print(f"CNN training skipped: {reason}")
        mark_status("CNN train/export", "SKIPPED", reason)
        if LAB_PRETRAIN and not any(name == "lab pretraining" and state == "SKIPPED" for name, state, _ in STATUS):
            mark_status("lab pretraining", "SKIPPED", "TensorFlow unavailable")
    else:
        run("train_cnn.py")
    run("run_offline.py")

    print("\nFINAL STATUS")
    lines = [f"- {step}: {state} — {reason}" for step, state, reason in STATUS]
    for line in lines:
        print(line)
    summary_path = Path("outputs/SUMMARY.md")
    if summary_path.is_file():
        summary = summary_path.read_text(encoding="utf-8")
        summary = summary.split("\n## Final status\n", 1)[0]
        summary += "\n\n## Final status\n\n" + "\n".join(lines) + "\n"
        body = summary
        while body.startswith(PREFIX + "\n"):
            body = body[len(PREFIX) + 1:]
        summary_path.write_text(PREFIX + "\n" + body, encoding="utf-8")
    print(PREFIX)
    print(f"DATA SOURCE: {DATA_SOURCE.upper()}")


if __name__ == "__main__":
    main()
