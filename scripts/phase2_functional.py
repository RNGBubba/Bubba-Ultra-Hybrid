#!/usr/bin/env python3
"""Phase 2 functional tests and llama.cpp bug pre-flight checks for Bubba 4B (b13435)."""
import base64
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase2_common import (  # noqa: E402
    LOGS, TMP, MODEL_4B, MMPROJ_4B, Server, Tee, now, gpu_mem, ram_status,
    request_json, write_json, make_png, log_highlights, stop_all_llama, llama_process_count,
)

OUT_TXT = LOGS / "phase2-functional.txt"
OUT_JSON = LOGS / "phase2-functional.json"
log = Tee(OUT_TXT)
results = {"started": now(), "build": "b13435 (0c93da0d7)",
           "engine": "llama.cpp prebuilt Windows CUDA 13.5", "tests": {}, "server_runs": []}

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


def brief_chat(resp):
    if not isinstance(resp, dict) or "choices" not in resp:
        return {"raw": str(resp)[:1200]}
    ch = resp["choices"][0]
    msg = ch.get("message", {})
    out = {
        "finish_reason": ch.get("finish_reason"),
        "content": (msg.get("content") or "")[:1200],
        "reasoning_content": (msg.get("reasoning_content") or "")[:1200],
        "reasoning_chars": len(msg.get("reasoning_content") or ""),
        "content_chars": len(msg.get("content") or ""),
        "tool_calls": msg.get("tool_calls") or [],
        "usage": resp.get("usage"),
        "timings": resp.get("timings"),
        "system_fingerprint": resp.get("system_fingerprint"),
    }
    return out


def parse_tool_calls(tc_list):
    parsed = []
    for tc in tc_list or []:
        fn = tc.get("function", {}) if isinstance(tc, dict) else {}
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                args_obj = json.loads(args)
            except Exception:
                args_obj = {"_raw": args}
        else:
            args_obj = args
        parsed.append({"id": tc.get("id"), "name": fn.get("name"), "arguments": args_obj})
    return parsed


def send_chat(name, body, timeout=600, save_full=True):
    status, resp, elapsed = request_json("POST", "/v1/chat/completions", body, timeout=timeout)
    if save_full:
        write_json(LOGS / f"phase2-resp-{name}.json", {"status": status, "elapsed_s": round(elapsed, 3), "response": resp})
    return status, resp, elapsed


