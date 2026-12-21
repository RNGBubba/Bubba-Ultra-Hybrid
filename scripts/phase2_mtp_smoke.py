#!/usr/bin/env python3
"""Quick smoke test: MTP draft head flags, and /apply-template + /tokenize calibration."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase2_common import (  # noqa: E402
    LOGS, MTP_4B, Server, Tee, now, request_json, gpu_mem, llama_process_count,
)

out = Tee(LOGS / "phase2-mtp-smoke.txt")
out.log(f"=== MTP + tokenizer smoke {now()} ===")
try:
    extra = [
        "--spec-type", "draft-mtp",
        "--spec-draft-model", str(MTP_4B),
        "--spec-draft-n-max", "3",
        "--spec-draft-type-k", "q8_0",
        "--spec-draft-type-v", "q8_0",
    ]
    srv = Server("mtp-smoke-4k", ctx_size=4096, extra_args=extra,
                 log_path=LOGS / "phase2-server-mtp-smoke-4k.log")
    with srv:
        info = srv.info()
        out.log("load: " + json.dumps({k: info[k] for k in ("load_seconds_to_health", "gpu_before", "gpu_after_load", "ram_after_load")}))
        for h in info["highlights"]:
            out.log("  LOG: " + h[:280])
        # one MTP request with forced 64 tokens
        body = {
            "model": "bubba-4b",
            "messages": [{"role": "user", "content": "Write a short sentence about the ocean."}],
            "temperature": 0, "seed": 42, "max_tokens": 64, "ignore_eos": True,
            "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        st, resp, el = request_json("POST", "/v1/chat/completions", body, timeout=120)
        out.log(f"mtp chat: HTTP {st}, wall={el:.2f}s")
        if isinstance(resp, dict):
            out.log("timings: " + json.dumps(resp.get("timings")))
            out.log("usage: " + json.dumps(resp.get("usage")))
            ch = (resp.get("choices") or [{}])[0]
            out.log("finish=" + str(ch.get("finish_reason")) + " content=" + repr((ch.get("message", {}).get("content") or "")[:200]))
        else:
            out.log(str(resp)[:800])
        # tokenizer calibration
        long_text = ("The quick brown fox jumps over the lazy dog. " * 120)
        msgs = [
            {"role": "system", "content": "You are a precise assistant."},
            {"role": "user", "content": long_text + "\n\nQuestion: What is this text about? Answer briefly."},
        ]
        st_a, tpl, _ = request_json("POST", "/apply-template", {"messages": msgs}, timeout=30)
        prompt = tpl.get("prompt", "") if isinstance(tpl, dict) else ""
        out.log(f"apply-template HTTP {st_a}, prompt_chars={len(prompt)}")
        for add_special in (False, True):
            st_t, tok, _ = request_json("POST", "/tokenize", {"content": prompt, "add_special": add_special, "parse_special": True}, timeout=60)
            n = len(tok.get("tokens", [])) if isinstance(tok, dict) else -1
            out.log(f"tokenize(add_special={add_special}): HTTP {st_t}, tokens={n}")
        body2 = {
            "model": "bubba-4b", "messages": msgs, "temperature": 0, "seed": 42,
            "max_tokens": 32, "ignore_eos": True, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        st2, resp2, el2 = request_json("POST", "/v1/chat/completions", body2, timeout=120)
        if isinstance(resp2, dict):
            out.log(f"calib chat: HTTP {st2}, usage={json.dumps(resp2.get('usage'))}")
            out.log(f"calib timings={json.dumps(resp2.get('timings'))}")
        else:
            out.log(f"calib chat HTTP {st2}: {str(resp2)[:500]}")
    after = srv.stop()
    out.log("after stop: " + json.dumps(after))
finally:
    out.log(f"state: gpu={gpu_mem()} llama_procs={llama_process_count()}")
    out.close()
