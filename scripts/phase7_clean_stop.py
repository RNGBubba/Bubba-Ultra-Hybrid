#!/usr/bin/env python3
"""Phase 7 clean-stop check: no llama/graph/J-Space/memory processes, ports
8080-8088 free, GPU idle, graph DB on E:, J-Space files, memory DB unchanged,
config valid, router decisions present, backups state. Writes logs/phase7-clean-stop.txt.
"""
import json
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase7_common as p

OUT = p.LOGS / "phase7-clean-stop.txt"


def main():
    lines = []
    t0 = time.perf_counter()
    for name, url in (("graph", p.SERVICE_URL), ("jspace", p.JSPACE_URL), ("memory", p.MEMORY_URL)):
        st, body, _e = p.http_request("POST", url + "/admin/shutdown", {}, timeout=5)
        if st == 200:
            time.sleep(0.5)
        lines.append(f"{name} shutdown probe: status={st} body={json.dumps(body)[:200]}")
    try:
        if p.c.health_ok(8080, 0.5):
            p.c.unload_all()
    except Exception:
        pass
    p.c.kill_all()
    time.sleep(1.2)
    lines.append(f"=== Phase 7 clean stop check {p.now()} ===")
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
            if m and int(m.group(1)) in tuple(range(8080, 8089)):
                listen[m.group(1)] = m.group(2)
        lines.append(f"ports 8080-8088 listening: {json.dumps(listen)}")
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

    # Graph data (read only)
    gdir = p.GRAPH_DIR
    gfiles = sorted([(f.name, f.stat().st_size) for f in gdir.glob("*")]) if gdir.exists() else []
    lines.append(f"graph dir {gdir}: {gfiles}")
    dbp = gdir / "graph.db"
    if dbp.exists():
        conn = sqlite3.connect(str(dbp))
        gcounts = {}
        for t in ("notes", "links", "searches"):
            gcounts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        lines.append("graph notes: " + json.dumps(
            [{"id": r[0], "title": r[1]} for r in conn.execute("SELECT id, title FROM notes ORDER BY id").fetchall()]))
        lines.append("graph links: " + json.dumps(
            [{"src": r[0], "relation": r[1], "dst": r[2]} for r in
             conn.execute("SELECT src, relation, dst FROM links ORDER BY id").fetchall()]))
        conn.close()
        lines.append(f"graph db {dbp}: {dbp.stat().st_size} bytes; counts={json.dumps(gcounts)}")

    # J-Space data
    jdir = p.JSPACE_DIR
    jfiles = sorted(jdir.glob("*.json")) if jdir.exists() else []
    jbytes = sum(f.stat().st_size for f in jfiles)
    lines.append(f"jspace dir {jdir}: {len(jfiles)} workspace file(s), {jbytes} bytes")
    stray = [str(x) for x in jdir.iterdir() if x.is_file() and x.suffix not in (".json",)] if jdir.exists() else []
    lines.append(f"jspace stray non-json files: {json.dumps(stray)}")

    # Memory data (read only)
    mem = p.ROOT / "memory"
    mem_files = sorted([(f.name, f.stat().st_size) for f in mem.glob("*")]) if mem.exists() else []
    lines.append(f"memory dir {mem}: {mem_files}")
    mdb = mem / "memory.db"
    if mdb.exists():
        conn = sqlite3.connect(str(mdb))
        mcounts = {}
        for t in ("raw", "episodes", "facts", "chunks", "entities", "summaries",
                  "graph_nodes", "graph_edges", "searches"):
            mcounts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        conn.close()
        lines.append(f"memory db {mdb}: {mdb.stat().st_size} bytes; counts={json.dumps(mcounts)}")

    # Disk
    try:
        df = subprocess.run(["df", "-h", "/e", "/f"], capture_output=True, text=True, timeout=20).stdout.strip().splitlines()
        for ln in df:
            lines.append("disk: " + " ".join(ln.split()))
    except Exception as e:
        lines.append(f"df error: {e}")

    # Router decisions (Phase 7)
    try:
        dec = Path(p.LOGS / "router-decisions.jsonl").read_text(encoding="utf-8").splitlines()
        picks = []
        for ln in dec:
            try:
                d = json.loads(ln)
            except Exception:
                continue
            if d.get("tag") in ("r03", "p6-jspace", "p7-graph", "p7-precedence-memory-graph",
                                "p7-precedence-jspace-graph", "p7-precedence-all-three"):
                picks.append({"tag": d.get("tag"), "time": d.get("time"), "rule": d.get("rule"),
                              "mode": d.get("mode"), "address": d.get("address"),
                              "available": d.get("available"),
                              "graph_service": (d.get("graph_service") or {}).get("address"),
                              "graph_available": (d.get("graph_service") or {}).get("available")})
        lines.append(f"router decisions total lines={len(dec)}; Phase 7 picks (last 12): {json.dumps(picks[-12:])}")
    except Exception as e:
        lines.append(f"router log error: {e}")

    # Config generator output
    try:
        rows = (p.LOGS / "phase7-config-gen.txt").read_text(encoding="utf-8").strip().splitlines()
        gen = None
        for ln in reversed(rows):
            if ln.strip().startswith("{"):
                gen = json.loads(ln)
                break
        if gen:
            lines.append(f"config gen: valid_exit={gen.get('validate_exit')} out={gen.get('validate_out')} "
                         f"graph={json.dumps(gen.get('graph'))} jspace={json.dumps(gen.get('jspace'))}")
    except Exception as e:
        lines.append(f"config gen read error: {e}")

    # Evidence files
    for path in (p.ROOT / "config/graph.json", p.ROOT / "scripts/graph_service.py",
                 p.ROOT / "config/llama-swap.yaml", p.ROOT / "logs/phase7-config-gen.txt",
                 p.ROOT / "logs/phase7-smoke.txt", p.ROOT / "logs/phase7-plan.txt",
                 p.ROOT / "logs/phase7-router.txt", p.ROOT / "logs/phase7-recall.txt",
                 p.ROOT / "logs/phase7-modes.txt", p.ROOT / "logs/phase7-backup.txt"):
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
