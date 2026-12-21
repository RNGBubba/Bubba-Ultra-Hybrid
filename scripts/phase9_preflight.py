#!/usr/bin/env python3
"""Phase 9 llama.cpp pre-flight / bug battery on the final build (b13435).

Re-runs the checks Phase 2 ran for Bubba 4B (phase2_functional.py +
phase2_retest_required.py), the Phase 3 2B/0.8B thinking-toggle check (#20833)
and the Phase 4 Ornith checks (phase4_preflight.py), plus the unrelated-greeting
tool_choice=required edge case on Ornith. All results are kept, pass or fail.

Direct llama-server.exe on CUDA, one model at a time:
  4B functional 4k default KV (#24737, #20182, #20614, #20837, follow-up, #20861,
                               #32348 edge + realistic retest, tool follow-up)
  4B image 4k q8_0 KV + mmproj (red square)
  0.8B and 2B slot toggle 4k q8_0 KV (#20833)
  Ornith 9B 4k q8_0 KV (#24737, #20182, #20837, #32348 realistic + edge, #20861)
  #21919 long-prompt tokenizer check: read from logs/phase9-bench-4b.json (256k/128k rows)

Evidence: logs/phase9-preflight.txt/.json,
logs/bench-responses/phase9-preflight-*.json,
logs/phase9-server-preflight-*.log.
"""
import argparse
import base64
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402
from phase2_common import make_png  # noqa: E402

OUT_TXT = c.LOGS / "phase9-preflight.txt"
OUT_JSON = c.LOGS / "phase9-preflight.json"
RESP_DIR = c.LOGS / "bench-responses"
RESP_DIR.mkdir(exist_ok=True)
ORNITH = c.MODELS / "Ornith-1.5-9B-Q4_K_M.gguf"
MMPROJ = c.MODELS / "mmproj-Qwen3.5-4B-Q8_0.gguf"
MTP_4B = c.MODELS / "mtp-Qwen3.5-4B-Q4_0.gguf"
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
WEATHER_PROMPT = "What is the weather in Paris right now? Use the get_weather tool."
EARCH = re.compile(r"\b(error|failed|fatal|abort|exception)\b", re.I)
log = None
results = None


def scan_log(path):
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    err = [ln.strip()[:240] for ln in lines if EARCH.search(ln) and "unused tensor" not in ln]
    build = [ln.strip()[:240] for ln in lines if "build 13435" in ln]
    unused = [ln.strip()[:200] for ln in lines if "unused tensor" in ln]
    loaded = any("model loaded" in ln.lower() for ln in lines)
    keys = ("CUDA0 model buffer", "CUDA0 KV buffer", "CUDA0 RS buffer", "CUDA0 compute buffer",
            "draft model", "draft-mtp", "draft KV", "h_nextn", "multimodal", "mmproj")
    buf = [ln.strip()[:240] for ln in lines if any(k.lower() in ln.lower() for k in keys)]
    return {"loaded": bool(loaded), "error_lines": err[:30], "build_lines": build[:2],
            "unused_tensor_warnings": len(unused), "unused_sample": unused[:2], "buffer_lines": buf[:30],
            "log_tail": [ln.strip()[:240] for ln in lines[-15:]]}


def start_server(name, model_file, alias, port, ctx, extra_args, log_path=None, timeout=300, kill_first=True):
    if kill_first:
        c.kill_all()
        time.sleep(1.0)
    gpu_before = c.gpu_mem()
    ram_before = c.ram_status()
    log_path = Path(log_path) if log_path else c.LOGS / f"phase9-server-preflight-{name}.log"
    args = [str(c.SERVER_BIN), "--host", c.HOST, "--port", str(port), "--model", str(model_file),
            "--alias", alias, "--ctx-size", str(ctx), "--n-gpu-layers", "99", "-lv", "4", "--jinja"]
    args += list(extra_args or [])
    logf = open(log_path, "w", encoding="utf-8", errors="replace")
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    t0 = time.perf_counter()
    p = subprocess.Popen(args, cwd=str(c.ROOT), stdout=logf, stderr=subprocess.STDOUT, creationflags=creation)
    while time.perf_counter() - t0 < timeout:
        if p.poll() is not None:
            logf.close()
            return {"ok": False, "error": f"server exited early code={p.returncode}", "log_path": str(log_path),
                    "scan": scan_log(log_path)}
        st, _b, _e = c.http_request("GET", f"http://{c.HOST}:{port}/health", timeout=2)
        if st == 200:
            load_s = round(time.perf_counter() - t0, 3)
            return {"ok": True, "proc": p, "logf": logf, "load_s": load_s, "port": port,
                    "alias": alias, "model_file": str(model_file), "ctx": ctx, "gpu_before": gpu_before,
                    "ram_before": ram_before, "gpu_after_load": c.gpu_mem(),
                    "ram_after_load": c.ram_status(), "log_path": str(log_path),
                    "scan": scan_log(log_path), "extra_args": list(extra_args or [])}
        time.sleep(0.3)
    try:
        logf.close()
    except Exception:
        pass
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=5)
        except Exception:
            p.kill()
    return {"ok": False, "error": f"health timeout after {timeout}s", "log_path": str(log_path),
            "scan": scan_log(log_path)}


