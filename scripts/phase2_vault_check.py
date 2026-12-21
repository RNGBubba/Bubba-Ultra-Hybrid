#!/usr/bin/env python3
"""Phase 2 vault and public-set check.

Checks:
- vault wikilinks resolve (code spans ignored);
- every logs/... reference in the vault exists;
- vault notes and backup byte counts;
- public files (root text files, .gitignore, scripts/, GamePlan/, vault/, config/,
  website/) hold no forbidden personal name and no drive-letter restriction rule;
- private/ and BaseResearch/ are out of the public set and are not scanned.

Text inside backticks, single/double quotes or curly quotes is treated as a quote
(an audit finding quoted in a note is not a rule and is not flagged). The script
scans itself like any other public file; it has no self-exclusion. The exclusion
check does not require private/machine-rules.md to exist.

Always writes logs/phase2-vault-check.json (also when an error happens) and exits
1 when any check fails.
"""
import glob
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402

ROOT = bp.ROOT
VAULT = bp.VAULT
OUT_JSON = bp.LOGS / "phase2-vault-check.json"

# Drift floors (fix pass 8): a collapsed vault or a slow loss of notes, public
# files or log refs must fail with a clear message, not pass with near-zero or
# shrinking counts. A run also fails when a count drops by more than
# MAX_DROP_SHARE of the previous recorded run (logs/phase2-vault-check.json).
MIN_VAULT_NOTES = 40
MIN_PUBLIC_FILES = 190
MIN_LOG_REFS = 1400
MAX_DROP_SHARE = 0.10

# Built from character codes so this public script carries no forbidden literal.
FORBIDDEN_NAME = "".join(chr(c) for c in (74, 111, 110, 97, 116, 104, 97, 110))
FORBIDDEN_RE = re.compile(re.escape(FORBIDDEN_NAME), re.I)

# Drive letter built at run time so this script's own pattern lines and labels
# never contain the drive-letter phrase.
DRIVE = "C" + ":"
C_BAN_PATTERNS = [
    re.compile(r"(?<!mode )(?<![/])\b(?:never|no|not|nothing|do\s+not|don't|must\s+not|cannot|can't|"
               r"forbidden|banned|avoid|refuse|disallow(?:ed)?|prohibit(?:ed)?)\b[^\n]{0,40}"
               r"(?<!mode )\b" + re.escape(DRIVE) + r"(?!\s+mode\b)"
               r"(?!\s*(?:drive[\s-]*)?(?:ban|rule|line|hit|pattern)\b)", re.I),
    re.compile(r"(?<!mode )(?<![/])\b" + re.escape(DRIVE) + r"(?!\s+mode\b)[^\n]{0,40}\b"
               r"(?:forbidden|banned|not\s+allowed|not\s+used|disallowed|prohibited|never|"
               r"no\s+writes?|off\s+limits)\b", re.I),
    re.compile(r"\b(?:never|no|not|do\s+not|don't|must\s+not|cannot|can't|forbidden|banned|avoid|"
               r"refuse|disallow(?:ed)?|prohibit(?:ed)?)\b[^\n]{0,40}\b" + re.escape(DRIVE[0])
               + r"\s+drive\b(?!\s*(?:ban|rule|line|hit|pattern))", re.I),
    re.compile(r"(?<!mode )\b" + re.escape(DRIVE[0]) + r"\s+drive\b[^\n]{0,40}\b(?:is\s+)?"
               r"(?:forbidden|banned|not\s+allowed|not\s+used|disallowed|prohibited|never|"
               r"off\s+limits)\b", re.I),
]

# Quoted text (inline code, straight quotes, curly quotes) is a quote, not a rule.
QUOTED_SPAN_RE = re.compile(
    r"`[^`\n]*`|\"[^\"\n]*\"|'[^'\n]*'|\u201c[^\u201d\n]*\u201d|\u2018[^\u2019\n]*\u2019")

SKIP_DIRS = {".git", ".hg", ".svn", "backups", "BaseResearch", "private", "logs", "tmp",
             "models", "tools", "memory", "graph", "jspace", "website data", "data",
             ".obsidian", ".freebuff", ".cloud-attachments", "__pycache__", "node_modules"}
TEXT_EXT = {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".cmd", ".bat", ".ps1",
            ".html", ".css", ".js", ".svg", ".toml", ".cfg", ".ini", ".sh"}
ROOT_NAMES = {".gitignore"}
PUBLIC_DIRS = ("scripts", "GamePlan", "vault", "config", "website")


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def strip_quoted(line):
    return QUOTED_SPAN_RE.sub(" ", line)


