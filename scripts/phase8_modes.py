#!/usr/bin/env python3
"""Phase 8 mode budget checks: website live beside Modes A-D with graph,
J-Space and one memory search.

For each mode: load the mode through llama-swap, measure baseline, start graph
(8088), J-Space (8087) and the memory service on a temporary copy of memory.db
(8084), start the website (8089), measure the website delta, run 3 page/API
cycles (index page, /api/status?fresh=1, /api/graph), then run one one-shot
memory search (budget probe) with the website live. Samples VRAM/RAM and checks
the limits. Evidence: logs/phase8-modes.txt/.json.
"""
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase8_common as p

OUT_TXT = p.LOGS / "phase8-modes.txt"
OUT_JSON = p.LOGS / "phase8-modes.json"
TMP_DIR = p.ROOT / "memory/_phase8_modes"
TMP_DB = TMP_DIR / "memory.db"
TMP_CFG = p.LOGS / "phase8-modes-memory-config.json"

MODES = [
    {"key": "A", "name": "Mode A (4B 32k MTP + 0.8B slot)",
     "loads": [("bubba-4b", 8081), ("bubba-slot", 8082)], "gpu_mark_mib": 11250,
     "expect_running": ["bubba-4b", "bubba-slot"]},
    {"key": "B", "name": "Mode B (Ornith 32k MTP + 4B plain)",
     "loads": [("bubba-9b", 8083), ("bubba-4b-coding", 8081)], "gpu_mark_mib": 11250,
     "expect_running": ["bubba-9b", "bubba-4b-coding"]},
    {"key": "C", "name": "Mode C (Ornith 262k)",
     "loads": [("bubba-9b-long", 8083)], "gpu_mark_mib": 12288,
     "expect_running": ["bubba-9b-long"]},
    {"key": "D", "name": "Mode D (4B 256k + 0.8B slot router)",
     "loads": [("bubba-4b-256k", 8081), ("bubba-slot-256k", 8082)], "gpu_mark_mib": 11250,
     "expect_running": ["bubba-4b-256k", "bubba-slot-256k"]},
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def delta(before, after):
    bg, ag = before["gpu"].get("used_mib"), after["gpu"].get("used_mib")
    br, ar = before["ram"].get("used_gb"), after["ram"].get("used_gb")
    return {"gpu_mib": (ag - bg) if None not in (bg, ag) else None,
            "ram_gb": round(ar - br, 3) if None not in (br, ar) else None}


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
        cfg = json.loads(p.CONFIGS.joinpath("memory.json").read_text(encoding="utf-8"))
        cfg["service"]["data_dir"] = str(TMP_DIR).replace("/", "\\")
        cfg["service"]["database"] = str(TMP_DB).replace("/", "\\")
        cfg["service"]["port"] = 8084
        TMP_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        res["idle"] = p.snapshot()
        log.log(f"=== Phase 8 website mode budget checks started {p.now()} ===")
        log.log(f"temp memory copy: {TMP_DB} bytes={TMP_DB.stat().st_size}; live DB will not change")
        swap = p.c.Swap(p.LOGS / "phase8-swap-modes.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        for mode in MODES:
            mk = mode["key"]
            mres = {"key": mk, "name": mode["name"], "gpu_mark_mib": mode["gpu_mark_mib"]}
            graph = jspace = memory = website = None
            smp = None
            log.log(f"--- {mode['name']} ---")
            try:
                loads = []
                for model, port in mode["loads"]:
                    r = p.c.timed_load(model, port, max_tokens=4, prompt="Reply with OK.", timeout=420)
                    loads.append({"model": model, "load_to_ready_s": r.get("load_to_ready_s"),
                                  "status": r.get("status"), "running": r.get("running")})
                    log.log(f"  load {model}: ready={r.get('load_to_ready_s')}s status={r.get('status')} "
                            f"running={r.get('running')}")
                mres["loads"] = loads
                mres["baseline"] = p.snapshot()
                log.log(f"  baseline: gpu={mres['baseline']['gpu']} ram={mres['baseline']['ram']} "
                        f"running={mres['baseline']['running']}")

                graph = p.graph_service(f"phase8-mode-{mk}-graph.stdout.log")
                mres["graph_start"] = graph.start()
                jspace = p.jspace_service(f"phase8-mode-{mk}-jspace.stdout.log")
                mres["jspace_start"] = jspace.start()
                memory = p.memory_service(TMP_CFG, f"phase8-mode-{mk}-memory.stdout.log")
                mres["memory_start"] = memory.start()
                mres["before_website"] = p.snapshot()
                log.log(f"  services: graph={mres['graph_start']['start_s']}s "
                        f"jspace={mres['jspace_start']['start_s']}s memory={mres['memory_start']['start_s']}s "
                        f"gpu={mres['before_website']['gpu']} ram={mres['before_website']['ram']}")

                mres["gpu_apps_before_website"] = p.gpu_compute_apps()
                website = p.website_service(f"phase8-mode-{mk}-website.stdout.log")
                mres["website_start"] = website.start()
                mres["after_website_start"] = p.snapshot()
                mres["gpu_apps_after_website"] = p.gpu_compute_apps()
                mres["python_in_gpu_apps"] = p.python_gpu_apps(mres["gpu_apps_after_website"])
                mres["website_delta"] = delta(mres["before_website"], mres["after_website_start"])
                log.log(f"  website start: {mres['website_start']['start_s']}s delta={json.dumps(mres['website_delta'])} "
                        f"python_in_gpu_apps={len(mres['python_in_gpu_apps'])}")

                cycles = []
                smp = p.Sampler(0.2)
                smp.start()
                for i in range(1, 4):
                    t0 = time.perf_counter()
                    page = p.get_json(p.SERVICE_URL + "/", timeout=10)
                    st = p.get_json(p.SERVICE_URL + "/api/status?fresh=1", timeout=20)
                    ga = p.get_json(p.SERVICE_URL + "/api/graph", timeout=10)
                    sb = st["body"] or {}
                    swap_s = sb.get("llama_swap") or {}
                    svcs = sb.get("services") or {}
                    running = swap_s.get("running_ids") or []
                    gbody = ga["body"] or {}
                    page_body = page["body"] if isinstance(page["body"], str) else ""
                    cyc = {
                        "run": i, "elapsed_s": round(time.perf_counter() - t0, 3),
                        "page_status": page["status"], "page_has_title": "BubbaAI" in page_body,
                        "status_status": st["status"], "swap_online": swap_s.get("online"),
                        "model_count": len(swap_s.get("models") or []),
                        "running": running,
                        "expected_running_ok": set(mode["expect_running"]).issubset(set(running)),
                        "services_online": {k: (v or {}).get("online") for k, v in svcs.items()},
                        "graph_status": ga["status"],
                        "graph_path": ((gbody.get("two_hop_path") or {}).get("display")),
                        "graph_path_ok": (gbody.get("two_hop_path") or {}).get("display") == p.EXPECTED_GRAPH_PATH,
                        "gpu_mib": (sb.get("system") or {}).get("gpu", {}).get("used_mib"),
                        "ram_gb": (sb.get("system") or {}).get("ram", {}).get("used_gb"),
                    }
                    cycles.append(cyc)
                    log.log(f"    website cycle {i}: status={st['status']} elapsed={cyc['elapsed_s']}s "
                            f"running={running} services={cyc['services_online']} path_ok={cyc['graph_path_ok']} "
                            f"gpu={cyc['gpu_mib']} ram={cyc['ram_gb']}")
                smp.stop()
                mres["cycles"] = cycles
                mres["cycle_peak"] = smp.summary()
                mres["after_cycles"] = p.snapshot()
                log.log(f"  cycles peak: {json.dumps(mres['cycle_peak'])}")

                search = p.svc_call(p.MEMORY_URL, "/tools/memory_search",
                                    {"query": "What is the launch code?", "k": 3,
                                     "session": f"phase8-mode-{mk}"}, timeout=240, sample=True, interval=0.25)
                sr = search.get("response") or {}
                top = [(x.get("rank"), x.get("fact_id"), x.get("text"), x.get("rerank_score"))
                       for x in (sr.get("results") or [])]
                mres["memory_search"] = {
                    "status": search["status"], "elapsed_s": search["elapsed_s"], "ok": sr.get("ok"),
                    "device": (sr.get("policy") or {}).get("device"),
                    "keep_both": (sr.get("policy") or {}).get("keep_both"),
                    "ephemeral": (sr.get("policy") or {}).get("ephemeral"),
                    "after_request_unloaded": sr.get("after_request_unloaded"),
                    "timings_ms": sr.get("timings_ms"), "peak": search.get("peak"),
                    "top": top, "top1_hit": bool(top and "cedar-42" in ((top[0][2] or "").lower())),
                }
                log.log(f"  memory search with website live: status={search['status']} "
                        f"elapsed={search['elapsed_s']}s device={mres['memory_search']['device']} "
                        f"unloaded_after={mres['memory_search']['after_request_unloaded']} "
                        f"timings={mres['memory_search']['timings_ms']} peak={search.get('peak')} "
                        f"top1={mres['memory_search']['top1_hit']}")
                mres["after_memory_search"] = p.snapshot()
                mres["memory_stop"] = memory.stop()
                memory = None
                time.sleep(0.25)
                mres["after_memory_stop"] = p.snapshot()
                mres["website_stop"] = website.stop()
                website = None
                mres["graph_stop"] = graph.stop()
                graph = None
                mres["jspace_stop"] = jspace.stop()
                jspace = None
                time.sleep(0.25)

                gv, rv = [], []
                for key in ("baseline", "before_website", "after_website_start", "after_cycles",
                            "after_memory_search", "after_memory_stop"):
                    g = mres[key]["gpu"].get("used_mib")
                    r = mres[key]["ram"].get("used_gb")
                    if g is not None:
                        gv.append(g)
                    if r is not None:
                        rv.append(r)
                for pk in (mres.get("cycle_peak") or {}, mres["memory_search"].get("peak") or {}):
                    if pk.get("gpu_max_mib") is not None:
                        gv.append(pk["gpu_max_mib"])
                    if pk.get("ram_max_gb") is not None:
                        rv.append(pk["ram_max_gb"])
                peak_gpu, peak_ram = max(gv), max(rv)
                cycles_ok = all(c["page_status"] == 200 and c["page_has_title"] and c["status_status"] == 200
                                and c["swap_online"] is True and c["model_count"] == 7
                                and c["expected_running_ok"] and c["services_online"] == {
                                    "memory": True, "jspace": True, "graph": True}
                                and c["graph_status"] == 200 and c["graph_path_ok"] for c in cycles)
                mres["budget"] = {
                    "baseline_gpu_mib": mres["baseline"]["gpu"].get("used_mib"),
                    "baseline_ram_gb": mres["baseline"]["ram"].get("used_gb"),
                    "website_delta": mres["website_delta"],
                    "website_delta_note": "whole-GPU readings drift with desktop apps; the website is Python-only and no python.exe appears in GPU compute apps",
                    "website_python_in_gpu_apps": len(mres["python_in_gpu_apps"]),
                    "website_gpu_apps_before": len(mres["gpu_apps_before_website"]),
                    "website_gpu_apps_after": len(mres["gpu_apps_after_website"]),
                    "peak_gpu_mib": peak_gpu, "peak_ram_gb": peak_ram,
                    "gpu_mark_mib": mode["gpu_mark_mib"],
                    "gpu_margin_to_mark_mib": mode["gpu_mark_mib"] - peak_gpu,
                    "gpu_free_card_mib": 12288 - peak_gpu,
                    "ram_limit_gb": 19.2, "ram_margin_gb": round(19.2 - peak_ram, 2),
                    "website_cycles_ok": cycles_ok,
                    "memory_search_top1": mres["memory_search"]["top1_hit"],
                }
                mres["budget"]["gpu_ok"] = peak_gpu <= mode["gpu_mark_mib"]
                mres["budget"]["ram_ok"] = peak_ram <= 19.2
                # Whole-GPU readings drift with desktop apps (seen -45 to +81 MiB). The website is
                # Python-only and starts no CUDA/llama child: check its RAM cost and that no
                # python.exe process appears in the GPU compute app list.
                mres["budget"]["website_light"] = ((mres["website_delta"]["ram_gb"] or 0) <= 0.2
                                                   and not mres["python_in_gpu_apps"])
                mres["budget"]["all_pass"] = bool(cycles_ok and mres["budget"]["memory_search_top1"]
                                                  and mres["budget"]["gpu_ok"] and mres["budget"]["ram_ok"]
                                                  and mres["budget"]["website_light"])
                log.log("  budget: " + json.dumps(mres["budget"]))
            except Exception as e:
                mres["error"] = f"{type(e).__name__}: {e}"
                log.log(f"  MODE {mk} ERROR: {mres['error']}")
            finally:
                if smp is not None and smp.is_alive():
                    try:
                        smp.stop()
                    except Exception:
                        pass
                for name, svc in (("website_stop", website), ("memory_stop", memory),
                                  ("graph_stop", graph), ("jspace_stop", jspace)):
                    if svc is not None:
                        try:
                            mres[name] = svc.stop()
                        except Exception as e:
                            mres[name + "_error"] = str(e)
                time.sleep(0.25)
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
        res["cleanup"] = p.stop_everything(None, None, None, memory_shutdown=True)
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
        log.log(f"=== Phase 8 website mode budget checks done {res['finished']} ===")
        p.write_json(OUT_JSON, res)
        log.close()


if __name__ == "__main__":
    main()