def stop_server(srv):
    p = srv.get("proc")
    if p is not None:
        try:
            p.terminate()
            p.wait(timeout=8)
        except Exception:
            try:
                p.kill()
                p.wait(timeout=5)
            except Exception:
                pass
    lf = srv.get("logf")
    if lf is not None:
        try:
            lf.close()
        except Exception:
            pass
    c.kill_all()
    time.sleep(2.0)
    return {"gpu": c.gpu_mem(), "ram": c.ram_status(),
            "llama_swap_processes": c.swap_count(), "llama_server_processes": c.llama_server_count()}


def brief(resp):
    if not isinstance(resp, dict) or "choices" not in resp:
        return {"raw": str(resp)[:1000]}
    ch = resp["choices"][0]
    msg = ch.get("message", {})
    return {
        "finish_reason": ch.get("finish_reason"),
        "content": (msg.get("content") or "")[:800],
        "reasoning_content": (msg.get("reasoning_content") or "")[:800],
        "reasoning_chars": len(msg.get("reasoning_content") or ""),
        "content_chars": len(msg.get("content") or ""),
        "tool_calls": msg.get("tool_calls") or [],
        "usage": resp.get("usage"), "timings": resp.get("timings"),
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


XML_TOOL_MARKERS = ("<tool_call", "</tool_call", "<function_calls", "</function_calls")


def xml_tool_call_in_text(text):
    """True when model text carries an XML tool-call block (tool_call or function_calls)."""
    low = str(text or "").lower()
    return any(marker in low for marker in XML_TOOL_MARKERS)


def post(port, body, tag, timeout=900, save=True):
    st, resp, el = c.http_request("POST", f"http://{c.HOST}:{port}/v1/chat/completions", body, timeout=timeout)
    if save:
        c.write_json(RESP_DIR / f"phase9-preflight-{tag}.json",
                     {"request": body, "http_status": st, "elapsed_s": el, "response": resp})
    return st, resp, el


def tool_request(port, model, prompt, thinking, cache_prompt, tool_choice, max_tokens, tag):
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You must call the provided tool when the user asks for it."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0, "seed": 42, "max_tokens": max_tokens, "cache_prompt": cache_prompt,
        "tools": TOOLS, "tool_choice": tool_choice, "parallel_tool_calls": False,
        "chat_template_kwargs": {"enable_thinking": thinking},
    }
    st, resp, el = post(port, body, tag)
    rec = {"tag": tag, "thinking": thinking, "cache_prompt": cache_prompt, "tool_choice": tool_choice,
           "http_status": st, "elapsed_s": round(el, 3)}
    if st == 200 and isinstance(resp, dict):
        ch = (resp.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        content = msg.get("content") or ""
        reasoning = msg.get("reasoning_content") or ""
        calls = parse_calls(msg.get("tool_calls"))
        valid = any(t["name"] == "get_weather" and isinstance(t["arguments"], dict)
                    and "paris" in str(t["arguments"].get("city", "")).lower() for t in calls)
        tim = resp.get("timings") or {}
        rec.update({
            "finish_reason": ch.get("finish_reason"), "tool_calls": calls,
            "valid_weather_call": bool(valid),
            "xml_tool_call_in_text": xml_tool_call_in_text(content + "\n" + reasoning),
            "content_excerpt": content[:400], "reasoning_chars": len(reasoning),
            "completion_tokens": (resp.get("usage") or {}).get("completion_tokens"),
            "prompt_tokens": (resp.get("usage") or {}).get("prompt_tokens"),
            "cache_n": tim.get("cache_n"), "predicted_tps": tim.get("predicted_per_second"),
        })
    else:
        rec["error"] = str(resp)[:500]
    return rec


def log_rec(rec):
    log.log(f"  {rec['tag']}: HTTP {rec.get('http_status')} {rec.get('elapsed_s')}s finish={rec.get('finish_reason')} "
            f"valid_call={rec.get('valid_weather_call')} xml={rec.get('xml_tool_call_in_text')} "
            f"reasoning_chars={rec.get('reasoning_chars')} completion={rec.get('completion_tokens')} "
            f"cache_n={rec.get('cache_n')} content={str(rec.get('content_excerpt', ''))[:90]!r} error={rec.get('error')}")


def save():
    c.write_json(OUT_JSON, results)


def run_4b_functional():
    log.log("\n=== 1. Bubba 4B functional + bug battery (4k, default fp16 KV, port 8081) ===")
    srv = start_server("4b-functional", c.MODEL_4B, "bubba-4b", 8081, 4096, [])
    out = {"started": c.now()}
    results["checks"]["4b_functional"] = out
    if not srv.get("ok"):
        out["error"] = srv.get("error"); out["scan"] = srv.get("scan")
        log.log("  SERVER LOAD FAILED: " + str(srv.get("error")))
        save(); return
    try:
        scan = srv["scan"]
        out["server"] = {k: srv[k] for k in ("load_s", "gpu_before", "gpu_after_load", "ram_before",
                                             "ram_after_load", "log_path", "extra_args")}
        out["server"]["build_lines"] = scan["build_lines"]
        out["checks"] = {}
        out["checks"]["24737_load"] = {"pass": bool(scan["loaded"] and not scan["error_lines"]),
                                       "loaded": scan["loaded"], "error_lines": scan["error_lines"],
                                       "build_lines": scan["build_lines"]}
        log.log(f"  loaded in {srv['load_s']}s; gpu_after={srv['gpu_after_load']}; build={scan['build_lines'][:1]}")
        log.log(f"  #24737 load: pass={out['checks']['24737_load']['pass']} loaded={scan['loaded']} errors={len(scan['error_lines'])}")
        st, models, _ = c.http_request("GET", "http://127.0.0.1:8081/v1/models", timeout=15)
        out["v1_models"] = {"status": st, "body": models}
        log.log(f"  /v1/models: HTTP {st} {str(models)[:200]}")

        # ---- #20182 thinking toggle ----
        prompt = "What is 17 + 25? Answer with just the number."
        st_on, resp_on, el_on = post(8081, {"model": "bubba-4b", "messages": [{"role": "user", "content": prompt}],
                                            "temperature": 0, "max_tokens": 768, "cache_prompt": False}, "4b-chat-thinking-on")
        b_on = brief(resp_on)
        st_off, resp_off, el_off = post(8081, {"model": "bubba-4b", "messages": [{"role": "user", "content": prompt}],
                                               "temperature": 0, "max_tokens": 64, "cache_prompt": False,
                                               "chat_template_kwargs": {"enable_thinking": False}}, "4b-chat-thinking-off")
        b_off = brief(resp_off)
        on_ok = st_on == 200 and ("42" in (b_on.get("content", "") + b_on.get("reasoning_content", ""))) and b_on.get("reasoning_chars", 0) > 0
        off_ok = (st_off == 200 and "42" in b_off.get("content", "") and b_off.get("reasoning_chars", 0) == 0
                  and "<think>" not in b_off.get("content", ""))
        out["checks"]["20182_thinking_toggle"] = {
            "pass": bool(on_ok and off_ok), "on": {k: b_on.get(k) for k in ("finish_reason", "content", "reasoning_chars", "usage")},
            "off": {k: b_off.get(k) for k in ("finish_reason", "content", "reasoning_chars", "usage")},
            "on_status": st_on, "off_status": st_off}
        log.log(f"  #20182 toggle: pass={on_ok and off_ok} on_reasoning={b_on.get('reasoning_chars')} on_content={b_on.get('content')!r} "
                f"off_reasoning={b_off.get('reasoning_chars')} off_content={b_off.get('content')!r}")

        # ---- #20614 + #20837 tool matrix (2 identical requests per combo) ----
        matrix = {}
        tool_prompt = "Call the get_weather tool for Paris now. You must use the tool; do not answer directly."
        for thinking in (True, False):
            for cache in (True, False):
                key = f"think_{'on' if thinking else 'off'}_cache_{'on' if cache else 'off'}"
                body = {"model": "bubba-4b",
                        "messages": [{"role": "system", "content": "You must call the provided tool when the user asks for it."},
                                     {"role": "user", "content": tool_prompt}],
                        "tools": TOOLS, "tool_choice": "auto", "parallel_tool_calls": False,
                        "temperature": 0, "max_tokens": 768, "cache_prompt": cache,
                        "chat_template_kwargs": {"enable_thinking": thinking}}
                reqs = []
                for attempt in (1, 2):
                    st, resp, el = post(8081, body, f"4b-tool-{key}-r{attempt}")
                    b = brief(resp)
                    calls = parse_calls(b.get("tool_calls"))
                    raw = (b.get("content", "") or "") + "\n" + (b.get("reasoning_content", "") or "")
                    valid = any(p["name"] == "get_weather" and isinstance(p["arguments"], dict)
                                and "paris" in str(p["arguments"].get("city", "")).lower() for p in calls)
                    reqs.append({"attempt": attempt, "status": st, "finish_reason": b.get("finish_reason"),
                                 "tool_calls": calls, "valid_call": bool(valid),
                                 "xml_in_text": xml_tool_call_in_text(raw),
                                 "cache_n": (b.get("timings") or {}).get("cache_n"),
                                 "reasoning_chars": b.get("reasoning_chars"),
                                 "usage": b.get("usage"), "elapsed_s": round(el, 2)})
                cache_reused = bool((reqs[1].get("cache_n") or 0) > 0)
                pass_here = all(r["valid_call"] and not r["xml_in_text"] and r["status"] == 200 for r in reqs)
                if cache:
                    pass_here = pass_here and cache_reused
                matrix[key] = {"requests": reqs, "cache_reused_on_second": cache_reused, "pass": bool(pass_here)}
                log.log(f"  #20614/#20837 {key}: pass={pass_here} cache_reused={cache_reused} "
                        f"r1_call={reqs[0]['valid_call']} r2_call={reqs[1]['valid_call']} xml={reqs[0]['xml_in_text']}/{reqs[1]['xml_in_text']} "
                        f"cache_n={reqs[0].get('cache_n')}/{reqs[1].get('cache_n')} finish={reqs[0]['finish_reason']}/{reqs[1]['finish_reason']}")
        out["checks"]["20614_20837_tool_matrix"] = {
            "pass": all(v["pass"] for v in matrix.values()), "combos": matrix}
        log.log(f"  tool matrix overall: pass={out['checks']['20614_20837_tool_matrix']['pass']} "
                f"({sum(1 for v in matrix.values() if v['pass'])}/{len(matrix)} combos)")

        # follow-up turn
        key = "think_off_cache_off"
        if matrix[key]["requests"][0]["valid_call"]:
            st, resp, el = post(8081, {
                "model": "bubba-4b", "messages": [{"role": "user", "content": tool_prompt}],
                "tools": TOOLS, "tool_choice": "auto", "parallel_tool_calls": False,
                "temperature": 0, "max_tokens": 768, "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": False}}, "4b-tool-followup-base")
            raw_tc = ((resp.get("choices") or [{}])[0].get("message", {}).get("tool_calls") or [None])[0] if isinstance(resp, dict) else None
            if raw_tc:
                follow_messages = [
                    {"role": "system", "content": "You must call the provided tool when the user asks for it."},
                    {"role": "user", "content": tool_prompt},
                    {"role": "assistant", "content": None, "tool_calls": [raw_tc]},
                    {"role": "tool", "tool_call_id": raw_tc.get("id", "call_1"),
                     "content": json.dumps({"city": "Paris", "temp_c": 22, "condition": "sunny"})},
                ]
                stf, respf, elf = post(8081, {"model": "bubba-4b", "messages": follow_messages, "tools": TOOLS,
                                               "tool_choice": "auto", "parallel_tool_calls": False,
                                               "temperature": 0, "max_tokens": 256, "cache_prompt": False,
                                               "chat_template_kwargs": {"enable_thinking": False}}, "4b-tool-followup")
                bf = brief(respf)
                ok = stf == 200 and ("22" in bf.get("content", "") or "sunny" in bf.get("content", "").lower())
                out["checks"]["tool_followup"] = {"pass": bool(ok), "status": stf, "finish_reason": bf.get("finish_reason"),
                                                  "content": bf.get("content", "")[:300], "elapsed_s": round(elf, 2)}
                log.log(f"  tool follow-up: pass={ok} HTTP {stf} finish={bf.get('finish_reason')} content={bf.get('content', '')[:160]!r}")

        # ---- #20861 prefill thinking on/off ----
        prefill_msgs = [{"role": "user", "content": "What are the names of the planets in the Solar System?"},
                        {"role": "assistant", "content": "Answer: "}]
        pf = {}
        for thinking in (True, False):
            key = "thinking_on" if thinking else "thinking_off"
            body = {"model": "bubba-4b", "messages": prefill_msgs, "temperature": 0, "max_tokens": 64,
                    "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": thinking}}
            st, resp, el = post(8081, body, f"4b-prefill-{key}")
            b = brief(resp)
            err = ""
            if isinstance(resp, dict) and "error" in resp:
                err = json.dumps(resp["error"])
            pf[key] = {"status": st, "elapsed_s": round(el, 2), "finish_reason": b.get("finish_reason"),
                       "content": (b.get("content") or "")[:300], "error_text": err[:400],
                       "bug_error_present": "Assistant response prefill is incompatible with enable_thinking" in err}
        out["checks"]["20861_prefill"] = {"pass": bool(pf["thinking_on"]["status"] == 200 and not pf["thinking_on"]["bug_error_present"]
                                                       and pf["thinking_off"]["status"] == 200), "requests": pf}
        log.log(f"  #20861 prefill: pass={out['checks']['20861_prefill']['pass']} on_status={pf['thinking_on']['status']} "
                f"on_finish={pf['thinking_on']['finish_reason']} on_content={pf['thinking_on']['content'][:100]!r} "
                f"off_status={pf['thinking_off']['status']}")

        # ---- #32348 edge case: unrelated greeting + tool_choice=required ----
        edge = {}
        greeting = "Hello, how are you?"
        for thinking in (False, True):
            tkey = "think_on" if thinking else "think_off"
            rows = []
            for lbl, cache in (("cache-r1", True), ("cache-r2", True), ("nocache", False)):
                st, resp, el = post(8081, {
                    "model": "bubba-4b", "messages": [{"role": "user", "content": greeting}], "tools": TOOLS,
                    "tool_choice": "required", "parallel_tool_calls": False, "temperature": 0,
                    "max_tokens": 512, "cache_prompt": cache,
                    "chat_template_kwargs": {"enable_thinking": thinking}}, f"4b-reqedge-{tkey}-{lbl}")
                b = brief(resp)
                calls = parse_calls(b.get("tool_calls"))
                rows.append({"label": lbl, "cache_prompt": cache, "status": st, "elapsed_s": round(el, 2),
                             "finish_reason": b.get("finish_reason"), "tool_calls": calls,
                             "reached_tool_call": bool(calls), "cache_n": (b.get("timings") or {}).get("cache_n"),
                             "reasoning_chars": b.get("reasoning_chars"),
                             "completion_tokens": (b.get("usage") or {}).get("completion_tokens"),
                             "content_excerpt": (b.get("content") or "")[:250]})
                log.log(f"  #32348 EDGE greeting required {tkey} {lbl}: HTTP {st} finish={rows[-1]['finish_reason']} "
                        f"calls={calls} cache_n={rows[-1]['cache_n']} reasoning_chars={rows[-1]['reasoning_chars']} "
                        f"completion={rows[-1]['completion_tokens']} content={rows[-1]['content_excerpt'][:90]!r}")
            cache_reused = bool((rows[1].get("cache_n") or 0) > 0)
            edge[tkey] = {"requests": rows, "cache_reused_on_second": cache_reused,
                          "cache_on_r1_call": rows[0]["reached_tool_call"],
                          "cache_on_r2_call": rows[1]["reached_tool_call"],
                          "nocache_call": rows[2]["reached_tool_call"],
                          "fail_on_cache_reuse": bool(cache_reused and not rows[1]["reached_tool_call"] and rows[2]["reached_tool_call"]),
                          "reached_tool_call_any": any(r["reached_tool_call"] for r in rows)}
        out["checks"]["32348_edge_greeting_required"] = edge
        log.log(f"  #32348 EDGE summary: {json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'requests'} for k, v in edge.items()})}")

        # ---- #32348 focused realistic retest ----
        real = {}
        for thinking in (False, True):
            tkey = "think_on" if thinking else "think_off"
            rows = []
            for lbl, cache in (("cache-r1", True), ("cache-r2", True), ("nocache", False)):
                rec = tool_request(8081, "bubba-4b", WEATHER_PROMPT, thinking, cache, "required",
                                   512 if not thinking else 512, f"4b-reqreal-{tkey}-{lbl}")
                rows.append({"label": lbl, **rec})
                log_rec(rows[-1] | {"tag": f"4b req real {tkey} {lbl}"})
            cache_reused = bool((rows[1].get("cache_n") or 0) > 0)
            real[tkey] = {"requests": rows, "cache_reused_on_second": cache_reused,
                          "all_valid": all(r.get("valid_weather_call") and not r.get("xml_tool_call_in_text") and r.get("http_status") == 200 for r in rows),
                          "fail_on_cache_reuse": bool(cache_reused and not rows[1].get("valid_weather_call") and rows[2].get("valid_weather_call"))}
        out["checks"]["32348_realistic_prompt"] = {"pass": bool(real["think_off"]["all_valid"] and real["think_on"]["all_valid"]),
                                                   "requests": real}
        log.log(f"  #32348 realistic: pass={out['checks']['32348_realistic_prompt']['pass']} "
                f"off_all={real['think_off']['all_valid']} on_all={real['think_on']['all_valid']} cache_n_r2={real['think_off']['requests'][1].get('cache_n')}")
    finally:
        out["stop"] = stop_server(srv)
        out["finished"] = c.now()
        log.log(f"  4B functional stopped: {json.dumps(out['stop'])}")
        save()


