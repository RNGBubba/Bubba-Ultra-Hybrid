#!/usr/bin/env python3
"""Focused retest of #32348 with a realistic weather prompt (Bubba 4B, b13435).

Original Phase 2 check used an unrelated greeting ("Hello, how are you?") with
tool_choice=required. This retest uses a weather request that matches the tool.
Thinking on/off x prompt cache on/off, 2 identical cache-on requests + 1 cache-off.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase2_common import (  # noqa: E402
    LOGS, Server, Tee, now, gpu_mem, ram_status, request_json, write_json,
    stop_all_llama, llama_process_count, log_highlights,
)

OUT_TXT = LOGS / "phase2-retest-required.txt"
OUT_JSON = LOGS / "phase2-retest-required.json"
log = Tee(OUT_TXT)
results = {
    "started": now(),
    "build": "b13435 (0c93da0d7)",
    "check": "#32348 tool_choice=required with prompt-cache reuse, realistic weather prompt",
    "prompt": "What is the weather in Paris right now? Use the get_weather tool.",
    "requests": [],
}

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


def brief(resp):
    if not isinstance(resp, dict) or "choices" not in resp:
        return {"raw": str(resp)[:1200]}
    ch = resp["choices"][0]
    msg = ch.get("message", {})
    return {
        "finish_reason": ch.get("finish_reason"),
        "content": (msg.get("content") or "")[:800],
        "reasoning_content": (msg.get("reasoning_content") or "")[:800],
        "reasoning_chars": len(msg.get("reasoning_content") or ""),
        "tool_calls": msg.get("tool_calls") or [],
        "usage": resp.get("usage"),
        "timings": resp.get("timings"),
    }


def parse_calls(tc_list):
    out = []
    for tc in tc_list or []:
        fn = tc.get("function", {}) if isinstance(tc, dict) else {}
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {"_raw": args}
        out.append({"id": tc.get("id"), "name": fn.get("name"), "arguments": args})
    return out


def send(name, body):
    st, resp, el = request_json("POST", "/v1/chat/completions", body, timeout=600)
    write_json(LOGS / f"phase2-resp-reqcache2-{name}.json",
               {"status": st, "elapsed_s": round(el, 3), "response": resp})
    return st, resp, el


def main():
    log.log(f"=== Phase 2 #32348 retest started {now()} ===")
    log.log(f"prompt: {results['prompt']}")
    srv = Server("retest-required-4k", ctx_size=4096, extra_args=[],
                 log_path=LOGS / "phase2-server-retest-required-4k.log")
    with srv:
        info = srv.info()
        log.log(f"server info: load_s={info['load_seconds_to_health']}, gpu_before={info['gpu_before']}, "
                f"gpu_after={info['gpu_after_load']}, ram_after={info['ram_after_load']}")
        log.log("server log highlights: " + json.dumps([
            h for h in info["highlights"]
            if any(s in h.lower() for s in ("build 13435", "cuda0", "model loaded", "listening"))
        ][:4]))
        results["server"] = info
        summary = {}
        for thinking in (False, True):
            tkey = "think_on" if thinking else "think_off"
            base = {
                "model": "bubba-4b",
                "messages": [{"role": "user", "content": results["prompt"]}],
                "tools": TOOLS,
                "tool_choice": "required",
                "parallel_tool_calls": False,
                "temperature": 0,
                "max_tokens": 512,
                "chat_template_kwargs": {"enable_thinking": thinking},
            }
            entries = []
            for label, cache in (("cache-r1", True), ("cache-r2", True), ("nocache", False)):
                body = dict(base, cache_prompt=cache)
                st, resp, el = send(f"{tkey}-{label}", body)
                b = brief(resp)
                parsed = parse_calls(b.get("tool_calls"))
                calls = bool(parsed)
                entry = {
                    "thinking": tkey, "label": label, "cache_prompt": cache,
                    "status": st, "elapsed_s": round(el, 2),
                    "finish_reason": b.get("finish_reason"),
                    "tool_calls": parsed, "reached_tool_call": calls,
                    "cache_n": (b.get("timings") or {}).get("cache_n"),
                    "prompt_tokens": (b.get("usage") or {}).get("prompt_tokens"),
                    "completion_tokens": (b.get("usage") or {}).get("completion_tokens"),
                    "reasoning_chars": b.get("reasoning_chars"),
                    "content_excerpt": b.get("content", "")[:300],
                    "reasoning_excerpt": b.get("reasoning_content", "")[:300],
                }
                results["requests"].append(entry)
                entries.append(entry)
                log.log(f"{tkey} {label}: HTTP {st}, {el:.2f}s, finish={entry['finish_reason']}, "
                        f"calls={parsed}, cache_n={entry['cache_n']}, "
                        f"prompt={entry['prompt_tokens']}, completion={entry['completion_tokens']}, "
                        f"reasoning_chars={entry['reasoning_chars']}, content={entry['content_excerpt']!r}")
            cache_reused = bool((entries[1].get("cache_n") or 0) > 0)
            summary[tkey] = {
                "cache_reused_on_second": cache_reused,
                "cache_on_calls": [e["reached_tool_call"] for e in entries[:2]],
                "nocache_call": entries[2]["reached_tool_call"],
                "all_required_checks_reached_tool_call": all(e["reached_tool_call"] for e in entries),
                "fail_on_cache_reuse_issue": bool(cache_reused and (not entries[1]["reached_tool_call"]) and entries[2]["reached_tool_call"]),
            }
        results["summary"] = summary
        log.log("retest summary: " + json.dumps(summary))
    after = srv.stop()
    results["after_stop"] = after
    log.log("after stop: " + json.dumps(after))
    time.sleep(1)
    results["final"] = {"finished": now(), "gpu": gpu_mem(), "ram": ram_status(),
                         "llama_server_processes": llama_process_count()}
    log.log("final state: " + json.dumps(results["final"]))
    log.log(f"=== Phase 2 #32348 retest done {now()} ===")
    write_json(OUT_JSON, results)
    log.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log.log(f"FATAL: {type(e).__name__}: {e}")
        stop_all_llama()
        log.log(f"state: gpu={gpu_mem()} procs={llama_process_count()}")
        log.close()
        raise
