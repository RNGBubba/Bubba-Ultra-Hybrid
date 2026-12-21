#!/usr/bin/env python3
"""Phase 4 Ornith (Bubba 9B) speed rows: 4k, 32k, 128k, 256k with q8_0 KV, plain and MTP.

Same method as the Phase 2/3 long-read rows: direct llama-server.exe on
127.0.0.1:8083, Ornith-1.5-9B-Q4_K_M, q8_0 KV for K and V, -fa on, long-read
prompt near the context limit, 128 forced output tokens (ignore_eos=true),
cache_prompt=false, temperature 0, seed 42, thinking off, 3 runs per point, all kept.
MTP point adds `--spec-type draft-mtp --spec-draft-n-max 2` (Ornith carries its own
MTP layer in the GGUF, no separate draft model file).

Default order (smallest first): off-4k, draft-mtp-4k, off-32k, draft-mtp-32k,
off-128k, draft-mtp-128k, off-256k, draft-mtp-256k. Results are saved after every
run. Use --only off-4k,draft-mtp-4k to run selected points and merge into the
existing JSON. Evidence: logs/phase4-ornith-bench.txt / .json,
logs/bench-responses/phase4-ornith-*.json, logs/phase4-server-ornith-*.log.
"""
import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402

OUT_TXT = c.LOGS / "phase4-ornith-bench.txt"
OUT_JSON = c.LOGS / "phase4-ornith-bench.json"
RESP_DIR = c.LOGS / "bench-responses"
ORNITH = c.MODELS / "Ornith-1.5-9B-Q4_K_M.gguf"
BASE = "http://127.0.0.1:8083"
MTP_FLAGS = ["--spec-type", "draft-mtp", "--spec-draft-n-max", "2"]
DEFAULT_ORDER = ["off-4k", "draft-mtp-4k", "off-32k", "draft-mtp-32k",
                 "off-128k", "draft-mtp-128k", "off-256k", "draft-mtp-256k"]
MODE_PARTS = {"off": ("off", 0), "draft-mtp": ("draft-mtp", 1)}
log = c.Tee(OUT_TXT, append=True)


