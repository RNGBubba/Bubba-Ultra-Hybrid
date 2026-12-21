#!/usr/bin/env python3
"""Phase 4 bug checks on Ornith (Bubba 9B): #24737, #20837, #20861, #32348.

Direct llama-server on 127.0.0.1:8083, Ornith-1.5-9B-Q4_K_M, q8_0 KV, -fa on,
`--jinja`, context 4096 (functions only). Records the build line, load log errors,
tool-call formats with thinking on/off and prompt cache on/off, prefill request
with thinking on, and `tool_choice=required` with prompt-cache reuse.
Evidence: logs/phase4-preflight.txt / .json, logs/bench-responses/phase4-preflight-*.json,
logs/phase4-server-preflight.log.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402

OUT_TXT = c.LOGS / "phase4-preflight.txt"
OUT_JSON = c.LOGS / "phase4-preflight.json"
RESP_DIR = c.LOGS / "bench-responses"
ORNITH = c.MODELS / "Ornith-1.5-9B-Q4_K_M.gguf"
BASE = "http://127.0.0.1:8083"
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
WEATHER_PROMPT = "What is the weather in Paris right now? Use the get_weather tool."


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


def start_server():
    c.kill_all()
    time.sleep(1.0)
    gpu_before = c.gpu_mem()
    ram_before = c.ram_status()
    log_path = c.LOGS / "phase4-server-preflight.log"
    logf = open(log_path, "w", encoding="utf-8", errors="replace")
    args = [str(c.SERVER_BIN), "--host", c.HOST, "--port", "8083", "--model", str(ORNITH),
            "--alias", "bubba-9b", "--ctx-size", "4096", "--n-gpu-layers", "99", "-lv", "4",
            "--jinja", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"]
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    t0 = time.perf_counter()
    p = subprocess.Popen(args, cwd=str(c.ROOT), stdout=logf, stderr=subprocess.STDOUT, creationflags=creation)
    deadline = t0 + 240
    while time.perf_counter() < deadline:
        if p.poll() is not None:
            raise RuntimeError(f"Ornith server exited early code={p.returncode}; tail={c.tail(log_path, 12)}")
        st, _b, _e = c.http_request("GET", BASE + "/health", timeout=2)
        if st == 200:
            return p, logf, log_path, round(time.perf_counter() - t0, 3), gpu_before, ram_before
        time.sleep(0.3)
    raise RuntimeError(f"Ornith server health timeout; tail={c.tail(log_path, 12)}")


def tool_call(tag, thinking, cache_prompt, tool_choice, max_tokens, res, run_idx=1):
    body = {
        "model": "bubba-9b",
        "messages": [
            {"role": "system", "content": "You must call the provided tool when the user asks for it."},
            {"role": "user", "content": WEATHER_PROMPT},
        ],
        "temperature": 0, "seed": 42, "max_tokens": max_tokens,
        "cache_prompt": cache_prompt, "tools": TOOLS, "tool_choice": tool_choice,
        "parallel_tool_calls": False,
        "chat_template_kwargs": {"enable_thinking": thinking},
    }
    t0 = time.perf_counter()
    st, resp, _e = c.http_request("POST", BASE + "/v1/chat/completions", body, timeout=600)
    elapsed = round(time.perf_counter() - t0, 3)
    c.write_json(RESP_DIR / f"phase4-preflight-{tag}.json",
                 {"request": body, "http_status": st, "elapsed_s": elapsed, "response": resp})
    rec = {"tag": tag, "thinking": thinking, "cache_prompt": cache_prompt, "tool_choice": tool_choice,
           "run": run_idx, "http_status": st, "elapsed_s": elapsed}
    if st == 200 and isinstance(resp, dict):
        ch = (resp.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        content = msg.get("content") or ""
        reasoning = msg.get("reasoning_content") or ""
        tcs = parse_tool_calls(msg.get("tool_calls"))
        valid = any(t["name"] == "get_weather" and "paris" in str((t.get("arguments") or {}).get("city", "")).lower()
                    for t in tcs)
        xml_in_text = "<tool_call" in content or "<tool_call" in reasoning
        tim = resp.get("timings") or {}
        rec.update({
            "finish_reason": ch.get("finish_reason"),
            "content_excerpt": content[:400],
            "reasoning_chars": len(reasoning),
            "tool_calls": tcs,
            "valid_weather_call": bool(valid),
            "xml_tool_call_in_text": bool(xml_in_text),
            "completion_tokens": (resp.get("usage") or {}).get("completion_tokens"),
            "cache_n": tim.get("cache_n"),
            "cached_tokens": ((resp.get("usage") or {}).get("prompt_tokens_details") or {}).get("cached_tokens"),
            "predicted_tps": tim.get("predicted_per_second"),
        })
    else:
        rec["error"] = str(resp)[:500]
    log.log(f"  {tag}: HTTP {st} {elapsed}s finish={rec.get('finish_reason')} valid={rec.get('valid_weather_call')} "
            f"xml_in_text={rec.get('xml_tool_call_in_text')} reasoning_chars={rec.get('reasoning_chars')} "
            f"completion={rec.get('completion_tokens')} cache_n={rec.get('cache_n')} cached={rec.get('cached_tokens')} "
            f"content={rec.get('content_excerpt', '')[:120]!r} error={rec.get('error')}")
    return rec


def main():
    log.log(f"=== Phase 4 Ornith bug checks started {c.now()} ===")
    res = {"started": c.now(), "build": "b13435 (0c93da0d7)", "model": "Ornith-1.5-9B-Q4_K_M.gguf",
           "kv": "q8_0", "ctx_size": 4096, "checks": {}}
    proc = None
    logf = None
    try:
        proc, logf, log_path, load_s, gpu_before, ram_before = start_server()
        res["server"] = {"load_s": load_s, "gpu_before": gpu_before, "gpu_after": c.gpu_mem(),
                         "ram_before": ram_before, "ram_after": c.ram_status(), "log": str(log_path)}
        log.log(f"Ornith loaded in {load_s}s; gpu={res['server']['gpu_after']} ram={res['server']['ram_after']}")

        # ---- #24737: load check, read log ----
        lines = Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines()
        err_rx = re.compile(r"\b(error|failed|fatal|abort|exception)\b", re.I)
        err_lines = [ln.strip()[:200] for ln in lines if err_rx.search(ln)]
        unused = [ln.strip()[:160] for ln in lines if "unused tensor" in ln]
        build_lines = [ln.strip()[:200] for ln in lines if "build 13435" in ln]
        loaded = any("model loaded" in ln for ln in lines)
        res["checks"]["24737_load"] = {
            "pass": bool(loaded and not err_lines),
            "model_loaded_line": loaded, "error_lines": err_lines,
            "unused_tensor_warnings": len(unused), "unused_tensor_sample": unused[:2],
            "build_line": build_lines[:1],
            "note": "Ornith GGUF carries its own 15-tensor MTP layer (blk.32, 33 blocks, nextn_predict_layers=1); without --spec-type draft-mtp llama.cpp lists blk.32 tensors as unused and ignores them (warning, not an error).",
        }
        log.log(f"  #24737 load: pass={res['checks']['24737_load']['pass']} loaded={loaded} error_lines={len(err_lines)} unused_warnings={len(unused)}")
        log.log("  build line: " + (build_lines[0] if build_lines else "<none>"))

        # ---- #20837: tool calls with thinking on/off (cache on/off) ----
        log.log("  #20837 tool call with thinking on/off:")
        c20837 = {}
        for thinking in (False, True):
            mt = 1024 if thinking else 256
            key = "thinking_on" if thinking else "thinking_off"
            c20837[f"{key}_cache_off"] = tool_call(f"20837-{key}-cache_off", thinking, False, "auto", mt, res, 1)
            c20837[f"{key}_cache_on_r1"] = tool_call(f"20837-{key}-cache_on-r1", thinking, True, "auto", mt, res, 1)
            c20837[f"{key}_cache_on_r2"] = tool_call(f"20837-{key}-cache_on-r2", thinking, True, "auto", mt, res, 2)
        ok_20837 = all(r.get("http_status") == 200 and r.get("valid_weather_call") and not r.get("xml_tool_call_in_text")
                       for r in c20837.values())
        cache_reuse = c20837["thinking_off_cache_on_r2"].get("cache_n", 0) or 0
        res["checks"]["20837"] = {"pass": bool(ok_20837), "requests": c20837,
                                  "cache_n_on_repeat_off": cache_reuse,
                                  "note": "issue reported on 9B: tool calls printed as XML when thinking is on"}
        log.log(f"  #20837 result: {'PASS' if ok_20837 else 'FAIL'} (cache_n on repeat off={cache_reuse})")

        # ---- #32348: tool_choice=required with prompt-cache reuse ----
        log.log("  #32348 tool_choice=required with cache reuse:")
        c32348 = {}
        for thinking in (False, True):
            mt = 1024 if thinking else 256
            key = "thinking_on" if thinking else "thinking_off"
            c32348[f"{key}_cache_off"] = tool_call(f"32348-{key}-cache_off", thinking, False, "required", mt, res, 1)
            c32348[f"{key}_cache_on_r1"] = tool_call(f"32348-{key}-cache_on-r1", thinking, True, "required", mt, res, 1)
            c32348[f"{key}_cache_on_r2"] = tool_call(f"32348-{key}-cache_on-r2", thinking, True, "required", mt, res, 2)
        ok_32348 = all(r.get("http_status") == 200 and r.get("valid_weather_call") and not r.get("xml_tool_call_in_text")
                       for r in c32348.values())
        res["checks"]["32348"] = {"pass": bool(ok_32348), "requests": c32348,
                                  "cache_n_on_repeat_off": c32348["thinking_off_cache_on_r2"].get("cache_n"),
                                  "cache_n_on_repeat_on": c32348["thinking_on_cache_on_r2"].get("cache_n")}
        log.log(f"  #32348 result: {'PASS' if ok_32348 else 'FAIL'} "
                f"(cache_n repeat off={res['checks']['32348']['cache_n_on_repeat_off']} "
                f"on={res['checks']['32348']['cache_n_on_repeat_on']})")

        # ---- #20861: prefill with thinking on ----
        log.log("  #20861 prefill with thinking on:")
        c20861 = {}
        for thinking in (True, False):
            key = "thinking_on" if thinking else "thinking_off"
            body = {
                "model": "bubba-9b",
                "messages": [
                    {"role": "user", "content": "How many planets are in the Solar System? Start your answer with 'Answer:'."},
                    {"role": "assistant", "content": "Answer: "},
                ],
                "temperature": 0, "seed": 42, "max_tokens": 128, "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": thinking},
            }
            t0 = time.perf_counter()
            st, resp, _e = c.http_request("POST", BASE + "/v1/chat/completions", body, timeout=300)
            elapsed = round(time.perf_counter() - t0, 3)
            c.write_json(RESP_DIR / f"phase4-preflight-20861-{key}.json",
                         {"request": body, "http_status": st, "elapsed_s": elapsed, "response": resp})
            rec = {"http_status": st, "elapsed_s": elapsed}
            if st == 200 and isinstance(resp, dict):
                ch = (resp.get("choices") or [{}])[0]
                msg = ch.get("message") or {}
                rec.update({"finish_reason": ch.get("finish_reason"),
                            "content_excerpt": (msg.get("content") or "")[:300],
                            "reasoning_chars": len(msg.get("reasoning_content") or "")})
            else:
                rec["error"] = str(resp)[:500]
            c20861[key] = rec
            log.log(f"  #20861 {key}: HTTP {st} {elapsed}s finish={rec.get('finish_reason')} "
                    f"content={rec.get('content_excerpt', '')[:140]!r} error={rec.get('error')}")
        ok_20861 = all(r["http_status"] == 200 for r in c20861.values())
        res["checks"]["20861"] = {"pass": bool(ok_20861), "requests": c20861}

        res["finished"] = c.now()
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log(f"PREFLIGHT ERROR: {res['error']}")
    finally:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=8)
            except Exception:
                pass
        if logf is not None:
            logf.close()
        c.kill_all()
        time.sleep(2.0)
        res["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                              "llama_swap_processes": c.swap_count(),
                              "llama_server_processes": c.llama_server_count()}
        c.write_json(OUT_JSON, res)
        log.log(f"final state: {json.dumps(res['final_state'])}")
        log.log(f"=== Phase 4 Ornith bug checks done {c.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
