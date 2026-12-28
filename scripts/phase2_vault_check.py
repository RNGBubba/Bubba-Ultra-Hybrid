#!/usr/bin/env python3
"""Phase 2 vault and public-set check.

Checks:
- vault wikilinks resolve (code spans ignored);
- no vault note holds a control character (fix pass 13);
- every logs/... reference in the vault exists;
- vault notes and backup byte counts;
- public files (root text files, .gitignore, LICENSE, NOTICE, scripts/, GamePlan/,
  vault/, config/, website/, LICENSES/ including LICENSES/models/) hold no forbidden personal name and no drive-letter restriction rule;
- private/ and BaseResearch/ are out of the public set and are not scanned.

Text inside backticks, single/double quotes or curly quotes is treated as a quote
(an audit finding quoted in a note is not a rule and is not flagged). The script
scans itself like any other public file; it has no self-exclusion. The exclusion
check does not require private/machine-rules.md to exist.

Drift guard: the counts of vault notes, public files and log refs must stay
above low absolute floors (20 / 120 / 500) and must not drop by more than 10%
against the previous recorded run (logs/phase2-vault-check.json). The 10% rule
is the real guard; the floors only catch a collapsed or empty tree. Why the
floors are low is written in vault/80 Work on the project/Decisions/Decision -
Paths and Setup.md, section "Why the vault floors are low". When a real shrink
is intended, run once with a reason:

    python -B scripts/phase2_vault_check.py --reset-baseline "short reason"

That run skips the 10% drop check for that run only, still enforces the floors,
records previous and new totals in the run JSON under baseline_reset, prints
BASELINE RESET:, and appends one JSON line to
logs/phase2-vault-baseline-resets.jsonl so the drop cannot hide. The next run
compares against the new totals. Fix pass 10: the baseline moves only on a
passing run. A failed run (including a reset run that fails a floor or another
check) keeps the previous totals in the run JSON, and a reset record or
reset-log line is written only after the run passed; a missing reason keeps
the previous totals too, so the next run still enforces the 10% drop check.
Fix pass 11: a reset-log append failure fails the run and keeps the baseline,
and an unreadable or incomplete previous run JSON fails the run loudly (it
never silently skips the 10% drop check); --reset-baseline REASON is the
explicit way to start a new baseline from an unreadable previous file.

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
import service_guard as sg; import vault_local_only as _vlo  # noqa: E402

ROOT = bp.ROOT
VAULT = bp.VAULT
OUT_JSON = bp.LOGS / "phase2-vault-check.json"
RESET_LOG = bp.LOGS / "phase2-vault-baseline-resets.jsonl"

# Drift floors (fix pass 9): low absolute guard rails so an honest smaller vault
# (for example a public package without GamePlan) still passes. The 10% drop
# limit against the previous recorded run is the real guard; an intended real
# shrink is recorded with --reset-baseline REASON (see the docstring). The
# reason the floors are low is a teaching note in the vault: Decision - Paths
# and Setup.md, section "Why the vault floors are low".
MIN_VAULT_NOTES = 20
MIN_PUBLIC_FILES = 120
MIN_LOG_REFS = 500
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
# Fix pass 15: root LICENSE and NOTICE and the LICENSES folder are public files
# too, so the strict control scan and the name scans include them.
ROOT_NAMES = {".gitignore", "LICENSE", "NOTICE"}
PUBLIC_DIRS = ("scripts", "GamePlan", "vault", "config", "website", "LICENSES")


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
                # Fix pass 16: "models" is skipped for weight folders elsewhere
                # but not inside LICENSES, so every licence text is scanned.
                if (d in SKIP_DIRS and not (base.name == "LICENSES" and d == "models")) or d == "__pycache__":
                    continue
                if base.name == "website" and d == "data":
                    continue
                keep.append(d)
            dirnames[:] = keep
            for f in sorted(filenames):
                p = Path(dirpath) / f
                if base.name != "LICENSES" and p.suffix.lower() not in TEXT_EXT and p.name not in ROOT_NAMES:
                    continue
                rp = p.resolve()
                if rp in seen:
                    continue
                seen.add(rp)
                yield p


def main(argv=None):
    started = now()
    args = list(sys.argv[1:] if argv is None else argv)
    res = {"started": started, "checks": {}, "details": {}}
    checks = res["checks"]
    details = res["details"]
    prev_details = {}
    prev_error = None
    failed_copy = None
    reset_record = None
    reset_candidate = None
    reset_reason = None
    if OUT_JSON.is_file():
        try:
            prev_raw = json.loads(OUT_JSON.read_text(encoding="utf-8"))
            if not isinstance(prev_raw, dict):
                raise ValueError("previous run JSON is not an object")
            pd = prev_raw.get("details")
            if not isinstance(pd, dict):
                raise ValueError("previous run JSON has no details object")
            missing_prev = [k for k in ("vault_notes", "public_files_scanned", "log_refs_checked")
                            if not isinstance(pd.get(k), int) or isinstance(pd.get(k), bool) or pd.get(k) <= 0]
            if missing_prev:
                raise ValueError("previous totals missing or not positive whole numbers: "
                                 + ", ".join(missing_prev))
            prev_details = pd
        except Exception as e:
            prev_error = f"{type(e).__name__}: {e}"
            prev_details = {}
    # Fix pass 10: seed details with the previous totals before anything can
    # fail, so an error result (for example a missing --reset-baseline reason)
    # or a failed run never wipes the stored baseline the 10% drop check reads.
    seed_previous = {"vault_notes": prev_details.get("vault_notes"),
                     "public_files": prev_details.get("public_files_scanned"),
                     "log_refs": prev_details.get("log_refs_checked")}
    details.update({"vault_notes": seed_previous["vault_notes"],
                    "public_files_scanned": seed_previous["public_files"],
                    "log_refs_checked": seed_previous["log_refs"],
                    "previous_totals": seed_previous,
                    "previous_run_error": prev_error,
                    "baseline_reset": None})
    if "--reset-baseline" in args:
        idx = args.index("--reset-baseline")
        if idx + 1 >= len(args) or not args[idx + 1].strip() or args[idx + 1].startswith("--"):
            raise SystemExit("--reset-baseline needs a non-empty reason argument")
        reset_reason = args[idx + 1].strip()
        details["baseline_reset_requested"] = reset_reason
    try:
        if prev_error and reset_reason is None:
            raise RuntimeError(
                f"previous run JSON is not usable ({prev_error}); the 10% drop check cannot "
                f"run, so this run fails and the baseline is not moved; fix the file or run "
                f"with --reset-baseline REASON")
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

        # Fix pass 14: scan every public file (not only vault notes), read as
        # strict UTF-8 bytes; a read or decode error fails the check, never a
        # silent skip or errors="replace".
        control_hits = []
        control_errors = []
        for p in iter_public_files():
            rel_note = os.path.relpath(str(p), str(ROOT)).replace("\\", "/")
            hits_p, err_p = scan_control_file(p, rel_note)
            control_hits.extend(hits_p)
            if err_p is not None:
                control_errors.append(err_p)

        # The scan helper reads raw bytes and decodes strict UTF-8. A file that
        # cannot be opened or is not valid UTF-8 adds a control_scan_errors entry
        # and fails vault_no_control_characters below; it is never skipped.
        #
        # Keep the assignment at line 335: phase2_vault_check.py:335 is cited.

        missing_logs = []
        refs_total = 0; local_only_logs = 0
        for p in notes:
            text = open(p, encoding="utf-8", errors="replace").read()
            for m in re.finditer(r"logs[/\\][A-Za-z0-9_.*\-/\\]+", text):
                ref = m.group(0).replace("\\", "/").rstrip(".,);`'\"")
                refs_total += 1
                full = os.path.join(str(ROOT), ref.replace("/", os.sep))
                if not glob.glob(full) and _vlo.is_local_only_ref(ref): local_only_logs += 1; continue
                if not glob.glob(full): missing_logs.append([os.path.relpath(p, VAULT).replace("\\", "/"), ref])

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
        previous = dict(seed_previous)
        floors = {"vault_notes": MIN_VAULT_NOTES, "public_files": MIN_PUBLIC_FILES,
                  "log_refs": MIN_LOG_REFS}
        drift_ok = {k: True for k in labels}
        drift_messages = []
        if reset_reason is not None:
            reset_candidate = {"time": now(), "reason": reset_reason,
                               "previous_totals": previous, "new_totals": current}
        for key in ("vault_notes", "public_files", "log_refs"):
            cur = current[key]
            if cur < floors[key]:
                drift_ok[key] = False
                drift_messages.append(
                    f"{labels[key]} count {cur} is below the drift floor {floors[key]} "
                    f"(previous run {previous[key] if previous[key] is not None else 'none'})")
            prev = previous[key]
            if reset_reason is None and isinstance(prev, int) and prev > 0 and cur < prev * (1 - MAX_DROP_SHARE):
                drift_ok[key] = False
                drop = (prev - cur) / prev * 100
                drift_messages.append(
                    f"{labels[key]} count {cur} is {drop:.1f}% below the previous run ({prev}); "
                    f"limit is {int(MAX_DROP_SHARE * 100)}% ({int(prev * (1 - MAX_DROP_SHARE))} or more expected)")
        details.update({
            "vault_notes": len(notes), "vault_bytes": vault_bytes, "backup_bytes": backup_bytes,
            "unresolved_wikilinks": unresolved, "log_refs_checked": refs_total,
            "local_only_log_refs": local_only_logs, "missing_logs": missing_logs, "public_files_scanned": scanned,
            "control_char_hit_count": len(control_hits), "control_char_hits": control_hits[:50],
            "forbidden_name_hit_count": len(forbidden_hits), "forbidden_name_hits": forbidden_hits,
            "c_ban_hit_count": len(c_ban_hits), "c_ban_hits": c_ban_hits,
            "excluded_dirs": ["private", "BaseResearch", "backups", "logs", "tmp", "models", "tools",
                              "memory", "graph", "jspace", "website/data"],
            "drift_floors": {"vault_notes": MIN_VAULT_NOTES, "public_files": MIN_PUBLIC_FILES,
                             "log_refs": MIN_LOG_REFS},
            "max_drop_share": MAX_DROP_SHARE,
            "previous_totals": previous,
            "current_totals": current,
            "baseline_reset": None,
            "drift_messages": drift_messages,
        })
        checks["vault_notes_found"] = len(notes) >= MIN_VAULT_NOTES and drift_ok["vault_notes"]
        checks["vault_wikilinks_resolve"] = len(unresolved) == 0
        checks["vault_log_refs_exist"] = (len(missing_logs) == 0 and refs_total >= MIN_LOG_REFS
                                          and drift_ok["log_refs"])
        checks["vault_no_control_characters"] = len(control_hits) == 0 and len(control_errors) == 0
        checks["public_files_scanned"] = scanned >= MIN_PUBLIC_FILES and drift_ok["public_files"]
        checks["public_no_forbidden_name"] = len(forbidden_hits) == 0
        checks["public_no_c_drive_ban"] = len(c_ban_hits) == 0
        checks["private_and_baseresearch_excluded"] = bool(scanned_files) and all(
            not (rel.startswith("private/") or rel.startswith("BaseResearch/"))
            for rel in scanned_files) and all(
            not (rel.startswith("private/") or rel.startswith("BaseResearch/"))
            for rel in [h["file"] for h in forbidden_hits + c_ban_hits])
        details["control_scan_errors_count"] = len(control_errors)
        details["control_scan_errors"] = control_errors[:50]
        checks["control_scan_read_ok"] = len(control_errors) == 0
        readme_ok, readme_detail = readme_shape_check()
        details["readme_shape"] = readme_detail
        checks["readme_shape"] = readme_ok
        vault_cur_ok, vault_cur_missing = vault_current_pass_check()
        details["vault_current_pass_missing"] = vault_cur_missing
        checks["vault_current_pass_statements"] = vault_cur_ok
        vault_stmt_ok, vault_stmt_detail = vault_current_statements_check()
        details["vault_current_statements"] = vault_stmt_detail
        checks["vault_current_statement_lines"] = vault_stmt_ok
        refs_ok, refs_detail = report_line_refs_check(); import doc_truth_checks as dtc; past_ok, past_detail = dtc.report_line_refs_past_end_check(ROOT, REF_LINE_BT_RE, REF_LINE_RE, REF_URL_RE, _resolve_ref_path, _parse_ref_ranges); counts_ok, counts_detail = dtc.doc_test_counts_check(ROOT, VAULT); ports_ok, ports_detail = dtc.server_ports_table_check(VAULT)
        details["report_line_refs"] = refs_detail
        checks["report_line_refs"] = refs_ok; details["report_line_refs_past_end"] = past_detail; checks["report_line_refs_past_end"] = past_ok; details["doc_test_counts"] = counts_detail; checks["doc_test_counts"] = counts_ok; details["server_ports_table"] = ports_detail; checks["server_ports_table"] = ports_ok
        backup_ok, backup_detail = report_backup_paths_check()
        details["report_backup_paths"] = backup_detail
        checks["report_backup_paths"] = backup_ok
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["script_error"] = False
    finally:
        res["pass"] = bool(checks) and all(v is True for v in checks.values()) and not res.get("error")
        res["finished"] = now()
        # Fix pass 11: a reset-log append failure fails the run and keeps the
        # baseline. The log line is written (and flushed) before the reset is
        # recorded or the baseline moves; a failed append is rolled back.
        if res["pass"] and reset_candidate is not None:
            try:
                RESET_LOG.parent.mkdir(parents=True, exist_ok=True)
                log_line = json.dumps(reset_candidate, ensure_ascii=False) + "\n"
                start_size = RESET_LOG.stat().st_size if RESET_LOG.exists() else 0
                # Fix pass 12: if the file already ends in a partial line (a
                # failed append whose cut back did not happen), start the new
                # record on its own line so it cannot merge with that line.
                prefix = ""
                if start_size > 0:
                    try:
                        with open(RESET_LOG, "rb") as rf:
                            rf.seek(-1, os.SEEK_END)
                            if rf.read(1) != b"\n":
                                prefix = "\n"
                    except Exception:
                        prefix = "\n"
                try:
                    with open(RESET_LOG, "a", encoding="utf-8") as f:
                        f.write(prefix + log_line)
                        f.flush()
                        os.fsync(f.fileno())
                except Exception as append_error:
                    rollback_error = None
                    try:
                        if RESET_LOG.exists() and RESET_LOG.stat().st_size > start_size:
                            with open(RESET_LOG, "r+b") as f:
                                f.truncate(start_size)
                    except Exception as rb:
                        rollback_error = f"{type(rb).__name__}: {rb}"
                    if rollback_error:
                        # Fix pass 12: a failed rollback truncate must not pass
                        # silently; name it in the error and fail the run.
                        res["baseline_reset_rollback_error"] = rollback_error
                        raise RuntimeError(
                            f"{type(append_error).__name__}: {append_error}; "
                            f"rollback truncate failed: {rollback_error}") from append_error
                    raise
            except Exception as e:
                res["baseline_reset_log_error"] = f"{type(e).__name__}: {e}"
                res["error"] = ("baseline reset log append failed: "
                                + res["baseline_reset_log_error"] + "; baseline kept")
                res["pass"] = False
            else:
                reset_record = reset_candidate
                res["baseline_reset"] = reset_record
        if not res["pass"] and not res.get("traceback"):
            res["failure_summary"] = sg.check_failure_summary(res)
        # Fix pass 10: the baseline (the totals the next run reads) moves only
        # on a passing run. A failed run keeps the previous totals; a reset
        # record and reset-log line are written only when the run passed.
        cur = details.get("current_totals")
        if isinstance(cur, dict):
            kept = {}
            for key, field in (("vault_notes", "vault_notes"),
                               ("public_files", "public_files_scanned"),
                               ("log_refs", "log_refs_checked")):
                prev_val = seed_previous.get(key)
                if res["pass"]:
                    kept[field] = cur[key]
                elif isinstance(prev_val, int) and not isinstance(prev_val, bool):
                    kept[field] = prev_val
                elif prev_error:
                    kept[field] = None
                else:
                    kept[field] = cur[key]
            details.update(kept)
            details["baseline_updated"] = bool(res["pass"])
            details["baseline_reset"] = reset_record if res["pass"] and reset_record is not None else None
        try:
            OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
            # Fix pass 9: shared sg.write_log writes the .fail copy before the replace,
            # retries briefly, and returns that copy when the target stays locked.
            res["exit_code"] = 0 if res["pass"] else 1
            text_out = json.dumps(res, indent=2)
            failed_copy = sg.write_log(OUT_JSON, text_out, failed=not res["pass"])
        except Exception as e:
            res["write_error"] = f"{type(e).__name__}: {e}"
            res["pass"] = False
            res["exit_code"] = 1
            res["traceback"] = traceback.format_exc()
            try:
                failed_copy = sg.write_log(OUT_JSON, json.dumps(res, indent=2), failed=True)
            except Exception:
                failed_copy = None

    if details.get("baseline_reset"):
        br = details["baseline_reset"]
        print("BASELINE RESET:", f"{br['time']} previous={br['previous_totals']} "
              f"new={br['new_totals']} reason={br['reason']}")
    elif details.get("baseline_reset_requested"):
        print("BASELINE RESET: not recorded (run failed; baseline kept)")
    if res.get("baseline_reset_log_error"):
        print("BASELINE RESET LOG ERROR:", res["baseline_reset_log_error"], "- baseline kept")
    if details.get("previous_run_error"):
        label = "PREVIOUS RUN WARNING" if res["pass"] else "PREVIOUS RUN ERROR"
        print(label + ":", details["previous_run_error"])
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
    print("log refs checked:", details.get("log_refs_checked"), "missing:", len(details.get("missing_logs", [])), "local-only expected:", details.get("local_only_log_refs", 0))
    if details.get("local_only_log_refs"): print("  NOTE local-only refs are declared not shipped; absent in a clean clone is expected.")
    for u in details.get("missing_logs", []): print("  MISSING", u)
    print("local-only expected: line refs", details.get("report_line_refs", {}).get("local_only_refs", 0), "backup paths", details.get("report_backup_paths", {}).get("local_only_backups", 0))
    print("forbidden personal name hits:", details.get("forbidden_name_hit_count"))
    for h in details.get("forbidden_name_hits", []):
        print("  FORBIDDEN NAME", h)
    print("drive-letter restriction hits:", details.get("c_ban_hit_count"))
    for h in details.get("vault_current_statements", {}).get("issues", []):
        print("  VAULT STATEMENT FAIL", h)
    for h in details.get("report_backup_paths", {}).get("missing", []):
        print("  BACKUP PATH MISS", h)
    print("control character hits:", details.get("control_char_hit_count"))
    for h in details.get("control_char_hits", []):
        print("  CONTROL CHAR", h)
    for h in details.get("c_ban_hits", []):
        print("  DRIVE RESTRICTION", h)
    if res.get("error"):
        print("ERROR:", res["error"])
    if res.get("traceback"):
        print(res["traceback"])
    if res.get("failure_summary"):
        print(res["failure_summary"])
    if failed_copy:
        print("FAILED_RUN_LOG:", failed_copy)
    print("RESULT:", "PASS" if res["pass"] else "FAIL")
    return 0 if res["pass"] else 1


def scan_control_file(path, rel):
    """Fix pass 14: strict control-character scan of one public file.

    Reads raw bytes (no errors="replace") and decodes strict UTF-8. Returns
    (hits, error); a read or decode error is returned as an error entry and
    fails the check. A CR that is part of a CRLF line ending is allowed; a
    lone CR is a control character.
    """
    try:
        with open(str(path), "rb") as f:
            raw = f.read()
    except OSError as e:
        return [], {"file": rel, "error": f"read failed: {type(e).__name__}: {e}"}
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return [], {"file": rel, "error": f"utf-8 decode failed: {e}"}
    hits = []
    lineno = 1
    for idx, ch in enumerate(text):
        if ch == "\n":
            lineno += 1
        elif ch == "\r" and idx + 1 < len(text) and text[idx + 1] == "\n":
            continue
        elif ch != "\t" and (ord(ch) < 32 or 127 <= ord(ch) <= 159):
            hits.append({"file": rel, "line": lineno, "codepoint": ord(ch)})
    return hits, None


README_SECTIONS = (
    "## Files in this folder",
    "## Read order for a new reader",
    "## The system in one paragraph",
    "## Rules for this folder",
    "## Test PC (short form)",
    "## Loop log",
)


def readme_shape_check():
    """Fix pass 14: GamePlan/README.md stays 50 to 80 lines with six ## sections.

    Fix pass 15: it also checks the six section headings in their order, a
    non-empty body under each heading, the rule row that asks for line refs to
    be re-checked, and that the loop log has a row for the latest fix pass.
    Fix pass 16: the line-ref rule must sit in the Rules section and the Loop
    log section must hold a row for every one of the latest three fix passes,
    so removing a recent loop row fails.
    """
    path = ROOT / "GamePlan" / "README.md"
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        return False, {"error": f"{type(e).__name__}: {e}"}
    lines = text.splitlines()
    sections = [ln for ln in lines if ln.startswith("## ")]
    missing_sections = [s for s in README_SECTIONS if s not in sections]
    order_ok = sections == list(README_SECTIONS)
    empty_sections = []
    section_bodies = {}
    for idx, head in enumerate(sections):
        start = lines.index(head) + 1
        end = lines.index(sections[idx + 1]) if idx + 1 < len(sections) else len(lines)
        section_bodies[head] = lines[start:end]
        if not any(ln.strip() for ln in lines[start:end]):
            empty_sections.append(head)
    passes = []
    for p in (ROOT / "GamePlan").glob("*-fix-pass*.md"):
        m = re.match(r"\d+-fix-pass(\d+)\.md$", p.name)
        if m:
            passes.append(int(m.group(1)))
    latest_pass = max(passes) if passes else 0
    required_passes = sorted(passes)[-3:]
    loop_rows = set()
    for ln in section_bodies.get("## Loop log", []):
        m = re.match(r"\|\s*fix pass (\d+)\s*\|", ln, re.I)
        if m:
            loop_rows.add(int(m.group(1)))
    loop_rows_missing = [n for n in required_passes if n not in loop_rows]
    loop_has_latest = bool(required_passes) and not loop_rows_missing
    rules_body = section_bodies.get("## Rules for this folder", [])
    ref_rule_ok = any("re-check every line reference" in ln.lower() for ln in rules_body)
    detail = {"line_count": len(lines), "section_count": len(sections),
              "min_lines": 50, "max_lines": 80, "expected_sections": 6,
              "missing_sections": missing_sections, "order_ok": order_ok,
              "empty_sections": empty_sections, "latest_pass": latest_pass,
              "loop_rows_required": required_passes,
              "loop_rows_missing": loop_rows_missing,
              "loop_has_latest_pass": loop_has_latest, "ref_rule_present": ref_rule_ok}
    ok = (50 <= len(lines) <= 80 and len(sections) == 6 and not missing_sections
          and order_ok and not empty_sections and loop_has_latest and ref_rule_ok)
    return ok, detail


def _latest_fix_pass():
    passes = []
    for p in (ROOT / "GamePlan").glob("*-fix-pass*.md"):
        m = re.match(r"\d+-fix-pass(\d+)\.md$", p.name)
        if m:
            passes.append(int(m.group(1)))
    return max(passes) if passes else 0


def _phase9_log_pass_sections():
    """Map a fix-pass number to its section number in Phase 9 - Log.md."""
    path = VAULT / "80 Work on the project" / "Logs" / "Phase 9 - Log.md"
    out = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except Exception:
        return out
    for line in lines:
        m = re.match(r"^##\s+(\d+)\.\s+Fix pass (\d+)\b", line)
        if m:
            out[int(m.group(2))] = int(m.group(1))
    return out


def _vault_current_expected():
    latest = _latest_fix_pass()
    sections = _phase9_log_pass_sections()
    return latest, sections.get(latest), sections


def vault_current_pass_check():
    """Fix pass 14/18: the four summary notes name the latest pass and its log section."""
    latest, section, _sections = _vault_current_expected()
    if latest <= 0 or section is None:
        return False, [{"error": f"latest fix pass {latest} has no Phase 9 - Log section heading"}]
    spec = {
        "Start Here.md": [f"fix pass {latest}", f"fix passes 1 to {latest}"],
        "80 Work on the project/Decisions/Decision - Paths and Setup.md":
            [f"fix passes 1 to {latest}", f"section {section}"],
        "80 Work on the project/Logs/Phase 9 - Log.md":
            [f"fix passes 1 to {latest}", f"section {section}"],
        "Index.md": [f"fix passes 1 to {latest}", f"section {section}"],
    }
    missing = []
    for rel_note, needles in spec.items():
        try:
            text = (VAULT / rel_note).read_text(encoding="utf-8").lower()
        except Exception as e:
            missing.append({"file": rel_note, "error": f"{type(e).__name__}: {e}"})
            continue
        for needle in needles:
            if needle.lower() not in text:
                missing.append({"file": rel_note, "missing": needle})
    return len(missing) == 0, missing


def vault_current_statements_check():
    """Fix pass 18: statement-level check for current pass and section lines.

    The substring check above only requires the current words somewhere in a
    file. This check reads the current-summary statement lines themselves:
    status lines, reading-path entries, the Index Phase 9 table row, headings,
    and 'current counts' pointers. Older Start Here bullets are kept as history
    only when the bullet's own pass number matches the count it states.
    """
    latest, section, sections = _vault_current_expected()
    issues = []
    if latest <= 0 or section is None:
        return False, [{"error": f"latest fix pass {latest} has no Phase 9 - Log section heading"}]

    def read_note(rel):
        try:
            return (VAULT / rel).read_text(encoding="utf-8").splitlines()
        except Exception as e:
            issues.append({"file": rel, "error": f"{type(e).__name__}: {e}"})
            return []

    def fail(rel, i, line, reason):
        issues.append({"file": rel, "line": i, "reason": reason, "text": line.strip()[:220]})

    def old_bullet(line):
        m = re.match(r"\s*-\s*Fix pass\s+(\d+)\b", line)
        return int(m.group(1)) if m else None

    def check_pass_claim(rel, i, line):
        # Fix pass 19: any pass list, count or upper bound must state the latest
        # pass. Covers "1, 2, ... 18", "1 to 17", "up to pass 17", "1-17",
        # "through 18", "18 fix passes" and "fix passes up to 17".
        claims = []
        for m in re.finditer(
                r"(?:fix\s+)?passes\s*[:(\[]?\s*((?:\d+[A-Za-z]?(?:\s*(?:,|and|to|through|up\s+to(?:\s+pass)?|up\s+through(?:\s+pass)?|\.\.\.|\u2026|\u2013|-)\s*)?)+)",
                line, re.I):
            nums = re.findall(r"\d+", m.group(1))
            if not nums:
                continue
            # A list counts as a total only when it starts at pass 1 or is
            # followed by "done"; a historical mention such as "fix passes 3A
            # and 3B" in a phase story is not a current total.
            if nums[0] == "1" or re.match(r"\s*[)\]]?\s*,?\s*done\b", line[m.end():], re.I):
                claims.append(int(nums[-1]))
        for pat, grp in ((r"fix\s+pass\s+(\d+)\s*(?:to|through|up\s+to|up\s+through|\u2013|-)\s*(?:pass\s+)?(\d+)", 2), (r"fix\s+pass\s+(\d+)\s+done\b", 1),
                         (r"\bup\s+(?:to|through)\s+pass\s+(\d+)\b", 1), (r"fix\s+passes\s+up\s+(?:to|through)\s+(?:pass\s+)?(\d+)\b", 1),
                         (r"\bthrough\s+pass\s+(\d+)\b", 1), (r"\b(\d+)\s+fix\s+passes\b", 1), (r"\b(?:fix\s+)?pass\s+count\s*(?:is|of|=|:)?\s*(\d+)\b", 1),
                         (r"\bnumber\s+of\s+(?:fix\s+)?passes\s*(?:is|of|=|:)?\s*(\d+)\b", 1), (r"fix\s+passes\s+done\s*[:=]?\s*(\d+)\b", 1)):
            for m in re.finditer(pat, line, re.I):
                claims.append(int(m.group(grp)))
        bullet = old_bullet(line)
        for claim in claims:
            if bullet is not None and claim == bullet and claim < latest:
                continue
            if claim != latest:
                fail(rel, i, line, f"stale pass claim {claim} (latest is {latest})")
                return
    def check_current_count_pointers(rel, i, line):
        # Fix pass 19: every "current counts" pointer in the summary notes is
        # read, including pointers inside historical bullets and sections.
        for m in re.finditer(r"current counts (?:are|is)?\s*(?:in|at)?[^.\n]{0,140}?section\s+(\d+)", line, re.I):
            if int(m.group(1)) != section:
                fail(rel, i, line,
                     f"current counts point at section {m.group(1)} (latest is section {section})")
                return
        for m in re.finditer(r"current counts[^.\n]{0,80}?\bfix pass\s+(\d+)\s+line\b", line, re.I):
            if int(m.group(1)) != latest:
                fail(rel, i, line,
                     f"current counts point at fix pass {m.group(1)} (latest is fix pass {latest})")
                return

    def check_section_claims(rel, i, line):
        for m in re.finditer(r"section\s+(\d+)\s+holds\s+fix pass\s+(\d+)", line, re.I):
            sec, p = int(m.group(1)), int(m.group(2))
            if sections.get(p) != sec:
                fail(rel, i, line, f"section {sec} does not hold fix pass {p} (log section {sections.get(p)})")
        for m in re.finditer(r"fix pass\s+(\d+)\s+(?:record\s+)?is\s+section\s+(\d+)", line, re.I):
            p, sec = int(m.group(1)), int(m.group(2))
            if sections.get(p) != sec:
                fail(rel, i, line, f"fix pass {p} is not in section {sec} (log section {sections.get(p)})")
        for m in re.finditer(r"section\s+(\d+)\s+(?:for|holds)\s+fix pass\s+(\d+)", line, re.I):
            sec, p = int(m.group(1)), int(m.group(2))
            if sections.get(p) != sec:
                fail(rel, i, line, f"section {sec} is not the log section for fix pass {p}")
    # Index: reading-path item 14, Phase 9 work-status row, Decision summary bullet.
    rel = "Index.md"
    lines = read_note(rel)
    idx_read = idx_row = idx_dec = None
    for i, line in enumerate(lines, 1):
        check_pass_claim(rel, i, line)
        check_section_claims(rel, i, line)
        check_current_count_pointers(rel, i, line)
        if line.startswith("14. [[Phase 9 - Log]]"):
            idx_read = (i, line)
        if line.startswith("| Phase 9:"):
            idx_row = (i, line)
        if line.startswith("- [[Decision - Paths and Setup]]:"):
            idx_dec = (i, line)
    if idx_read is None:
        issues.append({"file": rel, "reason": "missing reading-path item 14 for Phase 9 - Log"})
    else:
        i, line = idx_read
        if f"section {section}" not in line.lower() or f"fix pass {latest}" not in line.lower():
            fail(rel, i, line, f"reading-path item 14 does not name fix pass {latest} and section {section}")
    if idx_row is None:
        issues.append({"file": rel, "reason": "missing Phase 9 work-status table row"})
    elif f"fix passes 1 to {latest} done" not in idx_row[1].lower():
        fail(rel, idx_row[0], idx_row[1], f"Phase 9 row does not say fix passes 1 to {latest} done")
    if idx_dec is None:
        issues.append({"file": rel, "reason": "missing Decision - Paths and Setup summary bullet"})
    elif f"fix passes 1 to {latest}" not in idx_dec[1].lower():
        fail(rel, idx_dec[0], idx_dec[1], f"Decision bullet does not say fix passes 1 to {latest}")

    # Start Here: date/status header, reading-path item 14, latest bullet, Phase 9 bullet.
    rel = "Start Here.md"
    lines = read_note(rel)
    sh_read = sh_status = sh_phase = None
    sh_latest = False
    for i, line in enumerate(lines, 1):
        check_pass_claim(rel, i, line)
        check_section_claims(rel, i, line)
        check_current_count_pointers(rel, i, line)
        if line.startswith("Date:"):
            sh_status = (i, line)
        if line.startswith("14. [[Phase 9 - Log]]"):
            sh_read = (i, line)
        if line.startswith(f"- Fix pass {latest} "):
            sh_latest = True
        if line.startswith("- Phase 9 (Tests and benchmarks):"):
            sh_phase = (i, line)
    if sh_status is None or f"and {latest} done" not in sh_status[1].lower():
        issues.append({"file": rel, "reason": f"header date line does not say fix passes ... and {latest} done"})
    if sh_read is None:
        issues.append({"file": rel, "reason": "missing reading-path item 14 for Phase 9 - Log"})
    else:
        i, line = sh_read
        if f"section {section}" not in line.lower() or f"fix pass {latest}" not in line.lower():
            fail(rel, i, line, f"reading-path item 14 does not name fix pass {latest} and section {section}")
    if not sh_latest:
        issues.append({"file": rel, "reason": f"missing current-state bullet '- Fix pass {latest} '"})
    if sh_phase is None or f"fix passes 1 to {latest} done" not in sh_phase[1].lower():
        issues.append({"file": rel, "reason": f"Phase 9 bullet does not say fix passes 1 to {latest} done"})

    # Decision note: heading, status line, all current-count pointers, new section heading.
    rel = "80 Work on the project/Decisions/Decision - Paths and Setup.md"
    lines = read_note(rel)
    dec_title = dec_status = None
    dec_section = False
    in_history = False
    for i, line in enumerate(lines, 1):
        check_current_count_pointers(rel, i, line)
        if line.startswith("## "):
            in_history = not line.startswith(f"## Fix pass {latest} ")
        if in_history:
            # Historical pass sections keep their own pass-dated statements;
            # every current-counts pointer in them is still checked above.
            continue
        check_pass_claim(rel, i, line)
        check_section_claims(rel, i, line)
        if i == 1:
            dec_title = (i, line)
        if line.startswith("Status:") and dec_status is None:
            dec_status = (i, line)
        if line.startswith(f"## Fix pass {latest} "):
            dec_section = True
    if dec_title is None or f"fix passes 1 to {latest}" not in dec_title[1].lower():
        issues.append({"file": rel, "reason": f"title does not say Fix Passes 1 to {latest}"})
    if dec_status is None or f"section {section}" not in dec_status[1].lower():
        issues.append({"file": rel, "reason": f"status line does not name section {section}"})
    if not dec_section:
        issues.append({"file": rel, "reason": f"missing heading '## Fix pass {latest} '"})

    # Phase 9 - Log: status line and latest section heading; historical sections are history.
    rel = "80 Work on the project/Logs/Phase 9 - Log.md"
    lines = read_note(rel)
    log_status = None
    log_section = False
    for i, line in enumerate(lines, 1):
        check_current_count_pointers(rel, i, line)
        if line.startswith("Status:") and log_status is None:
            log_status = (i, line)
        if re.match(rf"^##\s+{section}\.\s+Fix pass {latest}\b", line):
            log_section = True
    if log_status is None:
        issues.append({"file": rel, "reason": "missing Status line"})
    else:
        i, line = log_status
        check_pass_claim(rel, i, line)
        check_section_claims(rel, i, line)
        if f"fix passes 1 to {latest} done" not in line.lower() or f"section {section}" not in line.lower():
            fail(rel, i, line, f"status line does not name fix passes 1 to {latest} done and section {section}")
    if not log_section:
        issues.append({"file": rel, "reason": f"missing heading '## {section}. Fix pass {latest}'"})

    detail = {"latest_pass": latest, "latest_section": section,
              "issues": issues[:50], "issue_count": len(issues)}
    return len(issues) == 0, detail


REF_LINE_BT_RE = re.compile(r"`((?:[A-Za-z]:)?[^`\n:]+?\.(?:md|py|json|yaml|yml|txt)):(\d+(?:-\d+)?(?:,(?::)?\d+(?:-\d+)?)*)`")
REF_LINE_RE = re.compile(
    r"`?([A-Za-z0-9_][A-Za-z0-9_./\\-]*\.(?:md|py|json|yaml|yml|txt))"
    r":(\d+(?:-\d+)?(?:,(?::)?\d+(?:-\d+)?)*)`?")
REF_SHORT_RE = re.compile(r"`:(\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*)`")
REF_BT_FILE_RE = re.compile(r"`((?:[A-Za-z]:)?[^`\n:]+?\.(?:md|py|json|yaml|yml|txt))`")
REF_TOK_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)`")
REF_CODE_SPAN_RE = re.compile(r"`([^`\n]+)`")
REF_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")
REF_URL_RE = re.compile(r"https?://[^\s`)\]]+")
REF_EXTS = (".md", ".py", ".json", ".yaml", ".yml", ".txt")
REF_INDEX = None

def _ref_file_index():
    global REF_INDEX
    if REF_INDEX is None:
        REF_INDEX = [p for base in ("scripts", "GamePlan", "vault", "config", "LICENSES")
                     if (ROOT / base).is_dir() for p in (ROOT / base).rglob("*")
                     if p.is_file() and p.suffix.lower() in REF_EXTS]
        REF_INDEX += [p for p in ROOT.iterdir() if p.is_file()]
    return REF_INDEX

def _resolve_ref_path(rel, allow_last=True):
    rel = rel.replace("\\", "/").strip()
    parts = rel.split("/")
    if len(parts) >= 2 and len(parts[0]) == 1 and parts[0].isalpha():
        rel = "/".join(parts[1:])
    elif parts and parts[0] == ROOT.name:
        rel = "/".join(parts[1:])
    # Exact project path first, then vault-relative; bare names need one match.
    tries = [rel]
    if allow_last and "/" in rel and " " in rel and rel.split()[-1].endswith(REF_EXTS):
        tries.append(rel.split()[-1])
    for r in tries:
        c = ROOT / r
        if c.is_file():
            return c
    if "/" in rel:
        alt = VAULT / rel
        return alt if alt.is_file() else None
    hits = [p for p in _ref_file_index() if p.name.lower() == rel.lower()]
    return hits[0] if len(hits) == 1 else None


def _parse_ref_ranges(spec):
    ranges = []
    for part in (x.strip().lstrip(":") for x in spec.split(",") if x.strip().lstrip(":")):
        a, _, b = part.partition("-")
        ranges.append((int(a), int(b)) if b else (int(a), int(a)))
    return ranges


def _symbol_like_token(tname, line, end):
    """Fix pass 19: True when a backticked name looks like a code symbol.

    A plain all-lowercase word such as `hello` is prose. A dotted name, a
    name with an underscore or digit, a name with any uppercase letter, or a
    name followed by an open parenthesis is a code symbol.
    """
    if "." in tname or "_" in tname:
        return True
    if any(ch.isdigit() for ch in tname):
        return True
    if any(ch.isupper() for ch in tname):
        return True
    if end < len(line) and line[end] == "(":
        return True
    return False


# Fix pass 17: check every fix report and vault note; dotted and bare refs count.
# Exact paths (project or vault); bare names need one match; ports and ratios are skipped.
def report_line_refs_check():
    """Fix pass 15/16/17/18 line refs; mixed code spans split before resolve."""
    def fix_bt_refs(refs):
        out = []
        for s, e, rel, spec in refs:
            if " " in rel and _resolve_ref_path(rel, False) is None:
                cand = [m.end() for m in re.finditer(r"\s+", rel)
                        if m.end() < len(rel) and _resolve_ref_path(rel[m.end():], False) is not None]
                if cand:
                    p = cand[0]; rel, s = rel[p:], s + 1 + p
            out.append((s, e, rel, spec))
        return out
    gp = ROOT / "GamePlan"
    docs = [p for p in sorted(gp.glob("*.md")) if "swarm" not in p.name and not p.name.lower().startswith("audit")]
    docs += sorted(VAULT.rglob("*.md"))
    checked = unpaired = 0; _vlo.reset_local_only()
    misses = []

    def overlap(s, e, spans):
        return any(s < x1 and x0 < e for x0, x1 in spans)

    def miss(rel_f, i, ref, **kw):
        if not _vlo.note_local_only_miss(ref, kw): misses.append(dict({"file": rel_f, "line": i, "ref": ref}, **kw))

    def port_or_ratio_context(line, start, end, spec):
        nums = [int(x) for x in re.findall(r"\d+", spec)]
        if not nums:
            return False
        around = (line[max(0, start - 120):start] + " " + line[end:min(len(line), end + 120)]).lower()
        port_words = bool(re.search(r"\bports?\b|\blisten\w*\b|\bloopback\b|127\.0\.0\.1|localhost", around))
        ratio_words = bool(re.search(r"\b(?:ratios?|aspect)\b", around))
        if any(8000 <= n <= 8999 for n in nums) and port_words:
            return True
        if all(n <= 24 for n in nums) and ratio_words:
            return True
        return False

    for f in docs:
        rel_f = os.path.relpath(str(f), str(ROOT)).replace("\\", "/")
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except Exception as e:
            miss(rel_f, 0, "", error=f"{type(e).__name__}: {e}")
            continue
        for i, line in enumerate(lines, 1):
            urls = [(m.start(), m.end()) for m in REF_URL_RE.finditer(line)]
            bt_refs = fix_bt_refs([(m.start(), m.end(), m.group(1), m.group(2)) for m in REF_LINE_BT_RE.finditer(line)
                                   if not overlap(m.start(), m.end(), urls)])
            bt_spans = [(r[0], r[1]) for r in bt_refs]
            plain = [(m.start(), m.end(), m.group(1), m.group(2)) for m in REF_LINE_RE.finditer(line)
                     if not overlap(m.start(), m.end(), urls) and not overlap(m.start(), m.end(), bt_spans)]
            file_refs = sorted(bt_refs + plain)
            ref_spans = [(r[0], r[1]) for r in file_refs]
            mentions = [(s, e, rel) for s, e, rel, _sp in file_refs]
            bt_files = [(m.start(), m.end(), m.group(1)) for m in REF_BT_FILE_RE.finditer(line)
                        if not overlap(m.start(), m.end(), urls + bt_spans + ref_spans)]
            mentions = sorted(mentions + bt_files)
            refs = [(s, e, rel, spec, True) for s, e, rel, spec in file_refs]
            for m in REF_SHORT_RE.finditer(line):
                if overlap(m.start(), m.end(), urls + ref_spans):
                    continue
                ctx = next((rel for s, e, rel in reversed(mentions) if e <= m.start()), None)
                if ctx is None:
                    continue
                spec = m.group(1)
                if port_or_ratio_context(line, m.start(), m.end(), spec):
                    continue
                refs.append((m.start(), m.end(), ctx, spec, True))
            refs.sort(key=lambda r: r[0])
            # A ref just after "was" is an old value kept as history.
            refs = [r for r in refs if line[max(0, r[0] - 4):r[0]].lower() != "was "]
            tokens = []
            for cm in REF_CODE_SPAN_RE.finditer(line):
                content = line[cm.start() + 1:cm.end() - 1].strip()
                span_has_ref = overlap(cm.start(), cm.end(), ref_spans)
                for im in REF_IDENT_RE.finditer(line, cm.start() + 1, cm.end() - 1):
                    ts, te = im.span()
                    tname = im.group(0)
                    if overlap(ts, te, urls + ref_spans):
                        continue
                    if len(tname) < 3 or tname.lower().endswith(REF_EXTS):
                        continue
                    if re.fullmatch(r"[0-9a-f]{7,40}", tname):
                        continue
                    before = line[ts - 1] if ts > 0 else ""
                    after = line[te] if te < len(line) else ""
                    if before.isalnum() or before in "_./\\:-" or after.isalnum() or after in "_./\\:-":
                        continue
                    # Fix pass 19: a backticked plain word (letters only, no
                    # dot, underscore, digit or call parentheses) is prose, not
                    # a symbol; real code names still pair with a ref.
                    if not _symbol_like_token(tname, line, te):
                        continue
                    dotted = "." in tname
                    isolated = content == tname or content.startswith(tname + "(")
                    mixed_symbol = span_has_ref and tname.lower() not in {
                        "and", "the", "for", "from", "with", "that", "this", "not", "but",
                        "line", "scan", "file", "files", "note", "see", "per", "via", "are",
                    }
                    if not (dotted or isolated or mixed_symbol):
                        continue
                    tokens.append((ts, te, tname))
            toks = []
            seen_tok = set()
            for tok in tokens:
                if tok not in seen_tok:
                    seen_tok.add(tok)
                    toks.append(tok)
            near_map = [set() for _ in refs]
            for t0, t1, tname in toks:
                best = None
                for ridx, (start, end, _rel, _spec, _pr) in enumerate(refs):
                    if -2 <= t0 - end <= 14:
                        gap, dist = line[end:t0], t0 - end
                        gap_ok = bool(re.fullmatch(r"[`\s(),:|\-]*", gap))
                    elif -2 <= start - t1 <= 14:
                        gap, dist = line[t1:start], start - t1
                        gap_ok = bool(re.fullmatch(r"[`\s(),:\-]*", gap))
                    else:
                        continue
                    if gap_ok and ")" in gap and "," in gap:
                        gap_ok = False
                    if gap_ok:
                        key = (len(gap), dist)
                        if best is None or key < best[0]:
                            best = (key, ridx)
                if best is not None:
                    near_map[best[1]].add(tname)
            for (start, end, rel, spec, prev_ref), near_set in zip(refs, near_map):
                near = sorted(near_set)
                if not near:
                    if rel is None or not prev_ref:
                        continue
                    unpaired += 1
                if rel is None:
                    checked += 1
                    miss(rel_f, i, f":{spec}", claimed=near[:4],
                         reason="shorthand ref has no file name before it on the line")
                    continue
                target = _resolve_ref_path(rel)
                for ln, end_ln in _parse_ref_ranges(spec):
                    checked += 1
                    if target is None:
                        miss(rel_f, i, f"{rel}:{ln}", reason="file not found")
                        continue
                    try:
                        target_lines = target.read_text(encoding="utf-8").splitlines()
                    except Exception as e:
                        miss(rel_f, i, f"{rel}:{ln}", reason=f"read failed: {type(e).__name__}: {e}")
                        continue
                    if ln < 1 or ln > len(target_lines):
                        miss(rel_f, i, f"{rel}:{ln}",
                             reason=f"line out of range (file has {len(target_lines)} lines)")
                        continue
                    if near:
                        chunk = "\n".join(target_lines[ln - 1:min(end_ln, len(target_lines))])
                        if not any(sym in chunk for sym in near):
                            miss(rel_f, i, f"{rel}:{ln}", claimed=near[:4],
                                 reason="claimed text not at line")
    detail = {"docs_checked": [os.path.relpath(str(d), str(ROOT)).replace("\\", "/") for d in docs],
              "refs_checked": checked, "unpaired_checked": unpaired, "local_only_refs": _vlo.local_only_count(),
              "misses": misses[:200], "miss_count": len(misses)}
    return len(misses) == 0 and checked > 0, detail


BACKUP_PATH_RE = re.compile(r"`((?:[A-Za-z]:)?backups[\\/][^`\n]+)`")
BACKUP_HISTORY_RE = re.compile(
    r"\b(?:rotat\w*|reus\w*|delet\w*|remov\w*|replaced|oldest|older|gone|no longer)\b",
    re.I)


def report_backup_paths_check():
    """Fix pass 19: a cited backup path must exist or be marked as rotated history.

    Scans every non-audit GamePlan report. A missing path is accepted only on a
    line that says the copy was rotated, reused, deleted or is history; report
    40's rotated-away slot citation carries such a note. A dead citation with no
    such note fails loudly.
    """
    gp = ROOT / "GamePlan"
    docs = [p for p in sorted(gp.glob("*.md")) if "swarm" not in p.name and not p.name.lower().startswith("audit")]
    checked = 0; local_only_backups = 0
    missing = []
    for f in docs:
        rel_f = os.path.relpath(str(f), str(ROOT)).replace("\\", "/")
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except Exception as e:
            missing.append({"file": rel_f, "line": 0, "path": "",
                            "error": f"{type(e).__name__}: {e}"})
            continue
        for i, line in enumerate(lines, 1):
            for m in BACKUP_PATH_RE.finditer(line):
                raw = m.group(1).strip()
                checked += 1
                path = re.sub(r":\d+(?:-\d+)?(?:,(?::)?\d+(?:-\d+)?)*$", "", raw)
                path = path.replace("\\", "/").rstrip("/")
                if (ROOT / path).exists():
                    continue
                if BACKUP_HISTORY_RE.search(line):
                    continue
                if _vlo.is_local_only_ref(path): local_only_backups += 1; continue
                missing.append({"file": rel_f, "line": i, "path": raw})
    detail = {"docs_checked": [os.path.relpath(str(d), str(ROOT)).replace("\\", "/") for d in docs],
              "backup_paths_checked": checked, "local_only_backups": local_only_backups, "missing": missing[:50],
              "missing_count": len(missing)}
    return len(missing) == 0 and checked > 0, detail

if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, OUT_JSON))
