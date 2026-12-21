#!/usr/bin/env python3
"""Phase 3 acceptance test: drafter slot with Bubba 0.8B then Bubba 2B.

Same test twice, changing only drafter.model in config/drafter.json:
  A. Generate + validate llama-swap config from drafter.json; snapshot configs for diff.
  B. llama-swap system tests (drafting off): cold load Mode A (bubba-4b + bubba-slot),
     chat check, 10 fixed router prompts + 4 extra rule checks, slot thinking toggle
     (#20833 on 2B), Mode E (4B 256k alone) and Mode D (4B 256k + slot router) VRAM,
     swap back to Mode A, Stop.
  C. Draft speed tests, direct llama-server (same method as Phase 2): draft off,
     draft-simple (slot GGUF), draft-mtp (separate head) at 4k and 32k, 3 runs each.
All runs kept. Evidence: logs/phase3-acceptance.{txt,json}, config/phase3-snapshots/,
logs/bench-responses/phase3-*.json, logs/phase3-server-*.log, logs/phase3-swap-*.log.
"""
import json
import re
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402
import router  # noqa: E402
from phase2_common import Server, request_json as direct_json, stop_all_llama  # noqa: E402

OUT_TXT = c.LOGS / "phase3-acceptance.txt"
OUT_JSON = c.LOGS / "phase3-acceptance.json"
SNAP_DIR = c.CONFIGS / "phase3-snapshots"
RESP_DIR = c.LOGS / "bench-responses"
SNAP_DIR.mkdir(parents=True, exist_ok=True)
RESP_DIR.mkdir(exist_ok=True)
log = c.Tee(OUT_TXT)


def read_log_matching(path, pattern, max_lines=50):
    rx = re.compile(pattern, re.IGNORECASE)
    out = []
    try:
        for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
            if rx.search(line):
                out.append(line.strip()[:280])
                if len(out) >= max_lines:
                    break
    except Exception as e:
        out.append(f"<log read error: {e}>")
    return out


def fixed_prompts():
    data = json.loads(c.FIXED_PROMPTS.read_text(encoding="utf-8"))
    return data.get("prompts", []), data.get("extra_checks", [])


def router_suite(prefix):
    fixed, extras = fixed_prompts()
    rows = []
    for group, items in (("fixed", fixed), ("extra", extras)):
        for p in items:
            q = dict(p)
            q["tag"] = f"{prefix}-{p['tag']}"
            try:
                res = router.decide(q, ask_model=True, log=True)
                ok = (res["mode"] == p["expected_mode"] and res["rule"] == p["expected_rule"]
                      and res["targets"] == p["expected_targets"])
                rows.append({"group": group, "tag": p["tag"], "expected_mode": p["expected_mode"],
                             "expected_rule": p["expected_rule"], "expected_targets": p["expected_targets"],
                             "pass": bool(ok), "actual": res})
                log.log(f"  router {p['tag']}: label={res['slot_label']} reply={res['slot'].get('reply')!r} "
                        f"mode={res['mode']} rule={res['rule']} expected={p['expected_mode']}/{p['expected_rule']} "
                        f"pass={ok} model_ms={res['slot'].get('model_ms')}")
            except Exception as e:
                rows.append({"group": group, "tag": p["tag"], "pass": False,
                             "error": f"{type(e).__name__}: {e}"})
                log.log(f"  router {p['tag']}: ERROR {type(e).__name__}: {e}")
    fixed_rows = [r for r in rows if r["group"] == "fixed"]
    extra_rows = [r for r in rows if r["group"] == "extra"]
    return {
        "rows": rows,
        "fixed_pass": sum(1 for r in fixed_rows if r["pass"]),
        "fixed_total": len(fixed_rows),
        "extra_pass": sum(1 for r in extra_rows if r["pass"]),
        "extra_total": len(extra_rows),
        "all_fixed_pass": all(r["pass"] for r in fixed_rows),
        "all_extra_pass": all(r["pass"] for r in extra_rows),
        "fixed_model_ms": [r["actual"]["slot"].get("model_ms") for r in fixed_rows if r.get("actual") and r["actual"]["slot"].get("model_ms") is not None],
    }


