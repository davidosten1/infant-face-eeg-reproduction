#!/usr/bin/env python
"""Extract session folders from the Zenodo archive into data/raw/ (skips macOS metadata).

Usage: python scripts/extract_raw.py raw_eeg.zip [--only sub-005_ses-001 ...]
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prawn_repro import config  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("zip_path", type=Path)
    p.add_argument("--only", nargs="*", default=None)
    args = p.parse_args()
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    n = 0
    with zipfile.ZipFile(args.zip_path) as z:
        for m in z.infolist():
            if m.is_dir() or m.filename.startswith("__MACOSX") or not m.filename.startswith("raw_eeg/"):
                continue
            rel = Path(m.filename).relative_to("raw_eeg")
            session = rel.parts[0]
            if args.only and session not in args.only:
                continue
            target = config.RAW_DIR / rel
            if target.exists() and target.stat().st_size == m.file_size:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(m) as src, open(target, "wb") as dst:
                while chunk := src.read(1 << 24):
                    dst.write(chunk)
            n += 1
    sessions = sorted(d.name for d in config.RAW_DIR.iterdir() if d.is_dir())
    print(f"extracted {n} new files; {len(sessions)} session folders in {config.RAW_DIR}")


if __name__ == "__main__":
    main()