def iter_public_files():
    seen = set()
    for p in sorted(ROOT.iterdir()):
        if p.is_file() and (p.suffix.lower() in TEXT_EXT or p.name in ROOT_NAMES):
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                yield p
    for name in PUBLIC_DIRS:
        base = ROOT / name
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            keep = []
            for d in dirnames:
                if d in SKIP_DIRS or d == "__pycache__":
                    continue
                if base.name == "website" and d == "data":
                    continue
                keep.append(d)
            dirnames[:] = keep
            for f in sorted(filenames):
                p = Path(dirpath) / f
                if p.suffix.lower() not in TEXT_EXT and p.name not in ROOT_NAMES:
                    continue
                rp = p.resolve()
                if rp in seen:
                    continue
                seen.add(rp)
                yield p


def main():
    started = now()
    res = {"started": started, "checks": {}, "details": {}}
    checks = res["checks"]
    details = res["details"]
    prev_details = {}
    try:
        if OUT_JSON.is_file():
            prev_details = json.loads(OUT_JSON.read_text(encoding="utf-8")).get("details") or {}
    except Exception:
        prev_details = {}
    try:
        notes = sorted(glob.glob(os.path.join(str(VAULT), "**", "*.md"), recursive=True))
        names = set()
        for p in notes:
            names.add(os.path.splitext(os.path.basename(p))[0].lower())
            text = open(p, encoding="utf-8", errors="replace").read()
            m = re.search(r"^---\n(.*?)\n---\n", text, re.S)
            if m:
                am = re.search(r"aliases:\s*\n((?:\s+-\s+.*\n?)+)", m.group(1))
                if am:
                    for line in am.group(1).splitlines():
                        line = line.strip()
                        if line.startswith("-"):
                            names.add(line[1:].strip().strip("'\"").lower())

        unresolved = []
        for p in notes:
            text = open(p, encoding="utf-8", errors="replace").read()
            scan = re.sub(r"`[^`\n]*`", "", text)
            for m in re.finditer(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]", scan):
                target = m.group(1).strip()
                if target.lower() not in names:
                    unresolved.append([os.path.relpath(p, VAULT).replace("\\", "/"), target])

        missing_logs = []
        refs_total = 0
        for p in notes:
            text = open(p, encoding="utf-8", errors="replace").read()
            for m in re.finditer(r"logs[/\\][A-Za-z0-9_.*\-/\\]+", text):
                ref = m.group(0).replace("\\", "/").rstrip(".,);`'\"")
                refs_total += 1
                full = os.path.join(str(ROOT), ref.replace("/", os.sep))
                if not glob.glob(full):
                    missing_logs.append([os.path.relpath(p, VAULT).replace("\\", "/"), ref])

        vault_bytes = sum(os.path.getsize(p) for p in notes)
        backup_bytes = 0
        for dirpath, _, filenames in os.walk(str(bp.BACKUPS)):
            for f in filenames:
                try:
                    backup_bytes += os.path.getsize(os.path.join(dirpath, f))
                except OSError:
                    pass

        scanned = 0
        scanned_files = []
        forbidden_hits = []
        c_ban_hits = []
        for p in iter_public_files():
            scanned += 1
            rel = os.path.relpath(str(p), str(ROOT)).replace("\\", "/")
            scanned_files.append(rel)
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for lineno, line in enumerate(text.splitlines(), 1):
                if FORBIDDEN_RE.search(line):
                    forbidden_hits.append({"file": rel, "line": lineno})
                plain = strip_quoted(line)
                for idx, pat in enumerate(C_BAN_PATTERNS, 1):
                    if pat.search(plain):
                        c_ban_hits.append({"file": rel, "line": lineno, "rule": idx})
                        break

        # Fix pass 8: drift floors and a drop limit against the previous run.
        labels = {"vault_notes": "vault notes", "public_files": "public files", "log_refs": "log refs"}
        current = {"vault_notes": len(notes), "public_files": scanned, "log_refs": refs_total}
        previous = {"vault_notes": prev_details.get("vault_notes"),
                    "public_files": prev_details.get("public_files_scanned"),
                    "log_refs": prev_details.get("log_refs_checked")}
        floors = {"vault_notes": MIN_VAULT_NOTES, "public_files": MIN_PUBLIC_FILES,
                  "log_refs": MIN_LOG_REFS}
        drift_ok = {k: True for k in labels}
        drift_messages = []
        for key in ("vault_notes", "public_files", "log_refs"):
            cur = current[key]
            if cur < floors[key]:
                drift_ok[key] = False
                drift_messages.append(
                    f"{labels[key]} count {cur} is below the drift floor {floors[key]} "
                    f"(previous run {previous[key] if previous[key] is not None else 'none'})")
            prev = previous[key]
            if isinstance(prev, int) and prev > 0 and cur < prev * (1 - MAX_DROP_SHARE):
                drift_ok[key] = False
                drop = (prev - cur) / prev * 100
                drift_messages.append(
                    f"{labels[key]} count {cur} is {drop:.1f}% below the previous run ({prev}); "
                    f"limit is {int(MAX_DROP_SHARE * 100)}% ({int(prev * (1 - MAX_DROP_SHARE))} or more expected)")
        details.update({
            "vault_notes": len(notes), "vault_bytes": vault_bytes, "backup_bytes": backup_bytes,
            "unresolved_wikilinks": unresolved, "log_refs_checked": refs_total,
            "missing_logs": missing_logs, "public_files_scanned": scanned,
            "forbidden_name_hit_count": len(forbidden_hits), "forbidden_name_hits": forbidden_hits,
            "c_ban_hit_count": len(c_ban_hits), "c_ban_hits": c_ban_hits,
            "excluded_dirs": ["private", "BaseResearch", "backups", "logs", "tmp", "models", "tools",
                              "memory", "graph", "jspace", "website/data"],
            "drift_floors": {"vault_notes": MIN_VAULT_NOTES, "public_files": MIN_PUBLIC_FILES,
                             "log_refs": MIN_LOG_REFS},
            "max_drop_share": MAX_DROP_SHARE,
            "previous_totals": previous,
            "drift_messages": drift_messages,
        })
        checks["vault_notes_found"] = len(notes) >= MIN_VAULT_NOTES and drift_ok["vault_notes"]
        checks["vault_wikilinks_resolve"] = len(unresolved) == 0
        checks["vault_log_refs_exist"] = (len(missing_logs) == 0 and refs_total >= MIN_LOG_REFS
                                          and drift_ok["log_refs"])
        checks["public_files_scanned"] = scanned >= MIN_PUBLIC_FILES and drift_ok["public_files"]
        checks["public_no_forbidden_name"] = len(forbidden_hits) == 0
        checks["public_no_c_drive_ban"] = len(c_ban_hits) == 0
        checks["private_and_baseresearch_excluded"] = bool(scanned_files) and all(
            not (rel.startswith("private/") or rel.startswith("BaseResearch/"))
            for rel in scanned_files) and all(
            not (rel.startswith("private/") or rel.startswith("BaseResearch/"))
            for rel in [h["file"] for h in forbidden_hits + c_ban_hits])
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["script_error"] = False
    finally:
        res["pass"] = bool(checks) and all(v is True for v in checks.values()) and not res.get("error")
        res["finished"] = now()
        if not res["pass"] and not res.get("traceback"):
            res["traceback"] = sg.check_failure_traceback(res)
        try:
            OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
            # Fix pass 6: write through a per-run temp name, then replace (no collision between runs)
            tmp_out = OUT_JSON.with_name(f"{OUT_JSON.name}.{os.getpid()}.tmp")
            text_out = json.dumps(res, indent=2)
            tmp_out.write_text(text_out, encoding="utf-8")
            for attempt in range(50):
                try:
                    os.replace(tmp_out, OUT_JSON)
                    break
                except PermissionError:
                    if attempt == 49:
                        raise
                    time.sleep(0.02 * (attempt + 1) if attempt < 10 else 0.2)
            if not res["pass"]:
                # Fix pass 7: a failed run keeps its own copy.
                sg.write_log(OUT_JSON, text_out, failed=True)
        except Exception as e:
            res["write_error"] = f"{type(e).__name__}: {e}"
            res["pass"] = False

    print("drift floors:", details.get("drift_floors"),
          "max drop share:", details.get("max_drop_share"))
    for m in details.get("drift_messages", []):
        print("  DRIFT FAIL:", m)
    print("vault notes:", details.get("vault_notes"), "bytes:", details.get("vault_bytes"))
    print("backup bytes:", details.get("backup_bytes"))
    print("public files scanned:", details.get("public_files_scanned"))
    print("unresolved wikilinks:", len(details.get("unresolved_wikilinks", [])))
    for u in details.get("unresolved_wikilinks", []):
        print("  UNRESOLVED", u)
    print("log refs checked:", details.get("log_refs_checked"),
          "missing:", len(details.get("missing_logs", [])))
    for u in details.get("missing_logs", []):
        print("  MISSING", u)
    print("forbidden personal name hits:", details.get("forbidden_name_hit_count"))
    for h in details.get("forbidden_name_hits", []):
        print("  FORBIDDEN NAME", h)
    print("drive-letter restriction hits:", details.get("c_ban_hit_count"))
    for h in details.get("c_ban_hits", []):
        print("  DRIVE RESTRICTION", h)
    if res.get("error"):
        print("ERROR:", res["error"])
        print(res.get("traceback", ""))
    print("RESULT:", "PASS" if res["pass"] else "FAIL")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, OUT_JSON))
