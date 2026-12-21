#!/usr/bin/env python3
"""Phase 9 Part 2B backup. Uses scripts/backup.py (5 rotating slots, main never deleted,
hard 400 GB cap, oldest slot rotated). Writes logs/phase9-part2b-backup.txt.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import backup  # noqa: E402

OUT = bp.LOGS / "phase9-part2b-backup.txt"


def main():
    return backup.make_backup("Phase 9 Part 2B (J-Space + graph) backup", date="2026-12-20", log_path=OUT)


if __name__ == "__main__":
    sys.exit(main())