def run_4b_image():
    log.log("\n=== 2. Bubba 4B image question (4k, q8_0 KV, mmproj, port 8081) ===")
    srv = start_server("4b-image", c.MODEL_4B, "bubba-4b", 8081, 4096,
                       ["-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "--mmproj", str(MMPROJ)])
    out = {"started": c.now()}
    results["checks"]["4b_image"] = out
    if not srv.get("ok"):
        out["error"] = srv.get("error"); out["scan"] = srv.get("scan")
        log.log("  SERVER LOAD FAILED: " + str(srv.get("error"))); save(); return
    try:
        out["server"] = {k: srv[k] for k in ("load_s", "gpu_before", "gpu_after_load", "ram_before",
                                             "ram_after_load", "log_path", "extra_args")}
        out["server"]["buffer_lines"] = srv["scan"]["buffer_lines"]
        image_path = make_png(c.TMP / "phase9-image-red-square.png")
        b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        body = {"model": "bubba-4b", "messages": [{"role": "user", "content": [
            {"type": "text", "text": "What color is the square in this image? Answer with one word."},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}}]}],
            "temperature": 0, "max_tokens": 128, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False}}
        st, resp, el = post(8081, body, "4b-image-red-square")
        b = brief(resp)
        text = (b.get("content") or "") + " " + (b.get("reasoning_content") or "")
        ok = st == 200 and "red" in text.lower()
        out.update({"pass": bool(ok), "status": st, "elapsed_s": round(el, 2), "finish_reason": b.get("finish_reason"),
                    "content": (b.get("content") or "")[:200], "image_path": str(image_path),
                    "gpu_after": c.gpu_mem()})
        log.log(f"  image: pass={ok} HTTP {st} {el:.2f}s finish={b.get('finish_reason')} content={(b.get('content') or '')[:120]!r} gpu={out['gpu_after']}")
    finally:
        out["stop"] = stop_server(srv)
        out["finished"] = c.now()
        log.log(f"  image server stopped: {json.dumps(out['stop'])}")
        save()


