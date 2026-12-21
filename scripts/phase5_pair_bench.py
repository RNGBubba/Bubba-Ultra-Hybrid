#!/usr/bin/env python3
"""Phase 5 gate: embedding + reranker real load and speed test (alone and pair, GPU and CPU/RAM).

Points (one model load set at a time):
  alone_gpu_embed, alone_gpu_rerank, pair_gpu,
  alone_cpu_embed, alone_cpu_rerank, pair_cpu.

Each point records cold load time, whole-GPU VRAM, Windows RAM, and 3 real runs
of the loaded model(s). Embedding uses /v1/embeddings; reranker uses /v1/rerank
(fallback /reranking). All runs kept. Evidence:
  logs/phase5-pair-bench.txt / .json, logs/phase5-server-pair-*.log,
  logs/bench-responses/phase5-pair-*.json.
"""
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p  # noqa: E402

OUT_TXT = p.LOGS / "phase5-pair-bench.txt"
OUT_JSON = p.LOGS / "phase5-pair-bench.json"
RESP_DIR = p.LOGS / "bench-responses"
RESP_DIR.mkdir(parents=True, exist_ok=True)
log = p.Tee(OUT_TXT)

CTX = 4096
BASE_EMBED_FLAGS = ["--ctx-size", str(CTX), "-lv", "4", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "--embedding"]
BASE_RERANK_FLAGS = ["--ctx-size", str(CTX), "-lv", "4", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "--rerank"]
GPU_FLAGS = ["--n-gpu-layers", "99"]
CPU_FLAGS = ["--device", "none", "--n-gpu-layers", "0"]

EMBED_TEXT = (
    "Memory note. mrbubba keeps the project files in the configured folders. "
    "The favourite tea of mrbubba is green tea, served in a blue cup near the library window. "
    "The archive records that the old stone bridge was repaired in spring, that the harbor master "
    "posts the tide each morning, and that the reading room closes at six. A careful assistant saves "
    "each fact with its source and date, searches the six linked tiers, re-orders the best matches "
    "with a reranker, and follows graph links only when the question needs more than one hop. "
    "Keep answers short, plain, and grounded in the stored text."
)
RERANK_QUERY = "What is mrbubba's favourite tea?"
RERANK_DOCS = [
    "mrbubba keeps the project files in the configured folders.",
    "The old stone bridge was repaired in spring after the winter floods.",
    "mrbubba's favourite tea is green tea, served in a blue cup near the library window.",
    "The harbor master posts the tide each morning beside the wooden gate.",
    "The reading room closes at six and keeps maps on the upper floor.",
    "A reranker orders found text by relevance to the question.",
]
RELEVANT_INDEX = 2


def run_embed(port, run_idx, tag):
    body = {"model": "bubba-embed", "input": EMBED_TEXT}
    st, resp, el = p.http_request("POST", f"http://127.0.0.1:{port}/v1/embeddings", body, timeout=120)
    rec = {"run": run_idx, "http_status": st, "wall_s": el, "gpu_after": p.gpu_mem(), "ram_after": p.ram_status()}
    if st == 200 and isinstance(resp, dict):
        data = resp.get("data") or []
        vec = (data[0] or {}).get("embedding") if data else None
        rec["request"] = body
        rec["prompt_tokens"] = (resp.get("usage") or {}).get("prompt_tokens")
        rec["usage"] = resp.get("usage")
        rec["timings"] = resp.get("timings")
        rec["vector_dim"] = len(vec) if isinstance(vec, list) else None
        rec["vector_head"] = vec[:4] if isinstance(vec, list) else None
        if rec["prompt_tokens"]:
            rec["tokens_per_s"] = round(rec["prompt_tokens"] / el, 2) if el else None
    else:
        rec["error"] = str(resp)[:600]
    p.write_json(RESP_DIR / f"phase5-pair-{tag}-embed-run{run_idx}.json",
                 {"request": body, "http_status": st, "wall_s": el, "response": resp})
    log.log(f"  embed {tag} run {run_idx}: HTTP {st} wall={el}s tokens={rec.get('prompt_tokens')} "
            f"tok/s={rec.get('tokens_per_s')} dim={rec.get('vector_dim')} gpu={(rec['gpu_after'] or {}).get('used_mib')} "
            f"ram={(rec['ram_after'] or {}).get('used_gb')} error={rec.get('error')}")
    return rec


