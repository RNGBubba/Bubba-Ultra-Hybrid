#!/usr/bin/env python3
"""Phase 9 router latency + llama-swap load/swap times on the final build.

Adapted from phase4_system.py and the router suite in phase3_acceptance.py.
Uses the current final config/llama-swap.yaml (7 models: bubba-4b MTP on,
bubba-9b MTP on, bubba-9b-long MTP off; no config edits).

Sequence (llama-swap on 127.0.0.1:8080):
  1. Mode A cold load (bubba-4b + bubba-slot), chat.
  2. Router suite: 10 fixed + 4 extra prompts with the slot model (final 0.8B),
     records slot reply model_ms, decide wall ms, pass/fail and >100 ms count.
  3. Swap Mode A -> Mode B (bubba-9b then bubba-4b-coding), chats.
  4. Swap Mode B -> Mode A (bubba-4b then bubba-slot), chat.
  5. Swap Mode A -> Mode C (bubba-9b-long), chat.
  6. Swap Mode C -> Mode A (bubba-4b then bubba-slot), chat.
  7. Unload all; stop swap; clean process check.

Evidence: logs/phase9-router-swap.txt/.json, logs/phase9-swap-system.log.
"""
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402
import router  # noqa: E402

OUT_TXT = c.LOGS / "phase9-router-swap.txt"
OUT_JSON = c.LOGS / "phase9-router-swap.json"
log = c.Tee(OUT_TXT)


def running_names():
    return [r.get("model") for r in (c.swap_running() or [])]


def run_router_suite(prefix):
    data = json.loads(c.FIXED_PROMPTS.read_text(encoding="utf-8"))
    rows = []
    for group, items in (("fixed", data.get("prompts", [])), ("extra", data.get("extra_checks", []))):
        for p in items:
            q = dict(p)
            q["tag"] = f"{prefix}-{p['tag']}"
            t0 = time.perf_counter()
            res = router.decide(q, ask_model=True, log=True)
            decide_ms = round((time.perf_counter() - t0) * 1000, 1)
            ok = (res["mode"] == p["expected_mode"] and res["rule"] == p["expected_rule"]
                  and res["targets"] == p["expected_targets"])
            if group == "fixed" and p["tag"] in ("r07", "r08"):
                ok = ok and res.get("available") is True
            slot = res.get("slot") or {}
            rows.append({"group": group, "tag": p["tag"], "expected_mode": p["expected_mode"],
                         "expected_rule": p["expected_rule"], "expected_targets": p["expected_targets"],
                         "pass": bool(ok), "actual": res,
                         "slot_model_ms": slot.get("model_ms"), "decide_ms": decide_ms,
                         "slot_reply": slot.get("reply"), "slot_label": res.get("slot_label")})
            log.log(f"  router {p['tag']}: label={res['slot_label']} reply={slot.get('reply')!r} "
                    f"mode={res['mode']}/{p['expected_mode']} rule={res['rule']}/{p['expected_rule']} "
                    f"targets={res['targets']} available={res['available']} pass={ok} "
                    f"slot_ms={slot.get('model_ms')} decide_ms={decide_ms}")
    fixed = [r for r in rows if r["group"] == "fixed"]
    extra = [r for r in rows if r["group"] == "extra"]
    lat = [r["slot_model_ms"] for r in fixed if r.get("slot_model_ms") is not None]
    lat_all = [r["slot_model_ms"] for r in rows if r.get("slot_model_ms") is not None]
    dec = [r["decide_ms"] for r in rows]
    stats = {
        "fixed_n": len(lat),
        "fixed_min_ms": round(min(lat), 1) if lat else None,
        "fixed_median_ms": round(statistics.median(lat), 1) if lat else None,
        "fixed_mean_ms": round(statistics.mean(lat), 1) if lat else None,
        "fixed_max_ms": round(max(lat), 1) if lat else None,
        "fixed_over_100": [r["tag"] for r in fixed if (r.get("slot_model_ms") or 0) > 100.0],
        "all_n": len(lat_all),
        "all_min_ms": round(min(lat_all), 1) if lat_all else None,
        "all_median_ms": round(statistics.median(lat_all), 1) if lat_all else None,
        "all_mean_ms": round(statistics.mean(lat_all), 1) if lat_all else None,
        "all_max_ms": round(max(lat_all), 1) if lat_all else None,
        "all_over_100": [r["tag"] for r in rows if (r.get("slot_model_ms") or 0) > 100.0],
        "decide_min_ms": round(min(dec), 1),
        "decide_median_ms": round(statistics.median(dec), 1),
        "decide_max_ms": round(max(dec), 1),
    }
    return {"rows": rows, "fixed_pass": sum(1 for r in fixed if r["pass"]), "fixed_total": len(fixed),
            "extra_pass": sum(1 for r in extra if r["pass"]), "extra_total": len(extra),
            "all_pass": all(r["pass"] for r in rows), "latency_stats": stats}