def run_thinking_toggle():
    log.log("\n## 1-2. Chat + thinking toggle (#20182)")
    prompt = "What is 17 + 25? Answer with just the number."
    # Thinking on (default)
    body_on = {
        "model": "bubba-4b",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": 768,
        "cache_prompt": False,
    }
    st, resp, el = send_chat("chat-thinking-on", body_on)
    b_on = brief_chat(resp)
    log.log(f"thinking-on: HTTP {st}, {el:.2f}s, finish={b_on.get('finish_reason')}, "
            f"reasoning_chars={b_on.get('reasoning_chars')}, content={b_on.get('content')!r}, "
            f"usage={b_on.get('usage')}, timings={b_on.get('timings')}")
    # Thinking off via chat_template_kwargs
    body_off = {
        "model": "bubba-4b",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": 64,
        "cache_prompt": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    st2, resp2, el2 = send_chat("chat-thinking-off", body_off)
    b_off = brief_chat(resp2)
    log.log(f"thinking-off: HTTP {st2}, {el2:.2f}s, finish={b_off.get('finish_reason')}, "
            f"reasoning_chars={b_off.get('reasoning_chars')}, content={b_off.get('content')!r}, "
            f"usage={b_off.get('usage')}, timings={b_off.get('timings')}")
    content_on = b_on.get("content", "")
    reasoning_on = b_on.get("reasoning_content", "")
    content_off = b_off.get("content", "")
    reasoning_off = b_off.get("reasoning_content", "")
    think_on_ok = st == 200 and ("42" in content_on or "42" in reasoning_on) and len(reasoning_on) > 0
    think_off_ok = st2 == 200 and "42" in content_off and len(reasoning_off) == 0 and "<think>" not in content_off
    results["tests"]["thinking_toggle"] = {
        "on": b_on, "off": b_off, "on_status": st, "off_status": st2,
        "pass": bool(think_on_ok and think_off_ok),
        "note": "PASS = thinking on gives reasoning_content and 42; thinking off gives 42 with no reasoning_content and no <think> tags.",
    }
    log.log(f"thinking toggle result: {'PASS' if think_on_ok and think_off_ok else 'FAIL'} "
            f"(on_ok={think_on_ok}, off_ok={think_off_ok})")


def run_tool_matrix():
    log.log("\n## 3. Tool call matrix: thinking on/off x prompt cache on/off (#20614, #20837)")
    matrix = {}
    prompt = "Call the get_weather tool for Paris now. You must use the tool; do not answer directly."
    for thinking in (True, False):
        for cache in (True, False):
            key = f"think_{'on' if thinking else 'off'}_cache_{'on' if cache else 'off'}"
            body = {
                "model": "bubba-4b",
                "messages": [
                    {"role": "system", "content": "You must call the provided tool when the user asks for it."},
                    {"role": "user", "content": prompt},
                ],
                "tools": TOOLS,
                "tool_choice": "auto",
                "parallel_tool_calls": False,
                "temperature": 0,
                "max_tokens": 768,
                "cache_prompt": cache,
                "chat_template_kwargs": {"enable_thinking": thinking},
            }
            logs = []
            first_resp = None
            for attempt in (1, 2):
                st, resp, el = send_chat(f"tool-{key}-r{attempt}", body)
                b = brief_chat(resp)
                parsed = parse_tool_calls(b.get("tool_calls"))
                raw_text = (b.get("content", "") or "") + "\n" + (b.get("reasoning_content", "") or "")
                xml_marker = ("<tool_call>" in raw_text) or ("</tool_call>" in raw_text)
                valid_call = any(
                    p["name"] == "get_weather" and isinstance(p["arguments"], dict)
                    and "paris" in str(p["arguments"].get("city", "")).lower()
                    for p in parsed
                )
                entry = {
                    "attempt": attempt, "status": st, "elapsed_s": round(el, 2),
                    "finish_reason": b.get("finish_reason"),
                    "parsed_tool_calls": parsed, "xml_in_text": bool(xml_marker),
                    "content_excerpt": b.get("content", "")[:500],
                    "reasoning_excerpt": b.get("reasoning_content", "")[:500],
                    "usage": b.get("usage"), "timings": b.get("timings"),
                    "valid_call": valid_call,
                }
                logs.append(entry)
                if attempt == 1:
                    first_resp = resp
                log.log(f"{key} r{attempt}: HTTP {st}, finish={b.get('finish_reason')}, "
                        f"tool_calls={parsed}, xml={xml_marker}, cache_n={(b.get('timings') or {}).get('cache_n')}, "
                        f"valid={valid_call}")
            cached_run = logs[1].get("timings") or {}
            cache_reused = bool(cached_run.get("cache_n", 0) and cached_run.get("cache_n", 0) > 0)
            if cache:
                # A cache-on test is meaningful only if the second request reused cache tokens.
                pass_here = (logs[0]["valid_call"] and logs[1]["valid_call"]
                             and not logs[0]["xml_in_text"] and not logs[1]["xml_in_text"]
                             and cache_reused)
            else:
                pass_here = logs[0]["valid_call"] and logs[1]["valid_call"] and not logs[0]["xml_in_text"] and not logs[1]["xml_in_text"]
            matrix[key] = {"requests": logs, "cache_reused_on_second": cache_reused,
                           "pass": bool(pass_here)}
    results["tests"]["tool_matrix"] = matrix
    log.log("tool matrix summary: " + json.dumps({k: {"pass": v["pass"], "cache_reused": v["cache_reused_on_second"]} for k, v in matrix.items()}))

    # Follow-up turn for one successful call (thinking off, cache off)
    key = "think_off_cache_off"
    r0 = matrix[key]["requests"][0]
    if r0["valid_call"]:
        tc = r0["parsed_tool_calls"][0]
        # get raw tool_call entry for tool_call_id
        st_f, resp_f, _ = send_chat(f"tool-{key}-r1", {
            "model": "bubba-4b", "messages": [{"role": "user", "content": prompt}],
            "tools": TOOLS, "tool_choice": "auto", "parallel_tool_calls": False,
            "temperature": 0, "max_tokens": 768, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False},
        })
        raw_tc = (resp_f.get("choices", [{}])[0].get("message", {}).get("tool_calls") or [])[0] if isinstance(resp_f, dict) else None
        if raw_tc:
            follow_messages = [
                {"role": "system", "content": "You must call the provided tool when the user asks for it."},
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": None, "tool_calls": [raw_tc]},
                {"role": "tool", "tool_call_id": raw_tc.get("id", "call_1"),
                 "content": json.dumps({"city": "Paris", "temp_c": 22, "condition": "sunny"})},
            ]
            st_ff, resp_ff, el_ff = send_chat("tool-followup", {
                "model": "bubba-4b", "messages": follow_messages, "tools": TOOLS,
                "tool_choice": "auto", "parallel_tool_calls": False, "temperature": 0,
                "max_tokens": 256, "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": False},
            })
            bf = brief_chat(resp_ff)
            follow_ok = st_ff == 200 and ("22" in bf.get("content", "") or "sunny" in bf.get("content", "").lower())
            results["tests"]["tool_followup"] = {"status": st_ff, "elapsed_s": round(el_ff, 2), "brief": bf, "pass": bool(follow_ok)}
            log.log(f"tool follow-up: HTTP {st_ff}, finish={bf.get('finish_reason')}, content={bf.get('content')!r}, pass={follow_ok}")
    return matrix


