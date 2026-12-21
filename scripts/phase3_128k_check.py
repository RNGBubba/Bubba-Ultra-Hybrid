#!/usr/bin/env python3
"""Phase 3 plan item: Bubba 4B at 128k + slot model at 4k (both slot models).

Plan 01-gameplan.md note: "Both models at 128k: 4B 7.9 GB estimate + 0.8B 3.0 GB
= ~10.9 GB estimate, tight. Test in Phase 3."
Direct llama-server, one set at a time (4B 128k plain on 8081 + slot on 8082):
load times, whole-GPU VRAM, RAM, one chat through the 4B, one router classify
call on the loaded slot. No benchmark speed row.
Evidence: logs/phase3-128k-slot.txt / .json, logs/phase3-server-128k-*.log.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402
import router  # noqa: E402

OUT_TXT = c.LOGS / "phase3-128k-slot.txt"
OUT_JSON = c.LOGS / "phase3-128k-slot.json"
HOST = c.HOST
BIN = str(c.SERVER_BIN)
MODELS = c.MODELS
drafter_cfg = json.loads(c.DRAFTER_JSON.read_text(encoding="utf-8"))
SLOTS = {"bubba-0.8b": MODELS / "Qwen3.5-0.8B-Q4_K_M.gguf",
         "bubba-2b": MODELS / "Qwen3.5-2B-Q4_K_M.gguf"}


def start(cmd, log_path, port, timeout=180):
    logf = open(log_path, "w", encoding="utf-8", errors="replace")
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=str(c.ROOT), stdout=logf, stderr=subprocess.STDOUT,
                         creationflags=creation)
    while time.perf_counter() - t0 < timeout:
        if p.poll() is not None:
            raise RuntimeError(f"server on {port} exited code={p.returncode}")
        st, _b, _e = c.http_request("GET", f"http://{HOST}:{port}/health", timeout=1.0)
        if st == 200:
            return p, round(time.perf_counter() - t0, 3)
        time.sleep(0.05)
    raise RuntimeError(f"server on {port} health timeout")


def chat(port, model, prompt, max_tokens=16):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False}}
    st, resp, el = c.http_request("POST", f"http://{HOST}:{port}/v1/chat/completions",
                                  body, timeout=180)
    content = None
    if isinstance(resp, dict):
        content = ((resp.get("choices") or [{}])[0].get("message") or {}).get("content")
    return {"status": st, "elapsed_s": el, "content": content}


def main():
    log = c.Tee(OUT_TXT)
    log.log(f"=== Phase 3 128k + slot check started {c.now()} ===")
    log.log("Plan 01-gameplan.md §4.2 note: both slot models with Bubba 4B at 128k (estimate 10.9 GB, tight).")
    c.kill_all()
    time.sleep(1.0)
    results = {"started": c.now(), "build": "b13435 (0c93da0d7)",
               "method": "direct llama-server; 4B 128k plain (q8_0 KV, -fa on, --ctx-size 131072) on 8081 + slot model 4k on 8082; one chat and one router classify; no speed row",
               "gpu_idle_before": c.gpu_mem(), "ram_idle_before": c.ram_status(), "cases": {}}
    log.log(f"idle: gpu={results['gpu_idle_before']} ram={results['ram_idle_before']}")
    for key in ("bubba-0.8b", "bubba-2b"):
        name = drafter_cfg["models"][key]["name"]
        case = {"drafter": key, "name": name}
        c.kill_all()
        time.sleep(1.0)
        log4 = c.LOGS / f"phase3-server-128k-4b-{key}.log"
        cmd4 = [BIN, "--host", HOST, "--port", "8081", "--model", str(c.MODEL_4B),
                "--alias", "bubba-4b-128k", "--ctx-size", "131072", "--n-gpu-layers", "99",
                "-lv", "4", "--jinja", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"]
        p4, t4 = start(cmd4, log4, 8081)
        case["load_4b_128k_s"] = t4
        case["gpu_after_4b"] = c.gpu_mem()
        case["ram_after_4b"] = c.ram_status()
        log.log(f"[{key}] 4B 128k loaded in {t4}s gpu={case['gpu_after_4b']}")
        logslot = c.LOGS / f"phase3-server-128k-slot-{key}.log"
        cmd_s = [BIN, "--host", HOST, "--port", "8082", "--model", str(SLOTS[key]),
                 "--alias", "bubba-slot", "--ctx-size", "4096", "--n-gpu-layers", "99",
                 "-lv", "4", "--jinja", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"]
        ps, ts = start(cmd_s, logslot, 8082)
        case["load_slot_s"] = ts
        case["gpu_both"] = c.gpu_mem()
        case["ram_both"] = c.ram_status()
        log.log(f"[{key}] slot loaded in {ts}s gpu={case['gpu_both']} ram={case['ram_both']}")
        case["chat"] = chat(8081, "bubba-4b-128k", "What is 2 + 2? Answer with one number.")
        log.log(f"[{key}] 4B 128k chat: {case['chat']}")
        try:
            case["router"] = router.classify("Summarise this long report and answer the question at the end.",
                                             100000, {"host": HOST, "port": 8082}, loaded_id="bubba-slot")
        except Exception as e:
            case["router"] = {"error": f"{type(e).__name__}: {e}"}
        log.log(f"[{key}] router on slot: {case['router']}")
        p4.terminate()
        ps.terminate()
        time.sleep(1.0)
        c.kill_all()
        time.sleep(1.0)
        case["gpu_after_stop"] = c.gpu_mem()
        case["processes_after_stop"] = {"llama_swap": c.swap_count(), "llama_server": c.llama_server_count()}
        log.log(f"[{key}] stopped: gpu={case['gpu_after_stop']} procs={case['processes_after_stop']}")
        results["cases"][key] = case
    results["finished"] = c.now()
    c.write_json(OUT_JSON, results)
    log.log(f"=== Phase 3 128k + slot check done {c.now()} ===")
    log.close()


if __name__ == "__main__":
    main()