def slot_toggle_test(drafter_key, slot_port=8082):
    st, models, _ = c.http_request("GET", f"http://127.0.0.1:{slot_port}/v1/models", timeout=10)
    loaded_id = None
    if st == 200 and isinstance(models, dict) and models.get("data"):
        loaded_id = models["data"][0].get("id")
    out = {"loaded_id": loaded_id, "calls": {}, "pass": False}
    prompt = "What is 17 + 25? Answer with just the number."
    for mode in ("default", "off", "on"):
        body = {"model": loaded_id, "messages": [{"role": "user", "content": prompt}],
                "temperature": 0, "max_tokens": 256, "cache_prompt": False}
        if mode == "off":
            body["chat_template_kwargs"] = {"enable_thinking": False}
        elif mode == "on":
            body["chat_template_kwargs"] = {"enable_thinking": True}
        st, resp, el = c.http_request("POST", f"http://127.0.0.1:{slot_port}/v1/chat/completions", body, timeout=180)
        rec = {"status": st, "elapsed_s": el}
        if isinstance(resp, dict) and resp.get("choices"):
            ch = resp["choices"][0]
            msg = ch.get("message") or {}
            rec.update({
                "content": (msg.get("content") or "")[:200],
                "reasoning_chars": len(msg.get("reasoning_content") or ""),
                "reasoning_excerpt": (msg.get("reasoning_content") or "")[:160],
                "finish_reason": ch.get("finish_reason"),
                "completion_tokens": (resp.get("usage") or {}).get("completion_tokens"),
            })
        else:
            rec["error"] = str(resp)[:400]
        out["calls"][mode] = rec
        log.log(f"  slot toggle {mode}: HTTP {st}, {el}s, content={rec.get('content')!r}, "
                f"reasoning_chars={rec.get('reasoning_chars')}, completion={rec.get('completion_tokens')}, "
                f"finish={rec.get('finish_reason')}")
    off = out["calls"].get("off", {})
    on = out["calls"].get("on", {})
    off_ok = off.get("status") == 200 and "42" in (off.get("content") or "") and off.get("reasoning_chars") == 0
    on_ok = on.get("status") == 200 and (on.get("reasoning_chars") or 0) > 0
    out["pass"] = bool(off_ok and on_ok)
    out["check"] = "#20833: thinking toggle on slot model (off gives answer 42 with no reasoning; on gives reasoning)"
    log.log(f"  slot toggle result ({drafter_key}): {'PASS' if out['pass'] else 'FAIL'} (off_ok={off_ok}, on_ok={on_ok})")
    return out