def run_prefill_check():
    log.log("\n## 4. Prefill with thinking on (#20861)")
    messages = [
        {"role": "user", "content": "What are the names of the planets in the Solar System?"},
        {"role": "assistant", "content": "Answer: "},
    ]
    out = {}
    body_on = {
        "model": "bubba-4b", "messages": messages, "temperature": 0, "max_tokens": 64,
        "cache_prompt": False,
        "chat_template_kwargs": {"enable_thinking": True},
    }
    st, resp, el = send_chat("prefill-thinking-on", body_on)
    b = brief_chat(resp)
    err_text = ""
    if isinstance(resp, dict) and "error" in resp:
        err_text = json.dumps(resp["error"])
    elif isinstance(resp, str):
        err_text = resp
    bug_text = "Assistant response prefill is incompatible with enable_thinking" in err_text
    out["thinking_on"] = {"status": st, "elapsed_s": round(el, 2), "brief": b, "error_text": err_text,
                          "bug_error_present": bug_text}
    log.log(f"prefill thinking on: HTTP {st}, error_text={err_text[:400]!r}, keys={list(resp.keys()) if isinstance(resp, dict) else type(resp).__name__}, "
            f"finish={b.get('finish_reason')}, content={b.get('content', '')[:200]!r}")

    body_off = dict(body_on)
    body_off["chat_template_kwargs"] = {"enable_thinking": False}
    st2, resp2, el2 = send_chat("prefill-thinking-off", body_off)
    b2 = brief_chat(resp2)
    err_text2 = ""
    if isinstance(resp2, dict) and "error" in resp2:
        err_text2 = json.dumps(resp2["error"])
    elif isinstance(resp2, str):
        err_text2 = resp2
    out["thinking_off"] = {"status": st2, "elapsed_s": round(el2, 2), "brief": b2, "error_text": err_text2}
    log.log(f"prefill thinking off: HTTP {st2}, error_text={err_text2[:400]!r}, "
            f"finish={b2.get('finish_reason')}, content={b2.get('content', '')[:300]!r}")
    results["tests"]["prefill_20861"] = out
    # PASS for the bug check = no 400 error with thinking on. If it errors, workaround is thinking off.
    return out


