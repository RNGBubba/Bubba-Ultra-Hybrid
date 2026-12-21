#!/usr/bin/env python3
"""Phase 9 Part 2B: graph plan, router/precedence and model-driven tool pick tests
on the final build (b13435, final config).

Sections (run one at a time, GPU/CUDA only for model work, one model load at a time):
  plan - Mode A through llama-swap; graph service on 8088 with a FRESH temporary DB under
         graph/_phase9_plan (live graph DB untouched). Adds the 3 Phase 7 linked notes,
         checks the two-hop path, runs the router tool wiring checks with the real slot
         model plus precedence checks memory > J-Space > graph, and runs the two-hop
         question through the real 4B model with client-side graph tools (3 runs).
  pick - Mode A through llama-swap; graph (temp copy of graph.db), J-Space (real config)
         and memory (temp copy of memory.db) services live. ALL 12 tools from the three
         services are attached at once; the model itself picks the service and tool for
         a graph question, a J-Space task and a memory question (3 runs each).

No final config file is changed. Live memory DB and live graph DB are hashed before and after.
Evidence: logs/phase9-graph-<section>.txt / .json, logs/phase9-graph-router.json.
"""
import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase7_common as p  # noqa: E402
import phase3_common as c  # noqa: E402

LIVE_DB = p.ROOT / "memory/memory.db"
LIVE_GRAPH = p.ROOT / "graph/graph.db"

NOTES = [
    {"title": "Orchid Room", "text": "The Orchid Room keeps the seed collection.", "tags": "room, collection"},
    {"title": "Hidden store", "text": "The hidden store is behind a locked door.", "tags": "store"},
    {"title": "Cabinet 9", "text": "Cabinet 9 is on the west wall.", "tags": "cabinet"},
]
LINKS = [
    {"source": "Orchid Room", "target": "Hidden store", "relation": "keeps"},
    {"source": "Hidden store", "target": "Cabinet 9", "relation": "located_in"},
]
QUESTION = "Where is the collection that the Orchid Room keeps? Search the graph and show the linked path."
GRAPH_SYSTEM = (
    "You are Bubba, a careful assistant with a knowledge graph. "
    "Use graph_search or graph_get before you answer. "
    "Give a short answer from the note text for every note on the best_path, including the final note's "
    "location fact, and copy the best_path display into your answer exactly so the user sees the linked path."
)
EXPECTED_PATH = "Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9"

PICK_SYSTEM = (
    "You are Bubba, a helpful assistant. Several local tool services are attached. "
    "Pick the right tool for the request and call one tool at a time. "
    "Use the tool results to answer in one short sentence."
)
PICK_GRAPH_TASK = (
    "Where is the collection that the Orchid Room keeps? "
    "Look it up in the knowledge graph with linked notes and show the linked path."
)
PICK_JSPACE_TASK = (
    "Plan a small library workshop and save your numbered steps in a new workspace for this request "
    "(do not reuse an earlier workspace name). "
    "Step 1: Pick the smallest room that seats at least 24 people. "
    "Rooms: Oak Room (30 seats), Pine Room (18 seats). "
    "Step 2: There are 3 sessions, each with 12 seats. Calculate total seats: 3 x 12. "
    "Step 3: State the final room and total seats. "
    "Save each step, then read the workspace back and answer in one short sentence with the final room and total seats."
)
PICK_MEMORY_TASK = "What is the launch code? Search long-term memory and answer in one short sentence."


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_file(path):
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": sha256(path)} if path.exists() else None


def graph_counts(path=LIVE_GRAPH):
    import sqlite3
    try:
        conn = sqlite3.connect(f"file:{str(path).replace(chr(92), '/')}?mode=ro&immutable=1", uri=True)
        out = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("notes", "links", "searches")}
        conn.close()
        return out
    except Exception as e:
        return {"error": str(e)}


