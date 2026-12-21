#!/usr/bin/env python3
"""Phase 9 Part 3 website live tests on the final build and final config.

Mode A through llama-swap, graph (temp copy of graph.db), J-Space (real config)
and memory (temp copy of memory.db) live, website on 8089. Covers:
1. Live plan: page/assets, /api/status, /api/models, /api/services, /api/graph,
   tool-loop chats (graph, memory, J-Space) and a plain chat.
2. Multi-tab and long-session checks: two concurrent sessions, a 10-turn
   long session on one session id, a chat with supplied history, RAM/VRAM watch.
3. Unload-all control through the website.
4. Website chats in Modes B, C and D (model set chosen by the request model id).
Live memory.db and graph.db are never written. Evidence:
logs/phase9-part3-website.txt/.json.
"""
import hashlib
import json
import re
import shutil
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase8_common as p

OUT_TXT = p.LOGS / "phase9-part3-website.txt"
OUT_JSON = p.LOGS / "phase9-part3-website.json"
TMP_MEM_DIR = p.ROOT / "memory/_phase9_part3_website"
TMP_MEM_DB = TMP_MEM_DIR / "memory.db"
TMP_MEM_CFG = p.LOGS / "phase9-part3-website-memory-config.json"
TMP_GRAPH_DIR = p.ROOT / "graph/_phase9_part3_website"
TMP_GRAPH_DB = TMP_GRAPH_DIR / "graph.db"
TMP_GRAPH_CFG = p.LOGS / "phase9-part3-website-graph-config.json"
LIVE_MEM = p.ROOT / "memory/memory.db"
LIVE_GRAPH = p.ROOT / "graph/graph.db"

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