def run_rerank(port, run_idx, tag):
    errors = []
    resp = None
    st = None
    el = None
    used_path = None
    for path in ("/v1/rerank", "/reranking"):
        body = {"model": "bubba-rerank", "query": RERANK_QUERY, "documents": RERANK_DOCS, "top_n": len(RERANK_DOCS)}
        st, resp, el = p.http_request("POST", f"http://127.0.0.1:{port}{path}", body, timeout=120)
        if st == 200:
            used_path = path
            break
        errors.append({"path": path, "http_status": st, "body": str(resp)[:400]})
    rec = {"run": run_idx, "http_status": st, "wall_s": el, "endpoint": used_path,
           "gpu_after": p.gpu_mem(), "ram_after": p.ram_status()}
    if used_path:
        items = []
        if isinstance(resp, dict):
            raw = resp.get("results") if isinstance(resp.get("results"), list) else resp.get("data")
            if isinstance(raw, list):
                for item in raw:
                    if not isinstance(item, dict):
                        continue
                    idx = item.get("index") if "index" in item else item.get("document_index")
                    score = item.get("relevance_score") if "relevance_score" in item else item.get("score")
                    items.append({"index": idx, "relevance_score": score})
        rec["results"] = items
        rec["top_index"] = items[0]["index"] if items else None
        rec["top_is_relevant"] = bool(items and items[0]["index"] == RELEVANT_INDEX)
        rec["usage"] = resp.get("usage") if isinstance(resp, dict) else None
        rec["timings"] = resp.get("timings") if isinstance(resp, dict) else None
        if rec["usage"] and rec["usage"].get("total_tokens"):
            rec["tokens_per_s"] = round(rec["usage"]["total_tokens"] / el, 2) if el else None
    else:
        rec["error"] = json.dumps(errors)[:900]
    p.write_json(RESP_DIR / f"phase5-pair-{tag}-rerank-run{run_idx}.json",
                 {"request": {"query": RERANK_QUERY, "documents": RERANK_DOCS}, "http_status": st,
                  "wall_s": el, "endpoint": used_path, "errors": errors, "response": resp})
    log.log(f"  rerank {tag} run {run_idx}: HTTP {st} path={used_path} wall={el}s "
            f"top_index={rec.get('top_index')} top_ok={rec.get('top_is_relevant')} "
            f"results={rec.get('results')} gpu={(rec['gpu_after'] or {}).get('used_mib')} "
            f"ram={(rec['ram_after'] or {}).get('used_gb')} error={rec.get('error')}")
    return rec


def summarize_runs(runs, key="tokens_per_s"):
    vals = [r[key] for r in runs if r.get("http_status") == 200 and r.get(key) is not None]
    return {"ok_runs": sum(1 for r in runs if r.get("http_status") == 200),
            "tokens_per_s_values": vals,
            "tokens_per_s_mean": round(statistics.mean(vals), 2) if vals else None,
            "wall_s_values": [r["wall_s"] for r in runs],
            "wall_s_mean": round(statistics.mean([r["wall_s"] for r in runs]), 3) if runs else None,
            "gpu_used_mib_max": max([((r.get("gpu_after") or {}).get("used_mib") or 0) for r in runs] or [0]),
            "ram_used_gb_max": max([((r.get("ram_after") or {}).get("used_gb") or 0) for r in runs] or [0])}


def stop_set(procs):
    stopped = []
    for pr in reversed(procs):
        if pr is not None:
            stopped.append({"name": pr.name, "stopped": pr.stop()})
    time.sleep(1.5)
    return {"stopped": stopped, "gpu": p.gpu_mem(), "ram": p.ram_status(),
            "llama_server_processes": p.llama_server_count()}


