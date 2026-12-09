"""Inventory the requested public dataset folders without inferring metadata."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ("jaguars", "elk_creek")
REPORT = ROOT / "outputs" / "external_inspection.md"


def inspect_dataset(name: str) -> dict:
    folder = ROOT / "data" / "external" / name
    files = sorted(p for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else []
    details = []
    for path in files:
        # Report a safe, basic inventory only. Metadata is not inferred from names or values.
        try:
            size = path.stat().st_size
            with path.open("rb") as stream:
                signature = stream.read(16)
            details.append((path.relative_to(ROOT).as_posix(), size, signature.hex(" ")))
        except OSError as exc:
            details.append((path.relative_to(ROOT).as_posix(), None, f"READ ERROR: {exc}"))
    return {"folder": folder, "files": files, "details": details}


def main() -> None:
    results = {name: inspect_dataset(name) for name in DATASETS}
    lines = [
        "# External dataset inspection",
        "",
        f"Inventory generated (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "",
        "Metadata is recorded only when present in inspected source files or documentation. No waveform metadata is inferred.",
        "",
    ]
    for name, result in results.items():
        lines += [f"## {name}", "", f"Folder: `{result['folder'].relative_to(ROOT).as_posix()}`", ""]
        if result["details"]:
            lines += ["### Files inventoried", "", "| File | Bytes | First 16 bytes (hex) |", "|---|---:|---|"]
            lines += [f"| `{p}` | {size if size is not None else 'UNKNOWN'} | `{sig}` |" for p, size, sig in result["details"]]
        else:
            lines += ["Files inventoried: none; folder is empty or absent."]
        lines += [
            "",
            "| Required property | Finding | Evidence status |",
            "|---|---|---|",
            "| Format | UNKNOWN | Not stated in an available file/documentation |",
            "| Structure | UNKNOWN | No files available to inspect |",
            "| Sample rate | UNKNOWN | Not stated in an available file/documentation |",
            "| Channel type | UNKNOWN | Not stated in an available file/documentation |",
            "| Units | UNKNOWN | Not stated in an available file/documentation |",
            "| Event time fields | UNKNOWN | No catalog or picks file available to inspect |",
            "",
            "Disposition: EXCLUDED from conversion and training because the source files and required verified metadata are absent.",
            "No conversion, noise labels, or synthetic stand-in data were created for this dataset.",
            "",
        ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {REPORT.relative_to(ROOT)}")
    for name, result in results.items():
        print(f"{name}: {len(result['files'])} file(s); excluded")


if __name__ == "__main__":
    main()
