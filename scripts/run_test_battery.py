#!/usr/bin/env python3
"""Release-gate test battery runner and real test-count writer (pass 142w M20).

This is the real gate step behind the documented test totals.  It runs the
project test scripts, captures exit codes and real counts from their output
(stdout summary or fresh result JSON), fails loudly if any script fails, and
writes logs/doc-test-counts.json as script filename -> [passed, total] for the
scripts whose real counts it measured.

The counts file is runtime output under logs/ and stays Git-ignored (the
project .gitignore ignores /logs/).  A clean clone has no counts file, so
doc_truth_checks.py falls back to its embedded clean-clone constants until the
gate runs.  By default the gate starts a fresh counts file; pass --merge to
keep prior entries for scripts not run in this invocation.

Usage:
  python -B scripts/run_test_battery.py                   # full default battery
  python -B scripts/run_test_battery.py notices_test.py launcher_check.py
  python -B scripts/run_test_battery.py --merge swift_test.py
  python -B scripts/run_test_battery.py --counts-out tmp/counts.json --json-out tmp/battery.json foo_test.py
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_COUNTS_OUT = ROOT / "logs" / "doc-test-counts.json"
DEFAULT_JSON_OUT = ROOT / "logs" / "test-battery.json"
DEFAULT_LOG_DIR = ROOT / "logs" / "test-battery"

# The full battery requested for pass 142w: the earlier pass tests, coding,
# finetune bench, launcher, vault/doc truth, notices and the live browser walk.
# Slow tests run before the documentation checks; the vault and doc-truth
# checks run last so they see the freshly written counts file.
DEFAULT_TESTS = [
    "pass142e_test.py",
    "pass142f_test.py",
    "pass142g_test.py",
    "pass142h_test.py",
    "pass142q_test.py",
    "pass142v_test.py",
    "pass142w_test.py",
    "pass142w_leftovers_test.py",
    "pass142w_memory_jspace_test.py",
    "website_settings_test.py",
    "website_settings_v2_test.py",
    "website_mcp_test.py",
    "website_data_check_test.py",
    "website_skills_test.py",
    "website_reasoning_test.py",
    "website_attachments_test.py",
    "browser_service_test.py",
    "stop_tool_cancel_test.py",
    "coding_workspace_test.py",
    "coding_chat_test.py",
    "model_sources_test.py",
    "public_bench_controls_test.py",
    "banned_names_scan_test.py",
    "phase9_config_validate_test.py",
    "phase9_stop_ownership_test.py",
    "phase9_service_guard_test.py",
    "launcher_check.py",
    "no_hardcoded_pc_test.py",
    "notices_test.py",
    "finetune_bench_test.py",
    "qa_142w_browser.py",
    "doc_truth_checks.py",
    "phase2_vault_check.py",
]

# Summary lines printed by the test scripts.  We take the last ratio found in
# the output, because summaries are printed at the end.
COUNT_PATTERNS = [
    re.compile(r"(?im)^[^\n]*\bchecks passed\s+(\d+)\s*/\s*(\d+)"),
    re.compile(r"(?im)^[^\n]*\b(\d+)\s*/\s*(\d+)\s+checks\b"),
    re.compile(r"(?im)^[^\n]*\bRESULT:\s*(?:PASS|FAIL)\s*\((\d+)\s*/\s*(\d+)\)"),
    re.compile(r"(?im)^[^\n]*\bchecks?\s*[:=]\s*(\d+)\s*/\s*(\d+)"),
    re.compile(r"(?im)^[^\n]*\b(?:passed|pass):\s*(\d+)\s*/\s*(\d+)"),
]


def _norm_stem(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("_", "-")).strip("-")


def parse_count_from_output(text):
    """Return (passed, total) from the last summary ratio in stdout/stderr, or None."""
    best = None
    for rx in COUNT_PATTERNS:
        for m in rx.finditer(text or ""):
            try:
                a, b = int(m.group(1)), int(m.group(2))
            except Exception:
                continue
            if b <= 0 or a < 0 or a > b:
                continue
            if best is None or m.end() > best[0]:
                best = (m.end(), a, b)
    return (best[1], best[2]) if best else None


def _count_from_json(data):
    if not isinstance(data, dict):
        return None
    for a_key, b_key in (("passed", "total"), ("checks_passed", "checks_total")):
        a, b = data.get(a_key), data.get(b_key)
        if isinstance(a, int) and not isinstance(a, bool) and isinstance(b, int) and not isinstance(b, bool):
            if b > 0 and 0 <= a <= b:
                return [a, b]
    checks = data.get("checks")
    if isinstance(checks, dict) and checks:
        vals = [v for v in checks.values() if isinstance(v, bool)]
        if vals:
            return [sum(1 for v in vals if v), len(vals)]
    return None


def count_from_fresh_sidecar(script, root, started):
    """Read a fresh result JSON in logs/ matching the script stem, if one exists."""
    logs = Path(root) / "logs"
    if not logs.is_dir():
        return None
    target = _norm_stem(Path(script).stem)
    candidates = []
    for p in logs.glob("*.json"):
        if _norm_stem(p.stem) != target:
            continue
        try:
            if p.stat().st_mtime < started - 2.0:
                continue
        except OSError:
            continue
        candidates.append(p)
    for p in sorted(candidates, key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        got = _count_from_json(data)
        if got:
            return got
    return None


def resolve_script(arg, root):
    p = Path(arg)
    if p.is_absolute():
        return p
    rel = Path(root) / "scripts" / p
    if rel.is_file():
        return rel
    rel2 = Path(root) / p
    if rel2.is_file():
        return rel2
    return rel if str(arg).endswith(".py") else p.with_suffix(".py")


def write_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def run_one(script, root, log_dir, timeout):
    started = time.time()
    started_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    command = [sys.executable, "-B", str(script)]
    rec = {
        "script": script.name,
        "path": str(script),
        "started": started_ts,
        "returncode": None,
        "result": "FAIL",
        "count": None,
        "elapsed_s": 0.0,
        "error": "",
    }
    try:
        proc = subprocess.run(command, cwd=str(root), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, env=env)
        out = (proc.stdout or "") + (proc.stderr or "")
        rec["returncode"] = proc.returncode
        rec["elapsed_s"] = round(time.time() - started, 1)
        rec["error"] = (proc.stderr or "")[-2000:]
        count = parse_count_from_output(out)
        if count is None:
            count = count_from_fresh_sidecar(script, root, started)
        if count is not None:
            rec["count"] = [int(count[0]), int(count[1])]
        rec["result"] = "PASS" if proc.returncode == 0 else "FAIL"
        log_text = out
    except subprocess.TimeoutExpired as e:
        rec["elapsed_s"] = round(time.time() - started, 1)
        rec["error"] = f"timed out after {timeout} s"
        partial = ""
        if e.stdout:
            partial += e.stdout if isinstance(e.stdout, str) else e.stdout.decode("utf-8", errors="replace")
        if e.stderr:
            partial += e.stderr if isinstance(e.stderr, str) else e.stderr.decode("utf-8", errors="replace")
        log_text = partial + f"\n[GATE] TIMEOUT after {timeout} s\n"
    except Exception as e:
        rec["elapsed_s"] = round(time.time() - started, 1)
        rec["error"] = f"{type(e).__name__}: {e}"
        log_text = f"[GATE] could not run {script}: {type(e).__name__}: {e}\n"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / (re.sub(r"[^A-Za-z0-9_.-]+", "_", script.stem) + ".log")
    log_path.write_text(log_text, encoding="utf-8")
    rec["log"] = str(log_path)
    return rec, log_text


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the test battery and write real test counts.")
    ap.add_argument("tests", nargs="*", help="test script names or paths (default: full battery)")
    ap.add_argument("--counts-out", default=str(DEFAULT_COUNTS_OUT),
                    help="doc-test-counts JSON path (default logs/doc-test-counts.json)")
    ap.add_argument("--json-out", default=str(DEFAULT_JSON_OUT),
                    help="battery summary JSON path (default logs/test-battery.json)")
    ap.add_argument("--log-dir", default=str(DEFAULT_LOG_DIR),
                    help="folder for per-test full logs (default logs/test-battery)")
    ap.add_argument("--merge", action="store_true",
                    help="preserve prior counts entries for scripts not run now")
    ap.add_argument("--timeout", type=int, default=3600, help="timeout per test script in seconds")
    args = ap.parse_args(argv)

    root = ROOT
    counts_out = Path(args.counts_out)
    if not counts_out.is_absolute():
        counts_out = root / counts_out
    json_out = Path(args.json_out)
    if not json_out.is_absolute():
        json_out = root / json_out
    log_dir = Path(args.log_dir)
    if not log_dir.is_absolute():
        log_dir = root / log_dir

    names = list(args.tests) if args.tests else list(DEFAULT_TESTS)
    scripts = [resolve_script(n, root) for n in names]
    missing = [str(p) for p in scripts if not p.is_file()]
    if missing:
        print("RESULT: FAIL - missing test script(s): " + ", ".join(missing), flush=True)
        return 2

    counts = {}
    if args.merge and counts_out.is_file():
        try:
            old = json.loads(counts_out.read_text(encoding="utf-8"))
            if isinstance(old, dict):
                for k, v in old.items():
                    if isinstance(v, (list, tuple)) and len(v) == 2:
                        counts[k] = [int(v[0]), int(v[1])]
        except Exception:
            pass
    # Always write the counts file as we go, so doc/vault checks later in the
    # same gate run see the real counts measured so far.
    write_json_atomic(counts_out, counts)

    summary = {
        "started": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "root": str(root),
        "scripts": [],
        "counts_file": str(counts_out),
        "counts_file_is_git_ignored": True,
        "result": "FAIL",
    }
    failures = []
    for i, script in enumerate(scripts, 1):
        print(f"[{i}/{len(scripts)}] {script.name} ...", flush=True)
        rec, out = run_one(script, root, log_dir, args.timeout)
        summary["scripts"].append(rec)
        if rec["result"] == "PASS" and rec["count"] is not None:
            counts[script.name] = rec["count"]
        write_json_atomic(counts_out, counts)
        if rec["result"] == "PASS":
            cnt = f" {rec['count'][0]}/{rec['count'][1]} checks" if rec["count"] else ""
            print(f"  PASS {script.name}{cnt} ({rec['elapsed_s']} s)", flush=True)
        else:
            failures.append(rec)
            print(f"  FAIL {script.name} rc={rec['returncode']} ({rec['elapsed_s']} s)", flush=True)
            tail = "\n".join((out or "").splitlines()[-12:])
            if tail:
                print("  --- last output ---\n" + tail, flush=True)

    summary["finished"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary["measured_counts"] = dict(counts)
    summary["passed_scripts"] = sum(1 for r in summary["scripts"] if r["result"] == "PASS")
    summary["total_scripts"] = len(summary["scripts"])
    summary["failures"] = [r["script"] for r in failures]
    summary["result"] = "PASS" if not failures else "FAIL"
    write_json_atomic(json_out, summary)

    print(f"counts written: {counts_out} (runtime output under logs/, stays Git-ignored)", flush=True)
    print(f"battery summary: {json_out}", flush=True)
    print(f"RESULT: {summary['result']} ({summary['passed_scripts']}/{summary['total_scripts']} scripts passed)", flush=True)
    if failures:
        print("FAILED scripts: " + ", ".join(r["script"] for r in failures), flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
