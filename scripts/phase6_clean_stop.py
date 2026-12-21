#!/usr/bin/env python3
"""Phase 6 clean-stop check: no llama/J-Space/memory processes, ports 8080-8087 free,
GPU idle, J-Space files on E:, memory DB unchanged, config valid, backups state.
Writes logs/phase6-clean-stop.txt.
"""
import json
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase6_common as p

OUT = p.LOGS / "phase6-clean-stop.txt"


def main():
    lines = []
    t0 = time.perf_counter()
    js_st, js_body, _e = p.http_request("POST", p.SERVICE_URL + "/admin/shutdown", {}, timeout=5)
    if js_st == 200:
        time.sleep(0.6)
    mem_st, mem_body, _e = p.http_request("POST", p.MEMORY_URL + "/admin/shutdown", {}, timeout=5)
    if mem_st == 200:
        time.sleep(0.6)
    try:
        if p.c.health_ok(8080, 0.5):
            p.c.unload_all()
    except Exception:
        pass
    p.c.kill_all()
    time.sleep(1.2)
    lines.append(f"=== Phase 6 clean stop check {p.now()} ===")
    lines.append(f"J-Space shutdown status before stop: {js_st}; memory shutdown status before stop: {mem_st}")
    counts = {"llama-swap.exe": p.c.swap_count(), "llama-server.exe": p.c.llama_server_count()}
    lines.append(f"process counts: llama_swap={counts['llama-swap.exe']} llama_server={counts['llama-server.exe']}")
    try:
        tl = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=20).stdout
        for name in ("llama-server.exe", "llama-swap.exe", "python.exe"):
            hits = [ln for ln in tl.splitlines() if name.lower() in ln.lower()]
            lines.append(f"tasklist {name}: {len(hits)} line(s)")
    except Exception as e:
        lines.append(f"tasklist error: {e}")
    try:
        ns = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=20).stdout
        listen = {}
        for line in ns.splitlines():
            m = re.match(r"\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)", line)
            if m and int(m.group(1)) in (8080, 8081, 8082, 8083, 8084, 8085, 8086, 8087):
                listen[m.group(1)] = m.group(2)
        lines.append(f"ports 8080-8087 listening: {json.dumps(listen)}")
    except Exception as e:
        lines.append(f"netstat error: {e}")
    try:
        apps = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=20).stdout.strip()
        lines.append(f"nvidia-smi compute apps: {apps if apps else '(none)'}")
    except Exception as e:
        lines.append(f"nvidia-smi compute apps error: {e}")
    lines.append(f"gpu: {json.dumps(p.gpu_mem())}")
    lines.append(f"ram: {json.dumps(p.ram_status())}")

    # J-Space data
    jdir = p.JSPACE_DIR
    files = sorted(jdir.glob("*.json")) if jdir.exists() else []
    total_bytes = sum(f.stat().st_size for f in files)
    lines.append(f"jspace dir {jdir}: {len(files)} workspace file(s), {total_bytes} bytes")
    lines.append("jspace newest: " + json.dumps(
        [{"name": f.name, "bytes": f.stat().st_size} for f in
         sorted(files, key=lambda x: x.stat().st_mtime, reverse=True)[:5]]))
    lines.append("jspace names: " + json.dumps([f.name for f in files]))
    stray = [str(x) for x in jdir.iterdir() if x.is_file() and x.suffix not in (".json",)] if jdir.exists() else []
    lines.append(f"jspace stray non-json files: {json.dumps(stray)}")

    # Memory data (read only)
    mem = p.ROOT / "memory"
    mem_files = sorted([(f.name, f.stat().st_size) for f in mem.glob("*")]) if mem.exists() else []
    lines.append(f"memory dir {mem}: {mem_files}")
    dbp = mem / "memory.db"
    if dbp.exists():
        conn = sqlite3.connect(str(dbp))
        counts_t = {}
        for t in ("raw", "episodes", "facts", "chunks", "entities", "summaries",
                  "graph_nodes", "graph_edges", "searches"):
            counts_t[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        conn.close()
        lines.append(f"memory db {dbp}: {dbp.stat().st_size} bytes; counts={json.dumps(counts_t)}")

    # Disk
    try:
        df = subprocess.run(["df", "-h", "/e", "/f"], capture_output=True, text=True, timeout=20).stdout.strip().splitlines()
        for ln in df:
            lines.append("disk: " + " ".join(ln.split()))
    except Exception as e:
        lines.append(f"df error: {e}")

    # Router decisions (Phase 6)
    try:
        dec = Path(p.LOGS / "router-decisions.jsonl").read_text(encoding="utf-8").splitlines()
        picks = []
        for ln in dec:
            try:
                d = json.loads(ln)
            except Exception:
                continue
            if d.get("tag") in ("r03", "p6-jspace"):
                picks.append({"tag": d.get("tag"), "time": d.get("time"), "rule": d.get("rule"),
                              "mode": d.get("mode"), "address": d.get("address"),
                              "available": d.get("available"), "targets": d.get("targets"),
                              "memory_service": (d.get("memory_service") or {}).get("address"),
                              "jspace_service": (d.get("jspace_service") or {}).get("address")})
        lines.append(f"router r03/p6-jspace decisions (last 6): {json.dumps(picks[-6:])}")
    except Exception as e:
        lines.append(f"router log error: {e}")

    # Config generator output
    try:
        rows = (p.LOGS / "phase6-config-gen.txt").read_text(encoding="utf-8").strip().splitlines()
        gen = None
        for ln in reversed(rows):
            if ln.strip().startswith("{"):
                gen = json.loads(ln)
                break
        if gen:
            lines.append(f"config gen: valid_exit={gen.get('validate_exit')} out={gen.get('validate_out')} "
                         f"jspace={json.dumps(gen.get('jspace'))}")
    except Exception as e:
        lines.append(f"config gen read error: {e}")

    # Configured files exist
    for path in (p.ROOT / "config/jspace.json", p.ROOT / "scripts/jspace_service.py",
                 p.ROOT / "config/llama-swap.yaml", p.ROOT / "logs/phase6-config-gen.txt",
                 p.ROOT / "logs/phase6-smoke.txt", p.ROOT / "logs/phase6-matrix.txt",
                 p.ROOT / "logs/phase6-recall.txt", p.ROOT / "logs/phase6-modes.txt"):
        lines.append(f"file {path}: exists={path.exists()} bytes={path.stat().st_size if path.exists() else None}")

    # Backups
    try:
        du = subprocess.run(["du", "-sk", "backups"], cwd=str(p.ROOT), capture_output=True, text=True, timeout=30).stdout.strip()
        lines.append(f"backups size: {du}")
        for slot in ("main", "slot1", "slot2", "slot3", "slot4", "slot5"):
            d = p.ROOT / "backups" / slot
            if d.exists():
                sz = subprocess.run(["du", "-sk", str(d)], capture_output=True, text=True, timeout=30).stdout.split()[0]
                lines.append(f"  backups/{slot}: {sz} KB")
    except Exception as e:
        lines.append(f"du error: {e}")

    lines.append(f"elapsed: {round(time.perf_counter() - t0, 2)} s")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