def start_server(log_path, ctx, mtp):
    c.kill_all()
    time.sleep(1.0)
    gpu_before = c.gpu_mem()
    ram_before = c.ram_status()
    logf = open(log_path, "w", encoding="utf-8", errors="replace")
    args = [str(c.SERVER_BIN), "--host", c.HOST, "--port", "8083", "--model", str(ORNITH),
            "--alias", "bubba-9b", "--ctx-size", str(ctx), "--n-gpu-layers", "99", "-lv", "4",
            "--jinja", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"]
    if mtp:
        args += MTP_FLAGS
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    t0 = time.perf_counter()
    p = subprocess.Popen(args, cwd=str(c.ROOT), stdout=logf, stderr=subprocess.STDOUT, creationflags=creation)
    while time.perf_counter() - t0 < 360:
        if p.poll() is not None:
            logf.close()
            raise RuntimeError(f"Ornith server exited early code={p.returncode}; tail={c.tail(log_path, 12)}")
        st, _b, _e = c.http_request("GET", BASE + "/health", timeout=2)
        if st == 200:
            return p, logf, round(time.perf_counter() - t0, 3), gpu_before, ram_before
        time.sleep(0.3)
    logf.close()
    raise RuntimeError(f"Ornith server health timeout at ctx={ctx} mtp={mtp}; tail={c.tail(log_path, 12)}")


def run_point(label, ctx, mode, n_runs, results):
    mtp = mode == "draft-mtp"
    short = f"{ctx // 1024}k"
    point = {"label": label, "mode": mode, "ctx_size": ctx, "mtp": mtp, "started": c.now(),
             "runs": [], "status": "starting"}
    results["points"][label] = point
    log.log(f"\n=== POINT {label}: ctx={ctx}, KV=q8_0, fa=on, mode={mode}, runs={n_runs} ===")
    srv_log = c.LOGS / f"phase4-server-ornith-{label}.log"
    proc = None
    logf = None
    try:
        proc, logf, load_s, gpu_before, ram_before = start_server(srv_log, ctx, mtp)
        point["server"] = {"load_seconds_to_health": load_s, "gpu_before": gpu_before,
                           "gpu_after_load": c.gpu_mem(), "ram_before": ram_before,
                           "ram_after_load": c.ram_status(), "server_log": str(srv_log),
                           "flags": MTP_FLAGS if mtp else []}
        gpu_load_mib = (point["server"]["gpu_after_load"] or {}).get("used_mib", 0)
        log.log(f"[{label}] server load={load_s}s gpu_before={(gpu_before or {}).get('used_mib')} "
                f"gpu_after_load={gpu_load_mib} MiB ram_after_load={(point['server']['ram_after_load'] or {}).get('used_gb')} GB")
        prompt = c.build_prompt_for_ctx(ctx, log=log, base=BASE)
        point["prompt"] = {k: v for k, v in prompt.items() if k != "messages"}
        log.log(f"[{label}] prompt tokens={prompt['template_tokens']}, paras={prompt['n_paras']}")
        for run_idx in range(1, n_runs + 1):
            body = {"model": "bubba-9b", "messages": prompt["messages"], "temperature": 0, "seed": 42,
                    "max_tokens": 128, "ignore_eos": True, "cache_prompt": False,
                    "chat_template_kwargs": {"enable_thinking": False}}
            t0 = time.perf_counter()
            st, resp, _e = c.http_request("POST", BASE + "/v1/chat/completions", body, timeout=3600)
            elapsed = round(time.perf_counter() - t0, 3)
            timing = resp.get("timings") if isinstance(resp, dict) else None
            usage = resp.get("usage") if isinstance(resp, dict) else None
            choice = (resp.get("choices") or [{}])[0] if isinstance(resp, dict) else {}
            entry = {"run": run_idx, "http_status": st, "elapsed_s": elapsed,
                     "finish_reason": choice.get("finish_reason"), "usage": usage, "timings": timing,
                     "gpu_after": c.gpu_mem(), "ram_after": c.ram_status(),
                     "llama_processes": c.llama_server_count(),
                     "server_alive": proc.poll() is None if proc else None}
            if isinstance(timing, dict):
                dn = timing.get("draft_n")
                da = timing.get("draft_n_accepted")
                entry["draft_accept_rate"] = round(da / dn, 4) if dn else None
            if st != 200:
                entry["error"] = str(resp)[:600]
            point["runs"].append(entry)
            c.write_json(RESP_DIR / f"phase4-ornith-{label}-run{run_idx}.json",
                         {"http_status": st, "elapsed_s": elapsed,
                          "request_meta": {"model": "Ornith-1.5-9B-Q4_K_M.gguf", "kv": "q8_0",
                                           "mode": mode, "ctx_size": ctx, "flags": MTP_FLAGS if mtp else [],
                                           "prompt_tokens": prompt["template_tokens"]},
                          "response": resp})
            c.write_json(OUT_JSON, results)
            if st == 200 and isinstance(timing, dict):
                log.log(f"[{label}] run {run_idx}: HTTP 200 wall={elapsed}s "
                        f"prompt={timing.get('prompt_per_second', 0):.1f} tok/s predicted={timing.get('predicted_per_second', 0):.2f} tok/s "
                        f"predicted_n={timing.get('predicted_n')} draft_n={timing.get('draft_n')} accepted={timing.get('draft_n_accepted')} "
                        f"gpu={(entry['gpu_after'] or {}).get('used_mib')} MiB ram={(entry['ram_after'] or {}).get('used_gb')} GB")
            else:
                log.log(f"[{label}] run {run_idx}: HTTP {st} wall={elapsed}s error={entry.get('error')}")
            time.sleep(0.3)
        ok = [r for r in point["runs"] if r.get("http_status") == 200 and isinstance(r.get("timings"), dict)]
        if ok:
            tps = [r["timings"].get("predicted_per_second") for r in ok]
            ptps = [r["timings"].get("prompt_per_second") for r in ok]
            acc = [r["draft_accept_rate"] for r in ok if r.get("draft_accept_rate") is not None]
            gpu_max = max(max((r.get("gpu_after") or {}).get("used_mib", 0) for r in ok), gpu_load_mib)
            point["summary"] = {
                "ok_runs": len(ok),
                "predicted_tps_mean": round(statistics.mean(tps), 3),
                "predicted_tps_min": round(min(tps), 3),
                "predicted_tps_max": round(max(tps), 3),
                "prompt_tps_mean": round(statistics.mean(ptps), 1),
                "wall_s_mean": round(statistics.mean([r["elapsed_s"] for r in ok]), 2),
                "gpu_used_mib_max": gpu_max,
                "ram_used_gb_max": max((r.get("ram_after") or {}).get("used_gb", 0) for r in ok),
                "draft_n_first": ok[0]["timings"].get("draft_n"),
                "draft_accepted_first": ok[0]["timings"].get("draft_n_accepted"),
                "draft_accept_rate_mean": round(statistics.mean(acc), 4) if acc else None,
                "floor_50_met": bool(statistics.mean(tps) >= 50.0),
            }
            point["status"] = "ok" if len(ok) == n_runs else "partial"
        else:
            point["status"] = "failed"
    except Exception as e:
        point["status"] = "failed"
        point["error"] = f"{type(e).__name__}: {e}"
        log.log(f"[{label}] POINT ERROR: {point['error']}")
    finally:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=8)
            except Exception:
                pass
        if logf is not None:
            try:
                logf.close()
            except Exception:
                pass
        c.kill_all()
        time.sleep(2.0)
        point["stop"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                         "llama_server_processes": c.llama_server_count()}
        point["finished"] = c.now()
        c.write_json(OUT_JSON, results)
        try:
            log.log(f"[{label}] status={point.get('status')} summary={json.dumps(point.get('summary'))}")
        except Exception:
            pass
    return point