def run_tool_required_cache_check():
    log.log("\n## 5. tool_choice=required with prompt-cache reuse (#32348)")
    out = {}
    for thinking in (False, True):
        tkey = "think_off" if not thinking else "think_on"
        base = {
            "model": "bubba-4b",
            "messages": [
                {"role": "user", "content": "Hello, how are you?"},
            ],
            "tools": TOOLS,
            "tool_choice": "required",
            "parallel_tool_calls": False,
            "temperature": 0,
            "max_tokens": 512,
            "chat_template_kwargs": {"enable_thinking": thinking},
        }
        req_log = []
        # two identical requests with cache_prompt=true so the second reuses prompt cache
        cache_body = dict(base, cache_prompt=True)
        for attempt in (1, 2):
            st, resp, el = send_chat(f"reqcache-{tkey}-cache-r{attempt}", cache_body)
            b = brief_chat(resp)
            parsed = parse_tool_calls(b.get("tool_calls"))
            req_log.append({
                "attempt": attempt, "cache_prompt": True, "status": st, "elapsed_s": round(el, 2),
                "finish_reason": b.get("finish_reason"), "tool_calls": parsed,
                "content_excerpt": b.get("content", "")[:400],
                "reasoning_chars": b.get("reasoning_chars"),
                "usage": b.get("usage"), "timings": b.get("timings"),
                "reached_tool_call": any(p["name"] == "get_weather" for p in parsed),
            })
            log.log(f"required {tkey} cache r{attempt}: HTTP {st}, finish={b.get('finish_reason')}, "
                    f"calls={parsed}, cache_n={(b.get('timings') or {}).get('cache_n')}, "
                    f"prompt_tokens={(b.get('usage') or {}).get('prompt_tokens')}, completion={(b.get('usage') or {}).get('completion_tokens')}")
        cache_off_body = dict(base, cache_prompt=False)
        st, resp, el = send_chat(f"reqcache-{tkey}-nocache", cache_off_body)
        b = brief_chat(resp)
        parsed = parse_tool_calls(b.get("tool_calls"))
        req_log.append({
            "attempt": "nocache", "cache_prompt": False, "status": st, "elapsed_s": round(el, 2),
            "finish_reason": b.get("finish_reason"), "tool_calls": parsed,
            "content_excerpt": b.get("content", "")[:400],
            "reasoning_chars": b.get("reasoning_chars"),
            "usage": b.get("usage"), "timings": b.get("timings"),
            "reached_tool_call": any(p["name"] == "get_weather" for p in parsed),
        })
        log.log(f"required {tkey} no-cache: HTTP {st}, finish={b.get('finish_reason')}, "
                f"calls={parsed}, cache_n={(b.get('timings') or {}).get('cache_n')}")
        cache_reuse_second = bool((req_log[1].get("timings") or {}).get("cache_n", 0))
        cached_fail = not req_log[1]["reached_tool_call"]
        control_ok = req_log[2]["reached_tool_call"]
        out[tkey] = {"requests": req_log, "cache_reused_on_second": cache_reuse_second,
                     "cached_request_reached_tool_call": req_log[1]["reached_tool_call"],
                     "nocache_reached_tool_call": control_ok,
                     "fail_on_cache_reuse": bool(cached_fail and cache_reuse_second and control_ok)}
    results["tests"]["tool_required_32348"] = out
    log.log("required tool summary: " + json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "requests"} for k, v in out.items()}))


