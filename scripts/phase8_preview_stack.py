#!/usr/bin/env python3
"""Start the Phase 8 stack for a visual preview and leave it running.

Mode A through llama-swap (bubba-4b + bubba-slot), graph, J-Space, memory on a
temporary DB copy (the live memory DB is not touched) and the website on 8089.
Stop it with scripts/phase8_clean_stop.py afterwards.
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase8_common as p

TMP_DIR = p.ROOT / "memory/_phase8_preview"
TMP_DB = TMP_DIR / "memory.db"
TMP_CFG = p.LOGS / "phase8-preview-memory-config.json"


def main():
    p.c.kill_all()
    time.sleep(1.0)
    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    live = p.ROOT / "memory/memory.db"
    shutil.copy2(live, TMP_DB)
    cfg = json.loads((p.CONFIGS / "memory.json").read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(TMP_DIR).replace("/", "\\")
    cfg["service"]["database"] = str(TMP_DB).replace("/", "\\")
    cfg["service"]["port"] = 8084
    TMP_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    swap = p.c.Swap(p.LOGS / "phase8-preview-swap.log")
    swap.start()
    w4 = p.c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
    ws = p.c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
    graph = p.graph_service("phase8-preview-graph.stdout.log")
    graph.start()
    jspace = p.jspace_service("phase8-preview-jspace.stdout.log")
    jspace.start()
    memory = p.memory_service(TMP_CFG, "phase8-preview-memory.stdout.log")
    memory.start()
    website = p.website_service("phase8-preview-website.stdout.log")
    website.start()
    st = p.get_json(p.SERVICE_URL + "/api/status?fresh=1", timeout=20)
    print(json.dumps({
        "swap_start_s": swap.start_s,
        "bubba-4b": w4.get("load_to_ready_s"), "bubba-slot": ws.get("load_to_ready_s"),
        "snapshot": p.snapshot(),
        "status": {k: st["body"].get(k) for k in ("ok", "local_only")} if isinstance(st["body"], dict) else None,
        "services_online": {k: (v or {}).get("online") for k, v in ((st["body"] or {}).get("services") or {}).items()}
        if isinstance(st["body"], dict) else None,
        "temp_memory_db": str(TMP_DB),
    }, indent=2))


if __name__ == "__main__":
    main()
