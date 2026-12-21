#!/usr/bin/env python3
"""Phase 3 extra rows for Bubba 4B: short chat, code task, tool call at 4k.

Same method as Phase 2 benchmark rows: direct llama-server on 127.0.0.1:8081,
4B Q4_K_M, q8_0 KV, -fa on, 4k context, 128 max output tokens (ignore_eos true
except tool-call, where a tool grammar forbids ignore_eos and EOS is allowed),
temperature 0, seed 42, cache_prompt false, thinking off, 3 runs per workload.
Fills the three prompt types that Phase 2 did not time (long read was done).
"""
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402
from phase2_common import Server, request_json as direct_json, stop_all_llama  # noqa: E402

OUT_TXT = c.LOGS / "phase3-extra-bench.txt"
OUT_JSON = c.LOGS / "phase3-extra-bench.json"
RESP_DIR = c.LOGS / "bench-responses"
RESP_DIR.mkdir(exist_ok=True)
log = c.Tee(OUT_TXT)

TOOLS = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Get the current weather for a city.",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string", "description": "City name"}},
            "required": ["city"],
        },
    },
}]

WORKLOADS = {
    "short-chat": {
        "messages": [
            {"role": "system", "content": "You are a helpful assistant. Answer in plain words."},
            {"role": "user", "content": "Explain in a few sentences why the sky is blue."},
        ],
    },
    "code-task": {
        "messages": [
            {"role": "system", "content": "You are a careful coding assistant. Write clean Python."},
            {"role": "user", "content": "Write a Python function called merge_intervals(intervals) that merges overlapping intervals and returns the sorted merged list. Include a short docstring."},
        ],
    },
    "tool-call": {
        "messages": [
            {"role": "system", "content": "You must call the provided tool when the user asks for it."},
            {"role": "user", "content": "What is the weather in Paris right now? Use the get_weather tool."},
        ],
        "tools": TOOLS,
        "tool_choice": "auto",
        "parallel_tool_calls": False,
    },
}


def parse_tool_calls(tc_list):
    out = []
    for tc in tc_list or []:
        fn = tc.get("function", {}) if isinstance(tc, dict) else {}
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {"_raw": args}
        out.append({"name": fn.get("name"), "arguments": args})
    return out