def run_point(label, embed_mode, rerank_mode):
    """embed_mode/rerank_mode: None, 'gpu', 'cpu'."""
    point = {"label": label, "embed_mode": embed_mode, "rerank_mode": rerank_mode,
             "started": p.now(), "servers": [], "embed_runs": [], "rerank_runs": [], "status": "starting"}
    log.log(f"\n=== POINT {label}: embed={embed_mode} rerank={rerank_mode} ctx={CTX} q8_0 KV fa=on ===")
    p.kill_all()
    time.sleep(1.5)
    point["gpu_before"] = p.gpu_mem()
    point["ram_before"] = p.ram_status()
    log.log(f"[{label}] before: gpu={point['gpu_before']} ram={point['ram_before']}")
    procs = []
    try:
        if embed_mode:
            flags = BASE_EMBED_FLAGS + (GPU_FLAGS if embed_mode == "gpu" else CPU_FLAGS)
            emb = p.LlamaProc("embed", p.EMBED_MODEL, p.EMBED_PORT, flags,
                              p.LOGS / f"phase5-server-pair-{label}-embed.log", "bubba-embed")
            emb.start()
            procs.append(emb)
            info = emb.info()
            point["servers"].append(info)
            point["embed_server"] = info
            log.log(f"[{label}] embed loaded in {info['load_to_health_s']}s; gpu={info['gpu_after_load']} "
                    f"ram={info['ram_after_load']}")
        if rerank_mode:
            flags = BASE_RERANK_FLAGS + (GPU_FLAGS if rerank_mode == "gpu" else CPU_FLAGS)
            rer = p.LlamaProc("rerank", p.RERANK_MODEL, p.RERANK_PORT, flags,
                              p.LOGS / f"phase5-server-pair-{label}-rerank.log", "bubba-rerank")
            rer.start()
            procs.append(rer)
            info = rer.info()
            point["servers"].append(info)
            point["rerank_server"] = info
            log.log(f"[{label}] rerank loaded in {info['load_to_health_s']}s; gpu={info['gpu_after_load']} "
                    f"ram={info['ram_after_load']}")
        point["loaded_gpu"] = p.gpu_mem()
        point["loaded_ram"] = p.ram_status()
        log.log(f"[{label}] loaded set: gpu={point['loaded_gpu']} ram={point['loaded_ram']}")
        if embed_mode:
            for i in range(1, 4):
                point["embed_runs"].append(run_embed(p.EMBED_PORT, i, label))
                p.write_json(OUT_JSON, results)
                time.sleep(0.2)
        if rerank_mode:
            for i in range(1, 4):
                point["rerank_runs"].append(run_rerank(p.RERANK_PORT, i, label))
                p.write_json(OUT_JSON, results)
                time.sleep(0.2)
        point["embed_summary"] = summarize_runs(point["embed_runs"]) if point["embed_runs"] else None
        point["rerank_summary"] = summarize_runs(point["rerank_runs"]) if point["rerank_runs"] else None
        ok = all(r.get("http_status") == 200 for r in point["embed_runs"] + point["rerank_runs"])
        point["status"] = "ok" if ok else "failed"
        log.log(f"[{label}] embed_summary={json.dumps(point['embed_summary'])}")
        log.log(f"[{label}] rerank_summary={json.dumps(point['rerank_summary'])}")
        # log highlights for buffer breakdown
        for info in point["servers"]:
            lines = Path(info["log"]).read_text(encoding="utf-8", errors="replace").splitlines()
            point.setdefault("log_breakdown", {})[info["name"]] = [
                ln.strip()[:240] for ln in lines
                if any(k in ln for k in ("memory breakdown", "CUDA0 (RTX", "Host", "model buffer size",
                                         "CUDA0 KV buffer", "compute buffer size", "offloaded", "model loaded",
                                         "error", "failed"))
            ][:20]
    except Exception as e:
        point["status"] = "failed"
        point["error"] = f"{type(e).__name__}: {e}"
        log.log(f"[{label}] ERROR: {point['error']}")
    finally:
        point["stop"] = stop_set(procs)
        point["finished"] = p.now()
        p.write_json(OUT_JSON, point) if False else None
        results["points"][label] = point
        p.write_json(OUT_JSON, results)
        log.log(f"[{label}] status={point['status']} stop={json.dumps(point['stop'])}")
    return point


def main():
    global results
    log.log(f"=== Phase 5 memory pair gate test started {p.now()} ===")
    log.log(f"build b13435 (0c93da0d7); GPU RTX 3060 12 GB; embed={p.EMBED_MODEL.name}; rerank={p.RERANK_MODEL.name}")
    results = {"started": p.now(), "build": "b13435 (0c93da0d7)",
               "models": {"embed": str(p.EMBED_MODEL), "rerank": str(p.RERANK_MODEL)},
               "method": {"ctx": CTX, "kv": "q8_0", "flash_attn": "on", "runs": 3,
                          "gpu_flags": GPU_FLAGS, "cpu_flags": CPU_FLAGS,
                          "embed": "POST /v1/embeddings fixed 120-word note",
                          "rerank": "POST /v1/rerank query + 6 documents",
                          "vram": "nvidia-smi memory.used whole GPU (includes desktop apps)",
                          "ram": "Windows used RAM via GlobalMemoryStatusEx"},
               "points": {}}
    p.write_json(OUT_JSON, results)
    order = [
        ("alone_gpu_embed", "gpu", None),
        ("alone_gpu_rerank", None, "gpu"),
        ("pair_gpu", "gpu", "gpu"),
        ("alone_cpu_embed", "cpu", None),
        ("alone_cpu_rerank", None, "cpu"),
        ("pair_cpu", "cpu", "cpu"),
    ]
    try:
        for label, em, rm in order:
            run_point(label, em, rm)
    finally:
        p.kill_all()
        time.sleep(2.0)
        results["finished"] = p.now()
        results["final_state"] = {"gpu": p.gpu_mem(), "ram": p.ram_status(),
                                  "llama_swap_processes": p.swap_count(),
                                  "llama_server_processes": p.llama_server_count()}
        p.write_json(OUT_JSON, results)
        log.log(f"final state: {json.dumps(results['final_state'])}")
        log.log(f"=== Phase 5 memory pair gate test done {p.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