def temp_graph():
    if TMP_GRAPH_DIR.exists():
        shutil.rmtree(TMP_GRAPH_DIR)
    TMP_GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(LIVE_GRAPH, TMP_GRAPH_DB)
    cfg = json.loads((p.CONFIGS / "graph.json").read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(TMP_GRAPH_DIR).replace("/", "\\")
    cfg["service"]["database"] = str(TMP_GRAPH_DB).replace("/", "\\")
    cfg["service"]["port"] = 8088
    cfg["service"]["log_file"] = str(p.LOGS / "phase9-part3-website-graph-service.log").replace("/", "\\")
    cfg["service"]["request_log"] = str(p.LOGS / "phase9-part3-website-graph-requests.jsonl").replace("/", "\\")
    TMP_GRAPH_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def remove_temps():
    out = {}
    for d in (TMP_MEM_DIR, TMP_GRAPH_DIR):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        out[d.name] = not d.exists()
    for f in (TMP_MEM_CFG, TMP_GRAPH_CFG):
        if f.exists():
            try:
                f.unlink()
            except Exception:
                pass
        out[f.name] = not f.exists()
    return out


def chat_summary(r):
    b = r["body"] if isinstance(r["body"], dict) else {}
    return {
        "status": r["status"], "reply": b.get("reply"), "tool_requested": b.get("tool_requested"),
        "tool_service": b.get("tool_service"), "auto_reason": b.get("auto_reason"),
        "tools_attached": b.get("tools_attached"),
        "tool_sequence": [e.get("name") for e in (b.get("tool_calls") or [])],
        "tool_statuses": [e.get("http_status") for e in (b.get("tool_calls") or [])],
        "rounds": b.get("rounds"), "elapsed_s": b.get("elapsed_s"),
        "usage_total": b.get("usage_total"), "error": b.get("error"),
        "started": b.get("started"), "finished": b.get("finished"),
        "body": b,
    }


def main():
    log = p.Tee(OUT_TXT)
    res = {"started": p.now()}
    swap = website = graph = jspace = memory = None
    smp = None
    try:
        res["live_memory_before"] = {"bytes": LIVE_MEM.stat().st_size, "sha256": sha256(LIVE_MEM)}
        res["live_graph_before"] = {"bytes": LIVE_GRAPH.stat().st_size, "sha256": sha256(LIVE_GRAPH)}
        p.c.kill_all()
        time.sleep(1.0)
        temp_memory()
        temp_graph()
        res["idle"] = p.snapshot()
        log.log(f"=== Phase 9 Part 3 website live tests started {p.now()} ===")
        log.log(f"idle: gpu={res['idle']['gpu']} ram={res['idle']['ram']}; temp DB copies ready")

        swap = p.c.Swap(p.LOGS / "phase9-part3-website-swap.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = p.c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = p.c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a"] = p.snapshot()
        log.log(f"Mode A ready: 4b={res['warm_4b'].get('load_to_ready_s')}s slot={res['warm_slot'].get('load_to_ready_s')}s "
                f"gpu={res['mode_a']['gpu']} ram={res['mode_a']['ram']} running={res['mode_a']['running']}")

        graph = p.graph_service("phase9-part3-website-graph.stdout.log", config=TMP_GRAPH_CFG)
        res["graph_start"] = graph.start()
        jspace = p.jspace_service("phase9-part3-website-jspace.stdout.log")
        res["jspace_start"] = jspace.start()
        memory = p.memory_service(TMP_MEM_CFG, "phase9-part3-website-memory.stdout.log")
        res["memory_start"] = memory.start()
        res["before_website"] = p.snapshot()
        log.log(f"services: graph={res['graph_start']['start_s']}s jspace={res['jspace_start']['start_s']}s "
                f"memory={res['memory_start']['start_s']}s gpu={res['before_website']['gpu']} ram={res['before_website']['ram']}")

        res["gpu_apps_before_website"] = p.gpu_compute_apps()
        website = p.website_service("phase9-part3-website.stdout.log")
        res["website_start"] = website.start()
        res["after_website_start"] = p.snapshot()
        res["gpu_apps_after_website"] = p.gpu_compute_apps()
        res["python_in_gpu_apps"] = p.python_gpu_apps(res["gpu_apps_after_website"])
        res["website_delta"] = snap_delta(res["before_website"], res["after_website_start"])
        log.log(f"website start: {res['website_start']['start_s']}s delta={json.dumps(res['website_delta'])} "
                f"python_in_gpu_apps={len(res['python_in_gpu_apps'])}")

        smp = p.Sampler(0.2)
        smp.start()

        # 1. Page, assets, API
        pages = {}
        for path, marker in (("/", "BubbaAI"), ("/styles.css", "--paper"), ("/app.js", "fetchJson"),
                             ("/favicon.svg", "<svg")):
            r = p.get_json(p.SERVICE_URL + path, timeout=10)
            body = r["body"] if isinstance(r["body"], str) else json.dumps(r["body"])
            pages[path] = {"status": r["status"], "bytes": len(body.encode("utf-8")),
                           "has_marker": marker in body, "elapsed_s": r["elapsed_s"]}
        res["pages"] = pages
        refs = {name: p.external_refs((p.WEBSITE_DIR / name).read_text(encoding="utf-8"))
                for name in ("index.html", "styles.css", "app.js")}
        res["external_refs"] = refs
        log.log("pages: " + json.dumps(pages) + " external_refs=" + json.dumps(refs))

        st = p.get_json(p.SERVICE_URL + "/api/status?fresh=1", timeout=20)
        sb = st["body"] or {}
        swap_s = sb.get("llama_swap") or {}
        svcs = sb.get("services") or {}
        res["status"] = {
            "status": st["status"], "elapsed_s": st["elapsed_s"], "ok": sb.get("ok"),
            "llama_online": swap_s.get("online"), "model_count": len(swap_s.get("models") or []),
            "running_ids": swap_s.get("running_ids"),
            "services_online": {k: (v or {}).get("online") for k, v in svcs.items()},
            "memory_facts": ((svcs.get("memory") or {}).get("stats") or {}).get("counts", {}).get("facts"),
            "jspace_workspaces": ((svcs.get("jspace") or {}).get("stats") or {}).get("workspaces"),
            "graph_notes": ((svcs.get("graph") or {}).get("stats") or {}).get("notes"),
            "graph_links": ((svcs.get("graph") or {}).get("stats") or {}).get("links"),
            "system": sb.get("system"),
        }
        log.log("status: " + json.dumps({k: v for k, v in res["status"].items() if k != "system"}))

        models = p.get_json(p.SERVICE_URL + "/api/models", timeout=15)
        mb = (models["body"] or {}).get("llama_swap") or {}
        res["models_api"] = {"status": models["status"], "online": mb.get("online"),
                             "count": len(mb.get("models") or []), "running_ids": mb.get("running_ids"),
                             "statuses": {m.get("id"): m.get("status") for m in (mb.get("models") or [])}}
        services = p.get_json(p.SERVICE_URL + "/api/services", timeout=20)
        ss = (services["body"] or {}).get("services") or {}
        res["services_api"] = {"status": services["status"], "online": {k: (v or {}).get("online") for k, v in ss.items()},
                               "tools": {k: (v or {}).get("tools") for k, v in ss.items()}}
        graph_api = p.get_json(p.SERVICE_URL + "/api/graph", timeout=10)
        gb = graph_api["body"] or {}
        res["graph_api"] = {"status": graph_api["status"], "ok": gb.get("ok"), "available": gb.get("available"),
                            "read_only": gb.get("read_only"), "note_count": gb.get("note_count"),
                            "link_count": gb.get("link_count"),
                            "two_hop_path": (gb.get("two_hop_path") or {}).get("display")}
        log.log("models: " + json.dumps(res["models_api"]))
        log.log("services: " + json.dumps(res["services_api"]))
        log.log("graph api: " + json.dumps(res["graph_api"]))

        # 2. Tool-loop chats in Mode A
        chats = {}
        graph_chat = p.post_json(p.SERVICE_URL + "/api/chat",
                                 {"message": GRAPH_QUESTION, "model": "bubba-4b", "tool": "auto",
                                  "thinking": False, "session": "p9-web-graph"}, timeout=300)
        gc = chat_summary(graph_chat)
        gc.pop("body", None)
        chats["graph"] = gc
        log.log(f"chat graph: status={gc['status']} service={gc['tool_service']} calls={gc['tool_sequence']} "
                f"elapsed={gc['elapsed_s']}s reply={json.dumps((gc['reply'] or '')[:220])}")

        memory_chat = p.post_json(p.SERVICE_URL + "/api/chat",
                                  {"message": MEMORY_QUESTION, "model": "bubba-4b", "tool": "memory",
                                   "thinking": False, "session": "p9-web-memory"}, timeout=300)
        mc = chat_summary(memory_chat)
        mc.pop("body", None)
        chats["memory"] = mc
        log.log(f"chat memory: status={mc['status']} calls={mc['tool_sequence']} elapsed={mc['elapsed_s']}s "
                f"reply={json.dumps((mc['reply'] or '')[:220])}")

        jspace_chat = p.post_json(p.SERVICE_URL + "/api/chat",
                                  {"message": JSPACE_TASK, "model": "bubba-4b", "tool": "jspace",
                                   "thinking": False, "session": "p9-web-jspace"}, timeout=300)
        jc = chat_summary(jspace_chat)
        jcb = jc.pop("body")
        ws_match = WORKSPACE_RE.search(json.dumps(jcb, ensure_ascii=False))
        ws_id = ws_match.group(0) if ws_match else None
        ws_file = (p.ROOT / "jspace" / (ws_id + ".json")) if ws_id else None
        jc["workspace"] = ws_id
        jc["workspace_file"] = str(ws_file) if ws_file else None
        jc["workspace_file_exists"] = bool(ws_file and ws_file.exists())
        chats["jspace"] = jc
        log.log(f"chat jspace: status={jc['status']} calls={jc['tool_sequence']} elapsed={jc['elapsed_s']}s "
                f"workspace={ws_id} file={jc['workspace_file_exists']} reply={json.dumps((jc['reply'] or '')[:220])}")

        plain_chat = p.post_json(p.SERVICE_URL + "/api/chat",
                                 {"message": "Reply with OK.", "model": "bubba-4b", "tool": "none",
                                  "thinking": False, "session": "p9-web-plain"}, timeout=120)
        pc = chat_summary(plain_chat)
        pcb = pc.pop("body")
        pc["tool_call_count"] = pcb.get("tool_call_count")
        chats["plain"] = pc
        log.log(f"chat plain: status={pc['status']} elapsed={pc['elapsed_s']}s reply={pc['reply']!r}")
        res["chats"] = chats
        res["after_plan"] = p.snapshot()

        # 3. Multi-tab: two concurrent sessions (two tabs sending at once)
        t_res = {}
        def one(tag, sess, msg):
            r = p.post_json(p.SERVICE_URL + "/api/chat",
                            {"message": msg, "model": "bubba-4b", "tool": "none", "thinking": False,
                             "session": sess}, timeout=120)
            b = r["body"] if isinstance(r["body"], dict) else {}
            t_res[tag] = {"status": r["status"], "reply": b.get("reply"), "elapsed_s": b.get("elapsed_s"),
                          "error": b.get("error"), "rounds": b.get("rounds")}
        t0 = time.perf_counter()
        th1 = threading.Thread(target=one, args=("tab1", "p9-web-tab1", "Say the word: one."))
        th2 = threading.Thread(target=one, args=("tab2", "p9-web-tab2", "Say the word: two."))
        th1.start(); th2.start(); th1.join(); th2.join()
        res["multitab"] = {"wall_s": round(time.perf_counter() - t0, 3), "tabs": t_res,
                           "snapshot_after": p.snapshot()}
        log.log("multi-tab concurrent sessions: " + json.dumps(res["multitab"]))

        # 4. Long session: 10 turns on one session id + one chat with supplied history
        long_turns = []
        res["long_session_start"] = p.snapshot()
        for i in range(1, 11):
            r = p.post_json(p.SERVICE_URL + "/api/chat",
                            {"message": "Reply with OK.", "model": "bubba-4b", "tool": "none",
                             "thinking": False, "session": "p9-web-long"}, timeout=120)
            b = r["body"] if isinstance(r["body"], dict) else {}
            long_turns.append({"turn": i, "status": r["status"], "reply": b.get("reply"),
                               "elapsed_s": b.get("elapsed_s"), "usage_total": b.get("usage_total"),
                               "error": b.get("error")})
        res["long_session"] = {
            "turns": long_turns,
            "all_200": all(t["status"] == 200 for t in long_turns),
            "all_reply": all(bool((t["reply"] or "").strip()) for t in long_turns),
            "snapshot_after": p.snapshot(),
        }
        res["long_session"]["ram_growth_gb"] = round(
            res["long_session"]["snapshot_after"]["ram"].get("used_gb", 0)
            - res["long_session_start"]["ram"].get("used_gb", 0), 3)
        hist = [{"role": "user", "content": "My name is Sam."},
                {"role": "assistant", "content": "Hello Sam."}]
        hr = p.post_json(p.SERVICE_URL + "/api/chat",
                         {"message": "Reply with one word: OK.", "model": "bubba-4b", "tool": "none",
                          "thinking": False, "session": "p9-web-history", "history": hist}, timeout=120)
        hb = hr["body"] if isinstance(hr["body"], dict) else {}
        res["history_chat"] = {"status": hr["status"], "reply": hb.get("reply"), "elapsed_s": hb.get("elapsed_s"),
                               "error": hb.get("error")}
        log.log("long session: " + json.dumps({"all_200": res["long_session"]["all_200"],
                                               "all_reply": res["long_session"]["all_reply"],
                                               "ram_growth_gb": res["long_session"]["ram_growth_gb"],
                                               "elapsed": [t["elapsed_s"] for t in long_turns]}))
        log.log("history chat: " + json.dumps(res["history_chat"]))

        # 5. Unload-all control
        unload = p.post_json(p.SERVICE_URL + "/api/models/unload", {}, timeout=60)
        ub = unload["body"] or {}
        time.sleep(0.5)
        after_unload = p.get_json(p.SERVICE_URL + "/api/status?fresh=1", timeout=20)
        ab = after_unload["body"] or {}
        res["unload_control"] = {
            "status": unload["status"], "ok": ub.get("ok"), "post_status": ub.get("post_status"),
            "running": ub.get("running"), "models_after_api": ub.get("models_after"),
            "running_ids_after": (ab.get("llama_swap") or {}).get("running_ids"),
            "models_after": {m.get("id"): m.get("status") for m in ((ab.get("llama_swap") or {}).get("models") or [])},
            "snapshot_after": p.snapshot(),
        }
        log.log("unload control: " + json.dumps({k: v for k, v in res["unload_control"].items() if k != "snapshot_after"}))
        log.log(f"after unload: gpu={res['unload_control']['snapshot_after']['gpu']} ram={res['unload_control']['snapshot_after']['ram']}")

        # 6. Website chats in Modes B, C and D
        # A single chat loads only the named model, so load the full mode set first.
        mode_chats = {}
        res["mode_loads"] = {}
        for mk, loads in (("B", [("bubba-4b-coding", 8081), ("bubba-9b", 8083)]),
                          ("C", [("bubba-9b-long", 8083)]),
                          ("D", [("bubba-4b-256k", 8081), ("bubba-slot-256k", 8082)])):
            res["mode_loads"][mk] = []
            for model, port in loads:
                r = p.c.timed_load(model, port, max_tokens=4, prompt="Reply with OK.", timeout=600)
                res["mode_loads"][mk].append({"model": model, "load_to_ready_s": r.get("load_to_ready_s"),
                                               "status": r.get("status"), "running": r.get("running")})
            log.log(f"mode {mk} loads before website chats: {json.dumps(res['mode_loads'][mk])}")
        plan = [
            ("B", "tool-memory", "bubba-4b-coding", "memory", MEMORY_QUESTION, "p9-web-B-mem", "memory_search", "cedar-42",
             ["bubba-9b", "bubba-4b-coding"]),
            ("B", "plain", "bubba-9b", "none", "Reply with OK.", "p9-web-B-plain", None, None,
             ["bubba-9b", "bubba-4b-coding"]),
            ("C", "tool-graph", "bubba-9b-long", "graph", GRAPH_QUESTION, "p9-web-C-graph", "graph_search", "cabinet 9",
             ["bubba-9b-long"]),
            ("C", "plain", "bubba-9b-long", "none", "Reply with OK.", "p9-web-C-plain", None, None, ["bubba-9b-long"]),
            ("D", "tool-memory", "bubba-4b-256k", "memory", MEMORY_QUESTION, "p9-web-D-mem", "memory_search", "cedar-42",
             ["bubba-4b-256k", "bubba-slot-256k"]),
            ("D", "plain", "bubba-4b-256k", "none", "Reply with OK.", "p9-web-D-plain", None, None,
             ["bubba-4b-256k", "bubba-slot-256k"]),
        ]
        for mk, label, model, tool, msg, sess, exp_tool, exp_sub, exp_running in plan:
            t_start = time.perf_counter()
            r = p.post_json(p.SERVICE_URL + "/api/chat",
                            {"message": msg, "model": model, "tool": tool, "thinking": False, "session": sess},
                            timeout=600)
            wall = round(time.perf_counter() - t_start, 3)
            cs = chat_summary(r)
            cs.pop("body", None)
            st2 = p.get_json(p.SERVICE_URL + "/api/status?fresh=1", timeout=20)
            s2 = st2["body"] or {}
            running = (s2.get("llama_swap") or {}).get("running_ids") or []
            online = {k: (v or {}).get("online") for k, v in (s2.get("services") or {}).items()}
            reply_low = (cs.get("reply") or "").lower()
            # llama-swap may report only the requested model after a chat (the mode peer is
            # reloaded on demand), so require the requested model and stay within the mode set.
            ok = (cs["status"] == 200 and bool((cs.get("reply") or "").strip())
                  and model in running and set(running).issubset(set(exp_running))
                  and online == {"memory": True, "jspace": True, "graph": True})
            if exp_tool:
                ok = ok and exp_tool in (cs.get("tool_sequence") or []) and all(x == 200 for x in cs["tool_statuses"]) \
                    and exp_sub in reply_low
            entry = {"mode": mk, "label": label, "model": model, "tool": tool, "status": cs["status"],
                     "reply": cs["reply"], "tool_service": cs["tool_service"],
                     "tool_sequence": cs["tool_sequence"], "tool_statuses": cs["tool_statuses"],
                     "rounds": cs["rounds"], "elapsed_s": cs["elapsed_s"], "wall_s": wall,
                     "usage_total": cs["usage_total"], "error": cs.get("error"),
                     "running_after": running, "expected_running": exp_running,
                     "services_online_after": online, "pass": bool(ok)}
            mode_chats[f"{mk}-{label}"] = entry
            log.log(f"website chat mode {mk} {label} ({model}, tool={tool}): status={cs['status']} "
                    f"calls={cs['tool_sequence']} wall={wall}s running={running} "
                    f"reply={json.dumps((cs.get('reply') or '')[:160])} pass={ok}")
        res["mode_chats"] = mode_chats

        smp.stop()
        res["peak_during_website"] = smp.summary()
        log.log("peak during website tests: " + json.dumps(res["peak_during_website"]))

        refs_flat = [x for v in refs.values() for x in v]
        gl = (chats["graph"]["reply"] or "").lower()
        ml = (chats["memory"]["reply"] or "").lower()
        jl = (chats["jspace"]["reply"] or "").lower()
        checks = {
            "services_started": all(isinstance(res[k].get("start_s"), (int, float))
                                    and (res[k].get("health") or {}).get("status") == "ok"
                                    for k in ("graph_start", "jspace_start", "memory_start", "website_start")),
            "page_loads": pages["/"]["status"] == 200 and pages["/"]["has_marker"],
            "assets_ok": all(pages[k]["status"] == 200 and pages[k]["has_marker"]
                             for k in ("/styles.css", "/app.js", "/favicon.svg")),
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
            "chat_graph_status": chats["graph"]["status"] == 200 and chats["graph"]["tool_service"] == "graph"
            and bool(chats["graph"]["auto_reason"]) and "graph_search" in chats["graph"]["tool_sequence"]
            and all(x == 200 for x in chats["graph"]["tool_statuses"]),
            "chat_graph_answer": all(w in gl for w in ("cabinet 9", "west", "orchid room", "hidden store", "keeps"))
            and ("located_in" in gl or "located in" in gl),
            "chat_memory_status": chats["memory"]["status"] == 200 and chats["memory"]["tool_service"] == "memory"
            and "memory_search" in chats["memory"]["tool_sequence"]
            and all(x == 200 for x in chats["memory"]["tool_statuses"]),
            "chat_memory_answer": "cedar-42" in ml,
            "chat_jspace_status": chats["jspace"]["status"] == 200 and chats["jspace"]["tool_service"] == "jspace"
            and "jspace_open" in chats["jspace"]["tool_sequence"] and "jspace_read" in chats["jspace"]["tool_sequence"]
            and chats["jspace"]["tool_sequence"].count("jspace_write_step") >= 2
            and all(x == 200 for x in chats["jspace"]["tool_statuses"]),
            "chat_jspace_answer": "oak" in jl and "36" in jl and chats["jspace"]["workspace_file_exists"]
            and str(chats["jspace"]["workspace_file"] or "").upper().startswith("E:"),
            "chat_plain": chats["plain"]["status"] == 200 and chats["plain"]["tool_call_count"] == 0
            and bool((chats["plain"]["reply"] or "").strip()) and not chats["plain"]["tools_attached"],
            "multitab_concurrent": all(v["status"] == 200 and bool((v["reply"] or "").strip())
                                       for v in res["multitab"]["tabs"].values()),
            "long_session": res["long_session"]["all_200"] and res["long_session"]["all_reply"],
            "history_chat": res["history_chat"]["status"] == 200 and bool((res["history_chat"]["reply"] or "").strip()),
            "unload_control": unload["status"] == 200 and ub.get("ok") is True
            and res["unload_control"]["running_ids_after"] == []
            and all(str(v).lower() == "unloaded" for v in (res["unload_control"]["models_after"] or {}).values())
            and bool(ub.get("models_after"))
            and all(str(v).lower() == "unloaded" for v in (ub.get("models_after") or {}).values()),
            "mode_b_website_chats": all(v["pass"] for v in mode_chats.values() if v["mode"] == "B"),
            "mode_c_website_chats": all(v["pass"] for v in mode_chats.values() if v["mode"] == "C"),
            "mode_d_website_chats": all(v["pass"] for v in mode_chats.values() if v["mode"] == "D"),
            "website_delta_small": (res["website_delta"]["ram_gb"] or 0) <= 0.2 and not res["python_in_gpu_apps"],
        }
        res["checks"] = checks
        res["pass"] = all(checks.values())
        res["summary"] = {"pass": res["pass"], "checks_pass": sum(1 for v in checks.values() if v),
                          "checks_total": len(checks), "all_pass": res["pass"]}
        log.log("checks: " + json.dumps(checks))
        log.log(f"WEBSITE RESULT: {'PASS' if res['pass'] else 'FAIL'} "
                f"({res['summary']['checks_pass']}/{res['summary']['checks_total']})")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["pass"] = False
        res["summary"] = {"all_pass": False}
        log.log("WEBSITE ERROR: " + res["error"])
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
        res["temp_removed"] = remove_temps()
        res["live_memory_after"] = {"bytes": LIVE_MEM.stat().st_size, "sha256": sha256(LIVE_MEM)}
        res["live_graph_after"] = {"bytes": LIVE_GRAPH.stat().st_size, "sha256": sha256(LIVE_GRAPH)}
        res["live_memory_unchanged"] = res["live_memory_after"]["sha256"] == res["live_memory_before"]["sha256"]
        res["live_graph_unchanged"] = res["live_graph_after"]["sha256"] == res["live_graph_before"]["sha256"]
        res["finished"] = p.now()
        log.log(f"live memory DB unchanged: {res['live_memory_unchanged']}; live graph DB unchanged: {res['live_graph_unchanged']}; "
                f"temp removed: {all(res['temp_removed'].values())}")
        log.log("cleanup: " + json.dumps((res.get("cleanup") or {}).get("final")))
        log.log(f"=== Phase 9 Part 3 website live tests done {res['finished']} ===")
        p.write_json(OUT_JSON, res)
        log.close()


if __name__ == "__main__":
    main()
