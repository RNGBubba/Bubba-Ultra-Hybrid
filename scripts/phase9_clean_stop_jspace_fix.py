#!/usr/bin/env python3
"""Phase 9 Part 2B J-Space fix clean stop (2026-12-20).

Stops any leftover tool service / llama process, removes temporary test copies,
checks ports 8080-8089, GPU/RAM, live memory DB, live graph DB, J-Space folder,
the fix-retest evidence files and the backup, and checks that the generated
llama-swap config still equals the final config (written to a temp file only).
Appends a dated block to logs/phase9-clean-stop.txt (earlier blocks kept).
"""
import glob
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
ROOT = bp.ROOT
LOGS = ROOT / "logs"
OUT = LOGS / "phase9-clean-stop.txt"
MEM_DIR = ROOT / "memory"
LIVE_DB = MEM_DIR / "memory.db"
LIVE_SHA = "6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac"
GRAPH_DIR = ROOT / "graph"
LIVE_GRAPH = GRAPH_DIR / "graph.db"
GRAPH_SHA = "03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3"
JSPACE_DIR = ROOT / "jspace"
BASELINE_GPU_MIB = 270
SECTIONS = [
    ("phase9-jspace-fix2-service-check", "Final direct J-Space service check (neutral schema)",
     lambda s: bool(s.get("pass")) and len(s.get("checks") or {}) == 12),
    ("phase9-jspace-matrix-fix2", "J-Space matrix Mode A (4 variants x 3), final neutral schema",
     lambda s: bool(s.get("pass")) and s.get("passes") == 12 and s.get("runs") == 12 and s.get("unique_workspaces") == 12),
    ("phase9-jspace-modes-fix2", "J-Space tool chats in Modes B, C, D, final neutral schema",
     lambda s: bool(s.get("all_pass")) and s.get("passes") == 9 and s.get("runs") == 9 and s.get("unique_workspaces") == 9),
    ("phase9-graph-pick-fix2", "Model-driven tool pick (graph, J-Space, memory), final neutral schema",
     lambda s: bool(s.get("all_pass")) and all(v.get("all_pass") for v in (s.get("tasks") or {}).values())),
]


def pick_runs_ok(d):
    runs = d.get("runs") or {}
    for service in ("graph", "jspace", "memory"):
        rows = runs.get(service) or []
        if len(rows) != 3:
            return False
        if not all(((r.get("summary") or {}).get("checks") or {}).get("pass") is True for r in rows):
            return False
    return True
sys.path.insert(0, str(ROOT / "scripts"))
import phase3_common as c  # noqa: E402
import stop_bubba as sb  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def http_try(method, url, body=None, timeout=3):
    try:
        return c.http_request(method, url, body, timeout=timeout)
    except Exception as e:
        return None, f"{type(e).__name__}: {e}", 0.0