def point_run(workload, n_runs=3, ctx=4096):
    label = f"extra-{workload}-4k"
    log.log(f"\n=== POINT {label}: ctx={ctx}, KV=q8_0, fa=on, runs={n_runs} ===")
    extra = ["-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"]
    srv = Server(label, ctx_size=ctx, extra_args=extra,
                 log_path=c.LOGS / f"phase3-server-{label}.log", timeout=240)
    base = WORKLOADS[workload]
    point = {"label": label, "workload": workload, "ctx_size": ctx, "started": c.now(),
             "runs": [], "status": "starting"}
    started = False
    try:
        srv.start()
        started = True
        info = srv.info()
        point["server"] = {k: info[k] for k in ("load_seconds_to_health", "gpu_before", "gpu_after_load",
                                               "ram_before", "ram_after_load", "server_log")}
        log.log(f"[{label}] load={info['load_seconds_to_health']}s, gpu_after_load={info['gpu_after_load']}")
        # Tool calls use a grammar; llama.cpp rejects ignore_eos together with a grammar
        # (HTTP 400 "EOG tokens cannot be banned when a grammar is set"), so EOS is allowed there.
        ignore_eos = workload != "tool-call"
        point["ignore_eos"] = ignore_eos
        for run_idx in range(1, n_runs + 1):
            body = {"model": "bubba-4b", "messages": base["messages"], "temperature": 0, "seed": 42,
                    "max_tokens": 128, "ignore_eos": ignore_eos, "cache_prompt": False,
                    "chat_template_kwargs": {"enable_thinking": False}}
            for k in ("tools", "tool_choice", "parallel_tool_calls"):
                if k in base:
                    body[k] = base[k]
            t0 = time.perf_counter()
            st, resp, _e = direct_json("POST", "/v1/chat/completions", body, timeout=600)
            elapsed = round(time.perf_counter() - t0, 3)
            timing = resp.get("timings") if isinstance(resp, dict) else None
            usage = resp.get("usage") if isinstance(resp, dict) else None
            choice = (resp.get("choices") or [{}])[0] if isinstance(resp, dict) else {}
            msg = choice.get("message", {}) if isinstance(choice, dict) else {}
            entry = {
                "run": run_idx, "http_status": st, "elapsed_s": elapsed,
                "finish_reason": choice.get("finish_reason"), "usage": usage, "timings": timing,
                "content_excerpt": (msg.get("content") or "")[:200],
                "tool_calls": parse_tool_calls(msg.get("tool_calls")),
                "gpu_after": c.gpu_mem(), "ram_after": c.ram_status(),
            }
            if st != 200:
                entry["error"] = str(resp)[:500]
            point["runs"].append(entry)
            c.write_json(RESP_DIR / f"phase3-{label}-run{run_idx}.json",
                         {"http_status": st, "elapsed_s": elapsed, "response": resp})
            if st == 200 and isinstance(timing, dict):
                log.log(f"[{label}] run {run_idx}: HTTP 200, wall={elapsed}s, "
                        f"prompt_tokens={(usage or {}).get('prompt_tokens')}, "
                        f"completion={(usage or {}).get('completion_tokens')}, "
                        f"prompt_tps={timing.get('prompt_per_second', 0):.1f}, "
                        f"predicted_tps={timing.get('predicted_per_second', 0):.2f}, "
                        f"predicted_n={timing.get('predicted_n')}, finish={choice.get('finish_reason')}, "
                        f"gpu={entry['gpu_after'].get('used_mib')} MiB, ram={entry['ram_after'].get('used_gb')} GB")
            else:
                log.log(f"[{label}] run {run_idx}: HTTP {st}, error={entry.get('error')}")
            time.sleep(0.3)
        ok = [r for r in point["runs"] if r.get("http_status") == 200 and isinstance(r.get("timings"), dict)]
        if ok:
            tps = [r["timings"].get("predicted_per_second") for r in ok]
            ptps = [r["timings"].get("prompt_per_second") for r in ok]
            point["summary"] = {
                "ok_runs": len(ok),
                "predicted_tps_mean": round(statistics.mean(tps), 3),
                "predicted_tps_min": round(min(tps), 3),
                "predicted_tps_max": round(max(tps), 3),
                "prompt_tps_mean": round(statistics.mean(ptps), 1),
                "wall_s_mean": round(statistics.mean([r["elapsed_s"] for r in ok]), 2),
                "prompt_tokens_first": (ok[0].get("usage") or {}).get("prompt_tokens"),
                "completion_tokens_first": (ok[0].get("usage") or {}).get("completion_tokens"),
                "gpu_used_mib_max": max(max((r.get("gpu_after") or {}).get("used_mib", 0) for r in ok),
                                        (point["server"].get("gpu_after_load") or {}).get("used_mib", 0)),
                "ram_used_gb_max": max((r.get("ram_after") or {}).get("used_gb", 0) for r in ok),
                "floor_50_met": bool(statistics.mean(tps) >= 50.0),
            }
            if workload == "tool-call":
                point["valid_tool_calls"] = sum(
                    1 for r in ok if any(t["name"] == "get_weather" and "paris" in str(t["arguments"].get("city", "")).lower()
                                         for t in r.get("tool_calls", [])))
            point["status"] = "ok" if len(ok) == n_runs else "partial"
        else:
            point["status"] = "failed"
    except Exception as e:
        point["status"] = "failed"
        point["error"] = f"{type(e).__name__}: {e}"
        log.log(f"[{label}] POINT ERROR: {type(e).__name__}: {e}")
    finally:
        if started:
            after = srv.stop()
            point["stop"] = after
            log.log(f"[{label}] stopped: {json.dumps(after)}")
        else:
            stop_all_llama()
        point["finished"] = c.now()
        try:
            log.log(f"[{label}] status={point.get('status')} summary={json.dumps(point.get('summary'))}")
        except Exception:
            pass
    return {label: point}


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    log.log(f"=== Phase 3 extra 4B benchmark rows started {c.now()} only={only} ===")
    c.kill_all()
    time.sleep(1.0)
    if only and OUT_JSON.exists():
        results = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        results.setdefault("reruns", []).append({"time": c.now(), "only": only})
    else:
        results = {"started": c.now(), "build": "b13435 (0c93da0d7)",
                   "model": "Qwen3.5-4B-Q4_K_M.gguf", "kv": "q8_0", "flash_attn": "on",
                   "ctx_size": 4096, "method": "direct llama-server 8081; 3 runs; max_tokens 128; cache_prompt false; temperature 0; seed 42; thinking off; ignore_eos true except tool-call (grammar forbids ignore_eos; EOS allowed)",
                   "gpu_idle_before": c.gpu_mem(), "points": {}}
    log.log(f"idle before: {c.gpu_mem()}")
    for wl in ((only,) if only else ("short-chat", "code-task", "tool-call")):
        results["points"].update(point_run(wl, n_runs=3, ctx=4096))
        c.write_json(OUT_JSON, results)
    stop_all_llama()
    time.sleep(2.0)
    results["finished"] = c.now()
    results["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                              "llama_swap_processes": c.swap_count(),
                              "llama_server_processes": c.llama_server_count()}
    c.write_json(OUT_JSON, results)
    log.log(f"=== Phase 3 extra rows done {c.now()} final={json.dumps(results['final_state'])} ===")
    log.close()


if __name__ == "__main__":
    main()