def run_slot_toggle(drafter_key):
    cfg = json.loads(c.DRAFTER_JSON.read_text(encoding="utf-8"))
    model_file = Path(cfg["models"][drafter_key]["path"])
    log.log(f"\n=== 3. Slot model thinking toggle #20833: {drafter_key} (4k, q8_0 KV, port 8082) ===")
    srv = start_server(f"slot-{drafter_key}", model_file, drafter_key, 8082, 4096,
                       ["-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"])
    out = {"started": c.now(), "model": drafter_key, "calls": {}}
    results["checks"][f"20833_{drafter_key}"] = out
    if not srv.get("ok"):
        out["error"] = srv.get("error"); out["scan"] = srv.get("scan")
        log.log("  SERVER LOAD FAILED: " + str(srv.get("error"))); save(); return
    try:
        out["server"] = {k: srv[k] for k in ("load_s", "gpu_before", "gpu_after_load", "ram_after_load", "log_path")}
        prompt = "What is 17 + 25? Answer with just the number."
        for mode in ("default", "off", "on"):
            body = {"model": drafter_key, "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0, "max_tokens": 256, "cache_prompt": False}
            if mode == "off":
                body["chat_template_kwargs"] = {"enable_thinking": False}
            elif mode == "on":
                body["chat_template_kwargs"] = {"enable_thinking": True}
            st, resp, el = post(8082, body, f"slot-{drafter_key}-{mode}")
            b = brief(resp)
            rec = {"status": st, "elapsed_s": round(el, 2), "content": (b.get("content") or "")[:200],
                   "reasoning_chars": b.get("reasoning_chars"), "finish_reason": b.get("finish_reason"),
                   "completion_tokens": (b.get("usage") or {}).get("completion_tokens")}
            out["calls"][mode] = rec
            log.log(f"  {drafter_key} {mode}: HTTP {st} {el:.2f}s content={rec['content']!r} "
                    f"reasoning_chars={rec['reasoning_chars']} completion={rec['completion_tokens']} finish={rec['finish_reason']}")
        off = out["calls"]["off"]; on = out["calls"]["on"]; default = out["calls"]["default"]
        off_ok = off["status"] == 200 and "42" in off["content"] and off["reasoning_chars"] == 0
        on_ok = on["status"] == 200 and (on["reasoning_chars"] or 0) > 0 and "42" in on["content"]
        out["toggle_pass"] = bool(off_ok and on_ok)
        out["default_thinks"] = bool((default.get("reasoning_chars") or 0) > 0)
        out["note"] = "Toggle pass = off gives 42 with no reasoning, on gives 42 with reasoning. default_thinks records whether no flag still thinks."
        log.log(f"  #20833 {drafter_key}: toggle_pass={out['toggle_pass']} default_thinks={out['default_thinks']}")
    finally:
        out["stop"] = stop_server(srv)
        out["finished"] = c.now()
        log.log(f"  slot server stopped: {json.dumps(out['stop'])}")
        save()


def run_ornith_preflight():
    log.log("\n=== 4. Ornith (Bubba 9B) pre-flight (4k, q8_0 KV, -fa on, --jinja, port 8083) ===")
    srv = start_server("ornith", ORNITH, "bubba-9b", 8083, 4096, ["-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"])
    out = {"started": c.now(), "checks": {}}
    results["checks"]["ornith"] = out
    if not srv.get("ok"):
        out["error"] = srv.get("error"); out["scan"] = srv.get("scan")
        log.log("  SERVER LOAD FAILED: " + str(srv.get("error"))); save(); return
    try:
        scan = srv["scan"]
        out["server"] = {k: srv[k] for k in ("load_s", "gpu_before", "gpu_after_load", "ram_before",
                                             "ram_after_load", "log_path", "extra_args")}
        out["server"]["build_lines"] = scan["build_lines"]
        out["checks"]["24737_load"] = {"pass": bool(scan["loaded"] and not scan["error_lines"]),
                                       "loaded": scan["loaded"], "error_lines": scan["error_lines"],
                                       "unused_tensor_warnings": scan["unused_tensor_warnings"],
                                       "unused_sample": scan["unused_sample"], "build_lines": scan["build_lines"]}
        log.log(f"  loaded in {srv['load_s']}s; gpu_after={srv['gpu_after_load']}; build={scan['build_lines'][:1]}; "
                f"unused_warnings={scan['unused_tensor_warnings']}; errors={len(scan['error_lines'])}")
        log.log(f"  #24737 load: pass={out['checks']['24737_load']['pass']}")

        # #20182 thinking toggle on Ornith
        prompt = "What is 17 + 25? Answer with just the number."
        st_on, resp_on, el_on = post(8083, {"model": "bubba-9b", "messages": [{"role": "user", "content": prompt}],
                                            "temperature": 0, "max_tokens": 768, "cache_prompt": False}, "ornith-chat-thinking-on")
        b_on = brief(resp_on)
        st_off, resp_off, el_off = post(8083, {"model": "bubba-9b", "messages": [{"role": "user", "content": prompt}],
                                               "temperature": 0, "max_tokens": 64, "cache_prompt": False,
                                               "chat_template_kwargs": {"enable_thinking": False}}, "ornith-chat-thinking-off")
        b_off = brief(resp_off)
        on_ok = st_on == 200 and ("42" in (b_on.get("content", "") + b_on.get("reasoning_content", ""))) and b_on.get("reasoning_chars", 0) > 0
        off_ok = (st_off == 200 and "42" in b_off.get("content", "") and b_off.get("reasoning_chars", 0) == 0
                  and "<think>" not in b_off.get("content", ""))
        out["checks"]["20182_thinking_toggle"] = {
            "pass": bool(on_ok and off_ok),
            "on": {k: b_on.get(k) for k in ("finish_reason", "content", "reasoning_chars", "usage")},
            "off": {k: b_off.get(k) for k in ("finish_reason", "content", "reasoning_chars", "usage")},
            "on_status": st_on, "off_status": st_off}
        log.log(f"  #20182 toggle: pass={on_ok and off_ok} on_reasoning={b_on.get('reasoning_chars')} on_content={b_on.get('content')!r} "
                f"off_reasoning={b_off.get('reasoning_chars')} off_content={b_off.get('content')!r}")

        # #20837 tool calls with thinking on/off, cache off/on
        c20837 = {}
        for thinking in (False, True):
            mt = 1024 if thinking else 256
            key = "thinking_on" if thinking else "thinking_off"
            c20837[f"{key}_cache_off"] = tool_request(8083, "bubba-9b", WEATHER_PROMPT, thinking, False, "auto", mt, f"ornith-20837-{key}-cache_off")
            c20837[f"{key}_cache_on_r1"] = tool_request(8083, "bubba-9b", WEATHER_PROMPT, thinking, True, "auto", mt, f"ornith-20837-{key}-cache_on-r1")
            c20837[f"{key}_cache_on_r2"] = tool_request(8083, "bubba-9b", WEATHER_PROMPT, thinking, True, "auto", mt, f"ornith-20837-{key}-cache_on-r2")
            for k in (f"{key}_cache_off", f"{key}_cache_on_r1", f"{key}_cache_on_r2"):
                log_rec(c20837[k])
        ok_20837 = all(r.get("http_status") == 200 and r.get("valid_weather_call") and not r.get("xml_tool_call_in_text") for r in c20837.values())
        out["checks"]["20837"] = {"pass": bool(ok_20837), "requests": c20837,
                                  "cache_n_on_repeat_off": c20837["thinking_off_cache_on_r2"].get("cache_n"),
                                  "cache_n_on_repeat_on": c20837["thinking_on_cache_on_r2"].get("cache_n")}
        log.log(f"  #20837: pass={ok_20837} cache_n repeat off={out['checks']['20837']['cache_n_on_repeat_off']} "
                f"on={out['checks']['20837']['cache_n_on_repeat_on']}")

        # #32348 realistic prompt required
        c32348 = {}
        for thinking in (False, True):
            mt = 1024 if thinking else 256
            key = "thinking_on" if thinking else "thinking_off"
            c32348[f"{key}_cache_off"] = tool_request(8083, "bubba-9b", WEATHER_PROMPT, thinking, False, "required", mt, f"ornith-32348-{key}-cache_off")
            c32348[f"{key}_cache_on_r1"] = tool_request(8083, "bubba-9b", WEATHER_PROMPT, thinking, True, "required", mt, f"ornith-32348-{key}-cache_on-r1")
            c32348[f"{key}_cache_on_r2"] = tool_request(8083, "bubba-9b", WEATHER_PROMPT, thinking, True, "required", mt, f"ornith-32348-{key}-cache_on-r2")
            for k in (f"{key}_cache_off", f"{key}_cache_on_r1", f"{key}_cache_on_r2"):
                log_rec(c32348[k])
        ok_32348 = all(r.get("http_status") == 200 and r.get("valid_weather_call") and not r.get("xml_tool_call_in_text") for r in c32348.values())
        out["checks"]["32348_realistic"] = {"pass": bool(ok_32348), "requests": c32348,
                                            "cache_n_on_repeat_off": c32348["thinking_off_cache_on_r2"].get("cache_n"),
                                            "cache_n_on_repeat_on": c32348["thinking_on_cache_on_r2"].get("cache_n")}
        log.log(f"  #32348 realistic: pass={ok_32348} cache_n repeat off={out['checks']['32348_realistic']['cache_n_on_repeat_off']} "
                f"on={out['checks']['32348_realistic']['cache_n_on_repeat_on']}")

        # #32348 edge case greeting required
        edge = {}
        greeting = "Hello, how are you?"
        for thinking in (False, True):
            tkey = "think_on" if thinking else "think_off"
            rows = []
            for lbl, cache in (("cache-r1", True), ("cache-r2", True), ("nocache", False)):
                rec = tool_request(8083, "bubba-9b", greeting, thinking, cache, "required", 512, f"ornith-reqedge-{tkey}-{lbl}")
                rows.append({"label": lbl, **rec})
                log_rec(rows[-1] | {"tag": f"ornith req edge {tkey} {lbl}"})
            cache_reused = bool((rows[1].get("cache_n") or 0) > 0)
            edge[tkey] = {"requests": rows, "cache_reused_on_second": cache_reused,
                          "cache_on_r1_call": rows[0]["valid_weather_call"],
                          "cache_on_r2_call": rows[1]["valid_weather_call"],
                          "nocache_call": rows[2]["valid_weather_call"],
                          "fail_on_cache_reuse": bool(cache_reused and not rows[1]["valid_weather_call"] and rows[2]["valid_weather_call"]),
                          "reached_tool_call_any": any(r["valid_weather_call"] for r in rows)}
        out["checks"]["32348_edge_greeting_required"] = edge
        log.log(f"  #32348 EDGE summary: {json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'requests'} for k, v in edge.items()})}")

        # #20861 prefill
        prefill = {}
        prefill_msgs = [{"role": "user", "content": "How many planets are in the Solar System? Start your answer with 'Answer:'."},
                        {"role": "assistant", "content": "Answer: "}]
        for thinking in (True, False):
            key = "thinking_on" if thinking else "thinking_off"
            body = {"model": "bubba-9b", "messages": prefill_msgs, "temperature": 0, "max_tokens": 128,
                    "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": thinking}}
            st, resp, el = post(8083, body, f"ornith-prefill-{key}")
            b = brief(resp)
            err = ""
            if isinstance(resp, dict) and "error" in resp:
                err = json.dumps(resp["error"])
            prefill[key] = {"status": st, "elapsed_s": round(el, 2), "finish_reason": b.get("finish_reason"),
                            "content": (b.get("content") or "")[:300], "error_text": err[:400],
                            "bug_error_present": "Assistant response prefill is incompatible with enable_thinking" in err}
            log.log(f"  #20861 {key}: HTTP {st} finish={prefill[key]['finish_reason']} content={prefill[key]['content'][:120]!r} err={err[:120]!r}")
        out["checks"]["20861_prefill"] = {"pass": bool(prefill["thinking_on"]["status"] == 200 and not prefill["thinking_on"]["bug_error_present"]
                                                       and prefill["thinking_off"]["status"] == 200), "requests": prefill}
        log.log(f"  #20861: pass={out['checks']['20861_prefill']['pass']}")
    finally:
        out["stop"] = stop_server(srv)
        out["finished"] = c.now()
        log.log(f"  Ornith stopped: {json.dumps(out['stop'])}")
        save()