def main():
    lines = []
    lines.append("")
    lines.append(f"=== Phase 9 Part 2B J-Space fix clean stop {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
    lines.append("Cause: J-Space saved-value + fresh-workspace fix retests finished (pick, matrix, modes).")

    summary = sb.stop_recorded_processes(log=lines.append)
    lines.append("recorded pid stop summary: " + json.dumps(summary))
    time.sleep(2.0)

    leftovers = []
    for base in (MEM_DIR, GRAPH_DIR, JSPACE_DIR):
        for d in sorted(base.glob("_phase9_*")):
            if d.is_dir():
                shutil.rmtree(d, ignore_errors=True)
                leftovers.append(f"{base.name}/{d.name}: removed={not d.exists()}")
    for pat in ("phase9-graph-pick*-config.json", "phase9-mem-*-config.json",
                "phase9-jspace-*-config.json", "phase9-jspace-fix-config.json",
                "phase9-jspace-fix2-config.json", "phase9-config-check.yaml"):
        for cfg in sorted(glob.glob(str(LOGS / pat))):
            try:
                os.remove(cfg)
                leftovers.append(f"{Path(cfg).name}: removed")
            except Exception as e:
                leftovers.append(f"{Path(cfg).name} remove error: {e}")
    lines.append("temp test cleanup: " + ("; ".join(leftovers) if leftovers else "(no temp dirs or temp configs left)"))

    llama_counts = {}
    llama_ok = False
    try:
        tl = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=20).stdout
        for name in ("llama-server.exe", "llama-swap.exe"):
            hits = [ln for ln in tl.splitlines() if name.lower() in ln.lower()]
            llama_counts[name] = len(hits)
            lines.append(f"tasklist {name}: {len(hits)} line(s)")
        llama_ok = len(llama_counts) == 2 and all(v == 0 for v in llama_counts.values())
    except Exception as e:
        lines.append(f"tasklist error: {e}")

    py_other = []
    py_ok = False
    try:
        ps2 = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python' } | "
               "ForEach-Object { $_.ProcessId.ToString() + ' | ' + $_.CommandLine }")
        r2 = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps2],
                            capture_output=True, text=True, timeout=30)
        for ln in (r2.stdout or "").splitlines():
            ln = ln.strip()
            if not ln or " | " not in ln:
                continue
            pid = ln.split(" | ", 1)[0].strip()
            if pid != str(os.getpid()):
                py_other.append(ln)
        lines.append(f"python.exe processes besides this clean-stop script: {len(py_other)}")
        for ln in py_other[:5]:
            lines.append("  python: " + ln[:220])
        py_ok = len(py_other) == 0
    except Exception as e:
        lines.append(f"python process check error: {e}")

    listen = {}
    ports_ok = False
    try:
        ns = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=20).stdout
        for line in ns.splitlines():
            m = re.match(r"\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)", line)
            if m and 8080 <= int(m.group(1)) <= 8089:
                listen[m.group(1)] = m.group(2)
        ports_ok = True
    except Exception as e:
        lines.append(f"netstat error: {e}")
    lines.append(f"ports 8080-8089 listening: {json.dumps(listen) if listen else '(none)'}")

    bubba_apps = []
    apps_query_ok = False
    try:
        r_apps = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory",
                                 "--format=csv,noheader"], capture_output=True, text=True, timeout=20)
        if r_apps.returncode != 0:
            raise RuntimeError(f"nvidia-smi exit {r_apps.returncode}: {(r_apps.stderr or '').strip()[:160]}")
        apps = (r_apps.stdout or "").strip()
        app_list = [a.strip() for a in apps.splitlines() if a.strip()]
        bubba_apps = [a for a in app_list if any(k in a.lower() for k in ("llama", "python"))]
        apps_query_ok = True
        lines.append(f"nvidia-smi compute apps: {len(app_list)} process(es); llama/python among them: {len(bubba_apps)}")
        lines.append("  desktop compute apps: " + "; ".join(sorted(set(a.split(",")[1].strip().split("\\")[-1] for a in app_list if "," in a))))
    except Exception as e:
        lines.append(f"nvidia-smi compute apps error: {e}")

    gs = []
    for i in range(4):
        g = c.gpu_mem()
        gs.append((g or {}).get("used_mib"))
        if i < 3:
            time.sleep(2.5)
    lines.append(f"gpu used samples (MiB, 2.5 s apart): {gs}; last={gs[-1]} total={(c.gpu_mem() or {}).get('total_mib')} baseline_start={BASELINE_GPU_MIB}")
    lines.append(f"ram: {json.dumps(c.ram_status())}")
    gpu_ok = bool(gs[-1] is not None and apps_query_ok and not bubba_apps)
    near = bool(gpu_ok and gs[-1] <= 350)
    lines.append(f"gpu check: near start baseline {BASELINE_GPU_MIB} MiB (<=350): {'yes' if near else 'no (desktop apps hold the difference; see compute apps above)'}; "
                 f"no llama/python compute app: {'PASS' if gpu_ok else 'FAIL'} (compute-app query ok={apps_query_ok})")

    db_ok = False
    if LIVE_DB.exists():
        conn = sqlite3.connect(str(LIVE_DB))
        counts_t = {}
        for t in ("raw", "episodes", "facts", "chunks", "entities", "summaries", "graph_nodes", "graph_edges", "searches"):
            counts_t[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        conn.close()
        db_sha = sha256(LIVE_DB)
        db_ok = db_sha == LIVE_SHA and LIVE_DB.stat().st_size == 434176
        lines.append(f"live memory DB: {LIVE_DB} {LIVE_DB.stat().st_size} bytes sha256={db_sha} (expected {LIVE_SHA[:12]}…: {'match' if db_ok else 'MISMATCH'})")
        lines.append(f"live memory DB counts={json.dumps(counts_t)}")
    lines.append(f"memory dir entries: {sorted(p.name for p in MEM_DIR.iterdir())}")

    graph_ok = False
    for side in ("graph.db-wal", "graph.db-shm"):
        f = GRAPH_DIR / side
        if f.exists() and (side.endswith("-shm") or f.stat().st_size == 0):
            try:
                f.unlink()
            except Exception as e:
                lines.append(f"graph sidecar remove error {side}: {e}")
    if LIVE_GRAPH.exists():
        conn = sqlite3.connect(f"file:{LIVE_GRAPH.as_posix()}?mode=ro", uri=True)
        gcounts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("notes", "links", "searches")}
        conn.close()
        graph_sha = sha256(LIVE_GRAPH)
        graph_ok = graph_sha == GRAPH_SHA and LIVE_GRAPH.stat().st_size == 40960
        lines.append(f"live graph DB: {LIVE_GRAPH} {LIVE_GRAPH.stat().st_size} bytes sha256={graph_sha} "
                     f"(expected {GRAPH_SHA[:12]}…: {'match' if graph_ok else 'MISMATCH'}) counts={json.dumps(gcounts)}")
    for side in ("graph.db-wal", "graph.db-shm"):
        f = GRAPH_DIR / side
        if f.exists() and (side.endswith("-shm") or f.stat().st_size == 0):
            try:
                f.unlink()
            except Exception:
                pass
    lines.append(f"graph dir entries: {sorted(p.name for p in GRAPH_DIR.iterdir())}")

    js_files = sorted(JSPACE_DIR.glob("*.json"))
    js_bytes = sum(f.stat().st_size for f in js_files)
    js_stray = [p.name for p in JSPACE_DIR.iterdir() if not (p.is_file() and p.suffix == ".json")]
    lines.append(f"J-Space folder: {len(js_files)} JSON files, {js_bytes} bytes, stray entries={js_stray}")

    w_files = sorted(p for p in (ROOT / "website").rglob("*") if p.is_file())
    w_bytes = sum(p.stat().st_size for p in w_files)
    lines.append(f"website files: {len(w_files)} files, {w_bytes} bytes")

    evidence = []
    sec_ok = True
    for tag, label, pass_fn in SECTIONS:
        jp = LOGS / f"{tag}.json"
        tp = LOGS / f"{tag}.txt"
        parsed = False
        pass_v = None
        expected_pass = False
        detail = ""
        if jp.exists():
            try:
                d = json.loads(jp.read_text(encoding="utf-8"))
                if "service-check" in tag:
                    parsed = isinstance(d, dict) and "checks" in d and "pass" in d
                    pass_v = d.get("pass")
                    expected_pass = bool(pass_fn(d))
                    ch = d.get("checks") or {}
                    detail = f"direct service check {sum(1 for v in ch.values() if v)}/{len(ch)} PASS"
                else:
                    parsed = "summary" in d
                    s = d.get("summary") or {}
                    if "matrix" in tag:
                        pass_v = s.get("pass")
                    else:
                        pass_v = s.get("all_pass")
                    expected_pass = bool(pass_fn(s))
                    if "pick" in tag:
                        expected_pass = expected_pass and pick_runs_ok(d)
                    if "matrix" in tag:
                        dc = ((d.get("direct") or {}).get("checks") or {})
                        detail = (f"matrix {s.get('passes')}/{s.get('runs')} PASS, {s.get('unique_workspaces')} unique workspaces, "
                                  f"direct checks {sum(1 for v in dc.values() if v)}/{len(dc)}")
                    elif "modes" in tag:
                        detail = (f"Modes B/C/D {s.get('passes')}/{s.get('runs')} PASS, "
                                  f"{s.get('unique_workspaces')} unique workspaces")
                    elif "pick" in tag:
                        rr = d.get("runs") or {}
                        parts = []
                        for service in ("graph", "jspace", "memory"):
                            rows = rr.get(service) or []
                            checks = [(r.get("summary") or {}).get("checks") or {} for r in rows]
                            passed = sum(1 for c in checks if c.get("pass") is True)
                            if service == "jspace":
                                s36 = sum(1 for c in checks if c.get("saved_has_36") is True)
                                fresh = sum(1 for c in checks if c.get("fresh_workspace_id") is True)
                                parts.append(f"J-Space {passed}/{len(rows)} (saved_has_36 {s36}/{len(rows)}, fresh ids {fresh}/{len(rows)})")
                            else:
                                parts.append(f"{service} {passed}/{len(rows)}")
                        detail = "pick " + ", ".join(parts) + " PASS"
            except Exception as e:
                pass_v = f"json error: {e}"
                detail = f"unavailable ({e})"
        ok = bool(jp.exists() and tp.exists() and parsed and expected_pass)
        sec_ok = sec_ok and ok
        evidence.append({"tag": tag, "label": label, "json": jp.exists(), "txt_bytes": tp.stat().st_size if tp.exists() else 0,
                         "json_bytes": jp.stat().st_size if jp.exists() else 0, "recorded_pass": pass_v,
                         "file_and_pass_ok": ok, "detail": detail})
        lines.append(f"evidence {tag}: txt={tp.stat().st_size if tp.exists() else 'missing'}B "
                     f"json={jp.stat().st_size if jp.exists() else 'missing'}B parsed={parsed} recorded_pass={pass_v} "
                     f"ok={ok} detail=({detail})")

    all_path = LOGS / "phase9-run-fix2-all.out"
    all_lines = all_path.read_text(encoding="utf-8", errors="replace").splitlines() if all_path.exists() else []
    all_ok = bool(all_path.exists()
                  and all(k in all_lines for k in ("pick_exit=0", "matrix_exit=0", "modes_exit=0"))
                  and any(ln.startswith("START ") for ln in all_lines)
                  and any(ln.startswith("ALL_DONE ") for ln in all_lines))
    wrapper_marker = "exit=0 (wrapper exit captured in logs/phase9-run-fix2-all.out)"
    run_tags = (("phase9-run-graph-pick-fix2.out", "pick_exit=0"),
                ("phase9-run-jspace-matrix-fix2.out", "matrix_exit=0"),
                ("phase9-run-jspace-modes-fix2.out", "modes_exit=0"))
    runs_ok = all_ok
    runs_ok_count = 0
    for tag, exit_key in run_tags:
        p = LOGS / tag
        txt = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
        nonempty = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        marker_ok = bool(nonempty and nonempty[-1] == wrapper_marker)
        all_line_ok = exit_key in all_lines
        ok = p.exists() and marker_ok and all_ok and all_line_ok
        runs_ok = runs_ok and ok
        runs_ok_count += 1 if ok else 0
        lines.append(f"run log {tag}: exists={p.exists()} wrapper_exit0={marker_ok} all_exit0={all_line_ok} bytes={p.stat().st_size if p.exists() else 0}")
    lines.append(f"run-all log {all_path.name}: exists={all_path.exists()} all_exit0={all_ok}")

    kept = [("phase9-jspace-matrix.json", "pre-fix matrix 11/12 (off_off run 2 FAIL kept)"),
            ("phase9-jspace-modes.json", "pre-fix modes 9/9"),
            ("phase9-graph-pick.json", "pre-fix pick J-Space saved-value 0/3 FAIL kept"),
            ("phase9-graph-pick-attempt1-workspacereuse.json", "pre-fix pick attempt 1 workspace reuse kept"),
            ("phase9-jspace-modes-attempt1-keyerror.json", "pre-fix modes attempt 1 script bug kept"),
            ("phase9-jspace-fix-service-check.json", "first fix pass direct check kept"),
            ("phase9-jspace-matrix-fix.json", "first fix pass matrix 12/12 kept"),
            ("phase9-jspace-modes-fix.json", "first fix pass modes 9/9 kept"),
            ("phase9-graph-pick-fix.json", "first fix pass pick 3/3 kept"),
            ("phase9-clean-stop-jspace-fix-attempt1-parserbug.out", "clean-stop helper parser bug kept"),
            ("phase9-clean-stop-jspace-fix-attempt2-gpudesktop-runlogcheck.out", "fix2 helper run-log/GPU check failure kept"),
            ("phase9-clean-stop-jspace-fix-attempt3-allmarkerbug.out", "fix2 helper ALL_DONE marker bug kept")]
    kept_ok = True
    for name, desc in kept:
        p = LOGS / name
        kept_ok = kept_ok and p.exists()
        lines.append(f"kept history {name}: exists={p.exists()} ({desc})")

    try:
        du = subprocess.run(["du", "-sk", str(ROOT / "backups")], capture_output=True, text=True, timeout=30).stdout.split()[0]
        slot5 = sorted(p.name for p in (ROOT / "backups/slot5").iterdir())
        backup_log = LOGS / "phase9-jspace-fix-backup.txt"
        backup_ok = (ROOT / "backups/slot5/2026-12-20").exists() and backup_log.exists()
        lines.append(f"backups size: {du} KB; slot5={slot5}; backup_log={backup_log.exists()}")
    except Exception as e:
        backup_ok = False
        lines.append(f"backups check error: {e}")

    cfg_ok = False
    tmp_out = LOGS / "phase9-config-check.yaml"
    try:
        r3 = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/phase3_slot_config.py"), "--out", str(tmp_out)],
                            capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        out3 = ((r3.stdout or "") + (r3.stderr or "")).strip().splitlines()
        out3_last = out3[-1] if out3 else ""
        if tmp_out.exists():
            same = sha256(tmp_out) == sha256(ROOT / "config/llama-swap.yaml")
            cfg_ok = same and r3.returncode == 0
            lines.append(f"config check: exit={r3.returncode} generated_equals_final={same} out=({out3_last[:220]})")
            tmp_out.unlink()
        else:
            lines.append(f"config check: exit={r3.returncode} generated file missing")
    except Exception as e:
        lines.append(f"config check error: {e}")
        if tmp_out.exists():
            try:
                tmp_out.unlink()
            except Exception:
                pass

    core_ok = bool(ports_ok and not listen and db_ok and graph_ok and sec_ok and runs_ok and kept_ok
                   and backup_ok and not leftovers and not js_stray and llama_ok and py_ok and cfg_ok and gpu_ok)
    ev_ok_count = sum(1 for e in evidence if e["file_and_pass_ok"])
    ev_count = len(evidence)
    lines.append("Clean stop status: " + ("PASS" if core_ok else "FAIL") +
                 " (core checks: llama tasklist 0/0, python jobs 0, ports 8080-8089 free, no llama/python compute app, "
                 "live memory DB unchanged, live graph DB unchanged, "
                 f"{ev_ok_count}/{ev_count} final fix2 evidence files present and pass, "
                 f"{runs_ok_count}/{len(run_tags)} run logs wrapper exit 0 + run-all exit 0, kept history present, backup slot5 present, "
                 "no temp copies, generated config equals final)")
    if ev_ok_count == ev_count and runs_ok_count == len(run_tags):
        lines.append("Final fix2 retest result: " + "; ".join(e["detail"] or e["label"] for e in evidence)
                     + "; all fix2 evidence files and run logs pass; earlier pre-fix and first-fix logs kept unchanged.")
    else:
        lines.append("Final fix2 retest result: NOT ALL PASS; "
                     + "; ".join(f"{e['tag']} ok={e['file_and_pass_ok']} ({e['detail']})" for e in evidence))
    lines.append("Changed in this pass: scripts/jspace_service.py (always-fresh jspace_open + neutral jspace_write_step schema "
                 "with no test numbers; audit replaced the first fix pass example); scripts/phase9_jspace.py and "
                 "scripts/phase9_graph.py (prefix option + fresh-workspace checks + fix2 temp tags); new scripts/phase9_jspace_fix_backup.py, "
                 "phase9_jspace_fix_check.py, phase9_clean_stop_jspace_fix.py; config/jspace.json and final config unchanged.")
    lines.append("Left for Part 3: Modes A-D budgets on a quiet desktop, website live tests (quiet-desktop modes with website, live plan and "
                 "browser checks on the tabbed UI, website chats in Modes B/C/D), optional graph extras, then the Phase 9 Part 3 audit and final doc pass.")

    with open(OUT, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
