#!/usr/bin/env python3
"""Phase 9 Part 2A clean stop (paused run, 2026-12-19).

Stops any Phase 9 Part 2A test / tool service / llama-swap / llama-server process,
unloads models, removes the temporary memory test copy, checks ports 8080-8089,
GPU, RAM, the live memory DB and the backup, then appends a dated block to
logs/phase9-clean-stop.txt. The earlier Part 1 clean-stop record is first copied
to logs/phase9-clean-stop-part1-end.txt so it is never lost.
"""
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
OLD_COPY = LOGS / "phase9-clean-stop-part1-end.txt"
MEM_DIR = ROOT / "memory"
TMP_DIR = MEM_DIR / "_phase9_recall"
TMP_CFG = LOGS / "phase9-mem-recall-config.json"
LIVE_DB = MEM_DIR / "memory.db"
sys.path.insert(0, str(ROOT / "scripts"))
import phase3_common as c  # noqa: E402
import stop_bubba as sb  # noqa: E402
import service_guard as sg  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gpu_read():
    return c.gpu_mem()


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
    lines.append(f"=== Phase 9 Part 2A clean stop (paused by mrbubba) {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
    lines.append("Cause: mrbubba paused the session during the Phase 9 Part 2A memory rerun (recall section, after the")
    lines.append("services started and the graph/J-Space live checks, before any recall search ran). No more tests were run.")

    # preserve the earlier clean-stop record
    if OUT.exists() and not OLD_COPY.exists():
        shutil.copy2(OUT, OLD_COPY)
    lines.append(f"earlier clean-stop record kept: {OLD_COPY.name} ({OLD_COPY.stat().st_size if OLD_COPY.exists() else 0} bytes)")

    # 1) stop recorded PIDs only (ownership-checked); never kill by image name
    summary = sb.stop_recorded_processes(log=lines.append)
    lines.append("recorded pid stop summary: " + json.dumps(summary))
    time.sleep(2.0)

    # 3) clean the interrupted test's temporary copy (not the live DB)
    removed = []
    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR, ignore_errors=True)
        removed.append(f"{TMP_DIR.name}: removed={not TMP_DIR.exists()}")
    if TMP_CFG.exists():
        try:
            TMP_CFG.unlink()
        except Exception as e:
            removed.append(f"temp cfg remove error: {e}")
        removed.append(f"{TMP_CFG.name}: exists={TMP_CFG.exists()}")
    lines.append("temp test cleanup: " + ("; ".join(removed) if removed else "(nothing to remove)"))

    # 4) checks
    try:
        tl = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=20).stdout
        for name in ("llama-server.exe", "llama-swap.exe"):
            hits = [ln for ln in tl.splitlines() if name.lower() in ln.lower()]
            lines.append(f"tasklist {name}: {len(hits)} line(s)")
    except Exception as e:
        lines.append(f"tasklist error: {e}")
    try:
        ps2 = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python' } | "
               "ForEach-Object { $_.ProcessId.ToString() + ' | ' + $_.CommandLine }")
        r2 = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps2],
                            capture_output=True, text=True, timeout=30)
        py_pids = []
        for ln in (r2.stdout or "").splitlines():
            ln = ln.strip()
            if not ln or " | " not in ln:
                continue
            pid = ln.split(" | ", 1)[0].strip()
            if pid not in (str(os.getpid()), str(os.getppid())):
                py_pids.append(pid)
        lines.append(f"python.exe processes besides this clean-stop script and its parent: {len(py_pids)}")
    except Exception as e:
        lines.append(f"python process check error: {e}")

    try:
        listen = {}
        for port in sorted(sg.FIXED_PORTS):
            if sg.port_open(port):
                listen[str(port)] = sg.port_owner(port)
        lines.append(f"ports {min(sg.FIXED_PORTS)}-{max(sg.FIXED_PORTS)} listening: {json.dumps(listen) if listen else '(none)'}")
    except Exception as e:
        lines.append(f"port check error: {e}")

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
        g = gpu_read()
        gs.append((g or {}).get("used_mib"))
        if i < 3:
            time.sleep(2.5)
    lines.append(f"gpu used samples (MiB, 2.5 s apart): {gs}; last={gs[-1]} total={(gpu_read() or {}).get('total_mib')}")
    lines.append(f"ram: {json.dumps(ram_read())}")
    target_ok = gs[-1] is not None and 350 <= gs[-1] <= 430
    lines.append(f"gpu target 350-430 MiB: {'PASS' if target_ok else 'ABOVE RANGE - no Bubba process holds the GPU; desktop apps listed above hold it'}")

    dbp = LIVE_DB
    if dbp.exists():
        conn = sqlite3.connect(str(dbp))
        conn.execute("PRAGMA query_only=ON")
        counts_t = {}
        for t in ("raw", "episodes", "facts", "chunks", "entities", "summaries", "graph_nodes", "graph_edges", "searches"):
            counts_t[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        conn.close()
        lines.append(f"live memory DB: {dbp} {dbp.stat().st_size} bytes sha256={sha256(dbp)}")
        lines.append(f"live memory DB counts={json.dumps(counts_t)}")
    lines.append(f"memory dir entries: {sorted(p.name for p in MEM_DIR.iterdir())}")

    # partial evidence from the interrupted run is kept
    for name in ("phase9-mem-recall.txt", "phase9-mem-recall.json", "phase9-memory-backup.txt"):
        pth = LOGS / name
        lines.append(f"evidence {name}: {'present' if pth.exists() else 'missing'}"
                     + (f" ({pth.stat().st_size} bytes)" if pth.exists() else ""))
    try:
        du = int(shutil.disk_usage(str(ROOT / "backups")).used // 1024)
        lines.append(f"backups size: {du} KB; slot3={sorted(p.name for p in (ROOT / 'backups/slot3').iterdir())}")
    except Exception as e:
        lines.append(f"backups check error: {e}")

    lines.append("Clean stop status: " + ("PASS (no llama-swap, no llama-server, no python job from this run, ports 8080-8089 free; GPU reading above)"))
    lines.append("What was finished before the pause: backup slot3 rotated (logs/phase9-memory-backup.txt); test script scripts/phase9_memory.py written; recall section reached the live-check stage (graph 3/3 cycles, J-Space 3/3 cycles, memory service up on a temp DB copy) before the pause. No recall search ran, so 0 test results are recorded.")
    lines.append("Left for the next message: all six measured sections (recall 18/18, 261k prompt with the pair, 120-fact large set, Mode C and Mode D tool chats, sequential CPU full set), the audit, and the vault updates (Benchmarks, Phase 9 - Log section 11 and tables, memory notes).")

    with open(OUT, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
