#!/usr/bin/env python3
"""Phase 8 plan test: website page, API model state, service panels, a real
tool-loop chat for Graph, Memory and J-Space, the unload-all control, and
service/RAM/VRAM deltas.

Mode A (bubba-4b + bubba-slot) through llama-swap 8080. Memory runs against a
temporary copy of memory.db so the live DB stays unchanged. Graph uses the real
graph DB (read-only snapshot for the page; chat search adds search rows).
Evidence: logs/phase8-plan.txt/.json.
"""
import hashlib
import json
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase8_common as p

OUT_TXT = p.LOGS / "phase8-plan.txt"
OUT_JSON = p.LOGS / "phase8-plan.json"
TMP_DIR = p.ROOT / "memory/_phase8_plan"
TMP_DB = TMP_DIR / "memory.db"
TMP_CFG = p.LOGS / "phase8-plan-memory-config.json"

GRAPH_QUESTION = ("Where is the collection that the Orchid Room keeps? "
                  "Search the graph and show the linked path.")
MEMORY_QUESTION = "What is the launch code? Search your memory and answer."
JSPACE_TASK = (
    "Plan a small library workshop with J-Space. "
    "Step 1: Pick the smallest room that seats at least 24 people. "
    "Rooms: Oak Room (30 seats), Pine Room (18 seats). "
    "Step 2: There are 3 sessions, each with 12 seats. Calculate total seats: 3 x 12. "
    "Step 3: State the final room and total seats. "
    "Save each step with jspace_write_step, then read the workspace back."
)
WORKSPACE_RE = re.compile(r"ws-\d{8}-\d{6}-[a-f0-9]+")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snap_delta(before, after):
    return {
        "gpu_mib": (after["gpu"].get("used_mib") - before["gpu"].get("used_mib"))
        if None not in (before["gpu"].get("used_mib"), after["gpu"].get("used_mib")) else None,
        "ram_gb": round(after["ram"].get("used_gb") - before["ram"].get("used_gb"), 3)
        if None not in (before["ram"].get("used_gb"), after["ram"].get("used_gb")) else None,
    }


