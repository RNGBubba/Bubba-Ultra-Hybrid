#!/usr/bin/env python3
"""Phase 7 mode budget checks: graph + J-Space + memory search beside Modes A-D.

For each mode: load the mode through llama-swap, measure baseline, start the
graph service on 127.0.0.1:8088, run 3 direct graph Graph RAG cycles, start
J-Space on 127.0.0.1:8087, run 3 direct J-Space cycles, then start the memory
service on a temporary copy of memory.db and run one search with the pair while
graph and J-Space stay live. Samples VRAM/RAM and checks the limits.

Modes:
  A = bubba-4b + bubba-slot
  B = bubba-9b + bubba-4b-coding
  C = bubba-9b-long
  D = bubba-4b-256k + bubba-slot-256k

Evidence: logs/phase7-modes.txt/.json.
"""
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase7_common as p

OUT_TXT = p.LOGS / "phase7-modes.txt"
OUT_JSON = p.LOGS / "phase7-modes.json"
TMP_DIR = p.ROOT / "memory/_phase7_modes"
TMP_DB = TMP_DIR / "memory.db"
TMP_CFG = p.LOGS / "phase7-modes-memory-config.json"
EXPECTED_PATH = "Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9"

MODES = [
    {"key": "A", "name": "Mode A (4B 32k MTP + 0.8B slot)",
     "loads": [("bubba-4b", 8081), ("bubba-slot", 8082)], "gpu_mark_mib": 11250},
    {"key": "B", "name": "Mode B (Ornith 32k MTP + 4B plain)",
     "loads": [("bubba-9b", 8083), ("bubba-4b-coding", 8081)], "gpu_mark_mib": 11250},
    {"key": "C", "name": "Mode C (Ornith 262k)",
     "loads": [("bubba-9b-long", 8083)], "gpu_mark_mib": 12288},
    {"key": "D", "name": "Mode D (4B 256k + 0.8B slot router)",
     "loads": [("bubba-4b-256k", 8081), ("bubba-slot-256k", 8082)], "gpu_mark_mib": 11250},
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    log = p.Tee(OUT_TXT)
    res = {"started": p.now(), "modes": []}
    swap = None
    live_db = p.ROOT / "memory/memory.db"
    try:
        res["live_db_before"] = {"bytes": live_db.stat().st_size, "sha256": sha256(live_db)}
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
        res["idle"] = p.snapshot()
        log.log(f"=== Phase 7 graph + J-Space mode budget checks started {p.now()} ===")
        log.log(f"temp memory copy: {TMP_DB} bytes={TMP_DB.stat().st_size}; live DB will not change")
        swap = p.c.Swap(p.LOGS / "phase7-swap-modes.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        for mode in MODES:
            mk = mode["key"]
            mres = {"key": mk, "name": mode["name"], "gpu_mark_mib": mode["gpu_mark_mib"]}
            graph = jspace = memory = None
            log.log(f"--- {mode['name']} ---")
            try:
                loads = []
                for model, port in mode["loads"]:
                    r = p.c.timed_load(model, port, max_tokens=4, prompt="Reply with OK.", timeout=420)
                    loads.append({"model": model, "load_to_ready_s": r.get("load_to_ready_s"),
                                  "status": r.get("status"), "reply": r.get("reply"),
                                  "running": r.get("running")})
                    log.log(f"  load {model}: ready={r.get('load_to_ready_s')}s status={r.get('status')} "
                            f"running={r.get('running')}")
                mres["loads"] = loads
                mres["baseline"] = p.snapshot()
                log.log(f"  baseline (no add-ons): gpu={mres['baseline']['gpu']} ram={mres['baseline']['ram']} "
                        f"running={mres['baseline']['running']}")

                graph = p.graph_service(f"phase7-mode-{mk}-graph.stdout.log")
                mres["graph_start"] = graph.start()
                mres["after_graph_start"] = p.snapshot()
                log.log(f"  graph start: {mres['graph_start']['start_s']}s "
                        f"gpu={mres['after_graph_start']['gpu']} ram={mres['after_graph_start']['ram']}")

                gcycles = []
                for i in range(1, 4):
                    r = p.svc_call(p.SERVICE_URL, "/tools/graph_search",
                                   {"query": "Where is the collection that the Orchid Room keeps?", "hops": 2},
                                   timeout=30, sample=True, interval=0.1)
                    rr = r["response"] or {}
                    best = (rr.get("best_path") or {}).get("display")
                    cyc = {"run": i, "status": r["status"], "elapsed_s": r["elapsed_s"],
                           "best_path": best, "path_ok": best == EXPECTED_PATH,
                           "notes": [(n.get("title"), n.get("distance")) for n in (rr.get("notes") or [])],
                           "peak": r.get("peak")}
                    gcycles.append(cyc)
                    log.log(f"    graph cycle {i}: status={cyc['status']} elapsed={cyc['elapsed_s']}s "
                            f"path_ok={cyc['path_ok']} peak={cyc['peak']}")
                mres["graph_cycles"] = gcycles
                mres["after_graph_cycles"] = p.snapshot()

                jspace = p.jspace_service(f"phase7-mode-{mk}-jspace.stdout.log")
                mres["jspace_start"] = jspace.start()
                mres["after_jspace_start"] = p.snapshot()
                log.log(f"  J-Space start: {mres['jspace_start']['start_s']}s "
                        f"gpu={mres['after_jspace_start']['gpu']} ram={mres['after_jspace_start']['ram']}")

                jcycles = []
                for i in range(1, 4):
                    smp = p.Sampler()
                    smp.start()
                    t0 = time.perf_counter()
                    o = p.http_request("POST", p.JSPACE_URL + "/tools/jspace_open",
                                       {"task": f"Mode {mk} Phase 7 budget cycle {i}: plan a short task."}, timeout=30)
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
                    jcycles.append(cyc)
                    log.log(f"    J-Space cycle {i}: statuses={cyc['statuses']} steps={cyc['steps']} "
                            f"elapsed={cyc['elapsed_s']}s")
                mres["jspace_cycles"] = jcycles
                mres["after_jspace_cycles"] = p.snapshot()

                memory = p.memory_service(TMP_CFG, f"phase7-mode-{mk}-memory.stdout.log")
                mres["memory_start"] = memory.start()
                search = p.svc_call(p.MEMORY_URL, "/tools/memory_search",
                                    {"query": "What is the launch code?", "k": 3,
                                     "session": f"phase7-mode-{mk}"}, timeout=240, sample=True, interval=0.25)
                sr = search.get("response") or {}
                top = [(x.get("rank"), x.get("fact_id"), x.get("text"), x.get("rerank_score"))
                       for x in (sr.get("results") or [])]
                mres["memory_search"] = {
                    "status": search["status"], "elapsed_s": search["elapsed_s"], "ok": sr.get("ok"),
                    "device": (sr.get("policy") or {}).get("device"),
                    "keep_both": (sr.get("policy") or {}).get("keep_both"),
                    "ephemeral": (sr.get("policy") or {}).get("ephemeral"),
                    "loaded_phases": sr.get("loaded_phases"),
                    "after_request_unloaded": sr.get("after_request_unloaded"),
                    "timings_ms": sr.get("timings_ms"), "peak": search.get("peak"),
                    "top": top, "top1_hit": bool(top and "cedar-42" in ((top[0][2] or "").lower())),
                }
                log.log(f"  memory search beside graph + J-Space + Mode {mk}: status={search['status']} "
                        f"elapsed={search['elapsed_s']}s device={mres['memory_search']['device']} "
                        f"ephemeral={mres['memory_search']['ephemeral']} "
                        f"unloaded_after={mres['memory_search']['after_request_unloaded']} "
                        f"timings={mres['memory_search']['timings_ms']} "
                        f"peak={search.get('peak')} top1={mres['memory_search']['top1_hit']}")
                mres["after_memory_search"] = p.snapshot()
                mres["memory_stop"] = memory.stop()
                memory = None
                time.sleep(0.3)
                mres["after_memory_stop"] = p.snapshot()

                gv, rv = [], []
                for key in ("baseline", "after_graph_start", "after_graph_cycles", "after_jspace_start",
                            "after_jspace_cycles", "after_memory_search", "after_memory_stop"):
                    g = mres[key]["gpu"].get("used_mib")
                    r = mres[key]["ram"].get("used_gb")
                    if g is not None:
                        gv.append(g)
                    if r is not None:
                        rv.append(r)
                for c in gcycles + jcycles:
                    pk = c.get("peak") or {}
                    if pk.get("gpu_max_mib") is not None:
                        gv.append(pk["gpu_max_mib"])
                    if pk.get("ram_max_gb") is not None:
                        rv.append(pk["ram_max_gb"])
                pk = mres["memory_search"].get("peak") or {}
                if pk.get("gpu_max_mib") is not None:
                    gv.append(pk["gpu_max_mib"])
                if pk.get("ram_max_gb") is not None:
                    rv.append(pk["ram_max_gb"])
                peak_gpu, peak_ram = max(gv), max(rv)
                bg, br = mres["baseline"]["gpu"].get("used_mib"), mres["baseline"]["ram"].get("used_gb")
                ag, ar = mres["after_graph_start"]["gpu"].get("used_mib"), mres["after_graph_start"]["ram"].get("used_gb")
                jg, jr = mres["after_jspace_start"]["gpu"].get("used_mib"), mres["after_jspace_start"]["ram"].get("used_gb")
                mres["budget"] = {
                    "baseline_gpu_mib": bg, "baseline_ram_gb": br,
                    "graph_delta_gpu_mib": (ag - bg) if None not in (bg, ag) else None,
                    "graph_delta_ram_gb": round(ar - br, 3) if None not in (br, ar) else None,
                    "jspace_delta_gpu_mib": (jg - ag) if None not in (ag, jg) else None,
                    "jspace_delta_ram_gb": round(jr - ar, 3) if None not in (ar, jr) else None,
                    "peak_gpu_mib": peak_gpu, "peak_ram_gb": peak_ram,
                    "gpu_mark_mib": mode["gpu_mark_mib"],
                    "gpu_margin_to_mark_mib": mode["gpu_mark_mib"] - peak_gpu,
                    "gpu_free_card_mib": 12288 - peak_gpu,
                    "ram_limit_gb": 19.2,
                    "ram_margin_gb": round(19.2 - peak_ram, 2),
                    "graph_cycles_ok": all(c["status"] == 200 and c["path_ok"] for c in gcycles),
                    "jspace_cycles_ok": all(c["statuses"] == [200, 200, 200, 200] and c["steps"] == 2 for c in jcycles),
                    "memory_search_top1": mres["memory_search"]["top1_hit"],
                }
                mres["budget"]["gpu_ok"] = peak_gpu <= mode["gpu_mark_mib"]
                mres["budget"]["ram_ok"] = peak_ram <= 19.2
                mres["budget"]["all_pass"] = bool(mres["budget"]["graph_cycles_ok"]
                                                  and mres["budget"]["jspace_cycles_ok"]
                                                  and mres["budget"]["memory_search_top1"]
                                                  and mres["budget"]["gpu_ok"] and mres["budget"]["ram_ok"])
                log.log(f"  budget: {json.dumps(mres['budget'])}")
            except Exception as e:
                mres["error"] = f"{type(e).__name__}: {e}"
                log.log(f"  MODE {mk} ERROR: {mres['error']}")
            finally:
                if memory is not None:
                    try:
                        mres["memory_stop"] = memory.stop()
                    except Exception as e:
                        mres["memory_stop_error"] = str(e)
                for name, svc in (("graph_stop", graph), ("jspace_stop", jspace)):
                    if svc is not None:
                        try:
                            mres[name] = svc.stop()
                        except Exception as e:
                            mres[name + "_error"] = str(e)
                time.sleep(0.3)
                res["modes"].append(mres)
        res["summary"] = {
            "modes": {m["key"]: bool((m.get("budget") or {}).get("all_pass")) for m in res["modes"]},
            "all_pass": all(bool((m.get("budget") or {}).get("all_pass")) for m in res["modes"]),
        }
        log.log("summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("MODES ERROR: " + res["error"])
    finally:
        res["cleanup"] = p.stop_everything(None, None, memory_shutdown=True)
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
        res["live_db_after"] = {"bytes": live_db.stat().st_size, "sha256": sha256(live_db)}
        res["live_db_unchanged"] = res["live_db_after"]["sha256"] == res["live_db_before"]["sha256"]
        res["temp_removed"] = not TMP_DIR.exists() and not TMP_CFG.exists()
        res["finished"] = p.now()
        log.log(f"live DB unchanged: {res['live_db_unchanged']}; temp removed: {res['temp_removed']}")
        log.log("cleanup: " + json.dumps((res.get("cleanup") or {}).get("final")))
        log.log(f"=== Phase 7 graph + J-Space mode budget checks done {p.now()} ===")
        p.write_json(OUT_JSON, res)
        log.close()


if __name__ == "__main__":
    main()