def temp_graph(tag, copy_live):
    tmpdir = p.GRAPH_DIR / f"_phase9_{tag}"
    if tmpdir.exists():
        shutil.rmtree(tmpdir)
    tmpdir.mkdir(parents=True, exist_ok=True)
    tmpdb = tmpdir / "graph.db"
    if copy_live:
        shutil.copy2(LIVE_GRAPH, tmpdb)
    cfg_path = p.LOGS / f"phase9-graph-{tag}-config.json"
    cfg = json.loads(p.GRAPH_JSON.read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(tmpdir).replace("/", "\\")
    cfg["service"]["database"] = str(tmpdb).replace("/", "\\")
    cfg["service"]["port"] = 8088
    cfg["service"]["log_file"] = str(p.LOGS / f"phase9-graph-{tag}-service.log").replace("/", "\\")
    cfg["service"]["request_log"] = str(p.LOGS / f"phase9-graph-{tag}-requests.jsonl").replace("/", "\\")
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return {"dir": tmpdir, "db": tmpdb, "cfg": cfg_path, "copied_live": copy_live}


def remove_temp(tmp):
    if tmp["dir"].exists():
        shutil.rmtree(tmp["dir"], ignore_errors=True)
    if tmp["cfg"].exists():
        try:
            tmp["cfg"].unlink()
        except Exception:
            pass
    return not tmp["dir"].exists() and not tmp["cfg"].exists()


def temp_memory(tag):
    tmpdir = p.ROOT / f"memory/_phase9_{tag}"
    if tmpdir.exists():
        shutil.rmtree(tmpdir)
    tmpdir.mkdir(parents=True, exist_ok=True)
    tmpdb = tmpdir / "memory.db"
    shutil.copy2(LIVE_DB, tmpdb)
    cfg_path = p.LOGS / f"phase9-mem-{tag}-config.json"
    cfg = json.loads(p.MEMORY_JSON.read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(tmpdir).replace("/", "\\")
    cfg["service"]["database"] = str(tmpdb).replace("/", "\\")
    cfg["service"]["port"] = 8084
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return {"dir": tmpdir, "db": tmpdb, "cfg": cfg_path}


def remove_mem_temp(tmp):
    if tmp["dir"].exists():
        shutil.rmtree(tmp["dir"], ignore_errors=True)
    if tmp["cfg"].exists():
        try:
            tmp["cfg"].unlink()
        except Exception:
            pass
    return not tmp["dir"].exists() and not tmp["cfg"].exists()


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


def run_multitool_chat(model, messages, tools, routes, thinking=False, cache_prompt=False,
                       max_rounds=10, max_tokens=1024, timeout=600, session="", tag="",
                       sample=True):
    """Client-side tool loop with tools from memory, J-Space and graph attached at once.

    routes: tool name -> {"url", "path", "service"}. Each call goes to the tool's own service.
    """
    transcript = [dict(m) for m in messages]
    res = {"model": model, "tag": tag, "session": session, "thinking": bool(thinking),
           "cache_prompt": bool(cache_prompt), "max_tokens": max_tokens, "max_rounds": max_rounds,
           "rounds": [], "events": [], "started": p.now()}
    smp = p.Sampler() if sample else None
    if smp:
        smp.start()
    t0 = time.perf_counter()
    final = None
    try:
        for r in range(max_rounds):
            body = {
                "model": model, "messages": transcript, "tools": tools,
                "tool_choice": "auto", "temperature": 0, "seed": 42,
                "max_tokens": max_tokens, "cache_prompt": bool(cache_prompt),
                "chat_template_kwargs": {"enable_thinking": bool(thinking)},
            }
            st, resp, el = p.http_request("POST", c.FRONT + "/v1/chat/completions", body, timeout=timeout)
            rd = {"round": r + 1, "status": st, "elapsed_s": el, "cache_prompt": bool(cache_prompt),
                  "thinking": bool(thinking)}
            if st != 200 or not isinstance(resp, dict):
                rd["error"] = str(resp)[:800]
                res["rounds"].append(rd)
                res["error"] = f"model HTTP {st}: {str(resp)[:400]}"
                break
            choice = (resp.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            content = msg.get("content") or ""
            reasoning = msg.get("reasoning_content") or ""
            tcs = msg.get("tool_calls") or []
            timings = resp.get("timings") or {}
            rd.update({
                "content": content, "reasoning_chars": len(reasoning),
                "finish_reason": choice.get("finish_reason"), "usage": resp.get("usage"),
                "timings": timings, "cache_n": timings.get("cache_n"),
                "tool_calls": [],
            })
            if not tcs:
                transcript.append({"role": "assistant", "content": content})
                final = content
                res["rounds"].append(rd)
                break
            transcript.append({"role": "assistant", "content": content, "tool_calls": tcs})
            for tc in tcs:
                fn = tc.get("function") or {}
                name = fn.get("name")
                args_raw = fn.get("arguments")
                try:
                    args = json.loads(args_raw) if isinstance(args_raw, str) else (args_raw or {})
                except Exception:
                    args = {"_raw": args_raw}
                if not isinstance(args, dict):
                    args = {"_raw": args}
                if session and name in ("memory_save", "memory_search") and not args.get("session"):
                    args["session"] = session
                route = routes.get(name)
                if route:
                    st2, r2, el2 = p.http_request("POST", route["url"] + route["path"], args, timeout=180)
                    svc = route["service"]
                else:
                    st2, r2, el2 = 400, {"ok": False, "error": f"unknown tool {name}"}, 0.0
                    svc = None
                ev = {
                    "round": r + 1, "tool": name, "service": svc, "arguments": args,
                    "http_status": st2, "elapsed_s": el2,
                    "ok": r2.get("ok") if isinstance(r2, dict) else None,
                    "response": r2,
                }
                if name == "jspace_open" and isinstance(r2, dict) and r2.get("workspace"):
                    ev["workspace"] = r2["workspace"]
                if svc == "memory" and isinstance(r2, dict):
                    ev["policy_device"] = (r2.get("policy") or {}).get("device")
                    ev["top_texts"] = [x.get("text") for x in (r2.get("results") or [])][:3]
                rd["tool_calls"].append({"name": name, "arguments": args, "service": svc})
                res["events"].append(ev)
                tool_content = json.dumps(r2, ensure_ascii=False)
                if len(tool_content) > 8000:
                    tool_content = tool_content[:7990] + "...}"
                transcript.append({"role": "tool", "tool_call_id": tc.get("id"), "content": tool_content})
            res["rounds"].append(rd)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
    if smp:
        smp.stop()
        res["peak"] = smp.summary()
    res["elapsed_s"] = round(time.perf_counter() - t0, 2)
    res["round_count"] = len(res["rounds"])
    res["tool_call_count"] = len(res["events"])
    res["tool_sequence"] = [(e.get("service"), e.get("tool")) for e in res["events"]]
    res["cache_n_values"] = [rd.get("cache_n") for rd in res["rounds"] if rd.get("cache_n") is not None]
    res["max_cache_n"] = max(res["cache_n_values"]) if res["cache_n_values"] else None
    res["final_content"] = final
    res["transcript"] = transcript
    res["finished"] = p.now()
    return res


def path_in_answer(final):
    low = (final or "").lower()
    return bool("orchid room" in low and "hidden store" in low and "cabinet 9" in low
                and "keeps" in low and ("located_in" in low or "located in" in low))


# ---------------------------------------------------------------- section: plan
def section_plan():
    log = c.Tee(p.LOGS / "phase9-graph-plan.txt")
    res = {"started": p.now(), "section": "plan"}
    swap = graph = None
    tmpg = None
    try:
        res["live_graph_before"] = hash_file(LIVE_GRAPH)
        res["live_graph_counts_before"] = graph_counts()
        res["live_db_before"] = hash_file(LIVE_DB)
        c.kill_all()
        time.sleep(1.0)
        res["idle"] = p.snapshot()
        tmpg = temp_graph("plan", copy_live=False)
        res["temp_graph"] = {"dir": str(tmpg["dir"]), "db": str(tmpg["db"]), "cfg": str(tmpg["cfg"]),
                             "copied_live": False, "on_e": str(tmpg["db"]).upper().startswith("E:")}
        log.log(f"=== Phase 9 Part 2B graph plan + router tests (Mode A, final build) started {p.now()} ===")
        log.log(f"fresh temp graph DB on E:: {tmpg['db']} (live graph DB is not touched)")

        swap = c.Swap(p.LOGS / "phase9-graph-swap-plan.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a_baseline"] = p.snapshot()
        log.log(f"Mode A ready: 4b={res['warm_4b'].get('load_to_ready_s')}s "
                f"slot={res['warm_slot'].get('load_to_ready_s')}s gpu={res['mode_a_baseline']['gpu']} "
                f"ram={res['mode_a_baseline']['ram']} running={res['mode_a_baseline']['running']}")

        graph = p.LocalService("scripts/graph_service.py", p.SERVICE_URL,
                               "phase9-graph-plan-service.stdout.log", config=tmpg["cfg"])
        res["graph_start"] = graph.start()
        res["after_graph_start"] = p.snapshot()
        log.log(f"graph service start={res['graph_start']['start_s']}s gpu={res['after_graph_start']['gpu']} "
                f"ram={res['after_graph_start']['ram']}")

        tools = p.get_tools(p.SERVICE_URL)
        tool_names = [t["function"]["name"] for t in tools]
        res["tools"] = tool_names
        log.log(f"graph tools: {tool_names}")
        st, stats0, _e = p.http_request("GET", p.SERVICE_URL + "/stats", timeout=10)
        res["stats_start"] = {"status": st, "notes": (stats0 or {}).get("notes"),
                              "links": (stats0 or {}).get("links"),
                              "searches": (stats0 or {}).get("searches"),
                              "database": (stats0 or {}).get("database")}

        notes_out, links_out, ids = [], [], {}
        for n in NOTES:
            r = p.svc_call(p.SERVICE_URL, "/tools/graph_add_note", n, timeout=30)
            body = r["response"] or {}
            ids[n["title"]] = body.get("id")
            notes_out.append({"request": n, "status": r["status"], "elapsed_s": r["elapsed_s"],
                              "response": body})
            log.log(f"add note {n['title']!r}: status={r['status']} id={body.get('id')} elapsed={r['elapsed_s']}s")
        for l in LINKS:
            r = p.svc_call(p.SERVICE_URL, "/tools/graph_add_link", l, timeout=30)
            body = r["response"] or {}
            links_out.append({"request": l, "status": r["status"], "elapsed_s": r["elapsed_s"],
                              "response": body})
            log.log(f"add link {l['source']} -[{l['relation']}]-> {l['target']}: status={r['status']} "
                    f"created={body.get('created')}")
        res["notes_added"] = notes_out
        res["links_added"] = links_out
        res["ids"] = ids

        q = "Where is the collection that the Orchid Room keeps?"
        d1 = p.svc_call(p.SERVICE_URL, "/tools/graph_search", {"query": q, "hops": 1}, timeout=30)
        d2 = p.svc_call(p.SERVICE_URL, "/tools/graph_search", {"query": q, "hops": 2}, timeout=30)
        s1, s2 = d1["response"] or {}, d2["response"] or {}
        h1 = [n.get("title") for n in (s1.get("notes") or [])]
        h2 = [n.get("title") for n in (s2.get("notes") or [])]
        best = (s2.get("best_path") or {}).get("display")
        log.log(f"direct graph_search hops=1: notes={h1}; hops=2: notes={h2} best_path={best!r}")
        res["direct_search_hops1"] = d1
        res["direct_search_hops2"] = d2
        res["direct_two_hop"] = {
            "one_hop_notes": h1, "two_hop_notes": h2,
            "one_hop_misses_answer": "Cabinet 9" not in h1,
            "two_hop_has_cabinet9": "Cabinet 9" in h2,
            "best_path": best, "best_path_ok": bool(best == EXPECTED_PATH),
        }

        st, stats1, _e = p.http_request("GET", p.SERVICE_URL + "/stats", timeout=10)
        res["graph_stats_before_model"] = {"status": st, "body": stats1}
        db_path = Path(str((stats1 or {}).get("database") or ""))
        res["db"] = {"path": str(db_path), "exists": db_path.exists(),
                     "bytes": db_path.stat().st_size if db_path.exists() else None,
                     "on_e": str(db_path).upper().startswith("E:")}
        log.log(f"graph stats: notes={(stats1 or {}).get('notes')} links={(stats1 or {}).get('links')} "
                f"searches={(stats1 or {}).get('searches')} db={db_path} bytes={res['db']['bytes']}")

        # Router tool wiring and precedence checks (real slot model in Mode A; --no-model for rule-only).
        router = {}
        router["r03_memory"] = p.run_router(
            "r03", ["--prompt-file", str(p.ROOT / "config/router-fixed-prompts.json")])
        router["p6_jspace"] = p.run_router(
            "p9-p6-jspace", ["--text", "Open a J-Space workspace and save the first step.",
                             "--flags", "jspace_tool", "--ctx-tokens", "80"])
        router["p7_graph"] = p.run_router(
            "p9-p7-graph", ["--text", "Find the linked path in the knowledge graph for the Orchid Room collection.",
                            "--flags", "graph_tool", "--ctx-tokens", "80"])
        prec = {
            "memory_graph": ("Use memory and graph tools for this request.", "memory_tool,graph_tool"),
            "jspace_graph": ("Use J-Space and graph tools for this request.", "jspace_tool,graph_tool"),
            "all_three": ("Use memory, J-Space and graph tools for this request.", "memory_tool,jspace_tool,graph_tool"),
        }
        for key, (text, flags) in prec.items():
            router[f"precedence_{key}_nomodel"] = p.run_router(
                f"p9-prec-{key.replace('_', '-')}-nomodel",
                ["--text", text, "--flags", flags, "--ctx-tokens", "80", "--no-model"])
            router[f"precedence_{key}_model"] = p.run_router(
                f"p9-prec-{key.replace('_', '-')}-model",
                ["--text", text, "--flags", flags, "--ctx-tokens", "80"])
        res["router"] = router
        (p.LOGS / "phase9-graph-router.json").write_text(json.dumps(router, indent=2, ensure_ascii=False),
                                                        encoding="utf-8")
        for k, v in router.items():
            d = v["parsed"]
            log.log(f"router {k}: exit={v['exit']} rule={d.get('rule')} mode={d.get('mode')} "
                    f"address={d.get('address')} available={d.get('available')} "
                    f"slot_label={d.get('slot_label')!r} reason={d.get('reason')!r}")
        r03 = router["r03_memory"]["parsed"]
        p6r = router["p6_jspace"]["parsed"]
        p7r = router["p7_graph"]["parsed"]
        rchecks = {
            "r03_rule_3_mode_a": r03.get("rule") == "3" and r03.get("mode") == "A",
            "r03_memory_8084": r03.get("address") == p.MEMORY_URL and r03.get("available") is True,
            "r03_graph_object": (r03.get("graph_service") or {}).get("address") == p.SERVICE_URL
            and (r03.get("graph_service") or {}).get("available") is True,
            "r03_jspace_object": (r03.get("jspace_service") or {}).get("address") == p.JSPACE_URL,
            "p6_rule_3_mode_a": p6r.get("rule") == "3" and p6r.get("mode") == "A",
            "p6_jspace_8087": p6r.get("address") == p.JSPACE_URL and p6r.get("available") is True,
            "p6_jspace_object": (p6r.get("jspace_service") or {}).get("address") == p.JSPACE_URL
            and (p6r.get("jspace_service") or {}).get("available") is True,
            "p6_memory_object": (p6r.get("memory_service") or {}).get("address") == p.MEMORY_URL,
            "p7_rule_3_mode_a": p7r.get("rule") == "3" and p7r.get("mode") == "A",
            "p7_graph_8088": p7r.get("address") == p.SERVICE_URL and p7r.get("available") is True,
            "p7_graph_object": (p7r.get("graph_service") or {}).get("address") == p.SERVICE_URL
            and (p7r.get("graph_service") or {}).get("available") is True,
            "p7_memory_object": (p7r.get("memory_service") or {}).get("address") == p.MEMORY_URL,
            "p7_jspace_object": (p7r.get("jspace_service") or {}).get("address") == p.JSPACE_URL,
            "p7_targets_mode_a": p7r.get("targets") == ["bubba-4b", "bubba-slot"],
        }
        for suffix, label in (("nomodel", "no-model"), ("model", "real slot")):
            mg = router[f"precedence_memory_graph_{suffix}"]["parsed"]
            jg = router[f"precedence_jspace_graph_{suffix}"]["parsed"]
            all3 = router[f"precedence_all_three_{suffix}"]["parsed"]
            rchecks[f"precedence_memory_over_graph_{suffix}"] = (
                mg.get("rule") == "3" and mg.get("address") == p.MEMORY_URL and mg.get("available") is True
                and "memory wins" in (mg.get("reason") or ""))
            rchecks[f"precedence_jspace_over_graph_{suffix}"] = (
                jg.get("rule") == "3" and jg.get("address") == p.JSPACE_URL and jg.get("available") is True
                and "J-Space wins" in (jg.get("reason") or ""))
            rchecks[f"precedence_memory_over_all_{suffix}"] = (
                all3.get("rule") == "3" and all3.get("address") == p.MEMORY_URL and all3.get("available") is True
                and "memory wins" in (all3.get("reason") or ""))
            log.log(f"precedence ({label}): memory+graph -> {mg.get('address')} rule={mg.get('rule')}; "
                    f"jspace+graph -> {jg.get('address')} rule={jg.get('rule')}; "
                    f"all three -> {all3.get('address')} rule={all3.get('rule')}")
        res["router_checks"] = rchecks
        log.log("router checks: " + json.dumps(rchecks))

        # Plan test: real 4B answers the two-hop question with client-side graph tools, 3 runs.
        runs = []
        for run_i in range(1, 4):
            out = p.run_tool_chat(
                "bubba-4b",
                [{"role": "system", "content": GRAPH_SYSTEM},
                 {"role": "user", "content": QUESTION}],
                tools, p.GRAPH_TOOL_PATHS, p.SERVICE_URL,
                thinking=False, cache_prompt=False, max_rounds=4, max_tokens=256, timeout=300,
                session=f"p9-graph-run{run_i}", tag=f"p9-graph-run{run_i}", sample=True)
            events = out.get("events") or []
            seq = [e.get("tool") for e in events]
            final = out.get("final_content") or ""
            low = final.lower()
            checks = {
                "no_error": not out.get("error"),
                "tool_called": out.get("tool_call_count", 0) >= 1,
                "graph_tool_called": any(t in ("graph_search", "graph_get") for t in seq),
                "tool_status_200": bool(events) and all(e.get("http_status") == 200 for e in events),
                "answer_has_cabinet9": "cabinet 9" in low,
                "answer_has_west": "west" in low,
                "answer_shows_path": path_in_answer(final),
            }
            checks["pass"] = all(checks.values())
            run = {"run": run_i, "tool_sequence": seq, "tool_call_count": out.get("tool_call_count"),
                   "round_count": out.get("round_count"), "elapsed_s": out.get("elapsed_s"),
                   "final_content": final, "checks": checks, "peak": out.get("peak"),
                   "rounds": out.get("rounds"), "events": events}
            runs.append(run)
            log.log(f"  model run {run_i}: pass={checks['pass']} tool_calls={run['tool_call_count']} "
                    f"seq={seq} rounds={run['round_count']} elapsed={run['elapsed_s']}s "
                    f"peak={run['peak']} answer={final!r}")
            if not checks["pass"]:
                log.log(f"    failed: {[k for k, v in checks.items() if not v and k != 'pass']}")
        res["runs"] = runs
        res["model_test"] = {
            "model": "bubba-4b", "mode": "A", "thinking": False, "cache_prompt": False,
            "max_tokens": 256, "runs": len(runs),
            "passes": sum(1 for r in runs if r["checks"]["pass"]),
            "all_pass": all(r["checks"]["pass"] for r in runs),
            "attach_way": "client-side tools over /v1/chat/completions through llama-swap 8080; graph service local HTTP on 127.0.0.1:8088",
            "tool_call_counts": [r["tool_call_count"] for r in runs],
            "tool_sequences": [r["tool_sequence"] for r in runs],
            "question": QUESTION, "expected_path": EXPECTED_PATH,
        }
        st, stats2, _e = p.http_request("GET", p.SERVICE_URL + "/stats", timeout=10)
        res["graph_stats_after_model"] = {"status": st, "body": stats2}
        res["after_model"] = p.snapshot()
        log.log(f"graph stats after: notes={(stats2 or {}).get('notes')} links={(stats2 or {}).get('links')} "
                f"searches={(stats2 or {}).get('searches')} db_bytes={(stats2 or {}).get('database_bytes')}")
        snaps = [res["idle"], res["mode_a_baseline"], res["after_graph_start"], res["after_model"]]
        peaks = [r.get("peak") for r in runs]
        pg, pr = collect_peaks(snaps, peaks)
        res["budget"] = {"baseline_gpu_mib": (res["mode_a_baseline"]["gpu"] or {}).get("used_mib"),
                         "baseline_ram_gb": (res["mode_a_baseline"]["ram"] or {}).get("used_gb"),
                         "peak_gpu_mib": pg, "peak_ram_gb": pr, "gpu_mark_mib": 11250,
                         "gpu_margin_to_mark_mib": (11250 - pg) if pg is not None else None,
                         "ram_limit_gb": 19.2, "ram_margin_gb": round(19.2 - pr, 2) if pr is not None else None,
                         "gpu_ok": pg is not None and pg <= 11250, "ram_ok": pr is not None and pr <= 19.2}
        res["summary"] = {
            "notes_added": len(notes_out), "links_added": len(links_out),
            "direct_two_hop_path_ok": res["direct_two_hop"]["best_path_ok"],
            "router_checks_pass": sum(1 for v in rchecks.values() if v), "router_checks_total": len(rchecks),
            "router_all_pass": all(rchecks.values()),
            "model_runs_pass": res["model_test"]["passes"], "model_runs_total": res["model_test"]["runs"],
            "model_all_pass": res["model_test"]["all_pass"],
            "data_on_e": res["db"]["on_e"],
            "attach_way": res["model_test"]["attach_way"],
            "tool_call_counts": res["model_test"]["tool_call_counts"],
            "budget_gpu_ok": res["budget"]["gpu_ok"], "budget_ram_ok": res["budget"]["ram_ok"],
        }
        res["summary"]["all_pass"] = bool(res["summary"]["direct_two_hop_path_ok"] and all(rchecks.values())
                                         and res["model_test"]["all_pass"] and res["db"]["on_e"]
                                         and res["budget"]["gpu_ok"] and res["budget"]["ram_ok"])
        log.log("summary: " + json.dumps({k: v for k, v in res["summary"].items() if k != "attach_way"}))
        log.log("budget: " + json.dumps(res["budget"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("PLAN ERROR: " + res["error"])
        import traceback
        log.log(traceback.format_exc()[-1500:])
    finally:
        res["cleanup"] = p.stop_everything(graph)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        if tmpg is not None:
            res["temp_removed"] = remove_temp(tmpg)
        res["live_graph_after"] = hash_file(LIVE_GRAPH)
        res["live_graph_counts_after"] = graph_counts()
        res["live_graph_unchanged"] = (res["live_graph_after"] or {}).get("sha256") == (res.get("live_graph_before") or {}).get("sha256")
        res["live_db_after"] = hash_file(LIVE_DB)
        res["live_db_unchanged"] = (res["live_db_after"] or {}).get("sha256") == (res.get("live_db_before") or {}).get("sha256")
        res["finished"] = p.now()
        log.log(f"live graph DB unchanged={res['live_graph_unchanged']} counts={res.get('live_graph_counts_after')}; "
                f"live memory DB unchanged={res['live_db_unchanged']}; temp removed={res.get('temp_removed')}; "
                f"cleanup={json.dumps((res.get('cleanup') or {}).get('final'))}")
        log.log(f"=== Phase 9 Part 2B graph plan + router done {p.now()} ===")
        p.write_json(p.LOGS / "phase9-graph-plan.json", res)
        log.close()


# ---------------------------------------------------------------- section: pick
def section_pick(prefix="phase9-graph-pick"):
    log = c.Tee(p.LOGS / f"{prefix}.txt")
    res = {"started": p.now(), "section": "pick"}
    swap = graph = jspace = memory = None
    tmpg = None
    tmpm = None
    try:
        res["live_graph_before"] = hash_file(LIVE_GRAPH)
        res["live_graph_counts_before"] = graph_counts()
        res["live_db_before"] = hash_file(LIVE_DB)
        res["jspace_before"] = jspace_files()
        c.kill_all()
        time.sleep(1.0)
        res["idle"] = p.snapshot()
        is_retest = prefix != "phase9-graph-pick"
        part = prefix.split("-")[-1]
        tmpg = temp_graph(("pick" + part) if is_retest else "pick", copy_live=True)
        tmpm = temp_memory(("2b_pick" + part) if is_retest else "2b_pick")
        log.log(f"=== Phase 9 Part 2B model-driven tool pick (Mode A, all 12 tools) started {p.now()} ===")
        log.log(f"graph temp copy: {tmpg['db']} (live graph DB untouched); "
                f"memory temp copy: {tmpm['db']} (live memory DB untouched)")

        swap = c.Swap(p.LOGS / f"{prefix}-swap.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a_baseline"] = p.snapshot()
        log.log(f"Mode A ready: 4b={res['warm_4b'].get('load_to_ready_s')}s "
                f"slot={res['warm_slot'].get('load_to_ready_s')}s gpu={res['mode_a_baseline']['gpu']} "
                f"ram={res['mode_a_baseline']['ram']} running={res['mode_a_baseline']['running']}")

        graph = p.LocalService("scripts/graph_service.py", p.SERVICE_URL,
                               f"{prefix}-graph.stdout.log", config=tmpg["cfg"])
        res["graph_start"] = graph.start()
        jspace = p.jspace_service(f"{prefix}-jspace.stdout.log")
        res["jspace_start"] = jspace.start()
        memory = p.memory_service(tmpm["cfg"], f"{prefix}-memory.stdout.log")
        res["memory_start"] = memory.start()
        res["after_services_start"] = p.snapshot()
        log.log(f"services started: graph={res['graph_start']['start_s']}s jspace={res['jspace_start']['start_s']}s "
                f"memory={res['memory_start']['start_s']}s gpu={res['after_services_start']['gpu']} "
                f"ram={res['after_services_start']['ram']}")

        graph_tools = p.get_tools(p.SERVICE_URL)
        jspace_tools = p.get_tools(p.JSPACE_URL)
        memory_tools = p.get_tools(p.MEMORY_URL)
        tools = graph_tools + jspace_tools + memory_tools
        names = [t["function"]["name"] for t in tools]
        routes = {}
        for t in graph_tools:
            n = t["function"]["name"]
            routes[n] = {"url": p.SERVICE_URL, "path": p.GRAPH_TOOL_PATHS.get(n, "/tools/" + n), "service": "graph"}
        for t in jspace_tools:
            n = t["function"]["name"]
            routes[n] = {"url": p.JSPACE_URL, "path": p.JSPACE_TOOL_PATHS.get(n, "/tools/" + n), "service": "jspace"}
        for t in memory_tools:
            n = t["function"]["name"]
            routes[n] = {"url": p.MEMORY_URL, "path": p.MEMORY_TOOL_PATHS.get(n, "/tools/" + n), "service": "memory"}
        res["tool_names"] = names
        res["tool_count"] = len(names)
        res["tools_unique"] = len(set(names)) == len(names)
        log.log(f"attached tools ({len(names)}): {names}")
        if not res["tools_unique"] or len(names) != 12:
            raise RuntimeError(f"expected 12 unique tools, got {len(names)} unique={len(set(names))}")

        runs = {"graph": [], "jspace": [], "memory": []}
        for run_i in range(1, 4):
            tag = f"p9-pick-graph-run{run_i}"
            out = run_multitool_chat(
                "bubba-4b",
                [{"role": "system", "content": PICK_SYSTEM},
                 {"role": "user", "content": PICK_GRAPH_TASK}],
                tools, routes, thinking=False, cache_prompt=False, max_rounds=6, max_tokens=512,
                timeout=300, session=tag, tag=tag, sample=True)
            events = out.get("events") or []
            final = out.get("final_content") or ""
            low = final.lower()
            checks = {
                "no_error": not out.get("error"),
                "first_tool_graph": bool(events) and events[0].get("service") == "graph",
                "graph_search_or_get_called": any(e.get("tool") in ("graph_search", "graph_get") for e in events),
                "all_calls_graph": bool(events) and all(e.get("service") == "graph" for e in events),
                "tool_status_200": bool(events) and all(e.get("http_status") == 200 for e in events),
                "answer_has_cabinet9": "cabinet 9" in low,
                "answer_has_west": "west" in low,
                "answer_shows_path": path_in_answer(final),
            }
            checks["pass"] = all(checks.values())
            rec = {"run": run_i, "task": PICK_GRAPH_TASK, "summary": {
                "tool_sequence": out.get("tool_sequence"), "tool_call_count": out.get("tool_call_count"),
                "round_count": out.get("round_count"), "elapsed_s": out.get("elapsed_s"),
                "final_content": final, "checks": checks, "peak": out.get("peak")}}
            runs["graph"].append({"record": rec, "chat": out})
            log.log(f"  pick graph run {run_i}: pass={checks['pass']} seq={out.get('tool_sequence')} "
                    f"rounds={out.get('round_count')} elapsed={out.get('elapsed_s')}s "
                    f"peak={out.get('peak')} answer={final!r}")
            if not checks["pass"]:
                log.log(f"    failed: {[k for k, v in checks.items() if not v and k != 'pass']}")

        seen_ws = set()
        for run_i in range(1, 4):
            tag = f"p9-pick-jspace-run{run_i}"
            out = run_multitool_chat(
                "bubba-4b",
                [{"role": "system", "content": PICK_SYSTEM},
                 {"role": "user", "content": PICK_JSPACE_TASK}],
                tools, routes, thinking=False, cache_prompt=False, max_rounds=10, max_tokens=1024,
                timeout=600, session=tag, tag=tag, sample=True)
            events = out.get("events") or []
            final = out.get("final_content") or ""
            low = final.lower()
            opens = [e for e in events if e.get("tool") == "jspace_open" and e.get("http_status") == 200]
            writes = [e for e in events if e.get("tool") == "jspace_write_step" and e.get("http_status") == 200]
            reads = [e for e in events if e.get("tool") == "jspace_read" and e.get("http_status") == 200]
            ws = (opens[0].get("response") or {}).get("workspace") if opens else None
            ws_file = p.JSPACE_DIR / f"{ws}.json" if ws else None
            saved = None
            if ws_file and ws_file.exists():
                try:
                    saved = json.loads(ws_file.read_text(encoding="utf-8"))
                except Exception:
                    saved = None
            saved_text = json.dumps((saved or {}).get("steps") or [], ensure_ascii=False).lower()
            created_new = bool(opens) and (opens[0].get("response") or {}).get("created") is True
            fresh_ws = bool(ws) and ws not in seen_ws
            if ws:
                seen_ws.add(ws)
            checks = {
                "no_error": not out.get("error"),
                "first_tool_jspace": bool(events) and events[0].get("service") == "jspace",
                "open_called": bool(opens),
                "open_created_new": created_new,
                "fresh_workspace_id": fresh_ws and created_new,
                "write_steps_at_least_2": len(writes) >= 2 and len((saved or {}).get("steps") or []) >= 2,
                "saved_has_oak": "oak" in saved_text,
                "saved_has_36": "36" in saved_text,
                "read_called": bool(reads),
                "all_calls_jspace": bool(events) and all(e.get("service") == "jspace" for e in events),
                "tool_status_200": bool(events) and all(e.get("http_status") == 200 for e in events),
                "workspace_file_on_e": bool(ws_file and ws_file.exists() and str(ws_file).upper().startswith("E:")),
                "answer_has_oak": "oak" in low,
                "answer_has_36": "36" in low,
            }
            checks["pass"] = all(checks.values())
            rec = {"run": run_i, "task": PICK_JSPACE_TASK, "summary": {
                "tool_sequence": out.get("tool_sequence"), "tool_call_count": out.get("tool_call_count"),
                "round_count": out.get("round_count"), "elapsed_s": out.get("elapsed_s"),
                "workspace": ws, "saved_steps": (saved or {}).get("steps") or [],
                "final_content": final, "checks": checks, "peak": out.get("peak")}}
            runs["jspace"].append({"record": rec, "chat": out})
            log.log(f"  pick jspace run {run_i}: pass={checks['pass']} ws={ws} seq={out.get('tool_sequence')} "
                    f"rounds={out.get('round_count')} elapsed={out.get('elapsed_s')}s "
                    f"steps={len((saved or {}).get('steps') or [])} peak={out.get('peak')} answer={final!r}")
            if not checks["pass"]:
                log.log(f"    failed: {[k for k, v in checks.items() if not v and k != 'pass']}")

        for run_i in range(1, 4):
            tag = f"p9-pick-memory-run{run_i}"
            out = run_multitool_chat(
                "bubba-4b",
                [{"role": "system", "content": PICK_SYSTEM},
                 {"role": "user", "content": PICK_MEMORY_TASK}],
                tools, routes, thinking=False, cache_prompt=False, max_rounds=6, max_tokens=512,
                timeout=300, session=tag, tag=tag, sample=True)
            events = out.get("events") or []
            final = out.get("final_content") or ""
            low = final.lower()
            searches = [e for e in events if e.get("tool") == "memory_search" and e.get("http_status") == 200]
            top_texts = []
            if searches:
                top_texts = [x.get("text") or "" for x in ((searches[0].get("response") or {}).get("results") or [])][:3]
            checks = {
                "no_error": not out.get("error"),
                "first_tool_memory": bool(events) and events[0].get("service") == "memory",
                "memory_search_called": bool(searches),
                "all_calls_memory": bool(events) and all(e.get("service") == "memory" for e in events),
                "tool_status_200": bool(events) and all(e.get("http_status") == 200 for e in events),
                "top1_has_cedar42": bool(top_texts and "cedar-42" in top_texts[0].lower()),
                "answer_has_cedar42": "cedar-42" in low,
            }
            checks["pass"] = all(checks.values())
            rec = {"run": run_i, "task": PICK_MEMORY_TASK, "summary": {
                "tool_sequence": out.get("tool_sequence"), "tool_call_count": out.get("tool_call_count"),
                "round_count": out.get("round_count"), "elapsed_s": out.get("elapsed_s"),
                "top_texts": top_texts, "final_content": final, "checks": checks, "peak": out.get("peak")}}
            runs["memory"].append({"record": rec, "chat": out})
            log.log(f"  pick memory run {run_i}: pass={checks['pass']} seq={out.get('tool_sequence')} "
                    f"rounds={out.get('round_count')} elapsed={out.get('elapsed_s')}s "
                    f"peak={out.get('peak')} top1={top_texts[:1]} answer={final!r}")
            if not checks["pass"]:
                log.log(f"    failed: {[k for k, v in checks.items() if not v and k != 'pass']}")

        res["runs"] = {k: [x["record"] for x in v] for k, v in runs.items()}
        res["chats"] = {k: [x["chat"] for x in v] for k, v in runs.items()}
        res["after_all"] = p.snapshot()
        snaps = [res["idle"], res["mode_a_baseline"], res["after_services_start"], res["after_all"]]
        peaks = [x["record"]["summary"].get("peak") for k in runs for x in runs[k]]
        pg, pr = collect_peaks(snaps, peaks)
        res["budget"] = {"baseline_gpu_mib": (res["mode_a_baseline"]["gpu"] or {}).get("used_mib"),
                         "baseline_ram_gb": (res["mode_a_baseline"]["ram"] or {}).get("used_gb"),
                         "peak_gpu_mib": pg, "peak_ram_gb": pr, "gpu_mark_mib": 11250,
                         "gpu_margin_to_mark_mib": (11250 - pg) if pg is not None else None,
                         "ram_limit_gb": 19.2, "ram_margin_gb": round(19.2 - pr, 2) if pr is not None else None,
                         "gpu_ok": pg is not None and pg <= 11250, "ram_ok": pr is not None and pr <= 19.2}
        res["summary"] = {
            "tool_count": len(names), "tools_unique": res["tools_unique"],
            "tasks": {k: {"runs": len(res["runs"][k]),
                          "passes": sum(1 for x in res["runs"][k] if x["summary"]["checks"]["pass"]),
                          "all_pass": all(x["summary"]["checks"]["pass"] for x in res["runs"][k]),
                          "sequences": [x["summary"]["tool_sequence"] for x in res["runs"][k]],
                          "elapsed_s": [x["summary"]["elapsed_s"] for x in res["runs"][k]]}
                      for k in ("graph", "jspace", "memory")},
            "attach_way": "12 client-side tools from memory (8084), J-Space (8087) and graph (8088) attached at once through /v1/chat/completions on llama-swap 8080; the model picks the service and tool",
            "budget_gpu_ok": res["budget"]["gpu_ok"], "budget_ram_ok": res["budget"]["ram_ok"],
        }
        res["summary"]["tasks"]["jspace"]["workspace_ids"] = [x["summary"]["workspace"] for x in res["runs"]["jspace"]]
        res["summary"]["tasks"]["jspace"]["workspaces_unique"] = (
            len(set(res["summary"]["tasks"]["jspace"]["workspace_ids"])) == len(res["runs"]["jspace"]))
        res["summary"]["all_pass"] = bool(all(v["all_pass"] for v in res["summary"]["tasks"].values())
                                         and res["summary"]["tasks"]["jspace"]["workspaces_unique"]
                                         and res["budget"]["gpu_ok"] and res["budget"]["ram_ok"])
        log.log("summary: " + json.dumps(res["summary"]))
        log.log("budget: " + json.dumps(res["budget"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("PICK ERROR: " + res["error"])
        import traceback
        log.log(traceback.format_exc()[-1500:])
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
        if tmpg is not None:
            res["temp_graph_removed"] = remove_temp(tmpg)
        if tmpm is not None:
            res["temp_memory_removed"] = remove_mem_temp(tmpm)
        res["jspace_after"] = jspace_files()
        res["jspace_files_added"] = res["jspace_after"]["count"] - res.get("jspace_before", {}).get("count", 0)
        res["live_graph_after"] = hash_file(LIVE_GRAPH)
        res["live_graph_counts_after"] = graph_counts()
        res["live_graph_unchanged"] = (res["live_graph_after"] or {}).get("sha256") == (res.get("live_graph_before") or {}).get("sha256")
        res["live_db_after"] = hash_file(LIVE_DB)
        res["live_db_unchanged"] = (res["live_db_after"] or {}).get("sha256") == (res.get("live_db_before") or {}).get("sha256")
        res["finished"] = p.now()
        log.log(f"jspace files added={res['jspace_files_added']}; live graph DB unchanged={res['live_graph_unchanged']} "
                f"counts={res.get('live_graph_counts_after')}; live memory DB unchanged={res['live_db_unchanged']}; "
                f"temp removed: graph={res.get('temp_graph_removed')} memory={res.get('temp_memory_removed')}; "
                f"cleanup={json.dumps((res.get('cleanup') or {}).get('final'))}")
        log.log(f"=== Phase 9 Part 2B model-driven tool pick done {p.now()} ===")
        p.write_json(p.LOGS / f"{prefix}.json", res)
        log.close()


SECTIONS = {"plan": section_plan, "pick": section_pick}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("section", choices=sorted(SECTIONS))
    ap.add_argument("--prefix", default=None, help="Output prefix under logs/ for the pick section")
    args = ap.parse_args()
    if args.section == "pick":
        SECTIONS[args.section](args.prefix or "phase9-graph-pick")
    else:
        SECTIONS[args.section]()


if __name__ == "__main__":
    main()
