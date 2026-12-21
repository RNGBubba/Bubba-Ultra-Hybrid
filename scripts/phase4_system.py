#!/usr/bin/env python3
"""Phase 4 system test through llama-swap: Ornith entries, Mode B and Mode C.

Checks the generated config (7 models, 4 groups), then with llama-swap on 127.0.0.1:8080:
  1. Mode A (bubba-4b + bubba-slot) cold load, chat, router suite (10 fixed + 4 extra).
  2. Router reaches Ornith for a heavy coding prompt (r07): decision -> Mode B targets
     [bubba-4b-coding, bubba-9b], then send a coding request to bubba-9b through the
     front: llama-swap unloads Mode A and loads Ornith (32k); then load bubba-4b-coding
     beside it (Mode B loaded). Chat on both.
  3. Normal prompt (r01): router decision -> Mode A, request stays on bubba-4b (no
     Ornith process, Mode A VRAM).
  4. Swap Mode B -> Mode A (bubba-4b then bubba-slot).
  5. Swap Mode A -> Mode C (bubba-9b-long, 262144 ctx, q8_0 KV) and back to Mode A.
  6. Unload all and stop; check no llama process is left.

Evidence: logs/phase4-system.txt / .json, logs/phase4-swap-system.log,
logs/router-decisions.jsonl.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402
import router  # noqa: E402

OUT_TXT = c.LOGS / "phase4-system.txt"
OUT_JSON = c.LOGS / "phase4-system.json"
FIXED = c.CONFIGS / "router-fixed-prompts.json"
log = c.Tee(OUT_TXT)


def running_names():
    return [r.get("model") for r in (c.swap_running() or [])]


def run_router_suite(prefix):
    data = json.loads(FIXED.read_text(encoding="utf-8"))
    rows = []
    for group, items in (("fixed", data.get("prompts", [])), ("extra", data.get("extra_checks", []))):
        for p in items:
            q = dict(p)
            q["tag"] = f"{prefix}-{p['tag']}"
            res = router.decide(q, ask_model=True, log=True)
            ok = (res["mode"] == p["expected_mode"] and res["rule"] == p["expected_rule"]
                  and res["targets"] == p["expected_targets"])
            if group == "fixed" and p["tag"] in ("r07", "r08"):
                ok = ok and res.get("available") is True
            rows.append({"group": group, "tag": p["tag"], "pass": bool(ok),
                         "expected_mode": p["expected_mode"], "expected_rule": p["expected_rule"],
                         "expected_targets": p["expected_targets"], "actual": res})
            log.log(f"  router {p['tag']}: label={res['slot_label']} reply={res['slot'].get('reply')!r} "
                    f"mode={res['mode']} rule={res['rule']} targets={res['targets']} "
                    f"available={res['available']} pass={ok} model_ms={res['slot'].get('model_ms')}")
    fixed = [r for r in rows if r["group"] == "fixed"]
    extra = [r for r in rows if r["group"] == "extra"]
    return {"rows": rows, "fixed_pass": sum(1 for r in fixed if r["pass"]), "fixed_total": len(fixed),
            "extra_pass": sum(1 for r in extra if r["pass"]), "extra_total": len(extra),
            "all_pass": all(r["pass"] for r in rows)}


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


def reach(tag, prompt_obj, res):
    r = router.decide(prompt_obj, ask_model=True, log=True)
    res[tag] = r
    log.log(f"  {tag}: label={r['slot_label']} mode={r['mode']} rule={r['rule']} group={r['group']} "
            f"targets={r['targets']} available={r['available']} model_ms={r['slot'].get('model_ms')}")
    return r


def main():
    log.log(f"=== Phase 4 system test started {c.now()} ===")
    c.kill_all()
    time.sleep(1.0)
    res = {"started": c.now(), "build": "b13435 (0c93da0d7)", "swap": "llama-swap v284 (d243996)",
           "gpu_idle_before": c.gpu_mem(), "ram_idle_before": c.ram_status()}
    gen = c.run_config_generator()
    res["generate"] = gen
    log.log("generate: " + json.dumps(gen, ensure_ascii=False))
    yaml_text = c.SWAP_CONFIG.read_text(encoding="utf-8")
    checks = {
        "entries": all(f'"{m}":' in yaml_text for m in ("bubba-9b", "bubba-9b-long", "bubba-4b-coding",
                                                       "bubba-4b", "bubba-4b-256k", "bubba-slot", "bubba-slot-256k")),
        "groups": all(g in yaml_text for g in ("main-4k:", "main-256k:", "coding-short:", "ornith-long:")),
        "ornith_port_8083": "--port 8083" in yaml_text,
        "ornith_q8_kv": yaml_text.count("-ctk q8_0") >= 7,
        "validate_ok": gen.get("validate_exit") == 0,
    }
    res["config_checks"] = checks
    log.log("config checks: " + json.dumps(checks))

    data = json.loads(FIXED.read_text(encoding="utf-8"))
    p_by_tag = {p["tag"]: p for p in data["prompts"] + data["extra_checks"]}
    normal_prompt = dict(p_by_tag["r01"])
    normal_prompt["tag"] = "p4-reach-normal"
    coding_prompt = dict(p_by_tag["r07"])
    coding_prompt["tag"] = "p4-reach-coding"
    remap = {p["tag"]: p for p in data["prompts"]}
    coding_prompt["expected_targets"] = remap["r07"]["expected_targets"]

    swap = c.Swap(c.LOGS / "phase4-swap-system.log")
    try:
        swap.start()
        res["swap_start_s"] = swap.start_s
        log.log(f"  llama-swap started in {swap.start_s}s")

        # ---- Mode A cold load ----
        res["unload_before_mode_a"] = c.unload_all()
        step_load("cold_load_bubba_4b", "bubba-4b", 8081, res)
        step_load("cold_load_bubba_slot", "bubba-slot", 8082, res, prompt="Say OK.")
        res["mode_a_gpu"] = c.gpu_mem()
        res["mode_a_ram"] = c.ram_status()
        res["mode_a_running"] = c.swap_running()
        log.log(f"  MODE A loaded: gpu={res['mode_a_gpu']} ram={res['mode_a_ram']} running={running_names()}")
        chat_front("mode_a_chat", "bubba-4b", "What is 2 + 2? Answer with one number.", res)

        # ---- Router suite with updated targets ----
        log.log("  router suite:")
        res["router_suite"] = run_router_suite("p4")
        log.log(f"  router fixed {res['router_suite']['fixed_pass']}/{res['router_suite']['fixed_total']}, "
                f"extra {res['router_suite']['extra_pass']}/{res['router_suite']['extra_total']}, "
                f"all_pass={res['router_suite']['all_pass']}")
        c.write_json(OUT_JSON, res)

        # ---- Router reach: normal prompt stays on 4B (Mode A) ----
        log.log("  reach check 1: normal prompt")
        rn = reach("reach_normal_decision", normal_prompt, res)
        chat_front("reach_normal_request", "bubba-4b", normal_prompt["text"], res)
        res["reach_normal_running_after"] = running_names()
        res["reach_normal_gpu_after"] = c.gpu_mem()
        res["reach_normal_ok"] = bool(
            rn["mode"] == "A" and rn["targets"] == ["bubba-4b", "bubba-slot"]
            and set(res["reach_normal_running_after"]) == {"bubba-4b", "bubba-slot"}
            and "bubba-9b" not in res["reach_normal_running_after"]
            and res["reach_normal_request"]["status"] == 200)
        log.log(f"  reach normal ok={res['reach_normal_ok']} running={res['reach_normal_running_after']} "
                f"gpu={(res['reach_normal_gpu_after'] or {}).get('used_mib')} MiB")
        c.write_json(OUT_JSON, res)

        # ---- Router reach: coding prompt swaps Mode A -> Mode B (Ornith + 4B plain) ----
        log.log("  reach check 2: coding prompt -> Ornith (Mode B)")
        rc = reach("reach_coding_decision", coding_prompt, res)
        code_req = step_load("swap_a_to_b_1_bubba_9b", "bubba-9b", 8083, res,
                             prompt="Write a Python function add(a, b) that returns a + b. Reply with code only.",
                             max_tokens=64, timeout=300)
        res["mode_b_partial_running"] = running_names()
        res["mode_b_partial_gpu"] = c.gpu_mem()
        log.log(f"  after bubba-9b load: running={res['mode_b_partial_running']} gpu={(res['mode_b_partial_gpu'] or {}).get('used_mib')} MiB")
        step_load("swap_a_to_b_2_bubba_4b_coding", "bubba-4b-coding", 8081, res)
        res["mode_b_gpu"] = c.gpu_mem()
        res["mode_b_ram"] = c.ram_status()
        res["mode_b_running"] = running_names()
        res["mode_b_running_detail"] = c.swap_running()
        log.log(f"  MODE B loaded: gpu={res['mode_b_gpu']} ram={res['mode_b_ram']} running={res['mode_b_running']}")
        chat_front("mode_b_9b_chat", "bubba-9b", "What is 7 * 6? Answer with one number.", res, max_tokens=16)
        chat_front("mode_b_4b_coding_chat", "bubba-4b-coding", "What is 2 + 2? Answer with one number.", res, max_tokens=16)
        res["reach_coding_ok"] = bool(
            rc["mode"] == "B" and rc["targets"] == ["bubba-4b-coding", "bubba-9b"] and rc["available"] is True
            and code_req["status"] == 200 and set(running_names()) == {"bubba-9b", "bubba-4b-coding"})
        log.log(f"  reach coding ok={res['reach_coding_ok']}")
        c.write_json(OUT_JSON, res)

        # ---- Swap back Mode B -> Mode A ----
        log.log("  swap back Mode B -> Mode A")
        step_load("swap_b_to_a_1_bubba_4b", "bubba-4b", 8081, res)
        res["after_b_to_a_partial_running"] = running_names()
        step_load("swap_b_to_a_2_bubba_slot", "bubba-slot", 8082, res, prompt="Say OK.")
        res["after_b_to_a_gpu"] = c.gpu_mem()
        res["after_b_to_a_ram"] = c.ram_status()
        res["after_b_to_a_running"] = running_names()
        log.log(f"  back in Mode A: gpu={(res['after_b_to_a_gpu'] or {}).get('used_mib')} MiB running={res['after_b_to_a_running']}")
        chat_front("after_b_to_a_chat", "bubba-4b", "What is 2 + 2? Answer with one number.", res)
        c.write_json(OUT_JSON, res)

        # ---- Swap Mode A -> Mode C (Ornith long, 262144 ctx) ----
        log.log("  swap Mode A -> Mode C (bubba-9b-long)")
        step_load("swap_a_to_c_bubba_9b_long", "bubba-9b-long", 8083, res,
                  prompt="Reply with OK.", max_tokens=16, timeout=600)
        res["mode_c_gpu"] = c.gpu_mem()
        res["mode_c_ram"] = c.ram_status()
        res["mode_c_running"] = running_names()
        res["mode_c_running_detail"] = c.swap_running()
        log.log(f"  MODE C loaded: gpu={res['mode_c_gpu']} ram={res['mode_c_ram']} running={res['mode_c_running']}")
        chat_front("mode_c_9b_long_chat", "bubba-9b-long", "What is 2 + 2? Answer with one number.", res, max_tokens=16)
        c.write_json(OUT_JSON, res)

        # ---- Swap back Mode C -> Mode A ----
        log.log("  swap back Mode C -> Mode A")
        step_load("swap_c_to_a_1_bubba_4b", "bubba-4b", 8081, res)
        step_load("swap_c_to_a_2_bubba_slot", "bubba-slot", 8082, res, prompt="Say OK.")
        res["after_c_to_a_gpu"] = c.gpu_mem()
        res["after_c_to_a_ram"] = c.ram_status()
        res["after_c_to_a_running"] = running_names()
        log.log(f"  back in Mode A: gpu={(res['after_c_to_a_gpu'] or {}).get('used_mib')} MiB running={res['after_c_to_a_running']}")
        res["unload_end"] = c.unload_all()
        log.log(f"  unload all: {res['unload_end']}")
        res["after_unload_gpu"] = c.gpu_mem()
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log(f"  SYSTEM TEST ERROR: {res['error']}")
    finally:
        res["stop"] = swap.stop()
        res["finished"] = c.now()
        res["final_processes"] = {"llama_swap": c.swap_count(), "llama_server": c.llama_server_count()}
        c.write_json(OUT_JSON, res)
        log.log(f"  stopped: {json.dumps(res['stop'])}")
        log.log(f"=== Phase 4 system test done {c.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