def main():
    ap = argparse.ArgumentParser(description="Phase 4 Ornith speed rows")
    ap.add_argument("--only", default=None, help="comma list of labels, e.g. off-4k,draft-mtp-4k")
    ap.add_argument("--order", default=None, help="comma list of labels in run order")
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()
    log.log(f"\n=== Phase 4 Ornith benchmark started {c.now()} only={args.only} ===")
    c.kill_all()
    time.sleep(1.0)
    if OUT_JSON.exists():
        results = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    else:
        results = {"started": c.now(), "build": "b13435 (0c93da0d7)",
                   "model": "Ornith-1.5-9B-Q4_K_M.gguf", "kv": "q8_0", "flash_attn": "on",
                   "method": "direct llama-server 8083; long-read prompt near ctx limit; 128 forced output tokens; cache_prompt false; temperature 0; seed 42; thinking off; 3 runs; MTP flags --spec-type draft-mtp --spec-draft-n-max 2",
                   "gpu_idle_before": c.gpu_mem(), "points": {}}
    labels = ([s.strip() for s in args.order.split(",") if s.strip()] if args.order
              else ([s.strip() for s in args.only.split(",") if s.strip()] if args.only else DEFAULT_ORDER))
    log.log(f"idle before: {c.gpu_mem()} ram={c.ram_status()}")
    for label in labels:
        mode, short = label.rsplit("-", 1)
        ctx = int(short.replace("k", "")) * 1024
        run_point(label, ctx, mode, args.runs, results)
        c.write_json(OUT_JSON, results)
    results["updated"] = c.now()
    results["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                              "llama_swap_processes": c.swap_count(),
                              "llama_server_processes": c.llama_server_count()}
    c.write_json(OUT_JSON, results)
    log.log(f"=== Phase 4 Ornith benchmark pass done {c.now()} final={json.dumps(results['final_state'])} ===")
    log.close()


if __name__ == "__main__":
    main()
