#!/usr/bin/env python3
"""Phase 8 clean-stop check: no llama/website/service processes, ports 8080-8089
free, GPU idle, website files inside the install root, graph DB counts, J-Space
files, memory DB hash, config valid, backups state. Writes logs/phase8-clean-stop.txt.

Stops only processes recorded in logs/bubba-pids.json and memory-children.json
(ownership-checked); never kills by image name. Reads the databases read-only.
llama-swap stdout/stderr is redirected to logs/bubba-llama-swap.stdout.log by
Start-Bubba.cmd, scripts/start_bubba.py and phase3_common.Swap.
"""
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import phase8_common as p  # noqa: E402
import service_guard as sg  # noqa: E402
import stop_bubba as sb  # noqa: E402

OUT = p.LOGS / "phase8-clean-stop.txt"
LLAMA_SWAP_LOG = bp.LOGS / "bubba-llama-swap.stdout.log"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_bytes(path):
    total = 0
    root = Path(path)
    if not root.exists():
        return 0
    for p in root.rglob("*"):
        try:
            if p.is_file():
                total += p.stat().st_size
        except OSError:
            pass
    return total


def main():
    lines = []
    t0 = time.perf_counter()
    lines.append(f"=== Phase 8 clean stop check {p.now()} ===")
    try:
        if sg.swap_healthy(sg.PORTS["llama_swap"], 0.5):
            p.c.unload_all()
    except Exception:
        pass
    summary = sb.stop_recorded_processes(log=lines.append)
    lines.append("recorded pid stop summary: " + json.dumps(summary))
    time.sleep(1.2)
    lines.append(f"process counts: llama_swap={p.c.swap_count()} llama_server={p.c.llama_server_count()}")
    try:
        tl = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=20).stdout
        for name in ("llama-server.exe", "llama-swap.exe", "python.exe"):
            hits = [ln for ln in tl.splitlines() if name.lower() in ln.lower()]
            lines.append(f"tasklist {name}: {len(hits)} line(s)")
    except Exception as e:
        lines.append(f"tasklist error: {e}")
    try:
        listen = {}
        for port in range(8080, 8090):
            if sg.port_open(port):
                listen[str(port)] = sg.port_owner(port)
        lines.append(f"ports 8080-8089 listening: {json.dumps(listen)}")
    except Exception as e:
        lines.append(f"port check error: {e}")
    try:
        apps = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=20).stdout.strip()
        lines.append(f"nvidia-smi compute apps: {apps if apps else '(none)'}")
    except Exception as e:
        lines.append(f"nvidia-smi compute apps error: {e}")
    lines.append(f"gpu: {json.dumps(p.gpu_mem())}")
    lines.append(f"ram: {json.dumps(p.ram_status())}")

    # Website files and data
    wfiles = p.website_files()
    lines.append(f"website dir {p.WEBSITE_DIR}: {json.dumps(wfiles)}")
    wbytes = sum(f["bytes"] for f in wfiles)
    all_inside = all(bp.is_inside(f["path"], p.ROOT) for f in wfiles)
    lines.append(f"website files total bytes={wbytes}; all_inside_root={all_inside}")
    ddir = p.WEBSITE_DATA
    dfiles = sorted([f.name for f in ddir.glob("*")]) if ddir.exists() else []
    lines.append(f"website data dir {ddir}: exists={ddir.exists()} files={json.dumps(dfiles)}")
    for lf in ("phase8-website-service.log", "phase8-website-requests.jsonl"):
        fp = bp.LOGS / lf
        lines.append(f"log {fp}: exists={fp.exists()} bytes={fp.stat().st_size if fp.exists() else None}")
    lines.append(f"llama-swap log {LLAMA_SWAP_LOG}: exists={LLAMA_SWAP_LOG.exists()} "
                 f"bytes={LLAMA_SWAP_LOG.stat().st_size if LLAMA_SWAP_LOG.exists() else None} "
                 "(stdout/stderr redirect)")

    # Graph data (read only)
    gdir = bp.GRAPH
    gfiles = sorted([(f.name, f.stat().st_size) for f in gdir.glob("*")]) if gdir.exists() else []
    lines.append(f"graph dir {gdir}: {gfiles}")
    dbp = gdir / "graph.db"
    if dbp.exists():
        # mode=ro&immutable=1: read-only copy form used by the other checks; no -wal/-shm sidecars
        conn = sqlite3.connect(f"file:{dbp.as_posix()}?mode=ro&immutable=1", uri=True)
        try:
            gcounts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("notes", "links", "searches")}
            notes = [{"id": r[0], "title": r[1]} for r in conn.execute("SELECT id, title FROM notes ORDER BY id").fetchall()]
            links = [{"src": r[0], "relation": r[1], "dst": r[2]} for r in
                     conn.execute("SELECT src, relation, dst FROM links ORDER BY id").fetchall()]
        finally:
            conn.close()
        lines.append("graph notes: " + json.dumps(notes))
        lines.append("graph links: " + json.dumps(links))
        lines.append(f"graph db {dbp}: {dbp.stat().st_size} bytes; counts={json.dumps(gcounts)}")

    # J-Space data
    jdir = bp.JSPACE
    jfiles = sorted(jdir.glob("*.json")) if jdir.exists() else []
    jbytes = sum(f.stat().st_size for f in jfiles)
    lines.append(f"jspace dir {jdir}: {len(jfiles)} workspace file(s), {jbytes} bytes")

    # Memory data (read only)
    mem = bp.MEMORY
    mem_files = sorted([(f.name, f.stat().st_size) for f in mem.glob("*")]) if mem.exists() else []
    lines.append(f"memory dir {mem}: {mem_files}")
    mdb = mem / "memory.db"
    if mdb.exists():
        # mode=ro&immutable=1: read-only copy form used by the other checks; no -wal/-shm sidecars
        conn = sqlite3.connect(f"file:{mdb.as_posix()}?mode=ro&immutable=1", uri=True)
        try:
            mcounts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                       for t in ("raw", "episodes", "facts", "chunks", "entities", "summaries",
                                 "graph_nodes", "graph_edges", "searches")}
        finally:
            conn.close()
        lines.append(f"memory db {mdb}: {mdb.stat().st_size} bytes; sha256={sha256(mdb)}; counts={json.dumps(mcounts)}")

    # Disk
    try:
        du = shutil.disk_usage(str(p.ROOT))
        lines.append(f"disk root {p.ROOT}: total={du.total} used={du.used} free={du.free}")
    except Exception as e:
        lines.append(f"disk usage error: {e}")

    # Config generator output
    try:
        rows = (bp.LOGS / "phase8-config-gen.txt").read_text(encoding="utf-8").strip().splitlines()
        gen = None
        for ln in reversed(rows):
            if ln.strip().startswith("{"):
                gen = json.loads(ln)
                break
        if gen:
            lines.append(f"config gen: valid_exit={gen.get('validate_exit')} out={gen.get('validate_out')} "
                         f"website={json.dumps(gen.get('website'))}")
    except Exception as e:
        lines.append(f"config gen read error: {e}")

    # Evidence files
    for path in (bp.CONFIG / "website.json", p.ROOT / "scripts/website_service.py",
                 bp.CONFIG / "llama-swap.yaml", bp.WEBSITE / "index.html",
                 bp.LOGS / "phase8-config-gen.txt", bp.LOGS / "phase8-logic-check.txt",
                 bp.LOGS / "phase8-smoke.txt", bp.LOGS / "phase8-plan.txt",
                 bp.LOGS / "phase8-modes.txt", bp.LOGS / "phase8-backup.txt"):
        lines.append(f"file {path}: exists={path.exists()} bytes={path.stat().st_size if path.exists() else None}")

    # Backups
    try:
        lines.append(f"backups size: {dir_bytes(bp.BACKUPS)} bytes")
        for slot in ("main", "slot1", "slot2", "slot3", "slot4", "slot5"):
            d = bp.BACKUPS / slot
            if d.exists():
                lines.append(f"  backups/{slot}: {dir_bytes(d)} bytes")
    except Exception as e:
        lines.append(f"backups check error: {e}")

    lines.append(f"elapsed: {round(time.perf_counter() - t0, 2)} s")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
