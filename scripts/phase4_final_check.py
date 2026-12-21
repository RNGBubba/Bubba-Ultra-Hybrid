#!/usr/bin/env python3
"""Phase 4 final config check through llama-swap (after the Ornith benchmark).

Regenerates config/llama-swap.yaml from drafter.json + ornith.json (validates),
then with llama-swap on 127.0.0.1:8080:
  1. Mode A cold load (bubba-4b + bubba-slot).
  2. Swap Mode A -> Mode B: bubba-9b (Ornith short, MTP per ornith.json) answers a
     coding prompt; then bubba-4b-coding loads beside it. Records GPU/RAM/running.
  3. Swap Mode B -> Mode A (bubba-4b + bubba-slot).
  4. Unload all and stop; check no llama process is left.
Evidence: logs/phase4-final-check.txt / .json, logs/phase4-swap-final.log.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402

OUT_TXT = c.LOGS / "phase4-final-check.txt"
OUT_JSON = c.LOGS / "phase4-final-check.json"
log = c.Tee(OUT_TXT)


def running_names():
    return [r.get("model") for r in (c.swap_running() or [])]


def main():
    log.log(f"=== Phase 4 final config check started {c.now()} ===")
    c.kill_all()
    time.sleep(1.0)
    res = {"started": c.now(), "gpu_idle_before": c.gpu_mem(), "ram_idle_before": c.ram_status()}
    gen = c.run_config_generator()
    res["generate"] = gen
    log.log("generate: " + json.dumps(gen, ensure_ascii=False))
    swap = c.Swap(c.LOGS / "phase4-swap-final.log")
    try:
        swap.start()
        res["swap_start_s"] = swap.start_s
        r = c.timed_load("bubba-4b", 8081, max_tokens=4, prompt="Reply with OK.")
        res["mode_a_4b"] = r
        log.log(f"  bubba-4b: ready={r['load_to_ready_s']}s status={r['status']} gpu={r['gpu_after']}")
        r = c.timed_load("bubba-slot", 8082, max_tokens=4, prompt="Say OK.")
        res["mode_a_slot"] = r
        res["mode_a_gpu"] = c.gpu_mem()
        res["mode_a_ram"] = c.ram_status()
        res["mode_a_running"] = running_names()
        log.log(f"  MODE A: gpu={res['mode_a_gpu']} ram={(res['mode_a_ram'] or {}).get('used_gb')} running={res['mode_a_running']}")

        r = c.timed_load("bubba-9b", 8083, max_tokens=48, timeout=300,
                         prompt="Write a Python function add(a, b) that returns a + b. Reply with code only.")
        res["swap_to_b_9b"] = r
        log.log(f"  bubba-9b (Ornith, MTP per ornith.json): ready={r['load_to_ready_s']}s status={r['status']} "
                f"gpu={r['gpu_after']} reply={r.get('reply')!r}")
        ch = c.front_chat("bubba-9b", "What is 7 * 6? Answer with one number.", max_tokens=16)
        ch["running_after"] = running_names()
        ch["gpu_after"] = c.gpu_mem()
        res["mode_b_9b_chat"] = ch
        log.log(f"  bubba-9b chat: status={ch['status']} content={ch.get('content')!r} elapsed={ch['elapsed_s']}s "
                f"draft_n={(ch.get('timings') or {}).get('draft_n')} accepted={(ch.get('timings') or {}).get('draft_n_accepted')} "
                f"gpu={(ch.get('gpu_after') or {}).get('used_mib')} MiB running={ch['running_after']}")
        r = c.timed_load("bubba-4b-coding", 8081, max_tokens=4, prompt="Reply with OK.")
        res["swap_to_b_4b_coding"] = r
        res["mode_b_gpu"] = c.gpu_mem()
        res["mode_b_ram"] = c.ram_status()
        res["mode_b_running"] = running_names()
        res["mode_b_running_detail"] = c.swap_running()
        log.log(f"  MODE B: gpu={res['mode_b_gpu']} ram={(res['mode_b_ram'] or {}).get('used_gb')} running={res['mode_b_running']}")

        r = c.timed_load("bubba-4b", 8081, max_tokens=4, prompt="Reply with OK.")
        res["back_to_a_4b"] = r
        r = c.timed_load("bubba-slot", 8082, max_tokens=4, prompt="Say OK.")
        res["back_to_a_slot"] = r
        res["after_back_gpu"] = c.gpu_mem()
        res["after_back_running"] = running_names()
        log.log(f"  back to MODE A: gpu={res['after_back_gpu']} running={res['after_back_running']}")
        res["unload"] = c.unload_all()
        log.log(f"  unload: {res['unload']}")
        res["after_unload_gpu"] = c.gpu_mem()
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log(f"  FINAL CHECK ERROR: {res['error']}")
    finally:
        res["stop"] = swap.stop()
        res["finished"] = c.now()
        res["final_processes"] = {"llama_swap": c.swap_count(), "llama_server": c.llama_server_count()}
        c.write_json(OUT_JSON, res)
        log.log(f"  stop: {json.dumps(res['stop'])}")
        log.log(f"=== Phase 4 final config check done {c.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
