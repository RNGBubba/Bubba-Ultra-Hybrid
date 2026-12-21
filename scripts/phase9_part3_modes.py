#!/usr/bin/env python3
"""Phase 9 Part 3 mode budget pass: Modes A, B, C and D in ONE pass on a quiet
desktop, with the website (8089), graph (8088), J-Space (8087) and memory
(8084) services live beside each mode.

For each mode: check the desktop is quiet, load the mode through llama-swap,
measure baseline, start graph (temp copy of graph.db), J-Space (real config)
and memory (temp copy of memory.db), start the website, measure the website
delta, run 3 page/API cycles, run one one-shot memory search (budget probe),
sample whole-GPU VRAM and RAM continuously across the whole mode section, and
record the real peaks. Live memory.db and graph.db are never written.
Evidence: logs/phase9-part3-modes.txt/.json.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase8_common as p

OUT_TXT = p.LOGS / "phase9-part3-modes.txt"
OUT_JSON = p.LOGS / "phase9-part3-modes.json"
TMP_MEM_DIR = p.ROOT / "memory/_phase9_part3_modes"
TMP_MEM_DB = TMP_MEM_DIR / "memory.db"
TMP_MEM_CFG = p.LOGS / "phase9-part3-modes-memory-config.json"
TMP_GRAPH_DIR = p.ROOT / "graph/_phase9_part3_modes"
TMP_GRAPH_DB = TMP_GRAPH_DIR / "graph.db"
TMP_GRAPH_CFG = p.LOGS / "phase9-part3-modes-graph-config.json"
LIVE_MEM = p.ROOT / "memory/memory.db"
LIVE_GRAPH = p.ROOT / "graph/graph.db"

MODES = [
    {"key": "A", "name": "Mode A (Bubba 4B 32k MTP + 0.8B slot)",
     "loads": [("bubba-4b", 8081), ("bubba-slot", 8082)], "gpu_mark_mib": 11250,
     "expect_running": ["bubba-4b", "bubba-slot"]},
    {"key": "B", "name": "Mode B (Ornith 32k MTP + 4B plain)",
     "loads": [("bubba-9b", 8083), ("bubba-4b-coding", 8081)], "gpu_mark_mib": 11250,
     "expect_running": ["bubba-9b", "bubba-4b-coding"]},
    {"key": "C", "name": "Mode C (Ornith 262k)",
     "loads": [("bubba-9b-long", 8083)], "gpu_mark_mib": 12288,
     "expect_running": ["bubba-9b-long"]},
    {"key": "D", "name": "Mode D (Bubba 4B 256k + 0.8B slot router)",
     "loads": [("bubba-4b-256k", 8081), ("bubba-slot-256k", 8082)], "gpu_mark_mib": 11250,
     "expect_running": ["bubba-4b-256k", "bubba-slot-256k"]},
]
GAME_RE = ["tft", "league", "riot", "valorant", "valo", "steam", "obs", "fortnite", "roblox",
           "minecraft", "gta", "cyberpunk", "warzone", "cs2", "dota", "overwatch"]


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


def desktop_info():
    """Quiet-desktop check: top RAM processes and game-like processes."""
    ps = ("$p = Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 10 "
          "ProcessName,@{n='MB';e={[math]::Round($_.WorkingSet64/1MB)}}; "
          "$p | ForEach-Object { $_.ProcessName + ':' + $_.MB }")
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, timeout=30)
        top = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()]
    except Exception as e:
        top = [f"error: {e}"]
    try:
        r2 = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                             "Get-Process | ForEach-Object { $_.ProcessName + ':' + [math]::Round($_.WorkingSet64/1MB) }"],
                            capture_output=True, text=True, timeout=30)
        procs = [ln.strip() for ln in (r2.stdout or "").splitlines() if ln.strip()]
    except Exception:
        procs = []
    games = []
    for item in procs:
        name = item.split(":", 1)[0]
        low = name.lower()
        if any(k in low for k in GAME_RE) and "discord" not in low and "riotclient" not in low:
            games.append(item)
    return {"time": p.now(), "top_ram_processes": top, "game_like_processes": games,
            "gpu": p.gpu_mem(), "ram": p.ram_status(), "gpu_compute_apps": p.gpu_compute_apps()}


def temp_graph():
    if TMP_GRAPH_DIR.exists():
        shutil.rmtree(TMP_GRAPH_DIR)
    TMP_GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(LIVE_GRAPH, TMP_GRAPH_DB)
    cfg = json.loads((p.CONFIGS / "graph.json").read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(TMP_GRAPH_DIR).replace("/", "\\")
    cfg["service"]["database"] = str(TMP_GRAPH_DB).replace("/", "\\")
    cfg["service"]["port"] = 8088
    cfg["service"]["log_file"] = str(p.LOGS / "phase9-part3-modes-graph-service.log").replace("/", "\\")
    cfg["service"]["request_log"] = str(p.LOGS / "phase9-part3-modes-graph-requests.jsonl").replace("/", "\\")
    TMP_GRAPH_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def temp_memory():
    if TMP_MEM_DIR.exists():
        shutil.rmtree(TMP_MEM_DIR)
    TMP_MEM_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(LIVE_MEM, TMP_MEM_DB)
    cfg = json.loads((p.CONFIGS / "memory.json").read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(TMP_MEM_DIR).replace("/", "\\")
    cfg["service"]["database"] = str(TMP_MEM_DB).replace("/", "\\")
    cfg["service"]["port"] = 8084
    TMP_MEM_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def remove_temps():
    out = {}
    for d in (TMP_MEM_DIR, TMP_GRAPH_DIR):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        out[str(d.name)] = not d.exists()
    for f in (TMP_MEM_CFG, TMP_GRAPH_CFG):
        if f.exists():
            try:
                f.unlink()
            except Exception:
                pass
        out[f.name] = not f.exists()
    return out


def main():
    log = p.Tee(OUT_TXT)
    res = {"started": p.now(), "modes": []}
    swap = None
    try:
        res["live_memory_before"] = {"bytes": LIVE_MEM.stat().st_size, "sha256": sha256(LIVE_MEM)}
        res["live_graph_before"] = {"bytes": LIVE_GRAPH.stat().st_size, "sha256": sha256(LIVE_GRAPH)}
        p.c.kill_all()
        time.sleep(1.0)
        res["desktop_before"] = desktop_info()
        log.log(f"=== Phase 9 Part 3 mode budget pass started {p.now()} ===")
        log.log("desktop before start: " + json.dumps(res["desktop_before"]))
        temp_memory()
        temp_graph()
        res["idle"] = p.snapshot()
        log.log(f"idle: gpu={res['idle']['gpu']} ram={res['idle']['ram']}; "
                f"temp DB copies ready (memory {TMP_MEM_DB.stat().st_size} B, graph {TMP_GRAPH_DB.stat().st_size} B)")
        swap = p.c.Swap(p.LOGS / "phase9-part3-modes-swap.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        for mode in MODES:
            mk = mode["key"]
            mres = {"key": mk, "name": mode["name"], "gpu_mark_mib": mode["gpu_mark_mib"]}
            graph = jspace = memory = website = None
            smp = None
            log.log(f"--- {mode['name']} ---")
            try:
                if mk == "B":
                    mres["desktop_before_mode"] = desktop_info()
                    log.log("  desktop check before Mode B RAM test: " + json.dumps(
                        {"top_ram_processes": mres["desktop_before_mode"]["top_ram_processes"][:6],
                         "game_like_processes": mres["desktop_before_mode"]["game_like_processes"],
                         "gpu": mres["desktop_before_mode"]["gpu"], "ram": mres["desktop_before_mode"]["ram"]}))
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
                smp = p.Sampler(0.2)
                smp.start()

                graph = p.graph_service(f"phase9-part3-mode-{mk}-graph.stdout.log", config=TMP_GRAPH_CFG)
                mres["graph_start"] = graph.start()
                jspace = p.jspace_service(f"phase9-part3-mode-{mk}-jspace.stdout.log")
                mres["jspace_start"] = jspace.start()
                memory = p.memory_service(TMP_MEM_CFG, f"phase9-part3-mode-{mk}-memory.stdout.log")
                mres["memory_start"] = memory.start()
                mres["before_website"] = p.snapshot()
                log.log(f"  services: graph={mres['graph_start']['start_s']}s jspace={mres['jspace_start']['start_s']}s "
                        f"memory={mres['memory_start']['start_s']}s gpu={mres['before_website']['gpu']} "
                        f"ram={mres['before_website']['ram']}")

                mres["gpu_apps_before_website"] = p.gpu_compute_apps()
                website = p.website_service(f"phase9-part3-mode-{mk}-website.stdout.log")
                mres["website_start"] = website.start()
                mres["after_website_start"] = p.snapshot()
                mres["gpu_apps_after_website"] = p.gpu_compute_apps()
                mres["python_in_gpu_apps"] = p.python_gpu_apps(mres["gpu_apps_after_website"])
                mres["website_delta"] = delta(mres["before_website"], mres["after_website_start"])
                log.log(f"  website start: {mres['website_start']['start_s']}s delta={json.dumps(mres['website_delta'])} "
                        f"python_in_gpu_apps={len(mres['python_in_gpu_apps'])}")

                cycles = []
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
                mres["cycles"] = cycles
                mres["after_cycles"] = p.snapshot()

                search = p.svc_call(p.MEMORY_URL, "/tools/memory_search",
                                    {"query": "What is the launch code?", "k": 3,
                                     "session": f"phase9-part3-mode-{mk}"}, timeout=240, sample=True, interval=0.25)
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
                        f"ephemeral={mres['memory_search']['ephemeral']} "
                        f"unloaded_after={mres['memory_search']['after_request_unloaded']} "
                        f"timings={mres['memory_search']['timings_ms']} peak={search.get('peak')} "
                        f"top1={mres['memory_search']['top1_hit']}")
                mres["after_memory_search"] = p.snapshot()
                smp.stop()
                mres["sampler"] = smp.summary()
                log.log(f"  continuous sampler across the mode: {json.dumps(mres['sampler'])}")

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
                for pk in (mres.get("sampler") or {}, mres["memory_search"].get("peak") or {}):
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
        res["temp_removed"] = remove_temps()
        res["live_memory_after"] = {"bytes": LIVE_MEM.stat().st_size, "sha256": sha256(LIVE_MEM)}
        res["live_graph_after"] = {"bytes": LIVE_GRAPH.stat().st_size, "sha256": sha256(LIVE_GRAPH)}
        res["live_memory_unchanged"] = res["live_memory_after"]["sha256"] == res["live_memory_before"]["sha256"]
        res["live_graph_unchanged"] = res["live_graph_after"]["sha256"] == res["live_graph_before"]["sha256"]
        res["finished"] = p.now()
        log.log(f"live memory DB unchanged: {res['live_memory_unchanged']}; live graph DB unchanged: {res['live_graph_unchanged']}; "
                f"temp removed: {all(res['temp_removed'].values())}")
        log.log("cleanup: " + json.dumps((res.get("cleanup") or {}).get("final")))
        log.log(f"=== Phase 9 Part 3 mode budget pass done {res['finished']} ===")
        p.write_json(OUT_JSON, res)
        log.close()


if __name__ == "__main__":
    main()