def step_load(tag, model, port, res, prompt="Reply with OK.", max_tokens=4, timeout=300):
    r = c.timed_load(model, port, max_tokens=max_tokens, prompt=prompt, timeout=timeout)
    res[tag] = r
    log.log(f"  {tag}: model={model} ready={r['load_to_ready_s']}s wall={r['request_wall_s']}s "
            f"status={r['status']} reply={r.get('reply')!r} gpu={(r.get('gpu_after') or {}).get('used_mib')} MiB "
            f"ram={(r.get('ram_after') or {}).get('used_gb')} GB running={r['running']}")
    return r


def chat_front(tag, model, prompt, res, max_tokens=16, timeout=300):
    r = c.front_chat(model, prompt, max_tokens=max_tokens, thinking=False, timeout=timeout)
    r["running_after"] = running_names()
    r["gpu_after"] = c.gpu_mem()
    res[tag] = r
    log.log(f"  {tag}: model={model} status={r['status']} content={r.get('content')!r} "
            f"elapsed={r['elapsed_s']}s running={r['running_after']} gpu={(r.get('gpu_after') or {}).get('used_mib')} MiB "
            f"error={r.get('error')}")
    return r


def main():
    log.log(f"=== Phase 9 router + swap check started {c.now()} ===")
    c.kill_all()
    time.sleep(1.0)
    res = {"started": c.now(), "build": "b13435 (0c93da0d7)", "swap": "llama-swap v284",
           "config": str(c.SWAP_CONFIG), "gpu_idle_before": c.gpu_mem(), "ram_idle_before": c.ram_status()}
    yaml_text = c.SWAP_CONFIG.read_text(encoding="utf-8")
    res["config_info"] = {
        "models_present": {m: (f'"{m}":' in yaml_text) for m in
                           ("bubba-4b", "bubba-4b-256k", "bubba-4b-coding", "bubba-slot", "bubba-slot-256k",
                            "bubba-9b", "bubba-9b-long")},
        "groups_present": {g: (f"        {g}:" in yaml_text) for g in
                           ("main-4k", "main-256k", "coding-short", "ornith-long")},
        "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(c.SWAP_CONFIG.stat().st_mtime)),
    }
    log.log("config: " + json.dumps(res["config_info"]))
    swap = c.Swap(c.LOGS / "phase9-swap-system.log")
    try:
        swap.start()
        res["swap_start_s"] = swap.start_s
        log.log(f"  llama-swap started in {swap.start_s}s; gpu={swap.gpu_before}")

        # ---- Mode A ----
        res["unload_before_mode_a"] = c.unload_all()
        step_load("cold_load_bubba_4b", "bubba-4b", 8081, res)
        step_load("cold_load_bubba_slot", "bubba-slot", 8082, res, prompt="Say OK.")
        res["mode_a_gpu"] = c.gpu_mem()
        res["mode_a_ram"] = c.ram_status()
        res["mode_a_running"] = running_names()
        log.log(f"  MODE A loaded: gpu={res['mode_a_gpu']} ram={res['mode_a_ram']} running={res['mode_a_running']}")
        chat_front("mode_a_chat", "bubba-4b", "What is 2 + 2? Answer with one number.", res)

        # ---- Router suite ----
        log.log("  router suite:")
        res["router_suite"] = run_router_suite("p9")
        ls = res["router_suite"]["latency_stats"]
        log.log(f"  router fixed {res['router_suite']['fixed_pass']}/{res['router_suite']['fixed_total']}, "
                f"extra {res['router_suite']['extra_pass']}/{res['router_suite']['extra_total']}, all_pass={res['router_suite']['all_pass']}")
        log.log(f"  router latency: fixed min/median/mean/max = {ls['fixed_min_ms']}/{ls['fixed_median_ms']}/{ls['fixed_mean_ms']}/{ls['fixed_max_ms']} ms, "
                f"over100={ls['fixed_over_100']}; all 14 min/median/mean/max = {ls['all_min_ms']}/{ls['all_median_ms']}/{ls['all_mean_ms']}/{ls['all_max_ms']} ms, "
                f"over100={ls['all_over_100']}; decide median/max = {ls['decide_median_ms']}/{ls['decide_max_ms']} ms")
        c.write_json(OUT_JSON, res)

        # ---- Mode A -> B ----
        log.log("  swap Mode A -> B")
        step_load("swap_a_to_b_1_bubba_9b", "bubba-9b", 8083, res,
                  prompt="Write a Python function add(a, b) that returns a + b. Reply with code only.",
                  max_tokens=64, timeout=300)
        step_load("swap_a_to_b_2_bubba_4b_coding", "bubba-4b-coding", 8081, res)
        res["mode_b_gpu"] = c.gpu_mem()
        res["mode_b_ram"] = c.ram_status()
        res["mode_b_running"] = running_names()
        res["mode_b_running_detail"] = c.swap_running()
        log.log(f"  MODE B loaded: gpu={res['mode_b_gpu']} ram={res['mode_b_ram']} running={res['mode_b_running']}")
        chat_front("mode_b_9b_chat", "bubba-9b", "What is 7 * 6? Answer with one number.", res, max_tokens=16)
        chat_front("mode_b_4b_coding_chat", "bubba-4b-coding", "What is 2 + 2? Answer with one number.", res, max_tokens=16)
        c.write_json(OUT_JSON, res)

        # ---- Mode B -> A ----
        log.log("  swap Mode B -> A")
        step_load("swap_b_to_a_1_bubba_4b", "bubba-4b", 8081, res)
        step_load("swap_b_to_a_2_bubba_slot", "bubba-slot", 8082, res, prompt="Say OK.")
        res["after_b_to_a_gpu"] = c.gpu_mem()
        res["after_b_to_a_ram"] = c.ram_status()
        res["after_b_to_a_running"] = running_names()
        log.log(f"  back in Mode A: gpu={res['after_b_to_a_gpu']} ram={res['after_b_to_a_ram']} running={res['after_b_to_a_running']}")
        chat_front("after_b_to_a_chat", "bubba-4b", "What is 2 + 2? Answer with one number.", res)
        c.write_json(OUT_JSON, res)

        # ---- Mode A -> C ----
        log.log("  swap Mode A -> C")
        step_load("swap_a_to_c_bubba_9b_long", "bubba-9b-long", 8083, res,
                  prompt="Reply with OK.", max_tokens=16, timeout=600)
        res["mode_c_gpu"] = c.gpu_mem()
        res["mode_c_ram"] = c.ram_status()
        res["mode_c_running"] = running_names()
        res["mode_c_running_detail"] = c.swap_running()
        log.log(f"  MODE C loaded: gpu={res['mode_c_gpu']} ram={res['mode_c_ram']} running={res['mode_c_running']}")
        chat_front("mode_c_9b_long_chat", "bubba-9b-long", "What is 2 + 2? Answer with one number.", res, max_tokens=16)
        c.write_json(OUT_JSON, res)

        # ---- Mode C -> A ----
        log.log("  swap Mode C -> A")
        step_load("swap_c_to_a_1_bubba_4b", "bubba-4b", 8081, res)
        step_load("swap_c_to_a_2_bubba_slot", "bubba-slot", 8082, res, prompt="Say OK.")
        res["after_c_to_a_gpu"] = c.gpu_mem()
        res["after_c_to_a_ram"] = c.ram_status()
        res["after_c_to_a_running"] = running_names()
        log.log(f"  back in Mode A: gpu={res['after_c_to_a_gpu']} ram={res['after_c_to_a_ram']} running={res['after_c_to_a_running']}")
        chat_front("after_c_to_a_chat", "bubba-4b", "What is 2 + 2? Answer with one number.", res)
        res["unload_end"] = c.unload_all()
        log.log(f"  unload all: {res['unload_end']}")
        res["after_unload_gpu"] = c.gpu_mem()

        # ---- Swap sums ----
        def ready(key):
            return ((res.get(key) or {}).get("load_to_ready_s"))
        def fmt(v):
            return "?" if v is None else f"{v:.3f}"
        sums = {
            "A_to_B_s": round((ready("swap_a_to_b_1_bubba_9b") or 0) + (ready("swap_a_to_b_2_bubba_4b_coding") or 0), 3),
            "B_to_A_s": round((ready("swap_b_to_a_1_bubba_4b") or 0) + (ready("swap_b_to_a_2_bubba_slot") or 0), 3),
            "A_to_C_s": round(ready("swap_a_to_c_bubba_9b_long") or 0, 3),
            "C_to_A_s": round((ready("swap_c_to_a_1_bubba_4b") or 0) + (ready("swap_c_to_a_2_bubba_slot") or 0), 3),
        }
        res["swap_sums"] = sums
        res["swap_budget_s"] = 30
        res["swap_sums_pass"] = all(v > 0 and v <= 30 for v in sums.values())
        log.log(f"  swap sums (load to ready, budget 30 s): {json.dumps(sums)} pass={res['swap_sums_pass']}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log(f"  ROUTER/SWAP ERROR: {res['error']}")
    finally:
        res["stop"] = swap.stop()
        res["finished"] = c.now()
        res["final_processes"] = {"llama_swap": c.swap_count(), "llama_server": c.llama_server_count()}
        c.write_json(OUT_JSON, res)
        log.log(f"  stopped: {json.dumps(res['stop'])}")
        log.log(f"=== Phase 9 router + swap check done {c.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
