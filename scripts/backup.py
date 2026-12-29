#!/usr/bin/env python3
"""Shared backup tool for BubbaAI. Enforces the backup rule in code.

Rule:
- One main backup in backups/main is never deleted.
- Five rotating slots (slot1..slot5). A new backup reuses a free slot; when all
  five slots hold a backup, the oldest slot is deleted and reused.
- Total size of the backups folder (main + slots + config-history + README)
  must stay under 400 GB. The script stops before the cap is passed.

Each backup copies vault, scripts, config and website, plus backups/README.md,
into backups/<slot>/<YYYY-MM-DD>/. It verifies file counts and tree hashes.
Writes a plain text record to logs/backup-YYYYMMDD-HHMMSS.txt (or --log PATH).

Usage:
  python -B scripts/backup.py --label "what this backup is for" [--date YYYY-MM-DD] [--log PATH]
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402

ROOT = bp.ROOT
BACKUPS = bp.BACKUPS
LOGS = bp.LOGS
STAMP = time.strftime("%Y%m%d-%H%M%S")
DEFAULT_LOG = LOGS / f"backup-{STAMP}.txt"
MAX_BYTES = 400 * 1024 ** 3  # 400 GB
SLOT_NAMES = [f"slot{i}" for i in range(1, 6)]
SOURCES = ("vault", "scripts", "config", "website")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def count_files(d):
    return sum(1 for p in Path(d).rglob("*") if p.is_file())


def dir_bytes(d):
    total = 0
    for p in Path(d).rglob("*"):
        try:
            if p.is_file():
                total += p.stat().st_size
        except OSError:
            pass
    return total


def sha256_of_tree(root):
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            h.update(rel.encode("utf-8"))
            h.update(sha256(p).encode("ascii"))
    return h.hexdigest()


def slot_dates(slot_dir):
    """Dated backup folders inside one slot (YYYY-MM-DD names)."""
    if not slot_dir.is_dir():
        return []
    out = []
    for p in slot_dir.iterdir():
        if p.is_dir() and len(p.name) == 10 and p.name[4] == "-" and p.name[7] == "-":
            out.append(p.name)
    return sorted(out)


def pick_slot(backups):
    """Return (slot_name, action, old_dates). Reuses a free slot or the oldest slot."""
    free = []
    used = []
    for name in SLOT_NAMES:
        slot = Path(backups) / name
        dates = slot_dates(slot)
        if not dates:
            free.append(name)
        else:
            used.append((min(dates), SLOT_NAMES.index(name), name, dates))
    if free:
        return free[0], "free", []
    used.sort()
    oldest_date, _idx, name, dates = used[0]
    return name, "rotate-oldest", dates


def make_backup(label, date=None, log_path=None, record_db_hashes=False):
    BACKUPS.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    date = date or time.strftime("%Y-%m-%d")
    log_file = Path(log_path) if log_path else DEFAULT_LOG
    if not log_file.is_absolute():
        log_file = ROOT / log_file
    log_file.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"=== BubbaAI backup: {label} ===",
             f"started: {time.strftime('%Y-%m-%d %H:%M:%S')}",
             f"date folder: {date}",
             f"rule: main backup is never deleted; 5 rotating slots; oldest slot is reused; hard cap {MAX_BYTES} bytes (400 GB)"]

    def fail(msg):
        lines.append("RESULT: FAIL - " + msg)
        log_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines))
        return 1

    # Date checks run after fail(), the log path and the header exist, so a bad
    # --date exits 1 with a RESULT: FAIL log and no traceback.
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(date)):
        return fail(f"--date must be YYYY-MM-DD, got {date!r}")
    try:
        time.strptime(str(date), "%Y-%m-%d")
    except Exception:
        return fail(f"--date must be a real date YYYY-MM-DD, got {date!r}")
    for stale in sorted(bp.TEMP.glob(".backup-stage-*")):
        if stale.is_dir():
            shutil.rmtree(stale, ignore_errors=True)
    main_dir = BACKUPS / "main"

    if not main_dir.is_dir() or not slot_dates(main_dir):
        return fail(f"main backup is missing: {main_dir} must hold a dated backup; it is never deleted")
    slot_name, action, old_dates = pick_slot(BACKUPS)
    if slot_name == "main" or slot_name not in SLOT_NAMES:
        return fail(f"refusing to write into the main backup folder {main_dir}")
    slot_dir = BACKUPS / slot_name
    dest = slot_dir / date
    same_day_rotate = action == "rotate-oldest" and date in old_dates

    if dest.exists() and not same_day_rotate:
        return fail(f"{dest} already exists; choose another date or slot")

    src_sizes = {}
    src_total = 0
    for name in SOURCES:
        src = ROOT / name
        if not src.is_dir():
            return fail(f"source folder missing: {src}")
        src_sizes[name] = dir_bytes(src)
        src_total += src_sizes[name]
    readme = BACKUPS / "README.md"
    readme_bytes = readme.stat().st_size if readme.is_file() else 0
    new_bytes = src_total + readme_bytes
    total_now = dir_bytes(BACKUPS)
    old_bytes = dir_bytes(slot_dir) if action == "rotate-oldest" else 0
    total_after = total_now - old_bytes + new_bytes
    lines.append(f"slot choice: {slot_name} ({action}; old dates {old_dates or 'none'})")
    lines.append(f"backups total before: {total_now} bytes")
    if total_after > MAX_BYTES:
        return fail(f"backup would take the backups folder to {total_after} bytes, over the {MAX_BYTES} byte (400 GB) cap; stopped before deleting or copying anything")
    free_disk = shutil.disk_usage(str(BACKUPS)).free
    if free_disk < new_bytes + 512 * 1024 * 1024:
        return fail(f"not enough free disk space for the new backup: need {new_bytes} bytes, free {free_disk} bytes")

    # Copy into a staging folder outside backups first, verify the trees, and
    # only then delete the oldest slot and move the new copy into place. A copy
    # failure therefore never loses the old slot backup.
    stage = bp.TEMP / f".backup-stage-{slot_name}-{date}-{os.getpid()}"
    if stage.exists():
        shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True, exist_ok=True)
    try:
        for name in SOURCES:
            src = ROOT / name
            dst = stage / name
            shutil.copytree(src, dst)
            live_files = count_files(src)
            copy_files = count_files(dst)
            live_hash = sha256_of_tree(src)
            copy_hash = sha256_of_tree(dst)
            ok = live_files == copy_files and live_hash == copy_hash
            lines.append(f"{name}: live {live_files} files / {src_sizes[name]} bytes; copy {copy_files} files / "
                         f"{dir_bytes(dst)} bytes; trees match={ok} sha256={copy_hash[:16]}")
            if not ok:
                raise RuntimeError(f"copy check failed for {name}; old slot backups kept")
        if readme.is_file():
            shutil.copy2(readme, stage / "backups-README.md")
            ok = sha256(readme) == sha256(stage / "backups-README.md")
            lines.append(f"backups-README.md copied: {readme_bytes} bytes match={ok} sha256={sha256(stage / 'backups-README.md')[:16]}")
            if not ok:
                raise RuntimeError("backups-README.md copy check failed; old slot backups kept")
    except Exception as e:
        shutil.rmtree(stage, ignore_errors=True)
        return fail(f"copy failed for {type(e).__name__}: {e}; old slot backups kept")

    # Pass 142w: move the verified copy into the slot before removing the old
    # backup, and rename the old backup back if the final move fails.
    slot_dir.mkdir(parents=True, exist_ok=True)
    incoming = slot_dir / f".incoming-{date}-{os.getpid()}"
    if incoming.exists():
        shutil.rmtree(incoming, ignore_errors=True)
    try:
        shutil.move(str(stage), str(incoming))
    except Exception as e:
        shutil.rmtree(incoming, ignore_errors=True)
        return fail(f"move into slot {slot_name} failed for {type(e).__name__}: {e}; old slot backups kept")
    moved_aside = []
    if action == "rotate-oldest":
        # Reuse the whole slot: move every child aside, including manually copied
        # folders alike. old_bytes above counted the whole slot, so the
        # total-after estimate matches what remains after rotation.
        removed = sorted(p.name for p in slot_dir.iterdir() if p != incoming)
        lines.append(f"rotate: clearing oldest slot {slot_name} (old dates {old_dates}; removing {removed}) after verified copy")
        try:
            for p in sorted(slot_dir.iterdir()):
                if p == incoming:
                    continue
                side = slot_dir / f".old-{p.name}-{os.getpid()}"
                p.rename(side)
                moved_aside.append((p, side))
        except Exception as e:
            for orig, side in reversed(moved_aside):
                try:
                    side.rename(orig)
                except Exception:
                    pass
            shutil.rmtree(incoming, ignore_errors=True)
            return fail(f"rotate cleanup failed for {type(e).__name__}: {e}; old slot backups restored")
    try:
        incoming.rename(dest)
    except Exception as e:
        for orig, side in reversed(moved_aside):
            try:
                side.rename(orig)
            except Exception:
                pass
        shutil.rmtree(incoming, ignore_errors=True)
        return fail(f"move into place failed for {type(e).__name__}: {e}; old slot backups restored")
    for _orig, side in moved_aside:
        try:
            if side.is_dir():
                shutil.rmtree(side)
            else:
                side.unlink()
        except Exception as e:
            lines.append(f"rotate cleanup warning: could not remove {side.name}: {e}")
    lines.append(f"destination: {dest}")
    if record_db_hashes:
        for label_db, p in (("live memory DB", ROOT / "memory" / "memory.db"),
                            ("live graph DB", ROOT / "graph" / "graph.db")):
            if p.exists():
                lines.append(f"{label_db}: {p.stat().st_size} bytes sha256={sha256(p)}")
    total_final = dir_bytes(BACKUPS)
    lines.append(f"backup size: {count_files(dest)} files / {dir_bytes(dest)} bytes")
    lines.append(f"backups total after: {total_final} bytes (cap {MAX_BYTES} bytes, {MAX_BYTES - total_final} bytes left)")
    if total_final > MAX_BYTES:
        shutil.rmtree(dest, ignore_errors=True)
        return fail(f"backups folder went over the {MAX_BYTES} byte (400 GB) cap; new copy removed")
    lines.append(f"slot after: {slot_name}/{date}")
    lines.append(f"finished: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("RESULT: PASS")
    if readme.is_file():
        try:
            with open(readme, "a", encoding="utf-8") as f:
                f.write(f"- `{slot_name}\\{date}\\` holds the backup for **{label}** "
                        f"(taken {time.strftime('%Y-%m-%d %H:%M:%S')}; log: `{log_file}`).\n")
        except Exception:
            pass
    log_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


def main():
    ap = argparse.ArgumentParser(description="BubbaAI backup with 5 rotating slots and a 400 GB cap")
    ap.add_argument("--label", default="manual backup")
    ap.add_argument("--date", default=None, help="date folder name (default today)")
    ap.add_argument("--log", default=None, help="log file path (default logs/backup-<stamp>.txt)")
    ap.add_argument("--record-db-hashes", action="store_true")
    args = ap.parse_args()
    return make_backup(args.label, date=args.date, log_path=args.log, record_db_hashes=args.record_db_hashes)


if __name__ == "__main__":
    sys.exit(main())