def check_21919():
    log.log("\n=== 5. Long-prompt tokenizer check #21919 (from phase9 long-read bench runs) ===")
    out = {"source": "logs/phase9-bench-4b.json", "points": {}}
    results["checks"]["21919_long_prompt"] = out
    p = c.LOGS / "phase9-bench-4b.json"
    if not p.exists():
        out["pass"] = None; out["note"] = "phase9-bench-4b.json not found yet"
        log.log("  bench JSON not found; run phase9_bench.py --model 4b first"); save(); return
    data = json.loads(p.read_text(encoding="utf-8"))
    out["rows"] = "Phase 9 Part 1 rows: 4B 128k plain, 256k plain, 256k MTP (128k MTP was not a Part 1 row and was not run)"
    for label in ("plain-128k", "plain-256k", "mtp-256k"):
        pt = (data.get("points") or {}).get(label)
        if not pt:
            out["points"][label] = {"present": False, "pass": False}
            continue
        runs = pt.get("runs") or []
        ok = pt.get("status") == "ok" and len(runs) == 3 and all(r.get("http_status") == 200 for r in runs)
        out["points"][label] = {"present": True, "status": pt.get("status"), "runs": len(runs),
                                "http_statuses": [r.get("http_status") for r in runs],
                                "prompt_tokens": (pt.get("seed") or {}).get("prompt_tokens") or (pt.get("prompt") or {}).get("template_tokens"),
                                "pass": bool(ok)}
        log.log(f"  #21919 {label}: status={pt.get('status')} runs={len(runs)} http={[r.get('http_status') for r in runs]} pass={ok}")
    missing = [k for k, v in out["points"].items() if not v.get("present")]
    out["pending"] = bool(missing)
    out["pass"] = None if missing else all(v.get("pass") for v in out["points"].values())
    if missing:
        out["note"] = "pending: 4B long-read points not measured yet: " + ", ".join(missing)
        log.log(f"  #21919 pending: waiting for 4B long-read points {missing}")
    else:
        log.log(f"  #21919 overall pass={out['pass']} (256k first, then 128k; plain and MTP each 3 runs)")
    save()


