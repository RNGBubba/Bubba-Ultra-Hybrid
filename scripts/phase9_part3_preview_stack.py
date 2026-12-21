#!/usr/bin/env python3
"""Start the Phase 9 Part 3 live stack for browser checks and leave it running.

Mode A through llama-swap (bubba-4b + bubba-slot), graph (temp copy of
graph.db), J-Space (real config), memory (temp copy of memory.db) and the
website on 8089. Stop it with scripts/phase9_clean_stop_part3.py afterwards.
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase8_common as p

TMP_MEM_DIR = p.ROOT / "memory/_phase9_part3_preview"
TMP_MEM_DB = TMP_MEM_DIR / "memory.db"
TMP_MEM_CFG = p.LOGS / "phase9-part3-preview-memory-config.json"
TMP_GRAPH_DIR = p.ROOT / "graph/_phase9_part3_preview"
TMP_GRAPH_DB = TMP_GRAPH_DIR / "graph.db"
TMP_GRAPH_CFG = p.LOGS / "phase9-part3-preview-graph-config.json"


def main():
    p.c.kill_all()
    time.sleep(1.0)
    for d in (TMP_MEM_DIR, TMP_GRAPH_DIR):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p.ROOT / "memory/memory.db", TMP_MEM_DB)
    cfg = json.loads((p.CONFIGS / "memory.json").read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(TMP_MEM_DIR).replace("/", "\\")
    cfg["service"]["database"] = str(TMP_MEM_DB).replace("/", "\\")
    cfg["service"]["port"] = 8084
    TMP_MEM_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    shutil.copy2(p.ROOT / "graph/graph.db", TMP_GRAPH_DB)
    gcfg = json.loads((p.CONFIGS / "graph.json").read_text(encoding="utf-8"))
    gcfg["service"]["data_dir"] = str(TMP_GRAPH_DIR).replace("/", "\\")
    gcfg["service"]["database"] = str(TMP_GRAPH_DB).replace("/", "\\")
    gcfg["service"]["port"] = 8088
    gcfg["service"]["log_file"] = str(p.LOGS / "phase9-part3-preview-graph-service.log").replace("/", "\\")
    gcfg["service"]["request_log"] = str(p.LOGS / "phase9-part3-preview-graph-requests.jsonl").replace("/", "\\")
    TMP_GRAPH_CFG.write_text(json.dumps(gcfg, indent=2), encoding="utf-8")

    swap = p.c.Swap(p.LOGS / "phase9-part3-preview-swap.log")
    swap.start()
    w4 = p.c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
    ws = p.c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
    graph = p.graph_service("phase9-part3-preview-graph.stdout.log", config=TMP_GRAPH_CFG)
    graph.start()
    jspace = p.jspace_service("phase9-part3-preview-jspace.stdout.log")
    jspace.start()
    memory = p.memory_service(TMP_MEM_CFG, "phase9-part3-preview-memory.stdout.log")
    memory.start()
    website = p.website_service("phase9-part3-preview-website.stdout.log")
    website.start()
    st = p.get_json(p.SERVICE_URL + "/api/status?fresh=1", timeout=20)
    print(json.dumps({
        "swap_start_s": swap.start_s,
        "bubba-4b": w4.get("load_to_ready_s"), "bubba-slot": ws.get("load_to_ready_s"),
        "snapshot": p.snapshot(),
        "status": {k: st["body"].get(k) for k in ("ok", "local_only")} if isinstance(st["body"], dict) else None,
        "services_online": {k: (v or {}).get("online") for k, v in ((st["body"] or {}).get("services") or {}).items()}
        if isinstance(st["body"], dict) else None,
        "temp_memory_db": str(TMP_MEM_DB), "temp_graph_db": str(TMP_GRAPH_DB),
    }, indent=2))


if __name__ == "__main__":
    main()
