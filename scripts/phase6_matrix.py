#!/usr/bin/env python3
"""Phase 6 J-Space tests: smoke multi-step task matrix through Mode A (llama-swap)
and the real 4B model, with client-side tools, plus router wiring checks.

Full run:  python -B scripts/phase6_matrix.py
Quick run: python -B scripts/phase6_matrix.py --quick

Evidence: logs/phase6-matrix.txt/.json (full), logs/phase6-matrix-quick.txt/.json (quick),
logs/phase6-router.txt, logs/phase6-jspace-requests.jsonl, logs/phase6-service.stdout.log.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase6_common as p

JSPACE_SYSTEM = (
    "You are Bubba, a careful planner with J-Space workspace tools. "
    "Use the tools for every step. Call one tool at a time and wait for its result. "
    "First call jspace_open with the task. Then call jspace_write_step once for each "
    "numbered step, using the exact workspace id returned by jspace_open. "
    "Then call jspace_read to check the saved steps. After that, answer in one short "
    "sentence with the final room and total seats. Do not skip the tools and do not "
    "answer until jspace_read has returned."
)
JSPACE_TASK = (
    "Plan a small library workshop with J-Space. "
    "Step 1: Pick the smallest room that seats at least 24 people. "
    "Rooms: Oak Room (30 seats), Pine Room (18 seats). "
    "Step 2: There are 3 sessions, each with 12 seats. Calculate total seats: 3 x 12. "
    "Step 3: State the final room and total seats. "
    "Save each step with jspace_write_step, then read the workspace back."
)
READBACK_SYSTEM = (
    "You are Bubba, a careful assistant with J-Space workspace tools. "
    "Call jspace_read with the workspace id before you answer. "
    "Answer from the saved workspace only, in one short sentence."
)
VARIANTS = [
    {"key": "off_off", "thinking": False, "cache_prompt": False},
    {"key": "off_on", "thinking": False, "cache_prompt": True},
    {"key": "on_off", "thinking": True, "cache_prompt": False},
    {"key": "on_on", "thinking": True, "cache_prompt": True},
]


def run_router(tag, extra_args):
    cmd = [sys.executable, "-B", str(p.ROOT / "scripts/router.py"), "--tag", tag] + extra_args
    r = subprocess.run(cmd, cwd=str(p.ROOT), capture_output=True, text=True, timeout=120)
    try:
        parsed = json.loads(r.stdout)
    except Exception:
        parsed = {"raw_stdout": r.stdout[:1200], "stderr": r.stderr[:500]}
    return {"exit": r.returncode, "cmd": cmd, "parsed": parsed}


def eval_matrix_run(write_res, readback_res, ws_expected=None):
    ev = write_res.get("events") or []
    names = [e.get("tool") for e in ev]
    opens = [e for e in ev if e.get("tool") == "jspace_open" and e.get("http_status") == 200]
    writes = [e for e in ev if e.get("tool") == "jspace_write_step" and e.get("http_status") == 200]
    reads = [e for e in ev if e.get("tool") == "jspace_read" and e.get("http_status") == 200]
    ws = None
    if opens:
        ws = (opens[0].get("response") or {}).get("workspace")
    ws_file = p.JSPACE_DIR / f"{ws}.json" if ws else None
    saved = None
    if ws_file and ws_file.exists():
        try:
            saved = json.loads(ws_file.read_text(encoding="utf-8"))
        except Exception:
            saved = None
    saved_text = json.dumps((saved or {}).get("steps") or [], ensure_ascii=False).lower()
    final_write = (write_res.get("final_content") or "").lower()
    ev_rb = readback_res.get("events") or []
    rb_reads = [e for e in ev_rb if e.get("tool") == "jspace_read" and e.get("http_status") == 200]
    rb_final = (readback_res.get("final_content") or "").lower()
    read_ws_matches = bool(rb_reads and ws_expected and ws_expected in str(rb_reads[0].get("arguments", {}).get("workspace", "")))
    checks = {
        "open_called": bool(opens),
        "write_steps_at_least_2": len(writes) >= 2 and (saved or {}).get("steps") is not None
        and len((saved or {}).get("steps") or []) >= 2,
        "saved_has_oak": "oak" in saved_text,
        "saved_has_36": "36" in saved_text,
        "read_called_in_write": bool(reads),
        "write_answer_has_oak": "oak" in final_write,
        "write_answer_has_36": "36" in final_write,
        "readback_read_called": bool(rb_reads),
        "readback_workspace_matches": read_ws_matches,
        "readback_answer_has_oak": "oak" in rb_final,
        "readback_answer_has_36": "36" in rb_final,
        "no_errors": not write_res.get("error") and not readback_res.get("error"),
    }
    checks["pass"] = all(checks.values())
    return {
        "workspace": ws, "workspace_path": str(ws_file) if ws_file else None,
        "workspace_file_exists": bool(ws_file and ws_file.exists()),
        "saved_steps": (saved or {}).get("steps") or [],
        "write_tool_sequence": names,
        "write_tool_calls": len(ev), "write_model_rounds": write_res.get("round_count"),
        "write_elapsed_s": write_res.get("elapsed_s"),
        "write_final": write_res.get("final_content"),
        "write_max_cache_n": write_res.get("max_cache_n"),
        "write_cache_reused": write_res.get("cache_reused"),
        "readback_tool_sequence": [e.get("tool") for e in ev_rb],
        "readback_tool_calls": len(ev_rb), "readback_model_rounds": readback_res.get("round_count"),
        "readback_elapsed_s": readback_res.get("elapsed_s"),
        "readback_final": readback_res.get("final_content"),
        "readback_max_cache_n": readback_res.get("max_cache_n"),
        "checks": checks,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="one run, thinking off, cache off; separate output")
    args = ap.parse_args()
    prefix = "phase6-matrix-quick" if args.quick else "phase6-matrix"
    out_txt = p.LOGS / f"{prefix}.txt"
    out_json = p.LOGS / f"{prefix}.json"
    log = p.c.Tee(out_txt)
    res = {"started": p.now(), "quick": args.quick}
    swap = None
    service = None
    try:
        p.c.kill_all()
        time.sleep(1.0)
        res["idle_gpu"] = p.gpu_mem()
        res["idle_ram"] = p.ram_status()
        log.log(f"=== Phase 6 J-Space matrix started {p.now()} (quick={args.quick}) ===")
        swap = p.c.Swap(p.LOGS / "phase6-swap-mode-a.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = p.c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = p.c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a_baseline"] = {"time": p.now(), "gpu": p.gpu_mem(), "ram": p.ram_status(),
                                  "running": [r.get("model") for r in (p.c.swap_running() or [])]}
        log.log(f"Mode A baseline: gpu={res['mode_a_baseline']['gpu']} ram={res['mode_a_baseline']['ram']} "
                f"running={res['mode_a_baseline']['running']}")

        service = p.Service("phase6-mode-a-service.stdout.log")
        res["service_start"] = service.start()
        log.log(f"J-Space service start: {json.dumps(res['service_start'])}")
        tools = p.get_tools()
        res["tools"] = [t["function"]["name"] for t in tools]
        log.log(f"J-Space tools: {res['tools']}")

        # Router wiring with the real slot model.
        router = {}
        router["r03_memory"] = run_router("r03", ["--prompt-file", str(p.ROOT / "config/router-fixed-prompts.json")])
        router["p6_jspace"] = run_router(
            "p6-jspace", ["--text", "Open a J-Space workspace and save the first step for the workshop plan.",
                          "--flags", "jspace_tool", "--ctx-tokens", "80"])
        res["router"] = router
        for k, v in router.items():
            d = v["parsed"]
            log.log(f"router {k}: exit={v['exit']} rule={d.get('rule')} mode={d.get('mode')} "
                    f"address={d.get('address')} available={d.get('available')} "
                    f"memory={((d.get('memory_service') or {}).get('address'))} "
                    f"jspace={((d.get('jspace_service') or {}).get('address'))} "
                    f"slot_label={d.get('slot_label')!r}")
        r03 = router["r03_memory"]["parsed"]
        p6r = router["p6_jspace"]["parsed"]
        router_checks = {
            "r03_rule_3": r03.get("rule") == "3" and r03.get("mode") == "A",
            "r03_address_8084": r03.get("address") == p.MEMORY_URL and r03.get("available") is True,
            "jspace_rule_3": p6r.get("rule") == "3" and p6r.get("mode") == "A",
            "jspace_address_8087": p6r.get("address") == p.SERVICE_URL and p6r.get("available") is True,
            "jspace_object": (p6r.get("jspace_service") or {}).get("address") == p.SERVICE_URL
            and (p6r.get("jspace_service") or {}).get("available") is True,
            "memory_object_on_jspace": (p6r.get("memory_service") or {}).get("address") == p.MEMORY_URL
            and (p6r.get("memory_service") or {}).get("available") is True,
        }
        res["router_checks"] = router_checks
        (p.LOGS / "phase6-router.txt").write_text(json.dumps(router, indent=2, ensure_ascii=False), encoding="utf-8")
        log.log("router checks: " + json.dumps(router_checks))

        variants = [VARIANTS[0]] if args.quick else VARIANTS
        runs_n = 1 if args.quick else 3
        all_runs = []
        for var in variants:
            for run_i in range(1, runs_n + 1):
                tag = f"{var['key']}-run{run_i}"
                write_res = p.run_tool_chat(
                    "bubba-4b",
                    [{"role": "system", "content": JSPACE_SYSTEM},
                     {"role": "user", "content": JSPACE_TASK}],
                    tools, p.JSPACE_TOOL_PATHS, p.SERVICE_URL,
                    thinking=var["thinking"], cache_prompt=var["cache_prompt"],
                    max_rounds=10, max_tokens=1024, timeout=600,
                    session=f"p6-{tag}", tag=f"{tag}-write", sample=True)
                ws = None
                opens = [e for e in write_res.get("events", []) if e.get("tool") == "jspace_open"
                         and e.get("http_status") == 200]
                if opens:
                    ws = (opens[0].get("response") or {}).get("workspace")
                readback_res = {"events": [], "rounds": [], "error": "no workspace opened"}
                if ws:
                    readback_res = p.run_tool_chat(
                        "bubba-4b",
                        [{"role": "system", "content": READBACK_SYSTEM},
                         {"role": "user", "content": f"Read J-Space workspace {ws} and tell me the final room and total seats saved there."}],
                        tools, p.JSPACE_TOOL_PATHS, p.SERVICE_URL,
                        thinking=var["thinking"], cache_prompt=var["cache_prompt"],
                        max_rounds=4, max_tokens=1024, timeout=600,
                        session=f"p6-{tag}-readback", tag=f"{tag}-readback", sample=True)
                ev = eval_matrix_run(write_res, readback_res, ws_expected=ws)
                checks = ev["checks"]
                checks["cache_off_no_reuse"] = (var["cache_prompt"] or (write_res.get("max_cache_n") == 0))
                checks["cache_on_reused"] = ((not var["cache_prompt"]) or bool(write_res.get("cache_reused")))
                checks["pass"] = all(checks.values())
                record = {"variant": var["key"], "run": run_i, "thinking": var["thinking"],
                          "cache_prompt": var["cache_prompt"], "tag": tag,
                          "summary": ev, "write": write_res, "readback": readback_res}
                all_runs.append(record)
                log.log(f"  {tag}: pass={checks['pass']} ws={ws} tool_calls={ev['write_tool_calls']}+"
                        f"{ev['readback_tool_calls']} rounds={ev['write_model_rounds']}+{ev['readback_model_rounds']} "
                        f"elapsed={ev['write_elapsed_s']}+{ev['readback_elapsed_s']}s "
                        f"cache_n={ev['write_max_cache_n']}/{ev['readback_max_cache_n']} "
                        f"reasoning={write_res.get('reasoning_chars_total')}+{readback_res.get('reasoning_chars_total')} "
                        f"answer={ev['write_final']!r} readback={ev['readback_final']!r} "
                        f"steps={len(ev['saved_steps'])}")
                bad = [k for k, v in checks.items() if not v and k != "pass"]
                if bad:
                    log.log(f"    FAILED CHECKS: {bad}; write_error={write_res.get('error')} "
                            f"readback_error={readback_res.get('error')} seq={ev['write_tool_sequence']}")
        res["runs"] = all_runs
        groups = {}
        for var in variants:
            vr = [x for x in all_runs if x["variant"] == var["key"]]
            groups[var["key"]] = {
                "runs": len(vr),
                "passes": sum(1 for x in vr if x["summary"]["checks"]["pass"]),
                "thinking": var["thinking"], "cache_prompt": var["cache_prompt"],
                "write_tool_calls": [x["summary"]["write_tool_calls"] for x in vr],
                "readback_tool_calls": [x["summary"]["readback_tool_calls"] for x in vr],
                "total_tool_calls": [x["summary"]["write_tool_calls"] + x["summary"]["readback_tool_calls"] for x in vr],
                "model_rounds": [x["summary"]["write_model_rounds"] + x["summary"]["readback_model_rounds"] for x in vr],
                "write_elapsed_s": [x["summary"]["write_elapsed_s"] for x in vr],
                "readback_elapsed_s": [x["summary"]["readback_elapsed_s"] for x in vr],
                "write_max_cache_n": [x["summary"]["write_max_cache_n"] for x in vr],
                "cache_reused": [x["summary"]["write_cache_reused"] for x in vr],
                "reasoning_chars": [x["write"].get("reasoning_chars_total") for x in vr],
                "mean_write_elapsed_s": round(sum(x["summary"]["write_elapsed_s"] for x in vr) / len(vr), 3),
                "mean_readback_elapsed_s": round(sum(x["summary"]["readback_elapsed_s"] for x in vr) / len(vr), 3),
            }
        res["groups"] = groups
        res["summary"] = {
            "variants": len(variants), "runs": len(all_runs),
            "passes": sum(1 for x in all_runs if x["summary"]["checks"]["pass"]),
            "all_pass": all(x["summary"]["checks"]["pass"] for x in all_runs),
            "router_all_pass": all(router_checks.values()),
            "attach_way": "client-side tools over /v1/chat/completions through llama-swap; service local HTTP on 127.0.0.1:8087",
        }
        res["after_all"] = {"time": p.now(), "gpu": p.gpu_mem(), "ram": p.ram_status(),
                            "running": [r.get("model") for r in (p.c.swap_running() or [])]}
        log.log("summary: " + json.dumps({k: v for k, v in res["summary"].items() if k != "attach_way"}))
        log.log(f"after all: gpu={res['after_all']['gpu']} ram={res['after_all']['ram']} running={res['after_all']['running']}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("MATRIX ERROR: " + res["error"])
    finally:
        res["cleanup"] = p.stop_everything(service)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        res["finished"] = p.now()
        log.log("cleanup: " + json.dumps(res["cleanup"]["final"]))
        log.log(f"=== Phase 6 J-Space matrix done {p.now()} ===")
        p.write_json(out_json, res)
        log.close()


if __name__ == "__main__":
    main()
