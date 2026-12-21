#!/usr/bin/env python3
"""Phase 7 regression: memory recall and J-Space still pass with graph live.

- Graph service runs on 127.0.0.1:8088 with the real graph database from config/paths.json.
- J-Space service runs on 127.0.0.1:8087 with the real config/data.
- Memory service runs on 127.0.0.1:8084 against a TEMPORARY copy of memory.db
  under memory/_phase7_recall (removed after); the live DB is hashed before/after.
- llama-swap runs Mode A (bubba-4b + bubba-slot).
Direct graph cycles, direct J-Space cycles, one real 4B J-Space task with a fresh
read-back, 6 recall queries x 3 runs, one 4B memory tool turn.
Evidence: logs/phase7-recall.txt/.json.
"""
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase7_common as p

OUT_TXT = p.LOGS / "phase7-recall.txt"
OUT_JSON = p.LOGS / "phase7-recall.json"
TMP_DIR = p.ROOT / "memory/_phase7_recall"
TMP_DB = TMP_DIR / "memory.db"
TMP_CFG = p.LOGS / "phase7-recall-memory-config.json"

RECALL_QUERIES = [
    ("q1", "What is the launch code?", "cedar-42"),
    ("q2", "Where does mrbubba keep the lab key?", "blue drawer"),
    ("q3", "When does the backup generator start?", "Sunday"),
    ("q4", "Which port does Project Nightingale use?", "8443"),
    ("q5", "Which GPU is stored in the server rack?", "RTX 3060"),
    ("q6", "What does the RTX 3060 connect to?", "monitoring station"),
]
MEM_SYSTEM = (
    "You are Bubba, a helpful assistant with long-term memory tools. "
    "When the user asks about something saved before, call memory_search first "
    "and answer from the tool result. Answer in one short sentence."
)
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


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    log = p.Tee(OUT_TXT)
    res = {"started": p.now()}
    swap = graph = jspace = memory = None
    live_db = p.ROOT / "memory/memory.db"
    try:
        res["live_db_before"] = {"path": str(live_db), "bytes": live_db.stat().st_size,
                                 "sha256": sha256(live_db)}
        p.c.kill_all()
        time.sleep(1.0)
        if TMP_DIR.exists():
            shutil.rmtree(TMP_DIR)
        TMP_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(live_db, TMP_DB)
        cfg = json.loads(p.MEMORY_JSON.read_text(encoding="utf-8"))
        cfg["service"]["data_dir"] = str(TMP_DIR).replace("/", "\\")
        cfg["service"]["database"] = str(TMP_DB).replace("/", "\\")
        cfg["service"]["port"] = 8084
        TMP_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        res["temp_memory"] = {"db": str(TMP_DB), "db_bytes": TMP_DB.stat().st_size,
                              "sha256": sha256(TMP_DB), "config": str(TMP_CFG)}
        res["idle"] = p.snapshot()
        log.log(f"=== Phase 7 recall + J-Space regression with graph live started {p.now()} ===")
        log.log(f"live DB sha256 before: {res['live_db_before']['sha256']} bytes={res['live_db_before']['bytes']}")

        swap = p.c.Swap(p.LOGS / "phase7-swap-recall.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = p.c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = p.c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a_baseline"] = p.snapshot()
        log.log(f"Mode A baseline: gpu={res['mode_a_baseline']['gpu']} ram={res['mode_a_baseline']['ram']} "
                f"running={res['mode_a_baseline']['running']}")

        graph = p.graph_service("phase7-recall-graph.stdout.log")
        res["graph_start"] = graph.start()
        res["after_graph_start"] = p.snapshot()
        log.log(f"graph start: {res['graph_start']['start_s']}s gpu={res['after_graph_start']['gpu']} "
                f"ram={res['after_graph_start']['ram']}")

        graph_cycles = []
        for i in range(1, 4):
            r = p.svc_call(p.SERVICE_URL, "/tools/graph_search",
                           {"query": "Where is the collection that the Orchid Room keeps?", "hops": 2},
                           timeout=30, sample=True, interval=0.1)
            rr = r["response"] or {}
            best = (rr.get("best_path") or {}).get("display")
            cyc = {"run": i, "status": r["status"], "elapsed_s": r["elapsed_s"],
                   "best_path": best, "notes": [(n.get("title"), n.get("distance")) for n in (rr.get("notes") or [])],
                   "peak": r.get("peak")}
            graph_cycles.append(cyc)
            log.log(f"  graph cycle {i}: status={cyc['status']} elapsed={cyc['elapsed_s']}s "
                    f"best_path={best!r} notes={cyc['notes']}")
        res["graph_cycles"] = graph_cycles
        res["after_graph_cycles"] = p.snapshot()

        jspace = p.jspace_service("phase7-recall-jspace.stdout.log")
        res["jspace_start"] = jspace.start()
        res["after_jspace_start"] = p.snapshot()
        log.log(f"J-Space start: {res['jspace_start']['start_s']}s gpu={res['after_jspace_start']['gpu']} "
                f"ram={res['after_jspace_start']['ram']}")

        js_cycles = []
        for i in range(1, 4):
            smp = p.Sampler()
            smp.start()
            t0 = time.perf_counter()
            o = p.http_request("POST", p.JSPACE_URL + "/tools/jspace_open",
                               {"task": f"Phase 7 recall check cycle {i}: plan a short task."}, timeout=30)
            ws = (o[1] or {}).get("workspace") if isinstance(o[1], dict) else None
            w1 = p.http_request("POST", p.JSPACE_URL + "/tools/jspace_write_step",
                                {"workspace": ws, "text": "Step 1: list the goal."}, timeout=30)
            w2 = p.http_request("POST", p.JSPACE_URL + "/tools/jspace_write_step",
                                {"workspace": ws, "text": "Step 2: write the answer."}, timeout=30)
            rd = p.http_request("POST", p.JSPACE_URL + "/tools/jspace_read", {"workspace": ws}, timeout=30)
            smp.stop()
            cyc = {"run": i, "workspace": ws, "statuses": [o[0], w1[0], w2[0], rd[0]],
                   "elapsed_s": round(time.perf_counter() - t0, 3),
                   "steps": (rd[1] or {}).get("step_count") if isinstance(rd[1], dict) else None,
                   "peak": smp.summary()}
            js_cycles.append(cyc)
            log.log(f"  J-Space cycle {i}: statuses={cyc['statuses']} steps={cyc['steps']} "
                    f"elapsed={cyc['elapsed_s']}s")
        res["jspace_cycles"] = js_cycles
        res["after_jspace_cycles"] = p.snapshot()

        # Real 4B J-Space task with fresh read-back, graph live beside it.
        js_tools = p.get_tools(p.JSPACE_URL)
        res["jspace_tools"] = [t["function"]["name"] for t in js_tools]
        write_res = p.run_tool_chat(
            "bubba-4b",
            [{"role": "system", "content": JSPACE_SYSTEM}, {"role": "user", "content": JSPACE_TASK}],
            js_tools, p.JSPACE_TOOL_PATHS, p.JSPACE_URL,
            thinking=False, cache_prompt=True, max_rounds=10, max_tokens=1024, timeout=600,
            session="p7-recall-jspace", tag="p7-recall-jspace-write", sample=True)
        ev = write_res.get("events") or []
        opens = [e for e in ev if e.get("tool") == "jspace_open" and e.get("http_status") == 200]
        writes = [e for e in ev if e.get("tool") == "jspace_write_step" and e.get("http_status") == 200]
        reads = [e for e in ev if e.get("tool") == "jspace_read" and e.get("http_status") == 200]
        ws = (opens[0].get("response") or {}).get("workspace") if opens else None
        ws_file = p.JSPACE_DIR / f"{ws}.json" if ws else None
        saved = json.loads(ws_file.read_text(encoding="utf-8")) if ws_file and ws_file.exists() else None
        saved_text = json.dumps((saved or {}).get("steps") or [], ensure_ascii=False).lower()
        final_write = (write_res.get("final_content") or "").lower()
        readback_res = {"events": [], "rounds": [], "error": "no workspace opened"}
        if ws:
            readback_res = p.run_tool_chat(
                "bubba-4b",
                [{"role": "system", "content": READBACK_SYSTEM},
                 {"role": "user", "content": f"Read J-Space workspace {ws} and tell me the final room and total seats saved there."}],
                js_tools, p.JSPACE_TOOL_PATHS, p.JSPACE_URL,
                thinking=False, cache_prompt=True, max_rounds=4, max_tokens=1024, timeout=600,
                session="p7-recall-jspace-readback", tag="p7-recall-jspace-readback", sample=True)
        ev_rb = readback_res.get("events") or []
        rb_reads = [e for e in ev_rb if e.get("tool") == "jspace_read" and e.get("http_status") == 200]
        rb_final = (readback_res.get("final_content") or "").lower()
        read_ws_match = bool(rb_reads and ws and ws in str(rb_reads[0].get("arguments", {}).get("workspace", "")))
        js_checks = {
            "open_called": bool(opens),
            "write_steps_at_least_2": len(writes) >= 2 and len((saved or {}).get("steps") or []) >= 2,
            "saved_file_on_e": bool(ws_file and ws_file.exists() and str(ws_file).upper().startswith("E:")),
            "saved_has_oak": "oak" in saved_text,
            "saved_has_36": "36" in saved_text,
            "read_called_in_write": bool(reads),
            "write_answer_has_oak": "oak" in final_write,
            "write_answer_has_36": "36" in final_write,
            "readback_read_called": bool(rb_reads),
            "readback_workspace_matches": read_ws_match,
            "readback_answer_has_oak": "oak" in rb_final,
            "readback_answer_has_36": "36" in rb_final,
            "no_errors": not write_res.get("error") and not readback_res.get("error"),
        }
        js_checks["pass"] = all(js_checks.values())
        res["jspace_model_task"] = {
            "workspace": ws, "workspace_path": str(ws_file) if ws_file else None,
            "saved_steps": (saved or {}).get("steps") or [],
            "write_tool_sequence": [e.get("tool") for e in ev],
            "write_tool_calls": len(ev), "write_model_rounds": write_res.get("round_count"),
            "write_elapsed_s": write_res.get("elapsed_s"), "write_final": write_res.get("final_content"),
            "write_max_cache_n": write_res.get("max_cache_n"),
            "readback_tool_sequence": [e.get("tool") for e in ev_rb],
            "readback_tool_calls": len(ev_rb), "readback_model_rounds": readback_res.get("round_count"),
            "readback_elapsed_s": readback_res.get("elapsed_s"),
            "readback_final": readback_res.get("final_content"),
            "checks": js_checks, "peak": write_res.get("peak"),
        }
        log.log(f"4B J-Space task with graph live: pass={js_checks['pass']} ws={ws} "
                f"write_calls={len(ev)} readback_calls={len(ev_rb)} "
                f"write={write_res.get('elapsed_s')}s readback={readback_res.get('elapsed_s')}s "
                f"answer={write_res.get('final_content')!r} readback={readback_res.get('final_content')!r}")
        if not js_checks["pass"]:
            log.log(f"  failed J-Space checks: {[k for k, v in js_checks.items() if not v and k != 'pass']}")
        res["after_jspace_model_task"] = p.snapshot()

        memory = p.memory_service(TMP_CFG, "phase7-recall-memory.stdout.log")
        res["memory_start"] = memory.start()
        res["after_memory_service_start"] = p.snapshot()
        log.log(f"memory service start: {res['memory_start']['start_s']}s gpu={res['after_memory_service_start']['gpu']} "
                f"ram={res['after_memory_service_start']['ram']}")

        queries = []
        for qid, qtext, expect in RECALL_QUERIES:
            runs = []
            for run_i in range(1, 4):
                r = p.svc_call(p.MEMORY_URL, "/tools/memory_search",
                               {"query": qtext, "k": 3, "session": "phase7-recall"}, timeout=180,
                               sample=(run_i == 1), interval=0.25)
                rr = r.get("response") or {}
                top = [(x.get("rank"), x.get("fact_id"), x.get("text"), x.get("rerank_score"))
                       for x in (rr.get("results") or [])]
                top_texts = [x[2] or "" for x in top]
                top1 = top_texts[0] if top_texts else ""
                one = {"run": run_i, "status": r["status"], "elapsed_s": r["elapsed_s"],
                       "ok": rr.get("ok"), "device": (rr.get("policy") or {}).get("device"),
                       "keep_both": (rr.get("policy") or {}).get("keep_both"),
                       "ephemeral": (rr.get("policy") or {}).get("ephemeral"),
                       "timings_ms": rr.get("timings_ms"), "peak": r.get("peak"), "top": top,
                       "top1_hit": expect.lower() in top1.lower(),
                       "top3_hit": any(expect.lower() in (t or "").lower() for t in top_texts),
                       "expected_rank": next((x[0] for x in top if expect.lower() in (x[2] or "").lower()), None)}
                runs.append(one)
                log.log(f"  {qid} run {run_i}: status={r['status']} top1={one['top1_hit']} "
                        f"rank={one['expected_rank']} elapsed={one['elapsed_s']}s device={one['device']} "
                        f"timings={one['timings_ms']}")
            queries.append({"id": qid, "query": qtext, "expected": expect, "runs": runs,
                            "top1_hits": sum(1 for x in runs if x["top1_hit"]),
                            "top3_hits": sum(1 for x in runs if x["top3_hit"])})
        res["queries"] = queries
        res["recall_summary"] = {
            "queries": len(queries), "runs": sum(len(q["runs"]) for q in queries),
            "top1_hits": sum(q["top1_hits"] for q in queries),
            "top3_hits": sum(q["top3_hits"] for q in queries),
            "all_top1": all(q["top1_hits"] == 3 for q in queries),
            "all_top3": all(q["top3_hits"] == 3 for q in queries),
        }
        log.log("recall summary: " + json.dumps(res["recall_summary"]))
        res["after_recall"] = p.snapshot()

        mem_tools = p.get_tools(p.MEMORY_URL)
        tool_res = p.run_tool_chat(
            "bubba-4b",
            [{"role": "system", "content": MEM_SYSTEM},
             {"role": "user", "content": "What is the launch code? Search your memory and answer."}],
            mem_tools, p.MEMORY_TOOL_PATHS, p.MEMORY_URL,
            thinking=False, cache_prompt=False, max_rounds=4, max_tokens=256, timeout=300,
            session="phase7-recall-tool", tag="4b-memory-recall", sample=True)
        ev = tool_res.get("events") or []
        top_texts = []
        search_called = False
        for e in ev:
            if e.get("tool") == "memory_search":
                search_called = True
                rr = e.get("response") or {}
                top_texts.extend([x.get("text") or "" for x in (rr.get("results") or [])][:3])
        final = tool_res.get("final_content") or ""
        res["tool_4b"] = {
            "tool_calls": tool_res.get("tool_call_count"), "tool_sequence": [e.get("tool") for e in ev],
            "search_called": search_called, "tool_top_texts": top_texts, "final": final,
            "answer_has_cedar42": "cedar-42" in final.lower(),
            "elapsed_s": tool_res.get("elapsed_s"), "peak": tool_res.get("peak"),
            "rounds": tool_res.get("rounds"), "events": ev,
        }
        res["tool_4b"]["pass"] = bool(search_called and "cedar-42" in final.lower()
                                      and any("cedar-42" in t.lower() for t in top_texts))
        log.log(f"4B memory tool regression: pass={res['tool_4b']['pass']} seq={res['tool_4b']['tool_sequence']} "
                f"final={final!r} elapsed={res['tool_4b']['elapsed_s']}s peak={res['tool_4b']['peak']}")
        res["after_all"] = p.snapshot()

        st, stats, _e = p.http_request("GET", p.MEMORY_URL + "/stats", timeout=30)
        res["memory_stats_temp"] = {"status": st, "counts": (stats or {}).get("counts"),
                                    "manager_loaded": ((stats or {}).get("manager") or {}).get("loaded")}
        st, gstats, _e = p.http_request("GET", p.SERVICE_URL + "/stats", timeout=30)
        res["graph_stats"] = {"status": st, "notes": (gstats or {}).get("notes"),
                              "links": (gstats or {}).get("links"),
                              "searches": (gstats or {}).get("searches"),
                              "database_bytes": (gstats or {}).get("database_bytes"),
                              "database": (gstats or {}).get("database")}
        st, jstats, _e = p.http_request("GET", p.JSPACE_URL + "/stats", timeout=30)
        res["jspace_stats"] = {"status": st, "workspaces": (jstats or {}).get("workspaces"),
                               "total_steps": (jstats or {}).get("total_steps"),
                               "data_bytes": (jstats or {}).get("data_bytes")}

        baseline = res["mode_a_baseline"]
        after_graph = res["after_graph_start"]
        after_js = res["after_jspace_start"]
        req_graph = res["graph_cycles"][0].get("peak") or {}
        res["addon_deltas"] = {
            "baseline_gpu_mib": baseline["gpu"].get("used_mib"),
            "baseline_ram_gb": baseline["ram"].get("used_gb"),
            "graph_start_gpu_mib": after_graph["gpu"].get("used_mib"),
            "graph_start_ram_gb": after_graph["ram"].get("used_gb"),
            "graph_delta_gpu_mib": after_graph["gpu"].get("used_mib") - baseline["gpu"].get("used_mib"),
            "graph_delta_ram_gb": round(after_graph["ram"].get("used_gb") - baseline["ram"].get("used_gb"), 3),
            "graph_request_peak_gpu_mib": req_graph.get("gpu_max_mib"),
            "graph_request_peak_ram_gb": req_graph.get("ram_max_gb"),
            "jspace_delta_after_graph_gpu_mib": after_js["gpu"].get("used_mib") - after_graph["gpu"].get("used_mib"),
            "jspace_delta_after_graph_ram_gb": round(after_js["ram"].get("used_gb") - after_graph["ram"].get("used_gb"), 3),
        }

        gv, rv = [], []
        for key in ("mode_a_baseline", "after_graph_start", "after_graph_cycles", "after_jspace_start",
                    "after_jspace_cycles", "after_jspace_model_task", "after_memory_service_start",
                    "after_recall", "after_all"):
            g = res[key]["gpu"].get("used_mib")
            r = res[key]["ram"].get("used_gb")
            if g is not None:
                gv.append(g)
            if r is not None:
                rv.append(r)
        for c in graph_cycles + js_cycles:
            pk = c.get("peak") or {}
            if pk.get("gpu_max_mib") is not None:
                gv.append(pk["gpu_max_mib"])
            if pk.get("ram_max_gb") is not None:
                rv.append(pk["ram_max_gb"])
        for obj, pkey in ((res["jspace_model_task"], "peak"), (res["tool_4b"], "peak")):
            pk = obj.get(pkey) or {}
            if pk.get("gpu_max_mib") is not None:
                gv.append(pk["gpu_max_mib"])
            if pk.get("ram_max_gb") is not None:
                rv.append(pk["ram_max_gb"])
        for q in queries:
            for r in q["runs"]:
                pk = r.get("peak") or {}
                if pk.get("gpu_max_mib") is not None:
                    gv.append(pk["gpu_max_mib"])
                if pk.get("ram_max_gb") is not None:
                    rv.append(pk["ram_max_gb"])
        peak_gpu, peak_ram = max(gv), max(rv)
        res["budget"] = {
            "gpu_reference_mib": 11250, "gpu_card_mib": 12288, "ram_limit_gb": 19.2,
            "peak_gpu_mib": peak_gpu, "peak_ram_gb": peak_ram,
            "gpu_margin_to_11250_mib": 11250 - peak_gpu, "gpu_free_card_mib": 12288 - peak_gpu,
            "ram_margin_gb": round(19.2 - peak_ram, 2),
        }
        res["budget"]["gpu_ok"] = peak_gpu <= 11250
        res["budget"]["ram_ok"] = peak_ram <= 19.2
        log.log("budget: " + json.dumps(res["budget"]))
        res["summary"] = {
            "graph_cycles_ok": all(c["status"] == 200 and c["best_path"] == "Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9"
                                   for c in graph_cycles),
            "jspace_cycles_ok": all(c["statuses"] == [200, 200, 200, 200] and c["steps"] == 2 for c in js_cycles),
            "jspace_model_task_pass": res["jspace_model_task"]["checks"]["pass"],
            "recall_all_top1": res["recall_summary"]["all_top1"],
            "recall_all_top3": res["recall_summary"]["all_top3"],
            "tool_4b_pass": res["tool_4b"]["pass"],
            "budget_gpu_ok": res["budget"]["gpu_ok"], "budget_ram_ok": res["budget"]["ram_ok"],
            "live_db_unchanged": None,
        }
        res["summary"]["all_pass"] = bool(all(v for k, v in res["summary"].items()
                                              if k not in ("all_pass", "live_db_unchanged"))
                                          and res["budget"]["gpu_ok"] and res["budget"]["ram_ok"])
        log.log("summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("RECALL ERROR: " + res["error"])
    finally:
        if memory is not None:
            try:
                res["memory_stop"] = memory.stop()
            except Exception as e:
                res["memory_stop_error"] = str(e)
        res["cleanup"] = p.stop_everything(graph, jspace)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        if TMP_DIR.exists():
            shutil.rmtree(TMP_DIR, ignore_errors=True)
        if TMP_CFG.exists():
            try:
                TMP_CFG.unlink()
            except Exception:
                pass
        res["live_db_after"] = {"path": str(live_db), "bytes": live_db.stat().st_size,
                                "sha256": sha256(live_db)}
        res["live_db_unchanged"] = res["live_db_after"]["sha256"] == res["live_db_before"]["sha256"]
        if isinstance(res.get("summary"), dict):
            res["summary"]["live_db_unchanged"] = res["live_db_unchanged"]
            res["summary"]["all_pass"] = bool(res["summary"]["all_pass"] and res["live_db_unchanged"])
        res["temp_removed"] = not TMP_DIR.exists() and not TMP_CFG.exists()
        res["finished"] = p.now()
        log.log(f"live DB unchanged: {res['live_db_unchanged']} sha256={res['live_db_after']['sha256']} "
                f"temp_removed={res['temp_removed']}")
        log.log("cleanup: " + json.dumps((res.get("cleanup") or {}).get("final")))
        log.log(f"=== Phase 7 recall + J-Space regression done {p.now()} ===")
        p.write_json(OUT_JSON, res)
        log.close()


if __name__ == "__main__":
    main()
