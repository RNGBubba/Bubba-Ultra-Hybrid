#!/usr/bin/env python3
"""Reusable website data integrity check (read-only on real data by default).

Counts chats, votes, coding projects and chats, commands, agents and usage rows
in a website data folder. Also snapshots every file with its name, size and
SHA-256 so a test or cleanup step can prove the folder is byte-for-byte the same.

Run:
  python scripts/website_data_check.py            # report the real website/data
  python scripts/website_data_check.py --json     # same, JSON only
  python scripts/website_data_check.py --dir DIR  # report another data folder

Module helpers (used by tests):
  snapshot(base)       -> dict path -> {size, sha256}
  diff_snapshots(a, b) -> {"same": bool, "added": [...], "removed": [...], "changed": [...]}
  counts(base)         -> dict of real counts
  report(base)         -> {"dir", "files", "bytes", "counts", "snapshot_hash"}
  scan_test_sources(root) -> list of test files that can write or delete inside real website/data
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402

REAL_DATA = bp.WEBSITE / "data"
DATA_KEYS = ("chats", "votes", "coding_projects", "coding_chats", "commands", "agents", "usage_rows")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(base):
    """Map each file under base to its size and SHA-256."""
    base = Path(base)
    out = {}
    if not base.is_dir():
        return out
    for p in sorted(base.rglob("*")):
        if p.is_file():
            try:
                st = p.stat()
                out[p.relative_to(base).as_posix()] = {"size": st.st_size, "sha256": _sha256(p)}
            except OSError:
                continue
    return out


def snapshot_hash(snap):
    h = hashlib.sha256()
    for rel in sorted(snap):
        e = snap[rel]
        h.update(f"{rel}|{e['size']}|{e['sha256']}\n".encode("utf-8"))
    return h.hexdigest()


def diff_snapshots(before, after):
    added = sorted(k for k in after if k not in before)
    removed = sorted(k for k in before if k not in after)
    changed = sorted(k for k in before if k in after and before[k] != after[k])
    return {"same": not (added or removed or changed), "added": added,
            "removed": removed, "changed": changed}


def _lines(path):
    try:
        return [r for r in path.read_text(encoding="utf-8", errors="replace").splitlines() if r.strip()]
    except OSError:
        return []


def _json_rows(path):
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if isinstance(data, dict):
        for key in ("projects", "items", "rows", "endpoints", "agents"):
            if isinstance(data.get(key), list):
                return data[key]
        return []
    return data if isinstance(data, list) else []


def counts(base):
    """Real counts for a website data folder (never zero-filled from templates)."""
    base = Path(base)
    chat_dir = base / "chat"
    chats = 0
    if chat_dir.is_dir():
        chats = sum(1 for p in chat_dir.glob("*.jsonl") if p.is_file() and p.stem != "defaults")
        # one chat file per chat id; count distinct chat ids that hold at least one record
        ids = set()
        for p in chat_dir.glob("*.jsonl"):
            if p.is_file() and p.stem != "defaults" and _lines(p):
                ids.add(p.stem)
        chats = len(ids)
    votes = len(_lines(base / "votes" / "votes.jsonl"))
    coding_projects = len(_json_rows(base / "coding" / "projects.json"))
    coding_chat_ids = set()
    cchat = base / "coding" / "chat"
    if cchat.is_dir():
        for p in cchat.glob("*.jsonl"):
            if not p.is_file():
                continue
            for line in _lines(p):
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if isinstance(rec, dict) and rec.get("chat_id"):
                    coding_chat_ids.add(str(rec["chat_id"]))
            if not any(True for line in _lines(p) if isinstance(_safe_json(line), dict) and _safe_json(line).get("chat_id")):
                if _lines(p):
                    coding_chat_ids.add("file:" + p.stem)
    commands = 0
    cmd_dir = base / "commands"
    if cmd_dir.is_dir():
        commands = sum(1 for p in cmd_dir.glob("*.md") if p.is_file())
    agents = 0
    adir = base / "agents"
    if adir.is_dir():
        agents = sum(1 for p in adir.glob("*/agents.md") if p.is_file())
    usage_rows = len(_lines(base / "usage" / "usage.jsonl"))
    out = {"chats": chats, "votes": votes, "coding_projects": coding_projects,
           "coding_chats": len(coding_chat_ids), "commands": commands, "agents": agents,
           "usage_rows": usage_rows}
    out["total"] = sum(out.values())
    return out


def _safe_json(line):
    try:
        return json.loads(line)
    except Exception:
        return None


def report(base):
    base = Path(base)
    snap = snapshot(base)
    return {"dir": str(base), "files": len(snap),
            "bytes": sum(e["size"] for e in snap.values()),
            "counts": counts(base), "snapshot_hash": snapshot_hash(snap)}


# Patterns that point into the real website data folder from a test script.
_REAL_PATTERNS = (
    re.compile(r'bp\.WEBSITE\s*/\s*["\']data["\']'),
    re.compile(r'SITE\s*/\s*["\']data["\']'),
    re.compile(r'ROOT\s*/\s*["\']website["\']\s*/\s*["\']data["\']'),
    re.compile(r'["\']website["\']\s*/\s*["\']data["\']'),
    re.compile(r'website[/\\]data'),
    re.compile(r'["\']website[/\\]data["\']'),
)
_WRITE_TOKENS = re.compile(
    r'\b(rmtree|rmdir|unlink|mkdir|write_text|write_bytes|open\s*\([^)]*["\'][wa])|os\.remove|os\.replace')
_ASSIGN_RE = re.compile(r'^\s*([A-Z][A-Z0-9_]*)\s*=\s*(.+)$')


def scan_test_sources(root=None):
    """Return test files whose code could write or delete inside the real website/data.

    A line counts when it points into the real website/data folder and holds a write or delete
    call, or when a variable assigned from the real folder is passed to a write or delete call.
    Read-only snapshots, hashes and reads are allowed.
    """
    root = Path(root) if root else bp.ROOT
    scripts = root / "scripts"
    bad = []
    for p in sorted(scripts.glob("*test*.py")):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        real_vars = set()
        hit = False
        for line in text.splitlines():
            if line.lstrip().startswith("#"):
                continue
            m = _ASSIGN_RE.match(line)
            if m and any(rx.search(m.group(2)) for rx in _REAL_PATTERNS):
                # Read-only assignments such as REAL_DATA = ROOT / "website" / "data" are fine.
                if m.group(1) in ("REAL_DATA",):
                    real_vars.add(m.group(1))
                else:
                    real_vars.add(m.group(1))
            if any(rx.search(line) for rx in _REAL_PATTERNS):
                if _WRITE_TOKENS.search(line):
                    hit = True
            if real_vars and _WRITE_TOKENS.search(line):
                for v in real_vars:
                    if re.search(r'\b' + re.escape(v) + r'\b', line):
                        # Snapshot/hash helpers are read-only; only direct write/delete calls count.
                        if re.search(r'(rmtree|rmdir|unlink|mkdir|write_text|write_bytes|'
                                     r'open\s*\([^)]*["\'][wa])', line):
                            hit = True
        if hit:
            bad.append(p.name)
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report website data files and counts (read-only).")
    ap.add_argument("--dir", default=None, help="data folder (default: real website/data)")
    ap.add_argument("--json", action="store_true", help="print JSON only")
    args = ap.parse_args(argv)
    base = Path(args.dir) if args.dir else REAL_DATA
    rep = report(base)
    if args.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    else:
        c = rep["counts"]
        print(f"data folder: {rep['dir']}")
        print(f"files: {rep['files']} ({rep['bytes']} bytes)")
        print(f"chats: {c['chats']}")
        print(f"votes: {c['votes']}")
        print(f"coding projects: {c['coding_projects']}")
        print(f"coding chats: {c['coding_chats']}")
        print(f"commands: {c['commands']}")
        print(f"agents: {c['agents']}")
        print(f"usage rows: {c['usage_rows']}")
        print(f"snapshot hash: {rep['snapshot_hash']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
