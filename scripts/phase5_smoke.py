#!/usr/bin/env python3
"""Phase 5 quick smoke test for scripts/memory_service.py (port 8084, temp DB on E:)."""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p

OUT = p.LOGS / "phase5-smoke.txt"
SMOKE_DIR = p.ROOT / "memory/_smoke"
SMOKE_CFG = p.MEMORY_DIR.parent / "logs/phase5-smoke-config.json"
SERVICE_LOG = p.LOGS / "phase5-smoke-service.log"


def main():
    SMOKE_DIR.mkdir(parents=True, exist_ok=True)
    for f in SMOKE_DIR.glob("*"):
        try:
            f.unlink()
        except Exception:
            pass
    cfg = json.loads(p.MEMORY_JSON.read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(SMOKE_DIR).replace("/", "\\")
    cfg["service"]["database"] = str(SMOKE_DIR / "smoke.db").replace("/", "\\")
    cfg["service"]["port"] = 8084
    SMOKE_CFG.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    lines = []

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    proc = subprocess.Popen([sys.executable, "-B", str(p.ROOT / "scripts/memory_service.py"),
                             "--config", str(SMOKE_CFG)],
                            cwd=str(p.ROOT), stdout=open(SERVICE_LOG, "w", encoding="utf-8"),
                            stderr=subprocess.STDOUT)
    base = p.SERVICE_URL
    try:
        ok = False
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 30:
            st, body, _e = p.http_request("GET", base + "/health", timeout=2)
            if st == 200:
                ok = True
                log(f"health: {json.dumps(body)}")
                break
            time.sleep(0.1)
        if not ok:
            raise RuntimeError("service health timeout: " + "\n".join(p.tail(SERVICE_LOG, 20)))
        st, tools, _e = p.http_request("GET", base + "/tools", timeout=5)
        log(f"tools: status={st} names={[t['function']['name'] for t in tools.get('tools', [])]}")
        save = {"text": "The launch code is cedar-42. mrbubba keeps the lab key in the blue drawer.",
                "facts": ["The launch code is cedar-42.", "mrbubba keeps the lab key in the blue drawer."],
                "session": "smoke", "source": "smoke", "entities": ["mrbubba", "cedar-42"],
                "triples": [["mrbubba", "uses_launch_code", "cedar-42"]]}
        st, res, el = p.http_request("POST", base + "/tools/memory_save", save, timeout=180)
        log(f"save: status={st} elapsed={el}s ok={res.get('ok')} raw={res.get('raw_id')} facts={res.get('fact_ids')} policy={json.dumps(res.get('policy', {}).get('device'))} loaded={res.get('loaded_during')} timings={res.get('timings_ms')} after={res.get('after_request_unloaded')} err={res.get('error')}")
        st, res2, el = p.http_request("POST", base + "/tools/memory_search",
                                      {"query": "What is the launch code?", "k": 2, "session": "smoke"},
                                      timeout=180)
        top = [(r.get("rank"), r.get("fact_id"), r.get("text"), r.get("rerank_score")) for r in res2.get("results", [])]
        log(f"search: status={st} elapsed={el}s ok={res2.get('ok')} top={top} candidates={res2.get('candidate_count')} paths={len(res2.get('graph_paths', []))} loaded={res2.get('loaded_phases')} timings={res2.get('timings_ms')} after={res2.get('after_request_unloaded')} err={res2.get('error')}")
        st, res3, el = p.http_request("POST", base + "/tools/graph_lookup", {"entity": "mrbubba", "hops": 2}, timeout=30)
        log(f"graph_lookup: status={st} nodes={len(res3.get('nodes', []))} paths={len(res3.get('paths', []))} facts={len(res3.get('facts', []))}")
        st, res4, el = p.http_request("GET", base + "/stats", timeout=30)
        log(f"stats: status={st} counts={json.dumps(res4.get('counts'))} db_bytes={res4.get('db_bytes')}")
        st, res5, el = p.http_request("POST", base + "/tools/memory_get", {"fact_id": 1}, timeout=30)
        log(f"get: status={st} ok={res5.get('ok')} entities={res5.get('fact', {}).get('entities')}")
        st, res6, _e = p.http_request("POST", base + "/admin/unload", {}, timeout=30)
        log(f"unload: status={st} body={json.dumps(res6)}")
        st, res7, _e = p.http_request("POST", base + "/admin/shutdown", {}, timeout=30)
        log(f"shutdown: status={st} body={json.dumps(res7)}")
        try:
            proc.wait(timeout=20)
            log(f"service exit code={proc.returncode}")
        except Exception:
            log("service did not exit; killing")
            proc.kill()
    finally:
        if proc.poll() is None:
            proc.kill()
        time.sleep(0.5)
        st, _b, _e = p.http_request("GET", base + "/health", timeout=1)
        launch = p.llama_server_count() if callable(p.llama_server_count) else None
        log(f"after: health={st} llama_server={launch} gpu={p.gpu_mem()} ram={p.ram_status()}")
        OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
