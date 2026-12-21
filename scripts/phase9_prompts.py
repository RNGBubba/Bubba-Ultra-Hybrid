#!/usr/bin/env python3
"""Phase 9 prompt-type speed rows (short chat, code task, tool call) on the final build.

Adapted from phase3_extra_bench.py (same workloads, tools, sampling and 4k method)
and uses the same direct-server helpers as phase9_bench.py. Plain model (no MTP),
q8_0 KV, -fa on, temperature 0, seed 42, max_tokens 128, cache_prompt=false,
thinking off, 3 runs per point, all kept. Tool-call runs allow EOS because the
tool grammar forbids ignore_eos=true (Phase 3 finding); they end at tool_calls.

Points:
  model 4b     : short-chat, code-task, tool-call at 32k, 128k, 256k
  model ornith : short-chat, code-task, tool-call at 4k, 32k, 128k, 256k

Evidence: logs/phase9-prompts-{model}.txt/.json,
logs/bench-responses/phase9-prompts-{model}-{workload}-{short}-run{n}.json,
logs/phase9-server-prompts-{model}-{short}.log.
"""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402
import phase9_bench as b  # noqa: E402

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

log = None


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


def out_paths(model_key):
    return c.LOGS / f"phase9-prompts-{model_key}.txt", c.LOGS / f"phase9-prompts-{model_key}.json"


