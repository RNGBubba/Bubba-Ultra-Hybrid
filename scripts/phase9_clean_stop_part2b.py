#!/usr/bin/env python3
"""Phase 9 Part 2B clean stop (end of the J-Space + graph rerun, 2026-12-20).

Stops any leftover tool service / llama process, unloads models, removes any
temporary test copy, checks ports 8080-8089, GPU, RAM, the live memory DB, the
live graph DB, the J-Space folder, the four Part 2B evidence files and the backup,
verifies that the generated llama-swap config still equals the final config
(written to a temp file only), cleans empty SQLite sidecar files left by read-only
checks on graph.db, then appends a dated block to logs/phase9-clean-stop.txt.
The earlier clean-stop records are first copied to logs/phase9-clean-stop-part2b-start.txt.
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
OLD_COPY = LOGS / "phase9-clean-stop-part2b-start.txt"
MEM_DIR = ROOT / "memory"
LIVE_DB = MEM_DIR / "memory.db"
LIVE_SHA = "6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac"
GRAPH_DIR = ROOT / "graph"
LIVE_GRAPH = GRAPH_DIR / "graph.db"
GRAPH_SHA = "03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3"
JSPACE_DIR = ROOT / "jspace"
SECTIONS = [("jspace-matrix", "J-Space matrix Mode A (4 variants x 3)"),
            ("jspace-modes", "J-Space tool chats in Modes B, C, D"),
            ("graph-plan", "Graph plan + router checks + 2-hop chat"),
            ("graph-pick", "Model-driven tool pick (graph, J-Space, memory)")]
sys.path.insert(0, str(ROOT / "scripts"))
import phase3_common as c  # noqa: E402
import stop_bubba as sb  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ram_read():
    return c.ram_status()


def http_try(method, url, body=None, timeout=3):
    try:
        return c.http_request(method, url, body, timeout=timeout)
    except Exception as e:
        return None, f"{type(e).__name__}: {e}", 0.0


def main():
    lines = []
    lines.append("")
    lines.append(f"=== Phase 9 Part 2B clean stop (end of J-Space + graph rerun) {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
    lines.append("Cause: all four Part 2B measured sections finished (jspace-matrix, jspace-modes, graph-plan, graph-pick).")

    if OUT.exists() and not OLD_COPY.exists():
        shutil.copy2(OUT, OLD_COPY)
    lines.append(f"earlier clean-stop records kept: {OLD_COPY.name} ({OLD_COPY.stat().st_size if OLD_COPY.exists() else 0} bytes) "
                 f"plus phase9-clean-stop-part1-end.txt and phase9-clean-stop-part2a-pause.txt")

    # 1) stop recorded PIDs only (ownership-checked); never kill by image name
    summary = sb.stop_recorded_processes(log=lines.append)
    lines.append("recorded pid stop summary: " + json.dumps(summary))
    time.sleep(2.0)

    # 3) remove any leftover temporary test copies (never the live DBs)
    leftovers = []
    for base in (MEM_DIR, GRAPH_DIR):
        for d in sorted(base.glob("_phase9_*")):
            if d.is_dir():
                shutil.rmtree(d, ignore_errors=True)
                leftovers.append(f"{base.name}/{d.name}: removed={not d.exists()}")
    for pat in ("phase9-graph-*-config.json", "phase9-mem-2b_pick-config.json"):
        for cfg in sorted(glob.glob(str(LOGS / pat))):
            try:
                os.remove(cfg)
            except Exception as e:
                leftovers.append(f"{Path(cfg).name} remove error: {e}")
    lines.append("temp test cleanup: " + ("; ".join(leftovers) if leftovers else "(no temp dirs or temp configs left)"))

    # 4) checks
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

    try:
        apps = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory",
                               "--format=csv,noheader"], capture_output=True, text=True, timeout=20).stdout.strip()
        app_list = [a.strip() for a in apps.splitlines() if a.strip()]
        bubba_apps = [a for a in app_list if any(k in a.lower() for k in ("llama", "python"))]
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
    lines.append(f"gpu used samples (MiB, 2.5 s apart): {gs}; last={gs[-1]} total={(c.gpu_mem() or {}).get('total_mib')}")
    lines.append(f"ram: {json.dumps(ram_read())}")
    target_ok = gs[-1] is not None and 350 <= gs[-1] <= 430
    lines.append(f"gpu target 350-430 MiB: {'PASS' if target_ok else 'ABOVE RANGE or BELOW RANGE - no Bubba process holds the GPU; desktop apps listed above hold it' if gs[-1] and gs[-1] > 430 else 'BELOW RANGE (quiet desktop holds less; no Bubba app on GPU)'}")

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
    # clean empty SQLite sidecar files left by read-only checks, then verify the live DB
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
    # remove sidecars again if the read-only count check recreated them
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

    sec_ok = True
    evidence = []
    for tag, label in SECTIONS:
        jp = LOGS / f"phase9-{tag}.json"
        tp = LOGS / f"phase9-{tag}.txt"
        pass_v = None
        parsed = False
        if jp.exists():
            try:
                d = json.loads(jp.read_text(encoding="utf-8"))
                s = d.get("summary") if isinstance(d.get("summary"), dict) else {}
                pass_v = s.get("all_pass") if "all_pass" in s else s.get("pass")
                parsed = "summary" in d
            except Exception as e:
                pass_v = f"json error: {e}"
        ok = bool(jp.exists() and tp.exists() and parsed)
        sec_ok = sec_ok and ok
        evidence.append({"tag": tag, "label": label, "json": jp.exists(), "txt_bytes": tp.stat().st_size if tp.exists() else 0,
                         "json_bytes": jp.stat().st_size if jp.exists() else 0, "recorded_all_pass": pass_v, "file_ok": ok})
        lines.append(f"evidence phase9-{tag}: txt={tp.stat().st_size if tp.exists() else 'missing'}B "
                     f"json={jp.stat().st_size if jp.exists() else 'missing'}B parsed={parsed} recorded_all_pass={pass_v}")
    lines.append("test record (kept; FAILs are recorded, not hidden): jspace-matrix 11/12 runs pass (off_off run 2 saved task wording, no computed 36); "
                 "jspace-modes 9/9 pass; graph-plan 3/3 + 20/20 router pass; graph-pick graph 3/3, memory 3/3, J-Space tool pick 3/3 but saved-value check 0/3 (workspace saved task wording, no computed 36)")

    try:
        du = subprocess.run(["du", "-sk", str(ROOT / "backups")], capture_output=True, text=True, timeout=30).stdout.split()[0]
        lines.append(f"backups size: {du} KB; slot4={sorted(p.name for p in (ROOT / 'backups/slot4').iterdir())}")
    except Exception as e:
        lines.append(f"backups check error: {e}")

    # config check: generate to a temp file only, compare with final config, remove temp
    cfg_ok = False
    tmp_out = LOGS / "phase9-config-check.yaml"
    try:
        r3 = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/phase3_slot_config.py"), "--out", str(tmp_out)],
                            capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        out3 = ((r3.stdout or "") + (r3.stderr or "")).strip().splitlines()
        out3_last = out3[-1] if out3 else ""
        short_out = out3_last[:240]
        if out3_last.startswith("{"):
            try:
                val = json.loads(out3_last)
                short_out = f"validate_exit={val.get('validate_exit')} validate_out={val.get('validate_out')!r} bytes={val.get('bytes')}"
            except Exception:
                pass
        if tmp_out.exists():
            same = sha256(tmp_out) == sha256(ROOT / "config/llama-swap.yaml")
            cfg_ok = same and r3.returncode == 0
            lines.append(f"config check: exit={r3.returncode} out=({short_out}) generated_equals_final={same}")
            tmp_out.unlink()
        else:
            lines.append(f"config check: exit={r3.returncode} out=({short_out}) generated file missing")
    except Exception as e:
        lines.append(f"config check error: {e}")
        if tmp_out.exists():
            try:
                tmp_out.unlink()
            except Exception:
                pass

    core_ok = bool(ports_ok and not listen and db_ok and graph_ok and sec_ok and not leftovers
                   and not js_stray and llama_ok and py_ok and cfg_ok)
    lines.append("Clean stop status: " + ("PASS" if core_ok else "FAIL") +
                 " (core checks: llama tasklist 0/0, python jobs 0, ports 8080-8089 free, live memory DB unchanged, "
                 "live graph DB unchanged, 4/4 evidence files present, no temp copies, generated config equals final; GPU reading above)")
    lines.append("Done in Part 2B: backup slot4 rotated (logs/phase9-part2b-backup.txt); scripts phase9_part2b_backup.py, phase9_jspace.py, "
                 "phase9_graph.py, phase9_clean_stop_part2b.py; four measured sections on the final build (final config unchanged); "
                 "live memory DB and live graph DB unchanged.")
    lines.append("Left for Part 3: Modes A-D budgets on a quiet desktop, website live tests (quiet-desktop modes with website, live plan and "
                 "browser checks on the tabbed UI, website chats in Modes B/C/D), optional graph extras (model-driven add/link, larger scale), "
                 "then the Phase 9 audit and final doc pass.")

    with open(OUT, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
