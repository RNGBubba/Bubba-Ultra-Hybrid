#!/usr/bin/env python3
"""Phase 3 final check: generated config with final drafter.model and drafting.mode through llama-swap.

Starts llama-swap, loads Mode A (bubba-4b + bubba-slot), sends one chat with 64 output
tokens and records timings (draft_n / accepted if drafting is on), VRAM, and stop state.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402

OUT_TXT = c.LOGS / "phase3-final-check.txt"
OUT_JSON = c.LOGS / "phase3-final-check.json"
log = c.Tee(OUT_TXT)


def main():
    log.log(f"=== Phase 3 final config check {c.now()} ===")
    cfg = json.loads(c.read_drafter_text())
    res = {"started": c.now(), "drafter_model": cfg["drafter"]["model"],
           "drafting_mode": cfg["drafting"]["mode"]}
    gen = c.run_config_generator()
    res["generate"] = gen
    log.log("generate: " + json.dumps(gen, ensure_ascii=False))
    cfg_text = c.SWAP_CONFIG.read_text(encoding="utf-8")
    res["config_lines_spec"] = [ln.strip() for ln in cfg_text.splitlines() if "spec-" in ln]
    log.log("spec lines in config: " + json.dumps(res["config_lines_spec"]))
    swap = c.Swap(c.LOGS / "phase3-swap-final.log")
    try:
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["unload"] = c.unload_all()
        res["cold_4b"] = c.timed_load("bubba-4b", 8081, max_tokens=4, prompt="Reply with OK.")
        res["cold_slot"] = c.timed_load("bubba-slot", 8082, max_tokens=4, prompt="Say OK.")
        res["mode_a_gpu"] = c.gpu_mem()
        res["mode_a_ram"] = c.ram_status()
        res["running"] = [r.get("model") for r in (c.swap_running() or [])]
        log.log(f"cold 4b ready={res['cold_4b']['load_to_ready_s']}s gpu={res['cold_4b']['gpu_after']}")
        log.log(f"cold slot ready={res['cold_slot']['load_to_ready_s']}s gpu={res['cold_slot']['gpu_after']}")
        log.log(f"Mode A final: gpu={res['mode_a_gpu']} ram={res['mode_a_ram']} running={res['running']}")
        body = {
            "model": "bubba-4b",
            "messages": [{"role": "user", "content": "Write one short sentence about the ocean."}],
            "temperature": 0, "seed": 42, "max_tokens": 64, "ignore_eos": True,
            "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False},
        }
        st, resp, el = c.http_request("POST", c.FRONT + "/v1/chat/completions", body, timeout=300)
        chat = {"status": st, "elapsed_s": el}
        if isinstance(resp, dict) and resp.get("choices"):
            ch = resp["choices"][0]
            chat["content"] = (ch.get("message") or {}).get("content", "")[:300]
            chat["finish_reason"] = ch.get("finish_reason")
            chat["usage"] = resp.get("usage")
            chat["timings"] = resp.get("timings")
        else:
            chat["error"] = str(resp)[:400]
        res["chat_64_tokens"] = chat
        log.log("chat 64 tokens: " + json.dumps(chat))
        res["gpu_after_chat"] = c.gpu_mem()
        res["unload_end"] = c.unload_all()
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log(f"FINAL CHECK ERROR: {res['error']}")
    finally:
        res["stop"] = swap.stop()
        res["finished"] = c.now()
        c.write_json(OUT_JSON, res)
        log.log("stop: " + json.dumps(res["stop"]))
        log.log(f"=== Phase 3 final config check done {c.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