def run_context(model_key, ctx, workloads, n_runs, results):
    short = f"{ctx // 1024}k"
    srv_log = c.LOGS / f"phase9-server-prompts-{model_key}-{short}.log"
    log.log(f"\n=== CONTEXT {model_key} {short}: ctx={ctx}, KV=q8_0, fa=on, plain, workloads={workloads}, runs={n_runs} ===")
    ctx_rec = {"ctx_size": ctx, "started": c.now(), "points": {}}
    results["contexts"][short] = ctx_rec
    srv = None
    try:
        srv = b.start_server(model_key, ctx, False, srv_log)
        if not srv.get("ok"):
            ctx_rec["error"] = srv.get("error")
            ctx_rec["scan"] = srv.get("scan")
            log.log(f"[{short}] server load failed: {ctx_rec['error']}")
            return
        scan = b.log_scan(srv_log)
        ctx_rec["server"] = {k: srv[k] for k in ("load_seconds_to_health", "gpu_before", "gpu_after_load",
                                                 "ram_before", "ram_after_load", "server_log")}
        ctx_rec["server"]["build_lines"] = scan["build_lines"]
        ctx_rec["server"]["error_lines"] = scan["error_lines"]
        gpu_load = (srv["gpu_after_load"] or {}).get("used_mib", 0)
        log.log(f"[{short}] loaded in {srv['load_seconds_to_health']}s; gpu_after_load={gpu_load} MiB "
                f"ram_after_load={(srv['ram_after_load'] or {}).get('used_gb')} GB")
        base = b.server_base(model_key)
        for wl in workloads:
            label = f"{wl}-{short}"
            base_wl = WORKLOADS[wl]
            ignore_eos = wl != "tool-call"
            point = {"label": label, "workload": wl, "ctx_size": ctx, "ignore_eos": ignore_eos,
                     "started": c.now(), "runs": [], "status": "starting"}
            ctx_rec["points"][label] = point
            for run_idx in range(1, n_runs + 1):
                body = {"model": b.model_alias(model_key), "messages": base_wl["messages"],
                        "temperature": 0, "seed": 42, "max_tokens": 128, "ignore_eos": ignore_eos,
                        "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}}
                for k in ("tools", "tool_choice", "parallel_tool_calls"):
                    if k in base_wl:
                        body[k] = base_wl[k]
                t0 = time.perf_counter()
                st, resp, _e = c.http_request("POST", base + "/v1/chat/completions", body, timeout=1200)
                elapsed = round(time.perf_counter() - t0, 3)
                timing = resp.get("timings") if isinstance(resp, dict) else None
                usage = resp.get("usage") if isinstance(resp, dict) else None
                choice = (resp.get("choices") or [{}])[0] if isinstance(resp, dict) else {}
                msg = choice.get("message", {}) if isinstance(choice, dict) else {}
                entry = {"run": run_idx, "http_status": st, "elapsed_s": elapsed,
                         "finish_reason": choice.get("finish_reason"), "usage": usage, "timings": timing,
                         "content_excerpt": (msg.get("content") or "")[:200],
                         "tool_calls": parse_tool_calls(msg.get("tool_calls")),
                         "gpu_after": c.gpu_mem(), "ram_after": c.ram_status(),
                         "server_alive": srv["proc"].poll() is None if srv.get("proc") else None}
                if st != 200:
                    entry["error"] = str(resp)[:600]
                point["runs"].append(entry)
                c.write_json(c.LOGS / "bench-responses" / f"phase9-prompts-{model_key}-{wl}-{short}-run{run_idx}.json",
                             {"http_status": st, "elapsed_s": elapsed, "request": body, "response": resp})
                if st == 200 and isinstance(timing, dict):
                    log.log(f"[{label}] run {run_idx}: HTTP 200 wall={elapsed}s output_tok={timing.get('predicted_per_second', 0):.3f}/s "
                            f"prompt_tok={timing.get('prompt_per_second', 0):.1f}/s prompt={usage.get('prompt_tokens') if usage else None} "
                            f"completion={usage.get('completion_tokens') if usage else None} finish={choice.get('finish_reason')} "
                            f"gpu={(entry['gpu_after'] or {}).get('used_mib')} MiB ram={(entry['ram_after'] or {}).get('used_gb')} GB")
                else:
                    log.log(f"[{label}] run {run_idx}: HTTP {st} wall={elapsed}s error={entry.get('error')}")
                c.write_json(out_paths(model_key)[1], results)
                time.sleep(0.3)
            summary = b.summarize(point["runs"], gpu_load)
            if summary and wl == "tool-call":
                ok = [r for r in point["runs"] if r.get("http_status") == 200]
                summary["valid_tool_calls"] = sum(
                    1 for r in ok if any(t.get("name") == "get_weather" and
                                         "paris" in str((t.get("arguments") or {}).get("city", "")).lower()
                                         for t in r.get("tool_calls", [])))
            point["summary"] = summary
            point["status"] = ("ok" if summary and summary["ok_runs"] == n_runs
                               else ("partial" if summary else "failed"))
            point["finished"] = c.now()
            log.log(f"[{label}] status={point['status']} summary={json.dumps(point['summary'])}")
    except Exception as e:
        ctx_rec["error"] = f"{type(e).__name__}: {e}"
        log.log(f"[{short}] CONTEXT ERROR: {ctx_rec['error']}")
    finally:
        if srv and srv.get("ok"):
            ctx_rec["stop"] = b.stop_server(srv)
            log.log(f"[{short}] stopped: {json.dumps(ctx_rec['stop'])}")
        else:
            c.kill_all()
            time.sleep(1.0)
        ctx_rec["finished"] = c.now()
        c.write_json(out_paths(model_key)[1], results)


def main():
    global log
    ap = argparse.ArgumentParser(description="Phase 9 prompt-type speed rows (4B or Ornith)")
    ap.add_argument("--model", required=True, choices=("4b", "ornith"))
    ap.add_argument("--contexts", default=None, help="comma list e.g. 32768,131072,262144")
    ap.add_argument("--workloads", default="short-chat,code-task,tool-call")
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()
    model_key = args.model
    if args.contexts:
        contexts = [int(x) for x in args.contexts.split(",") if x.strip()]
    else:
        contexts = [32768, 131072, 262144] if model_key == "4b" else [4096, 32768, 131072, 262144]
    workloads = [s.strip() for s in args.workloads.split(",") if s.strip()]
    out_txt, out_json = out_paths(model_key)
    log = c.Tee(out_txt, append=True)
    log.log(f"\n=== Phase 9 prompt-type rows started {c.now()} model={model_key} contexts={contexts} workloads={workloads} ===")
    c.kill_all()
    time.sleep(1.0)
    if out_json.exists():
        results = json.loads(out_json.read_text(encoding="utf-8"))
    else:
        results = {"started": c.now(), "build": "b13435 (0c93da0d7)", "model_key": model_key,
                   "engine": "llama.cpp prebuilt Windows CUDA 13.5",
                   "method": {
                       "direct_server": True, "port": 8081 if model_key == "4b" else 8083,
                       "kv": "q8_0", "flash_attn": "on", "temperature": 0, "seed": 42,
                       "max_tokens": 128, "ignore_eos": "true except tool-call (grammar; EOS allowed)",
                       "cache_prompt": False, "thinking": "off", "runs_per_point": args.runs,
                       "plain": True, "workloads": "same prompts/tools as phase3_extra_bench.py",
                       "vram": "nvidia-smi memory.used whole GPU (includes desktop apps)",
                   },
                   "gpu_idle_before": c.gpu_mem(), "contexts": {}}
    results.setdefault("sessions", []).append({"started": c.now(), "contexts": contexts, "workloads": workloads,
                                               "gpu_idle_before": c.gpu_mem(), "ram_idle_before": c.ram_status()})
    log.log(f"idle before: gpu={c.gpu_mem()} ram={c.ram_status()}")
    for ctx in contexts:
        run_context(model_key, ctx, workloads, args.runs, results)
        c.write_json(out_json, results)
    results["updated"] = c.now()
    results["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                              "llama_swap_processes": c.swap_count(),
                              "llama_server_processes": c.llama_server_count()}
    c.write_json(out_json, results)
    log.log("\n=== SUMMARY ===")
    for short, ctx_rec in results.get("contexts", {}).items():
        for label, p in (ctx_rec.get("points") or {}).items():
            s = p.get("summary") or {}
            log.log(f"{model_key} {label}: status={p.get('status')} tps_runs={s.get('tps_runs')} median={s.get('tps_median')} "
                    f"floor50={s.get('floor_result')} gpu_max={s.get('gpu_used_mib_max')} ram_max={s.get('ram_used_gb_max')} "
                    f"wall_med={s.get('wall_s_median')}"
                    + (f" valid_tool_calls={s.get('valid_tool_calls')}" if 'valid_tool_calls' in s else ""))
    log.log(f"=== Phase 9 prompt-type rows done {c.now()} final={json.dumps(results['final_state'])} ===")
    log.close()


if __name__ == "__main__":
    main()