def main():
    log = p.Tee(OUT_TXT)
    res = {"started": p.now()}
    swap = website = graph = jspace = memory = None
    smp = None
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
        res["temp_memory_db"] = {"path": str(TMP_DB), "bytes": TMP_DB.stat().st_size}
        res["idle"] = p.snapshot()
        log.log(f"=== Phase 8 website plan test started {p.now()} ===")
        log.log(f"idle: gpu={res['idle']['gpu']} ram={res['idle']['ram']}; temp memory DB copy ready")

        # 1. Mode A through llama-swap
        swap = p.c.Swap(p.LOGS / "phase8-swap-plan.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = p.c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = p.c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a"] = p.snapshot()
        log.log(f"Mode A ready: 4b={res['warm_4b'].get('load_to_ready_s')}s "
                f"slot={res['warm_slot'].get('load_to_ready_s')}s "
                f"gpu={res['mode_a']['gpu']} ram={res['mode_a']['ram']} running={res['mode_a']['running']}")

        # 2. Tool services live (memory on temp DB copy)
        graph = p.graph_service("phase8-plan-graph.stdout.log")
        res["graph_start"] = graph.start()
        jspace = p.jspace_service("phase8-plan-jspace.stdout.log")
        res["jspace_start"] = jspace.start()
        memory = p.memory_service(TMP_CFG, "phase8-plan-memory.stdout.log")
        res["memory_start"] = memory.start()
        res["before_website"] = p.snapshot()
        log.log(f"services: graph={res['graph_start']['start_s']}s jspace={res['jspace_start']['start_s']}s "
                f"memory={res['memory_start']['start_s']}s gpu={res['before_website']['gpu']} "
                f"ram={res['before_website']['ram']}")

        # 3. Website service
        res["gpu_apps_before_website"] = p.gpu_compute_apps()
        website = p.website_service("phase8-plan-website.stdout.log")
        res["website_start"] = website.start()
        res["after_website_start"] = p.snapshot()
        res["gpu_apps_after_website"] = p.gpu_compute_apps()
        res["python_in_gpu_apps"] = p.python_gpu_apps(res["gpu_apps_after_website"])
        res["website_delta"] = snap_delta(res["before_website"], res["after_website_start"])
        log.log(f"website start: {res['website_start']['start_s']}s delta={json.dumps(res['website_delta'])} "
                f"python_in_gpu_apps={len(res['python_in_gpu_apps'])}")

        smp = p.Sampler(0.25)
        smp.start()

        # 4. Page and API checks
        pages = {}
        refs = {}
        for path, marker in (("/", "BubbaAI"), ("/styles.css", "--paper"), ("/app.js", "fetchJson"),
                             ("/favicon.svg", "<svg")):
            r = p.get_json(p.SERVICE_URL + path, timeout=10)
            body = r["body"] if isinstance(r["body"], str) else json.dumps(r["body"])
            pages[path] = {"status": r["status"], "bytes": len(body.encode("utf-8")),
                           "has_marker": marker in body, "elapsed_s": r["elapsed_s"]}
        res["pages"] = pages
        for name in ("index.html", "styles.css", "app.js"):
            refs[name] = p.external_refs((p.WEBSITE_DIR / name).read_text(encoding="utf-8"))
        res["external_refs"] = refs
        log.log("pages: " + json.dumps(pages) + " external_refs=" + json.dumps(refs))

        st = p.get_json(p.SERVICE_URL + "/api/status?fresh=1", timeout=20)
        sb = st["body"] or {}
        swap_s = sb.get("llama_swap") or {}
        svcs = sb.get("services") or {}
        res["status"] = {
            "status": st["status"], "elapsed_s": st["elapsed_s"],
            "llama_online": swap_s.get("online"),
            "model_count": len(swap_s.get("models") or []),
            "running_ids": swap_s.get("running_ids"),
            "models_ready": [m.get("id") for m in (swap_s.get("models") or [])
                              if str(m.get("status")).lower() in ("ready", "loaded")],
            "services_online": {k: (v or {}).get("online") for k, v in svcs.items()},
            "memory_facts": ((svcs.get("memory") or {}).get("stats") or {}).get("counts", {}).get("facts"),
            "jspace_workspaces": ((svcs.get("jspace") or {}).get("stats") or {}).get("workspaces"),
            "graph_notes": ((svcs.get("graph") or {}).get("stats") or {}).get("notes"),
            "graph_links": ((svcs.get("graph") or {}).get("stats") or {}).get("links"),
            "system": sb.get("system"),
            "website": sb.get("website"),
        }
        log.log("status: " + json.dumps({k: v for k, v in res["status"].items() if k not in ("website", "system")}))

        models = p.get_json(p.SERVICE_URL + "/api/models", timeout=15)
        mb = (models["body"] or {}).get("llama_swap") or {}
        res["models_api"] = {"status": models["status"], "online": mb.get("online"),
                             "count": len(mb.get("models") or []), "running_ids": mb.get("running_ids"),
                             "statuses": {m.get("id"): m.get("status") for m in (mb.get("models") or [])}}
        log.log("models api: " + json.dumps(res["models_api"]))

        services = p.get_json(p.SERVICE_URL + "/api/services", timeout=20)
        ss = (services["body"] or {}).get("services") or {}
        res["services_api"] = {"status": services["status"], "online": {k: (v or {}).get("online") for k, v in ss.items()},
                               "tools": {k: (v or {}).get("tools") for k, v in ss.items()}}
        log.log("services api: " + json.dumps(res["services_api"]))

        graph_api = p.get_json(p.SERVICE_URL + "/api/graph", timeout=10)
        gb = graph_api["body"] or {}
        res["graph_api"] = {
            "status": graph_api["status"], "ok": gb.get("ok"), "available": gb.get("available"),
            "read_only": gb.get("read_only"), "note_count": gb.get("note_count"),
            "link_count": gb.get("link_count"), "database": gb.get("database"),
            "database_bytes": gb.get("database_bytes"),
            "two_hop_path": (gb.get("two_hop_path") or {}).get("display"),
            "titles": (gb.get("two_hop_path") or {}).get("titles"),
            "steps": (gb.get("two_hop_path") or {}).get("steps"),
        }
        log.log("graph api: " + json.dumps({k: v for k, v in res["graph_api"].items() if k != "steps"}))

        # 5. Chat through the tool loop: Graph (auto tool), Memory, J-Space, plain chat
        chats = {}
        graph_chat = p.post_json(p.SERVICE_URL + "/api/chat",
                                 {"message": GRAPH_QUESTION, "model": "bubba-4b", "tool": "auto",
                                  "thinking": False, "session": "p8-graph"}, timeout=300)
        gcb = graph_chat["body"] or {}
        gseq = [e.get("name") for e in (gcb.get("tool_calls") or [])]
        glow = (gcb.get("reply") or "").lower()
        chats["graph"] = {
            "status": graph_chat["status"], "reply": gcb.get("reply"), "tool_requested": gcb.get("tool_requested"),
            "tool_service": gcb.get("tool_service"), "auto_reason": gcb.get("auto_reason"),
            "tools_attached": gcb.get("tools_attached"), "tool_sequence": gseq,
            "tool_statuses": [e.get("http_status") for e in (gcb.get("tool_calls") or [])],
            "tool_calls_detail": gcb.get("tool_calls"), "rounds": gcb.get("rounds"),
            "elapsed_s": gcb.get("elapsed_s"), "usage_total": gcb.get("usage_total"),
            "thinking": gcb.get("thinking"), "cache_prompt": gcb.get("cache_prompt"),
            "started": gcb.get("started"), "finished": gcb.get("finished"),
            "error": gcb.get("error"),
        }
        log.log(f"chat graph: status={graph_chat['status']} service={gcb.get('tool_service')} "
                f"calls={gseq} elapsed={gcb.get('elapsed_s')}s reply={json.dumps((gcb.get('reply') or '')[:240])}")

        memory_chat = p.post_json(p.SERVICE_URL + "/api/chat",
                                  {"message": MEMORY_QUESTION, "model": "bubba-4b", "tool": "memory",
                                   "thinking": False, "session": "p8-memory"}, timeout=300)
        mcb = memory_chat["body"] or {}
        mseq = [e.get("name") for e in (mcb.get("tool_calls") or [])]
        chats["memory"] = {
            "status": memory_chat["status"], "reply": mcb.get("reply"),
            "tool_service": mcb.get("tool_service"), "tools_attached": mcb.get("tools_attached"),
            "tool_sequence": mseq,
            "tool_statuses": [e.get("http_status") for e in (mcb.get("tool_calls") or [])],
            "tool_calls_detail": mcb.get("tool_calls"), "rounds": mcb.get("rounds"),
            "elapsed_s": mcb.get("elapsed_s"), "usage_total": mcb.get("usage_total"),
        }
        log.log(f"chat memory: status={memory_chat['status']} calls={mseq} elapsed={mcb.get('elapsed_s')}s "
                f"reply={json.dumps((mcb.get('reply') or '')[:240])}")

        jspace_chat = p.post_json(p.SERVICE_URL + "/api/chat",
                                  {"message": JSPACE_TASK, "model": "bubba-4b", "tool": "jspace",
                                   "thinking": False, "session": "p8-jspace"}, timeout=300)
        jcb = jspace_chat["body"] or {}
        jseq = [e.get("name") for e in (jcb.get("tool_calls") or [])]
        jlow = (jcb.get("reply") or "").lower()
        ws_match = WORKSPACE_RE.search(json.dumps(jcb, ensure_ascii=False))
        ws_id = ws_match.group(0) if ws_match else None
        ws_file = (p.ROOT / "jspace" / (ws_id + ".json")) if ws_id else None
        chats["jspace"] = {
            "status": jspace_chat["status"], "reply": jcb.get("reply"),
            "tool_service": jcb.get("tool_service"), "tools_attached": jcb.get("tools_attached"),
            "tool_sequence": jseq,
            "tool_statuses": [e.get("http_status") for e in (jcb.get("tool_calls") or [])],
            "tool_calls_detail": jcb.get("tool_calls"), "rounds": jcb.get("rounds"),
            "elapsed_s": jcb.get("elapsed_s"), "usage_total": jcb.get("usage_total"),
            "workspace": ws_id, "workspace_file": str(ws_file) if ws_file else None,
            "workspace_file_exists": bool(ws_file and ws_file.exists()),
        }
        log.log(f"chat jspace: status={jspace_chat['status']} calls={jseq} elapsed={jcb.get('elapsed_s')}s "
                f"workspace={ws_id} file={chats['jspace']['workspace_file_exists']} "
                f"reply={json.dumps((jcb.get('reply') or '')[:240])}")

        plain_chat = p.post_json(p.SERVICE_URL + "/api/chat",
                                 {"message": "Reply with OK.", "model": "bubba-4b", "tool": "none",
                                  "thinking": False, "session": "p8-plain"}, timeout=120)
        pcb = plain_chat["body"] or {}
        chats["plain"] = {"status": plain_chat["status"], "reply": pcb.get("reply"),
                          "tool_service": pcb.get("tool_service"), "tools_attached": pcb.get("tools_attached"),
                          "tool_call_count": pcb.get("tool_call_count"), "elapsed_s": pcb.get("elapsed_s"),
                          "rounds": pcb.get("rounds"), "usage_total": pcb.get("usage_total")}
        log.log(f"chat plain: status={plain_chat['status']} elapsed={plain_chat['elapsed_s']}s reply={pcb.get('reply')!r}")
        res["chats"] = chats

        # 6. Unload-all control through the website
        unload = p.post_json(p.SERVICE_URL + "/api/models/unload", {}, timeout=60)
        ub = unload["body"] or {}
        time.sleep(0.5)
        after_unload = p.get_json(p.SERVICE_URL + "/api/status?fresh=1", timeout=20)
        ab = after_unload["body"] or {}
        res["unload_control"] = {
            "status": unload["status"], "ok": ub.get("ok"), "post_status": ub.get("post_status"),
            "unload_s": ub.get("unload_s"), "running": ub.get("running"),
            "models_after_api": ub.get("models_after"),
            "status_after": after_unload["status"],
            "running_ids_after": (ab.get("llama_swap") or {}).get("running_ids"),
            "models_after": {m.get("id"): m.get("status") for m in ((ab.get("llama_swap") or {}).get("models") or [])},
            "snapshot_after": p.snapshot(),
        }
        log.log("unload control: " + json.dumps({k: v for k, v in res["unload_control"].items() if k != "snapshot_after"}))
        log.log(f"after unload: gpu={res['unload_control']['snapshot_after']['gpu']} ram={res['unload_control']['snapshot_after']['ram']}")

        smp.stop()
        res["peak_during_plan"] = smp.summary()
        log.log("peak during plan (website live + page/API + 4 chats + unload): " + json.dumps(res["peak_during_plan"]))

        refs_flat = [x for v in refs.values() for x in v]
        gc = chats["graph"]
        mc = chats["memory"]
        jc = chats["jspace"]
        pc = chats["plain"]
        gl = (gc["reply"] or "").lower()
        ml = (mc["reply"] or "").lower()
        jl = (jc["reply"] or "").lower()
        checks = {
            "services_started": all(isinstance(res[k].get("start_s"), (int, float))
                                    and (res[k].get("health") or {}).get("status") == "ok"
                                    for k in ("graph_start", "jspace_start", "memory_start", "website_start")),
            "page_loads": pages["/"]["status"] == 200 and pages["/"]["has_marker"],
            "assets_ok": all(pages[k]["status"] == 200 and pages[k]["has_marker"] for k in ("/styles.css", "/app.js", "/favicon.svg")),
            "no_external_refs": len(refs_flat) == 0,
            "status_model_state": st["status"] == 200 and sb.get("ok") is True
            and swap_s.get("online") is True and len(swap_s.get("models") or []) == 7
            and set(["bubba-4b", "bubba-slot"]).issubset(set(swap_s.get("running_ids") or []))
            and str((res["models_api"]["statuses"] or {}).get("bubba-4b")).lower() in ("ready", "loaded")
            and str((res["models_api"]["statuses"] or {}).get("bubba-slot")).lower() in ("ready", "loaded"),
            "status_services_panels": all((v or {}).get("online") is True for v in svcs.values())
            and all((v or {}).get("stats") for v in svcs.values())
            and res["status"]["memory_facts"] == 8 and res["status"]["graph_notes"] == 3
            and res["status"]["graph_links"] == 2 and (res["status"]["jspace_workspaces"] or 0) >= 44,
            "status_system_telemetry": bool((sb.get("system") or {}).get("ram", {}).get("used_gb"))
            and (sb.get("system") or {}).get("gpu", {}).get("used_mib") is not None,
            "models_api": models["status"] == 200 and res["models_api"]["count"] == 7
            and set(res["models_api"]["running_ids"] or []) == {"bubba-4b", "bubba-slot"},
            "services_api": services["status"] == 200 and all(res["services_api"]["online"].values())
            and all(len(v or []) == 4 for v in res["services_api"]["tools"].values()),
            "graph_api": graph_api["status"] == 200 and gb.get("ok") is True and gb.get("available") is True
            and gb.get("read_only") is True and gb.get("note_count") == 3 and gb.get("link_count") == 2
            and res["graph_api"]["two_hop_path"] == p.EXPECTED_GRAPH_PATH,
            "chat_graph_status": gc["status"] == 200 and gc["tool_service"] == "graph"
            and bool(gc["auto_reason"]) and "graph_search" in gc["tool_sequence"]
            and all(x == 200 for x in gc["tool_statuses"]) and len(gc["tool_sequence"]) >= 1
            and bool(gc.get("started") and gc.get("finished")) and gc["started"] <= gc["finished"],
            "chat_graph_answer": all(w in gl for w in ("cabinet 9", "west", "orchid room", "hidden store", "keeps"))
            and ("located_in" in gl or "located in" in gl),
            "chat_memory_status": mc["status"] == 200 and mc["tool_service"] == "memory"
            and "memory_search" in mc["tool_sequence"] and all(x == 200 for x in mc["tool_statuses"]),
            "chat_memory_answer": "cedar-42" in ml,
            "chat_jspace_status": jc["status"] == 200 and jc["tool_service"] == "jspace"
            and "jspace_open" in jc["tool_sequence"] and "jspace_read" in jc["tool_sequence"]
            and jc["tool_sequence"].count("jspace_write_step") >= 2
            and all(x == 200 for x in jc["tool_statuses"]),
            "chat_jspace_answer": "oak" in jl and "36" in jl and jc["workspace_file_exists"]
            and str(jc["workspace_file"] or "").upper().startswith("E:"),
            "chat_plain": pc["status"] == 200 and pc["tool_call_count"] == 0
            and bool((pc["reply"] or "").strip()) and not pc["tools_attached"],
            "unload_control": unload["status"] == 200 and ub.get("ok") is True
            and res["unload_control"]["running_ids_after"] == []
            and all(str(v).lower() == "unloaded" for v in (res["unload_control"]["models_after"] or {}).values())
            and bool(ub.get("models_after"))
            and all(str(v).lower() == "unloaded" for v in (ub.get("models_after") or {}).values()),
            # Whole-GPU readings drift with desktop apps; the website is Python-only and starts no
            # CUDA/llama child. Check its RAM cost and that no python.exe is in the GPU app list.
            "website_delta_small": (res["website_delta"]["ram_gb"] or 0) <= 0.2
            and not res["python_in_gpu_apps"],
        }
        res["checks"] = checks
        res["pass"] = all(checks.values())
        log.log("checks: " + json.dumps(checks))
        log.log(f"PLAN RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["pass"] = False
        log.log("PLAN ERROR: " + res["error"])
    finally:
        if smp is not None and smp.is_alive():
            try:
                smp.stop()
            except Exception:
                pass
        res["cleanup"] = p.stop_everything(website, graph, jspace, memory_shutdown=True)
        website = graph = jspace = memory = None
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
        log.log(f"=== Phase 8 website plan test done {res['finished']} ===")
        p.write_json(OUT_JSON, res)
        log.close()


if __name__ == "__main__":
    main()