def run_image_test():
    log.log("\n## 6. Image question with mmproj")
    image_path = make_png(TMP / "phase2-image-red-square.png")
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    body = {
        "model": "bubba-4b",
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": "What color is the square in this image? Answer with one word."},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}},
            ],
        }],
        "temperature": 0, "max_tokens": 128, "cache_prompt": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    srv = Server("image-4k", ctx_size=4096, mmproj=MMPROJ_4B,
                 extra_args=["-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"],
                 log_path=LOGS / "phase2-server-image-4k.log")
    log.log(f"starting server with mmproj at 4k, q8_0 KV ...")
    with srv:
        info = srv.info()
        log.log(f"server info: load_s={info['load_seconds_to_health']}, gpu_before={info['gpu_before']}, "
                f"gpu_after={info['gpu_after_load']}, ram_after={info['ram_after_load']}")
        for h in info["highlights"]:
            if any(s.lower() in h.lower() for s in ("mmproj", "multimodal", "model loaded", "CUDA0", "KV cache", "model buffer", "listening", "error", "failed", "clip")):
                log.log("  LOG: " + h[:250])
        results["server_runs"].append({"image_4k": info})
        st, resp, el = send_chat("image-red-square", body, timeout=300)
        b = brief_chat(resp)
        text = (b.get("content", "") or "") + " " + (b.get("reasoning_content", "") or "")
        pass_img = st == 200 and "red" in text.lower()
        results["tests"]["image"] = {"status": st, "elapsed_s": round(el, 2), "brief": b,
                                     "image_path": str(image_path), "pass": bool(pass_img)}
        log.log(f"image question: HTTP {st}, {el:.2f}s, finish={b.get('finish_reason')}, "
                f"content={b.get('content')!r}, pass={pass_img}")
        log.log(f"VRAM with mmproj: {gpu_mem()}")
    after = srv.stop()
    results["server_runs"].append({"image_4k_stop": after})
    log.log(f"after image server stop: {after}")


def main():
    log.log(f"=== Phase 2 functional tests started {now()} ===")
    # Text server at 4k, default fp16 KV like the Phase 1 config
    srv = Server("functional-4k", ctx_size=4096,
                 extra_args=[], log_path=LOGS / "phase2-server-functional-4k.log")
    log.log("starting text server 4B 4k default fp16 KV on 127.0.0.1:8081 ...")
    with srv:
        info = srv.info()
        log.log(f"server info: load_s={info['load_seconds_to_health']}, gpu_before={info['gpu_before']}, "
                f"gpu_after={info['gpu_after_load']}, ram_after={info['ram_after_load']}")
        for h in info["highlights"]:
            log.log("  LOG: " + h[:250])
        results["server_runs"].append({"functional_4k": info})
        st, models, _ = request_json("GET", "/v1/models", timeout=15)
        log.log(f"/v1/models: HTTP {st}, {json.dumps(models)[:500]}")
        results["v1_models"] = models
        run_thinking_toggle()
        run_tool_matrix()
        run_prefill_check()
        run_tool_required_cache_check()
    after = srv.stop()
    results["server_runs"].append({"functional_4k_stop": after})
    log.log(f"after functional server stop: {after}")

    run_image_test()

    # final clean state check
    time.sleep(2)
    results["final"] = {
        "finished": now(),
        "gpu": gpu_mem(),
        "ram": ram_status(),
        "llama_server_processes": llama_process_count(),
    }
    log.log(f"=== Phase 2 functional tests done {now()} ===")
    log.log("final state: " + json.dumps(results["final"]))
    write_json(OUT_JSON, results)
    log.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log.log(f"FATAL: {type(e).__name__}: {e}")
        try:
            log.log("stopping any llama-server...")
            stop_all_llama()
            log.log(f"state: gpu={gpu_mem()} procs={llama_process_count()}")
        except Exception as e2:
            log.log(f"cleanup error: {e2}")
        log.close()
        raise
