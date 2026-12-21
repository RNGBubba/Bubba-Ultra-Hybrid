#!/usr/bin/env python3
"""Phase 9 Part 2B: J-Space full test set on the final build (b13435, final config).

Sections (run one at a time, GPU/CUDA only for model work, one model load at a time):
  matrix - Mode A (bubba-4b + bubba-slot) through llama-swap, J-Space service on 8087:
           direct service checks + the Phase 6 multi-step library workshop task,
           4 variants (thinking off/on x prompt cache off/on) x 3 runs with a fresh
           read-back session per run. Same task and checks as Phase 6.
  modes  - J-Space tool chats in Mode B (bubba-4b-coding beside Ornith 32k),
           Mode C (bubba-9b-long alone) and Mode D (bubba-4b-256k + slot), 3 runs each
           with a fresh read-back session; thinking off, prompt cache off.

No final config file is changed. Workspaces are saved under the J-Space folder from config/paths.json (kept
as evidence). The live memory DB and live graph DB are hashed before and after.
Evidence: logs/phase9-jspace-<section>.txt / .json, logs/phase9-jspace-<section>-service.stdout.log.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase7_common as p  # noqa: E402
import phase3_common as c  # noqa: E402
import phase6_matrix as m  # noqa: E402

LIVE_DB = p.ROOT / "memory/memory.db"
LIVE_GRAPH = p.ROOT / "graph/graph.db"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_file(path):
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": sha256(path)} if path.exists() else None


def jspace_files():
    files = sorted(p.JSPACE_DIR.glob("*.json"))
    return {"count": len(files), "bytes": sum(f.stat().st_size for f in files)}


def collect_peaks(snaps, peaks):
    gv, rv = [], []
    for s in snaps:
        g = ((s or {}).get("gpu") or {}).get("used_mib")
        r = ((s or {}).get("ram") or {}).get("used_gb")
        if g is not None:
            gv.append(g)
        if r is not None:
            rv.append(r)
    for pk in peaks:
        if not isinstance(pk, dict):
            continue
        if pk.get("gpu_max_mib") is not None:
            gv.append(pk["gpu_max_mib"])
        if pk.get("ram_max_gb") is not None:
            rv.append(pk["ram_max_gb"])
    return max(gv) if gv else None, max(rv) if rv else None


def direct_checks(log):
    out = {}
    st, health, el = p.http_request("GET", p.JSPACE_URL + "/health", timeout=10)
    out["health"] = {"status": st, "elapsed_s": el, "body": health}
    tools = p.get_tools(p.JSPACE_URL)
    names = [t["function"]["name"] for t in tools]
    out["tools"] = names
    out["tools_ok"] = names == ["jspace_open", "jspace_write_step", "jspace_read", "jspace_list"]
    schemas = {t["function"]["name"]: t["function"] for t in tools}
    open_props = ((schemas.get("jspace_open") or {}).get("parameters") or {}).get("properties") or {}
    write_fn = schemas.get("jspace_write_step") or {}
    write_text_desc = ((((write_fn.get("parameters") or {}).get("properties") or {})
                        .get("text") or {}).get("description") or "")
    write_contract = ((write_fn.get("description") or "") + " " + write_text_desc).lower()
    out["open_schema_parameters"] = sorted(open_props.keys())
    out["write_contract_mentions_result"] = ("computed result" in write_contract
                                            and "not the task wording" in write_contract)
    st2, stats, el2 = p.http_request("GET", p.JSPACE_URL + "/stats", timeout=10)
    out["stats"] = {"status": st2, "elapsed_s": el2, "body": stats}
    st3, miss, el3 = p.http_request("POST", p.JSPACE_URL + "/tools/jspace_read",
                                    {"workspace": "missing-ws-phase9"}, timeout=10)
    out["missing_workspace"] = {"status": st3, "elapsed_s": el3, "body": miss}
    st4, lst, el4 = p.http_request("POST", p.JSPACE_URL + "/tools/jspace_list", {}, timeout=10)
    out["list"] = {"status": st4, "elapsed_s": el4, "count": (lst or {}).get("count") if isinstance(lst, dict) else None}
    out["checks"] = {
        "health_200": st == 200,
        "tools_four": out["tools_ok"],
        "stats_200": st2 == 200,
        "missing_workspace_404": st3 == 404,
        "list_200": st4 == 200,
        "open_has_no_workspace_param": "workspace" not in open_props,
        "write_contract_result": out["write_contract_mentions_result"],
    }
    out["all_pass"] = all(out["checks"].values())
    log.log(f"direct service checks: {json.dumps(out['checks'])} tools={names} "
            f"workspaces={(stats or {}).get('workspaces') if isinstance(stats, dict) else None}")
    return out


def eval_run(write_res, readback_res, ws):
    ev = m.eval_matrix_run(write_res, readback_res, ws_expected=ws)
    checks = ev["checks"]
    wpath = ev.get("workspace_path") or ""
    opens = [e for e in (write_res.get("events") or [])
             if e.get("tool") == "jspace_open" and e.get("http_status") == 200]
    checks["workspace_file_on_e"] = bool(ev.get("workspace_file_exists") and wpath.upper().startswith("E:"))
    checks["open_created_new"] = bool(opens) and (opens[0].get("response") or {}).get("created") is True
    checks["write_cache_or_off_ok"] = True
    return ev, checks


# ---------------------------------------------------------------- section: matrix
def section_matrix(prefix="phase9-jspace-matrix"):
    log = c.Tee(p.LOGS / f"{prefix}.txt")
    res = {"started": p.now(), "section": "matrix"}
    swap = service = None
    try:
        res["jspace_before"] = jspace_files()
        res["live_db_before"] = hash_file(LIVE_DB)
        res["live_graph_before"] = hash_file(LIVE_GRAPH)
        c.kill_all()
        time.sleep(1.0)
        res["idle"] = p.snapshot()
        log.log(f"=== Phase 9 Part 2B J-Space matrix (Mode A, final build) started {p.now()} ===")
        log.log(f"build b13435 (0c93da0d7); idle gpu={res['idle']['gpu']} ram={res['idle']['ram']}")

        swap = c.Swap(p.LOGS / f"{prefix}-swap.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a_baseline"] = p.snapshot()
        log.log(f"Mode A ready: 4b={res['warm_4b'].get('load_to_ready_s')}s "
                f"slot={res['warm_slot'].get('load_to_ready_s')}s gpu={res['mode_a_baseline']['gpu']} "
                f"ram={res['mode_a_baseline']['ram']} running={res['mode_a_baseline']['running']}")

        service = p.jspace_service(f"{prefix}-service.stdout.log")
        res["jspace_start"] = service.start()
        res["mode_a_with_jspace"] = p.snapshot()
        log.log(f"J-Space start: {res['jspace_start']['start_s']}s gpu={res['mode_a_with_jspace']['gpu']} "
                f"ram={res['mode_a_with_jspace']['ram']}")

        res["direct"] = direct_checks(log)
        tools = p.get_tools(p.JSPACE_URL)

        all_runs = []
        seen_ws = set()
        for var in m.VARIANTS:
            for run_i in range(1, 4):
                tag = f"p9-{var['key']}-run{run_i}"
                write_res = p.run_tool_chat(
                    "bubba-4b",
                    [{"role": "system", "content": m.JSPACE_SYSTEM},
                     {"role": "user", "content": m.JSPACE_TASK}],
                    tools, p.JSPACE_TOOL_PATHS, p.JSPACE_URL,
                    thinking=var["thinking"], cache_prompt=var["cache_prompt"],
                    max_rounds=10, max_tokens=1024, timeout=600,
                    session=tag, tag=f"{tag}-write", sample=True)
                ws = None
                opens = [e for e in write_res.get("events", []) if e.get("tool") == "jspace_open"
                         and e.get("http_status") == 200]
                if opens:
                    ws = (opens[0].get("response") or {}).get("workspace")
                readback_res = {"events": [], "rounds": [], "error": "no workspace opened"}
                if ws:
                    readback_res = p.run_tool_chat(
                        "bubba-4b",
                        [{"role": "system", "content": m.READBACK_SYSTEM},
                         {"role": "user",
                          "content": f"Read J-Space workspace {ws} and tell me the final room and total seats saved there."}],
                        tools, p.JSPACE_TOOL_PATHS, p.JSPACE_URL,
                        thinking=var["thinking"], cache_prompt=var["cache_prompt"],
                        max_rounds=4, max_tokens=1024, timeout=600,
                        session=f"{tag}-readback", tag=f"{tag}-readback", sample=True)
                ev, checks = eval_run(write_res, readback_res, ws)
                checks["fresh_workspace_id"] = (bool(ws) and ws not in seen_ws
                                                and checks.get("open_created_new", False))
                if ws:
                    seen_ws.add(ws)
                checks["cache_off_no_reuse"] = (var["cache_prompt"] or (write_res.get("max_cache_n") == 0
                                                                        and readback_res.get("max_cache_n") == 0))
                checks["cache_on_reused"] = ((not var["cache_prompt"]) or bool(write_res.get("cache_reused")))
                checks["pass"] = all(checks.values())
                record = {"variant": var["key"], "run": run_i, "thinking": var["thinking"],
                          "cache_prompt": var["cache_prompt"], "tag": tag, "summary": ev,
                          "write": write_res, "readback": readback_res}
                all_runs.append(record)
                log.log(f"  {tag}: pass={checks['pass']} ws={ws} tool_calls={ev['write_tool_calls']}+"
                        f"{ev['readback_tool_calls']} rounds={ev['write_model_rounds']}+{ev['readback_model_rounds']} "
                        f"elapsed={ev['write_elapsed_s']}+{ev['readback_elapsed_s']}s "
                        f"cache_n={ev['write_max_cache_n']}/{ev['readback_max_cache_n']} "
                        f"reasoning={write_res.get('reasoning_chars_total')}+{readback_res.get('reasoning_chars_total')} "
                        f"peak={write_res.get('peak')} steps={len(ev['saved_steps'])} "
                        f"answer={ev['write_final']!r} readback={ev['readback_final']!r}")
                bad = [k for k, v in checks.items() if not v and k != "pass"]
                if bad:
                    log.log(f"    FAILED CHECKS: {bad}; write_error={write_res.get('error')} "
                            f"readback_error={readback_res.get('error')} seq={ev['write_tool_sequence']}")

        res["runs"] = all_runs
        groups = {}
        for var in m.VARIANTS:
            vr = [x for x in all_runs if x["variant"] == var["key"]]
            groups[var["key"]] = {
                "runs": len(vr), "passes": sum(1 for x in vr if x["summary"]["checks"]["pass"]),
                "thinking": var["thinking"], "cache_prompt": var["cache_prompt"],
                "write_tool_calls": [x["summary"]["write_tool_calls"] for x in vr],
                "readback_tool_calls": [x["summary"]["readback_tool_calls"] for x in vr],
                "total_tool_calls": [x["summary"]["write_tool_calls"] + x["summary"]["readback_tool_calls"] for x in vr],
                "model_rounds": [x["summary"]["write_model_rounds"] + x["summary"]["readback_model_rounds"] for x in vr],
                "write_elapsed_s": [x["summary"]["write_elapsed_s"] for x in vr],
                "readback_elapsed_s": [x["summary"]["readback_elapsed_s"] for x in vr],
                "write_max_cache_n": [x["summary"]["write_max_cache_n"] for x in vr],
                "readback_max_cache_n": [x["summary"]["readback_max_cache_n"] for x in vr],
                "cache_reused": [x["summary"]["write_cache_reused"] for x in vr],
                "reasoning_chars_write": [x["write"].get("reasoning_chars_total") for x in vr],
                "reasoning_chars_readback": [x["readback"].get("reasoning_chars_total") for x in vr],
                "mean_write_elapsed_s": round(sum(x["summary"]["write_elapsed_s"] for x in vr) / len(vr), 3),
                "mean_readback_elapsed_s": round(sum(x["summary"]["readback_elapsed_s"] for x in vr) / len(vr), 3),
            }
        res["groups"] = groups
        res["after_all"] = p.snapshot()
        snaps = [res["idle"], res["mode_a_baseline"], res["mode_a_with_jspace"], res["after_all"]]
        peaks = [x["write"].get("peak") for x in all_runs] + [x["readback"].get("peak") for x in all_runs]
        pg, pr = collect_peaks(snaps, peaks)
        res["budget"] = {
            "baseline_gpu_mib": (res["mode_a_baseline"]["gpu"] or {}).get("used_mib"),
            "baseline_ram_gb": (res["mode_a_baseline"]["ram"] or {}).get("used_gb"),
            "peak_gpu_mib": pg, "peak_ram_gb": pr, "gpu_mark_mib": 11250,
            "gpu_margin_to_mark_mib": (11250 - pg) if pg is not None else None,
            "gpu_free_card_mib": (12288 - pg) if pg is not None else None,
            "ram_limit_gb": 19.2, "ram_margin_gb": round(19.2 - pr, 2) if pr is not None else None,
            "gpu_ok": pg is not None and pg <= 11250, "ram_ok": pr is not None and pr <= 19.2,
        }
        workspaces_unique = len(seen_ws) == len(all_runs)
        groups_pass = all(g["passes"] == 3 for g in groups.values()) and workspaces_unique
        res["summary"] = {
            "variants": len(m.VARIANTS), "runs": len(all_runs),
            "passes": sum(1 for x in all_runs if x["summary"]["checks"]["pass"]),
            "unique_workspaces": len(seen_ws), "all_workspaces_unique": workspaces_unique,
            "all_runs_pass": groups_pass,
            "direct_checks_pass": res["direct"]["all_pass"],
            "budget_gpu_ok": res["budget"]["gpu_ok"], "budget_ram_ok": res["budget"]["ram_ok"],
            "attach_way": "client-side tools over /v1/chat/completions through llama-swap 8080; J-Space service local HTTP on 127.0.0.1:8087",
        }
        res["summary"]["pass"] = bool(groups_pass and res["direct"]["all_pass"]
                                      and res["budget"]["gpu_ok"] and res["budget"]["ram_ok"])
        log.log("groups summary: " + json.dumps({k: {"passes": v["passes"], "write_s": v["write_elapsed_s"],
                                                    "readback_s": v["readback_elapsed_s"],
                                                    "write_calls": v["write_tool_calls"]}
                                                for k, v in groups.items()}))
        log.log("summary: " + json.dumps({k: v for k, v in res["summary"].items() if k != "attach_way"}))
        log.log("budget: " + json.dumps(res["budget"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("MATRIX ERROR: " + res["error"])
        import traceback
        log.log(traceback.format_exc()[-1500:])
    finally:
        res["cleanup"] = p.stop_everything(None, service)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        res["jspace_after"] = jspace_files()
        res["jspace_files_added"] = res["jspace_after"]["count"] - res.get("jspace_before", {}).get("count", 0)
        res["live_db_after"] = hash_file(LIVE_DB)
        res["live_db_unchanged"] = (res["live_db_after"] or {}).get("sha256") == (res.get("live_db_before") or {}).get("sha256")
        res["live_graph_after"] = hash_file(LIVE_GRAPH)
        res["live_graph_unchanged"] = (res["live_graph_after"] or {}).get("sha256") == (res.get("live_graph_before") or {}).get("sha256")
        res["finished"] = p.now()
        log.log(f"jspace files added={res['jspace_files_added']}; live memory DB unchanged={res['live_db_unchanged']}; "
                f"live graph DB unchanged={res['live_graph_unchanged']}; "
                f"cleanup={json.dumps((res.get('cleanup') or {}).get('final'))}")
        log.log(f"=== Phase 9 Part 2B J-Space matrix done {p.now()} ===")
        p.write_json(p.LOGS / f"{prefix}.json", res)
        log.close()


# ---------------------------------------------------------------- section: modes
MODES = [
    {"key": "B", "name": "Mode B (bubba-9b Ornith 32k + bubba-4b-coding plain)",
     "loads": [("bubba-9b", 8083), ("bubba-4b-coding", 8081)],
     "chat_model": "bubba-4b-coding", "gpu_mark_mib": 11250},
    {"key": "C", "name": "Mode C (bubba-9b-long Ornith 262k alone)",
     "loads": [("bubba-9b-long", 8083)],
     "chat_model": "bubba-9b-long", "gpu_mark_mib": 12288},
    {"key": "D", "name": "Mode D (bubba-4b-256k + bubba-slot-256k)",
     "loads": [("bubba-4b-256k", 8081), ("bubba-slot-256k", 8082)],
     "chat_model": "bubba-4b-256k", "gpu_mark_mib": 11250},
]


def section_modes(prefix="phase9-jspace-modes"):
    log = c.Tee(p.LOGS / f"{prefix}.txt")
    res = {"started": p.now(), "section": "modes", "modes": []}
    swap = None
    try:
        res["jspace_before"] = jspace_files()
        res["live_db_before"] = hash_file(LIVE_DB)
        res["live_graph_before"] = hash_file(LIVE_GRAPH)
        c.kill_all()
        time.sleep(1.0)
        res["idle"] = p.snapshot()
        log.log(f"=== Phase 9 Part 2B J-Space tool chats in Modes B, C, D started {p.now()} ===")
        log.log(f"build b13435 (0c93da0d7); idle gpu={res['idle']['gpu']} ram={res['idle']['ram']}; "
                "thinking off, prompt cache off, 3 runs per mode, fresh read-back each run")

        swap = c.Swap(p.LOGS / f"{prefix}-swap.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        seen_ws = set()

        for mode in MODES:
            mk = mode["key"]
            mres = {"key": mk, "name": mode["name"], "chat_model": mode["chat_model"],
                    "gpu_mark_mib": mode["gpu_mark_mib"], "thinking": False, "cache_prompt": False}
            service = None
            log.log(f"--- {mode['name']} ---")
            try:
                loads = []
                for model, port in mode["loads"]:
                    r = c.timed_load(model, port, max_tokens=4, prompt="Reply with OK.", timeout=420)
                    loads.append({"model": model, "load_to_ready_s": r.get("load_to_ready_s"),
                                  "status": r.get("status"), "reply": r.get("reply"),
                                  "running": r.get("running")})
                    log.log(f"  load {model}: ready={r.get('load_to_ready_s')}s status={r.get('status')} "
                            f"running={r.get('running')}")
                mres["loads"] = loads
                mres["after_loads"] = p.snapshot()
                log.log(f"  after loads: gpu={mres['after_loads']['gpu']} ram={mres['after_loads']['ram']} "
                        f"running={mres['after_loads']['running']}")

                service = p.jspace_service(f"{prefix}-mode-{mk}-service.stdout.log")
                mres["jspace_start"] = service.start()
                mres["baseline"] = p.snapshot()
                log.log(f"  J-Space start={mres['jspace_start']['start_s']}s gpu={mres['baseline']['gpu']} "
                        f"ram={mres['baseline']['ram']}")

                tools = p.get_tools(p.JSPACE_URL)
                mres["direct"] = direct_checks(log)
                runs = []
                for run_i in range(1, 4):
                    tag = f"p9-mode{mk}-run{run_i}"
                    write_res = p.run_tool_chat(
                        mode["chat_model"],
                        [{"role": "system", "content": m.JSPACE_SYSTEM},
                         {"role": "user", "content": m.JSPACE_TASK}],
                        tools, p.JSPACE_TOOL_PATHS, p.JSPACE_URL,
                        thinking=False, cache_prompt=False, max_rounds=10, max_tokens=1024,
                        timeout=600, session=tag, tag=f"{tag}-write", sample=True)
                    ws = None
                    opens = [e for e in write_res.get("events", []) if e.get("tool") == "jspace_open"
                             and e.get("http_status") == 200]
                    if opens:
                        ws = (opens[0].get("response") or {}).get("workspace")
                    readback_res = {"events": [], "rounds": [], "error": "no workspace opened"}
                    if ws:
                        readback_res = p.run_tool_chat(
                            mode["chat_model"],
                            [{"role": "system", "content": m.READBACK_SYSTEM},
                             {"role": "user",
                              "content": f"Read J-Space workspace {ws} and tell me the final room and total seats saved there."}],
                            tools, p.JSPACE_TOOL_PATHS, p.JSPACE_URL,
                            thinking=False, cache_prompt=False, max_rounds=4, max_tokens=1024,
                            timeout=600, session=f"{tag}-readback", tag=f"{tag}-readback", sample=True)
                    ev, checks = eval_run(write_res, readback_res, ws)
                    checks["fresh_workspace_id"] = (bool(ws) and ws not in seen_ws
                                                    and checks.get("open_created_new", False))
                    if ws:
                        seen_ws.add(ws)
                    checks["cache_off_no_reuse"] = (write_res.get("max_cache_n") == 0
                                                    and readback_res.get("max_cache_n") == 0)
                    checks["cache_on_reused"] = True
                    checks["pass"] = all(checks.values())
                    rec = {"run": run_i, "tag": tag, "summary": ev, "write": write_res, "readback": readback_res}
                    runs.append(rec)
                    log.log(f"    run {run_i}: pass={checks['pass']} ws={ws} tool_calls={ev['write_tool_calls']}+"
                            f"{ev['readback_tool_calls']} rounds={ev['write_model_rounds']}+{ev['readback_model_rounds']} "
                            f"elapsed={ev['write_elapsed_s']}+{ev['readback_elapsed_s']}s "
                            f"peak={write_res.get('peak')} steps={len(ev['saved_steps'])} "
                            f"answer={ev['write_final']!r} readback={ev['readback_final']!r}")
                    bad = [k for k, v in checks.items() if not v and k != "pass"]
                    if bad:
                        log.log(f"      FAILED CHECKS: {bad}; write_error={write_res.get('error')} "
                                f"readback_error={readback_res.get('error')} seq={ev['write_tool_sequence']}")
                mres["runs"] = runs
                mres["after_chats"] = p.snapshot()
                snaps = [res["idle"], mres["after_loads"], mres["baseline"], mres["after_chats"]]
                peaks = [x["write"].get("peak") for x in runs] + [x["readback"].get("peak") for x in runs]
                pg, pr = collect_peaks(snaps, peaks)
                bg = (mres["after_loads"].get("gpu") or {}).get("used_mib")
                jg = (mres["baseline"].get("gpu") or {}).get("used_mib")
                br = (mres["after_loads"].get("ram") or {}).get("used_gb")
                jr = (mres["baseline"].get("ram") or {}).get("used_gb")
                mres["budget"] = {
                    "baseline_gpu_mib_after_loads": bg, "baseline_ram_gb_after_loads": br,
                    "jspace_delta_gpu_mib": (jg - bg) if None not in (bg, jg) else None,
                    "jspace_delta_ram_gb": round(jr - br, 3) if None not in (br, jr) else None,
                    "peak_gpu_mib": pg, "peak_ram_gb": pr, "gpu_mark_mib": mode["gpu_mark_mib"],
                    "gpu_margin_to_mark_mib": (mode["gpu_mark_mib"] - pg) if pg is not None else None,
                    "gpu_free_card_mib": (12288 - pg) if pg is not None else None,
                    "ram_limit_gb": 19.2, "ram_margin_gb": round(19.2 - pr, 2) if pr is not None else None,
                    "gpu_ok": pg is not None and pg <= mode["gpu_mark_mib"],
                    "ram_ok": pr is not None and pr <= 19.2,
                }
                mres["summary"] = {
                    "runs": len(runs), "passes": sum(1 for x in runs if x["summary"]["checks"]["pass"]),
                    "all_pass": all(x["summary"]["checks"]["pass"] for x in runs),
                    "direct_checks_pass": mres["direct"]["all_pass"],
                    "write_elapsed_s": [x["summary"]["write_elapsed_s"] for x in runs],
                    "readback_elapsed_s": [x["summary"]["readback_elapsed_s"] for x in runs],
                    "write_tool_calls": [x["summary"]["write_tool_calls"] for x in runs],
                    "readback_tool_calls": [x["summary"]["readback_tool_calls"] for x in runs],
                    "budget_gpu_ok": mres["budget"]["gpu_ok"], "budget_ram_ok": mres["budget"]["ram_ok"],
                }
                mres["summary"]["pass"] = bool(mres["summary"]["all_pass"] and mres["direct"]["all_pass"]
                                               and mres["budget"]["gpu_ok"] and mres["budget"]["ram_ok"])
                log.log(f"  mode {mk} summary: {json.dumps(mres['summary'])}")
                log.log(f"  mode {mk} budget: {json.dumps(mres['budget'])}")
            except Exception as e:
                mres["error"] = f"{type(e).__name__}: {e}"
                log.log(f"  MODE {mk} ERROR: {mres['error']}")
                import traceback
                log.log(traceback.format_exc()[-1200:])
            finally:
                if service is not None:
                    try:
                        mres["jspace_stop"] = service.stop()
                    except Exception as e:
                        mres["jspace_stop_error"] = str(e)
                time.sleep(0.3)
                res["modes"].append(mres)

        res["after_all"] = p.snapshot()
        res["summary"] = {
            "modes": {x["key"]: bool((x.get("summary") or {}).get("pass")) for x in res["modes"]},
            "runs": sum(len(x.get("runs") or []) for x in res["modes"]),
            "passes": sum((x.get("summary") or {}).get("passes", 0) for x in res["modes"]),
        }
        res["summary"]["unique_workspaces"] = len(seen_ws)
        res["summary"]["all_workspaces_unique"] = len(seen_ws) == res["summary"]["runs"]
        res["summary"]["all_pass"] = (all(res["summary"]["modes"].values()) and len(res["summary"]["modes"]) == 3
                                       and res["summary"]["all_workspaces_unique"])
        log.log("summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("MODES ERROR: " + res["error"])
        import traceback
        log.log(traceback.format_exc()[-1500:])
    finally:
        res["cleanup"] = p.stop_everything(None, None)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        res["jspace_after"] = jspace_files()
        res["jspace_files_added"] = res["jspace_after"]["count"] - res.get("jspace_before", {}).get("count", 0)
        res["live_db_after"] = hash_file(LIVE_DB)
        res["live_db_unchanged"] = (res["live_db_after"] or {}).get("sha256") == (res.get("live_db_before") or {}).get("sha256")
        res["live_graph_after"] = hash_file(LIVE_GRAPH)
        res["live_graph_unchanged"] = (res["live_graph_after"] or {}).get("sha256") == (res.get("live_graph_before") or {}).get("sha256")
        res["finished"] = p.now()
        log.log(f"jspace files added={res['jspace_files_added']}; live memory DB unchanged={res['live_db_unchanged']}; "
                f"live graph DB unchanged={res['live_graph_unchanged']}; "
                f"cleanup={json.dumps((res.get('cleanup') or {}).get('final'))}")
        log.log(f"=== Phase 9 Part 2B J-Space modes done {p.now()} ===")
        p.write_json(p.LOGS / f"{prefix}.json", res)
        log.close()


SECTIONS = {"matrix": section_matrix, "modes": section_modes}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("section", choices=sorted(SECTIONS))
    ap.add_argument("--prefix", default=None, help="Output prefix under logs/ (default: phase9-jspace-<section>)")
    args = ap.parse_args()
    SECTIONS[args.section](args.prefix or f"phase9-jspace-{args.section}")


if __name__ == "__main__":
    main()
