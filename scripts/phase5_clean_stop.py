#!/usr/bin/env python3
"""Phase 5 clean-stop check: no llama/memory processes, ports 8080-8086 free, GPU idle,
memory DB on E:, vault/backups state. Writes logs/phase5-clean-stop.txt."""
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p
import phase3_common as c

OUT = p.LOGS / "phase5-clean-stop.txt"


def main():
    lines = []
    t0 = time.perf_counter()
    # stop anything from the memory service or llama-swap if present
    st, _b, _e = p.http_request("POST", p.SERVICE_URL + "/admin/shutdown", {}, timeout=5)
    if st == 200:
        time.sleep(0.6)
    c.kill_all()
    time.sleep(1.0)
    lines.append(f"=== Phase 5 clean stop check {p.now()} ===")
    lines.append(f"service shutdown response HTTP status before stop: {st}")
    counts = {"llama-swap.exe": c.swap_count(), "llama-server.exe": c.llama_server_count()}
    lines.append(f"process counts: llama_swap={counts['llama-swap.exe']} llama_server={counts['llama-server.exe']}")
    try:
        tl = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=20).stdout
        for name in ("llama-server.exe", "llama-swap.exe"):
            hits = [ln for ln in tl.splitlines() if name.lower() in ln.lower()]
            lines.append(f"tasklist {name}: {len(hits)} line(s)")
    except Exception as e:
        lines.append(f"tasklist error: {e}")
    try:
        ns = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=20).stdout
        listen = {}
        for line in ns.splitlines():
            m = re.match(r"\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)", line)
            if m and int(m.group(1)) in (8080, 8081, 8082, 8083, 8084, 8085, 8086):
                listen[m.group(1)] = m.group(2)
        lines.append(f"ports 8080-8086 listening: {json.dumps(listen)}")
    except Exception as e:
        lines.append(f"netstat error: {e}")
    try:
        apps = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
                              capture_output=True, text=True, timeout=20).stdout.strip()
        lines.append(f"nvidia-smi compute apps: {apps if apps else '(none)'}")
    except Exception as e:
        lines.append(f"nvidia-smi compute apps error: {e}")
    lines.append(f"gpu: {json.dumps(p.gpu_mem())}")
    lines.append(f"ram: {json.dumps(p.ram_status())}")
    # memory data
    mem = p.MEMORY_DIR
    files = sorted([(f.name, f.stat().st_size) for f in mem.glob("*")]) if mem.exists() else []
    lines.append(f"memory dir {mem}: {files}")
    dbp = mem / "memory.db"
    if dbp.exists():
        conn = sqlite3.connect(str(dbp))
        counts_t = {}
        for t in ("raw", "episodes", "facts", "chunks", "entities", "summaries", "graph_nodes", "graph_edges", "searches"):
            counts_t[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        conn.close()
        lines.append(f"memory db {dbp}: {dbp.stat().st_size} bytes; counts={json.dumps(counts_t)}")
    # disk
    try:
        df = subprocess.run(["df", "-h", "/e", "/f"], capture_output=True, text=True, timeout=20).stdout.strip().splitlines()
        for ln in df:
            lines.append("disk: " + " ".join(ln.split()))
    except Exception as e:
        lines.append(f"df error: {e}")
    # router lines for rules 3 and 6
    try:
        dec = Path(p.LOGS / "router-decisions.jsonl").read_text(encoding="utf-8").splitlines()
        picks = []
        for ln in dec:
            try:
                d = json.loads(ln)
            except Exception:
                continue
            if d.get("tag") in ("r03", "x02") and d.get("address"):
                picks.append({"tag": d.get("tag"), "rule": d.get("rule"), "mode": d.get("mode"),
                              "address": d.get("address"), "available": d.get("available"),
                              "targets": d.get("targets"), "time": d.get("time")})
        lines.append(f"router rules 3/6 decisions: {json.dumps(picks)}")
    except Exception as e:
        lines.append(f"router log error: {e}")
    # config + generator
    try:
        gen = json.loads((p.LOGS / "phase5-config-gen.txt").read_text(encoding="utf-8").strip().splitlines()[-1])
        lines.append(f"config gen: valid_exit={gen.get('validate_exit')} out={gen.get('validate_out')} models={gen.get('memory', {}).get('models', {})}")
    except Exception as e:
        lines.append(f"config gen read error: {e}")
    # backups size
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