def system_test(drafter_key, draft_cfg):
    log.log(f"\n=== SYSTEM TEST through llama-swap: drafter={drafter_key} ===")
    res = {"started": c.now()}
    snap_cfg = SNAP_DIR / f"llama-swap-{drafter_key}-off.yaml"
    gen = c.run_config_generator(draft_mode="off", out=snap_cfg)
    res["generate_snapshot"] = gen
    # live config is the same as the snapshot
    gen_live = c.run_config_generator(draft_mode="off")
    res["generate_live"] = gen_live
    res["config_diff_live_vs_snapshot"] = None
    try:
        a = snap_cfg.read_text(encoding="utf-8")
        b = c.SWAP_CONFIG.read_text(encoding="utf-8")
        res["config_diff_live_vs_snapshot"] = "identical" if a == b else "DIFFERENT"
    except Exception as e:
        res["config_diff_live_vs_snapshot"] = f"error: {e}"
    log.log(f"  generated config: {json.dumps(gen, ensure_ascii=False)}")

    swap = c.Swap(c.LOGS / f"phase3-swap-{drafter_key}-system.log")
    try:
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["gpu_before"] = swap.gpu_before
        res["ram_before"] = swap.ram_before
        log.log(f"  llama-swap started in {swap.start_s}s; gpu={swap.gpu_before}")

        # ---- Mode A cold load: bubba-4b then bubba-slot ----
        un = c.unload_all()
        res["unload_before_mode_a"] = un
        c_4b = c.timed_load("bubba-4b", 8081, max_tokens=4, prompt="Reply with OK.")
        res["cold_load_bubba_4b"] = c_4b
        log.log(f"  cold bubba-4b: load_to_ready={c_4b['load_to_ready_s']}s, wall={c_4b['request_wall_s']}s, "
                f"status={c_4b['status']}, gpu={c_4b['gpu_after']}, running={c_4b['running']}")
        c_slot = c.timed_load("bubba-slot", 8082, max_tokens=4, prompt="Say OK.")
        res["cold_load_bubba_slot"] = c_slot
        log.log(f"  cold bubba-slot: load_to_ready={c_slot['load_to_ready_s']}s, wall={c_slot['request_wall_s']}s, "
                f"status={c_slot['status']}, gpu={c_slot['gpu_after']}, running={c_slot['running']}")
        res["mode_a_gpu"] = c.gpu_mem()
        res["mode_a_ram"] = c.ram_status()
        res["mode_a_running"] = c.swap_running()
        res["mode_a_statuses"] = c.swap_model_statuses()
        log.log(f"  MODE A loaded: gpu={res['mode_a_gpu']}, ram={res['mode_a_ram']}, running={res['mode_a_running']}")

        # ---- Chat via front on bubba-4b ----
        res["mode_a_chat"] = c.front_chat("bubba-4b", "What is 2 + 2? Answer with one number.", max_tokens=16)
        log.log(f"  Mode A chat: status={res['mode_a_chat']['status']}, content={res['mode_a_chat'].get('content')!r}, "
                f"elapsed={res['mode_a_chat']['elapsed_s']}s, error={res['mode_a_chat'].get('error')}")

        # ---- Router picks on 10 fixed prompts + 4 extra checks ----
        log.log("  router suite (slot loaded on 8082, non-thinking):")
        res["router"] = router_suite(drafter_key)
        log.log(f"  router fixed: {res['router']['fixed_pass']}/{res['router']['fixed_total']} PASS; "
                f"extra: {res['router']['extra_pass']}/{res['router']['extra_total']} PASS; "
                f"model_ms={res['router']['fixed_model_ms']}")

        # ---- Slot thinking toggle (#20833 on 2B; recorded for both) ----
        log.log("  slot thinking toggle:")
        res["slot_toggle"] = slot_toggle_test(drafter_key)

        # ---- Mode E (4B 256k alone) then Mode D (4B 256k + slot router) ----
        res["unload_before_mode_d"] = c.unload_all()
        c_256 = c.timed_load("bubba-4b-256k", 8081, max_tokens=4, prompt="Reply with OK.", timeout=300)
        res["cold_load_bubba_4b_256k"] = c_256
        res["mode_e_gpu"] = c.gpu_mem()
        log.log(f"  cold bubba-4b-256k: load_to_ready={c_256['load_to_ready_s']}s, wall={c_256['request_wall_s']}s, "
                f"status={c_256['status']}, gpu={c_256['gpu_after']}, running={c_256['running']}")
        c_slot256 = c.timed_load("bubba-slot-256k", 8082, max_tokens=4, prompt="Say OK.", timeout=180)
        res["cold_load_bubba_slot_256k"] = c_slot256
        res["mode_d_gpu"] = c.gpu_mem()
        res["mode_d_ram"] = c.ram_status()
        res["mode_d_running"] = c.swap_running()
        log.log(f"  cold bubba-slot-256k: load_to_ready={c_slot256['load_to_ready_s']}s, wall={c_slot256['request_wall_s']}s, "
                f"status={c_slot256['status']}, gpu={c_slot256['gpu_after']}, running={c_slot256['running']}")
        log.log(f"  MODE D loaded: gpu={res['mode_d_gpu']}, ram={res['mode_d_ram']}, running={res['mode_d_running']}")

        res["mode_d_chat"] = c.front_chat("bubba-4b-256k", "What is 2 + 2? Answer with one number.", max_tokens=16)
        log.log(f"  Mode D chat (bubba-4b-256k): status={res['mode_d_chat']['status']}, "
                f"content={res['mode_d_chat'].get('content')!r}, elapsed={res['mode_d_chat']['elapsed_s']}s, "
                f"error={res['mode_d_chat'].get('error')}")
        md_prompt = {"tag": f"{drafter_key}-modeD-check",
                     "text": "Read this 60000-token report and answer the question at the end.",
                     "context_tokens": 60000, "flags": {}}
        try:
            res["mode_d_router"] = router.decide(md_prompt, ask_model=True, log=True)
            log.log(f"  Mode D router check: slot_id={res['mode_d_router']['slot'].get('model_id')} "
                    f"label={res['mode_d_router']['slot_label']} mode={res['mode_d_router']['mode']} "
                    f"targets={res['mode_d_router']['targets']}")
        except Exception as e:
            res["mode_d_router"] = {"error": f"{type(e).__name__}: {e}"}
            log.log(f"  Mode D router check ERROR: {e}")

        # ---- Swap back: Mode D/E -> Mode A ----
        swap_4b = c.timed_load("bubba-4b", 8081, max_tokens=4, prompt="Reply with OK.")
        res["swap_back_load_bubba_4b"] = swap_4b
        log.log(f"  SWAP BACK bubba-4b: load_to_ready={swap_4b['load_to_ready_s']}s, wall={swap_4b['request_wall_s']}s, "
                f"status={swap_4b['status']}, gpu={swap_4b['gpu_after']}, running={swap_4b['running']}")
        swap_slot = c.timed_load("bubba-slot", 8082, max_tokens=4, prompt="Say OK.")
        res["swap_back_load_bubba_slot"] = swap_slot
        res["after_swap_back_gpu"] = c.gpu_mem()
        res["after_swap_back_running"] = c.swap_running()
        log.log(f"  SWAP BACK bubba-slot: load_to_ready={swap_slot['load_to_ready_s']}s, "
                f"status={swap_slot['status']}, gpu={swap_slot['gpu_after']}, running={swap_slot['running']}")

        # ---- Unload check inside the running swap ----
        res["unload_end"] = c.unload_all()
        log.log(f"  unload at end: {res['unload_end']}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log(f"  SYSTEM TEST ERROR: {type(e).__name__}: {e}")
    finally:
        res["stop"] = swap.stop()
        res["finished"] = c.now()
        log.log(f"  llama-swap stopped: {json.dumps(res['stop'])}")
    return res


def draft_extra_args(mode, drafter_key, draft_cfg):
    slot = draft_cfg["models"][drafter_key]
    n_max = str(draft_cfg.get("drafting", {}).get("n_max", 3))
    if mode == "off":
        return []
    if mode == "draft-simple":
        return ["--spec-type", "draft-simple", "--spec-draft-model", slot["path"],
                "--spec-draft-n-max", n_max, "--spec-draft-ngl", "99",
                "--spec-draft-type-k", "q8_0", "--spec-draft-type-v", "q8_0"]
    if mode == "draft-mtp":
        return ["--spec-type", "draft-mtp", "--spec-draft-model", draft_cfg["drafting"]["mtp_head"],
                "--spec-draft-n-max", n_max,
                "--spec-draft-type-k", "q8_0", "--spec-draft-type-v", "q8_0"]
    raise ValueError(mode)


def draft_point(drafter_key, mode, ctx, n_runs=3):
    short = f"{ctx // 1024}k"
    label = f"p3-{drafter_key}-{mode}-{short}"
    extra = ["-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"] + draft_extra_args(mode, drafter_key, json.loads(c.read_drafter_text()))
    srv_log = c.LOGS / f"phase3-server-{drafter_key}-{mode}-{short}.log"
    point = {"label": label, "drafter": drafter_key, "mode": mode, "ctx_size": ctx,
             "extra_args": extra, "started": c.now(), "runs": [], "status": "starting"}
    srv = Server(label, ctx_size=ctx, extra_args=extra, log_path=srv_log, timeout=360)
    started = False
    try:
        srv.start()
        started = True
        info = srv.info()
        point["server"] = {k: info[k] for k in ("load_seconds_to_health", "gpu_before", "gpu_after_load",
                                               "ram_before", "ram_after_load", "server_log")}
        point["highlights"] = info["highlights"]
        log.log(f"[{label}] server load={info['load_seconds_to_health']}s, gpu_before={info['gpu_before']}, "
                f"gpu_after_load={info['gpu_after_load']}, ram_after_load={info['ram_after_load']}")
        for h in info["highlights"]:
            low = h.lower()
            if any(k in low for k in ("draft", "spec", "tokenizer", "vocab", "error", "failed", "model buffer", "kv buffer", "compute buffer", "rs buffer")):
                log.log("  LOG: " + h[:260])
        prompt = c.build_prompt_for_ctx(ctx, log=log)
        point["prompt"] = {k: v for k, v in prompt.items() if k != "messages"}
        log.log(f"[{label}] prompt tokens={prompt['template_tokens']}, paras={prompt['n_paras']}")
        time.sleep(0.5)
        for run_idx in range(1, n_runs + 1):
            body = {
                "model": "bubba-4b",
                "messages": prompt["messages"],
                "temperature": 0, "seed": 42, "max_tokens": 128, "ignore_eos": True,
                "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False},
            }
            t0 = time.perf_counter()
            st, resp, el = direct_json("POST", "/v1/chat/completions", body, timeout=1200)
            elapsed = round(time.perf_counter() - t0, 3)
            timing = resp.get("timings") if isinstance(resp, dict) else None
            usage = resp.get("usage") if isinstance(resp, dict) else None
            choice = (resp.get("choices") or [{}])[0] if isinstance(resp, dict) else {}
            entry = {
                "run": run_idx, "http_status": st, "elapsed_s": elapsed,
                "finish_reason": choice.get("finish_reason"),
                "usage": usage, "timings": timing,
                "gpu_after": c.gpu_mem(), "ram_after": c.ram_status(),
                "llama_processes": c.llama_server_count(),
                "server_alive": srv.proc.poll() is None if srv.proc else None,
            }
            if isinstance(timing, dict):
                dn = timing.get("draft_n")
                da = timing.get("draft_n_accepted")
                entry["draft_accept_rate"] = round(da / dn, 4) if dn else None
            if st != 200:
                entry["error"] = str(resp)[:600]
            point["runs"].append(entry)
            c.write_json(RESP_DIR / f"phase3-{drafter_key}-{mode}-{short}-run{run_idx}.json",
                         {"http_status": st, "elapsed_s": elapsed,
                          "request_meta": {"drafter": drafter_key, "mode": mode, "ctx_size": ctx,
                                           "extra_args": extra, "prompt_tokens": prompt["template_tokens"]},
                          "response": resp})
            if st == 200 and isinstance(timing, dict):
                log.log(f"[{label}] run {run_idx}: HTTP 200, wall={elapsed}s, "
                        f"prompt={timing.get('prompt_per_second', 0):.1f} tok/s, "
                        f"predicted={timing.get('predicted_per_second', 0):.2f} tok/s, "
                        f"predicted_n={timing.get('predicted_n')}, draft_n={timing.get('draft_n')}, "
                        f"accepted={timing.get('draft_n_accepted')}, cache_n={timing.get('cache_n')}, "
                        f"gpu={entry['gpu_after'].get('used_mib')} MiB, ram={entry['ram_after'].get('used_gb')} GB")
            else:
                log.log(f"[{label}] run {run_idx}: HTTP {st}, wall={elapsed}s, error={entry.get('error')}")
            time.sleep(0.3)
        ok_runs = [r for r in point["runs"] if r.get("http_status") == 200 and isinstance(r.get("timings"), dict)]
        if ok_runs:
            tps = [r["timings"].get("predicted_per_second") for r in ok_runs if r["timings"].get("predicted_per_second") is not None]
            ptps = [r["timings"].get("prompt_per_second") for r in ok_runs if r["timings"].get("prompt_per_second") is not None]
            acc = [r["draft_accept_rate"] for r in ok_runs if r.get("draft_accept_rate") is not None]
            point["summary"] = {
                "ok_runs": len(ok_runs),
                "predicted_tps_mean": round(statistics.mean(tps), 3) if tps else None,
                "predicted_tps_min": round(min(tps), 3) if tps else None,
                "predicted_tps_max": round(max(tps), 3) if tps else None,
                "prompt_tps_mean": round(statistics.mean(ptps), 1) if ptps else None,
                "wall_s_mean": round(statistics.mean([r["elapsed_s"] for r in ok_runs]), 2),
                "gpu_used_mib_max": max(max((r.get("gpu_after") or {}).get("used_mib", 0) for r in ok_runs),
                                        (point["server"].get("gpu_after_load") or {}).get("used_mib", 0)),
                "ram_used_gb_max": max((r.get("ram_after") or {}).get("used_gb", 0) for r in ok_runs),
                "draft_n_first": (ok_runs[0]["timings"].get("draft_n")),
                "draft_accepted_first": (ok_runs[0]["timings"].get("draft_n_accepted")),
                "draft_accept_rate_mean": round(statistics.mean(acc), 4) if acc else None,
                "floor_50_met": bool(statistics.mean(tps) >= 50.0) if tps else None,
            }
            point["status"] = "ok" if len(ok_runs) == n_runs else "partial"
        else:
            point["status"] = "failed"
        # tokenizer / draft log lines after the runs
        point["tokenizer_draft_lines"] = read_log_matching(
            srv_log, r"vocab|tokenizer|draft|speculative|spec-type|spec_type|mismatch|does not match", 40)
    except Exception as e:
        point["status"] = "failed"
        point["error"] = f"{type(e).__name__}: {e}"
        log.log(f"[{label}] POINT ERROR: {type(e).__name__}: {e}")
        point["tokenizer_draft_lines"] = read_log_matching(srv_log, r"vocab|tokenizer|draft|speculative|mismatch|error|failed", 40)
    finally:
        if started:
            after = srv.stop()
            point["stop"] = after
            log.log(f"[{label}] stopped: {json.dumps(after)}")
        else:
            stop_all_llama()
        point["finished"] = c.now()
        try:
            log.log(f"[{label}] status={point.get('status')} summary={json.dumps(point.get('summary'))}")
        except Exception:
            pass
    return point


def run_drafter(drafter_key, results):
    log.log(f"\n############ DRAFTER {drafter_key} ############")
    prev = json.loads(c.read_drafter_text())["drafter"]["model"]
    # Step A: change only drafter.model; keep a snapshot of the file text.
    c.set_drafter_model(drafter_key)
    drafter_text = c.read_drafter_text()
    snap = SNAP_DIR / f"drafter-{drafter_key}.json"
    snap.write_text(drafter_text, encoding="utf-8", newline="\n")
    log.log(f"[{drafter_key}] drafter.json: {prev} -> {drafter_key} (snapshot {snap.name})")

    # Step B: llama-swap system test (drafting off)
    results["drafters"][drafter_key] = {"system": system_test(drafter_key, json.loads(drafter_text))}
    c.write_json(OUT_JSON, results)

    # Step C: draft speed tests (direct server, 4k and 32k, 3 runs each)
    log.log(f"\n=== DRAFT SPEED TESTS: drafter={drafter_key} (direct llama-server, same method as Phase 2) ===")
    c.kill_all()
    time.sleep(1.0)
    draft_cfg = json.loads(drafter_text)
    points = {}
    for ctx in (4096, 32768):
        for mode in ("off", "draft-simple", "draft-mtp"):
            label = f"p3-{drafter_key}-{mode}-{ctx // 1024}k"
            pt = draft_point(drafter_key, mode, ctx, n_runs=3)
            points[label] = pt
            results["drafters"][drafter_key].setdefault("draft_points", {})[label] = pt
            c.write_json(OUT_JSON, results)
    results["drafters"][drafter_key]["draft_finished"] = c.now()
    c.write_json(OUT_JSON, results)


def main():
    log.log(f"=== Phase 3 acceptance started {c.now()} ===")
    log.log(f"build b13435 (0c93da0d7); front http://127.0.0.1:8080; config {c.SWAP_CONFIG}")
    c.kill_all()
    time.sleep(1.0)
    results = {
        "started": c.now(), "build": "b13435 (0c93da0d7)",
        "engine": "llama.cpp prebuilt Windows CUDA 13.5",
        "swap": "llama-swap v284 (d243996)",
        "method": {
            "system_tests": "through llama-swap on 127.0.0.1:8080; cold load timed from request send to model state ready + upstream /health 200",
            "draft_benchmarks": "direct llama-server on 127.0.0.1:8081, q8_0 KV, -fa on, long-read prompt, 128 forced output tokens, cache_prompt=false, temperature 0, seed 42, thinking off, 3 runs",
            "vram": "nvidia-smi memory.used whole GPU (includes desktop apps ~480-500 MiB)",
        },
        "gpu_idle_before": c.gpu_mem(),
        "drafters": {},
    }
    log.log(f"idle before: {results['gpu_idle_before']}, ram={c.ram_status()}")
    try:
        for key in ("bubba-0.8b", "bubba-2b"):
            run_drafter(key, results)
    finally:
        c.kill_all()
        time.sleep(2.0)
        results["finished"] = c.now()
        results["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                                  "llama_swap_processes": c.swap_count(),
                                  "llama_server_processes": c.llama_server_count()}
        c.write_json(OUT_JSON, results)
        log.log(f"final state: {json.dumps(results['final_state'])}")
        log.log(f"=== Phase 3 acceptance done {c.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