def main():
    global log, results
    ap = argparse.ArgumentParser(description="Phase 9 pre-flight / bug battery")
    ap.add_argument("--only-21919", action="store_true",
                    help="Read phase9-bench-4b.json again and update only the #21919 check in existing logs")
    args = ap.parse_args()
    if args.only_21919:
        if not OUT_JSON.exists():
            raise SystemExit("logs/phase9-preflight.json not found; run the full pre-flight first")
        log = c.Tee(OUT_TXT, append=True)
        results = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        log.log(f"\n=== Phase 9 pre-flight #21919 update {c.now()} (after 4B long-read rows) ===")
        check_21919()
        results["updated_21919"] = c.now()
        results["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                                  "llama_swap_processes": c.swap_count(),
                                  "llama_server_processes": c.llama_server_count()}
        save()
        log.log(f"  21919_long_prompt: pass={results['checks']['21919_long_prompt'].get('pass')}")
        log.log(f"=== Phase 9 pre-flight #21919 update done {c.now()} ===")
        log.close()
        return
    log = c.Tee(OUT_TXT)
    results = {"started": c.now(), "build": "b13435 (0c93da0d7)",
               "engine": "llama.cpp prebuilt Windows CUDA 13.5",
               "gpu_idle_before": c.gpu_mem(), "ram_idle_before": c.ram_status(), "checks": {}}
    log.log(f"=== Phase 9 pre-flight started {c.now()} ===")
    log.log(f"idle before: gpu={results['gpu_idle_before']} ram={results['ram_idle_before']}")
    c.kill_all(); time.sleep(1.0)
    try:
        run_4b_functional()
        run_4b_image()
        run_slot_toggle("bubba-0.8b")
        run_slot_toggle("bubba-2b")
        run_ornith_preflight()
        check_21919()
    finally:
        c.kill_all(); time.sleep(2.0)
        results["finished"] = c.now()
        results["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                                  "llama_swap_processes": c.swap_count(),
                                  "llama_server_processes": c.llama_server_count()}
        save()
        log.log("\n=== SUMMARY ===")
        for name, ck in results.get("checks", {}).items():
            if isinstance(ck, dict) and "pass" in ck:
                log.log(f"  {name}: pass={ck['pass']}")
            elif isinstance(ck, dict) and name.startswith("20833"):
                log.log(f"  {name}: toggle_pass={ck.get('toggle_pass')} default_thinks={ck.get('default_thinks')}")
            elif isinstance(ck, dict) and name == "4b_functional":
                for k, v in (ck.get("checks") or {}).items():
                    if isinstance(v, dict) and "pass" in v:
                        log.log(f"  4b {k}: pass={v['pass']}")
            elif isinstance(ck, dict) and name == "ornith":
                for k, v in (ck.get("checks") or {}).items():
                    if isinstance(v, dict) and "pass" in v:
                        log.log(f"  ornith {k}: pass={v['pass']}")
        log.log(f"final state: {json.dumps(results['final_state'])}")
        log.log(f"=== Phase 9 pre-flight done {c.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
