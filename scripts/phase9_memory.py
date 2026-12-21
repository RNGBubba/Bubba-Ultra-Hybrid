#!/usr/bin/env python3
"""Phase 9 Part 2A: memory rerun on the final build (llama.cpp b13435, final config).

Sections (run one at a time, GPU/CUDA only for model work, one model load / GPU job at a time):
  recall    - full 6-query x 3 = 18/18 fact set, Mode A loaded, J-Space (8087) and graph (8088) live
  long261k  - 261k-token long-read prompt on Mode D (bubba-4b-256k + bubba-slot-256k) with the memory pair loaded
  large_set - larger retrieval set: 120 facts (8 live DB facts + 112 similar distractors), 6 queries x 3
  mode_c    - Ornith Mode C memory tool chat (save + new-session search), on-demand CPU pair
  mode_d    - Mode D (256k) memory tool chat (save + new-session search), final-config memory policy
  seq_cpu   - sequential CPU branch (forced temp config) on the full 9-fact candidate set (8 live + 1 save), 6 queries x 3

No final config file is changed. Every memory test uses a TEMPORARY copy of memory.db under
memory/_phase9_<tag> (removed after); the live DB is hashed before and after.
Evidence: logs/phase9-mem-<section>.txt / .json and logs/phase9-mem-*.log.
"""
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
MEMORY_URL = p.MEMORY_URL
JSPACE_URL = p.JSPACE_URL
GRAPH_URL = p.SERVICE_URL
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
    "When the user asks you to remember or save something, call memory_save with the exact fact. "
    "When the user asks about something saved before, call memory_search first and answer from the tool result. "
    "Answer in one short sentence."
)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def temp_memory(tag, overrides=None):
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
    if overrides:
        cfg["service"].update(overrides)
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return {"dir": tmpdir, "db": tmpdb, "cfg": cfg_path, "overrides": overrides or {},
            "db_bytes": tmpdb.stat().st_size, "db_sha256": sha256(tmpdb)}


def remove_temp(tmp):
    if tmp["dir"].exists():
        shutil.rmtree(tmp["dir"], ignore_errors=True)
    if tmp["cfg"].exists():
        try:
            tmp["cfg"].unlink()
        except Exception:
            pass
    return not tmp["dir"].exists() and not tmp["cfg"].exists()


def get_json(url, path, timeout=20):
    st, body, el = p.http_request("GET", url + path, timeout=timeout)
    return st, body, el


def stats_memory():
    st, body, _e = get_json(MEMORY_URL, "/stats", timeout=30)
    if st != 200 or not isinstance(body, dict):
        return {"status": st}
    mgr = body.get("manager") or {}
    return {"status": st, "counts": body.get("counts"), "db_bytes": body.get("db_bytes"),
            "graph": body.get("graph"), "loaded": mgr.get("loaded"),
            "load_history": mgr.get("load_history")}


def load_history_since(stats, n=4):
    hist = (stats or {}).get("load_history") or []
    return [{k: h.get(k) for k in ("key", "device", "port", "load_s", "started", "gpu_after", "ram_after")}
            for h in hist[-n:]]


def child_starts_from_history(hist):
    out = {}
    for h in hist or []:
        out.setdefault(h.get("key"), []).append(h.get("load_s"))
    return out


def summarize_search(r, expect=None):
    rr = r.get("response") or {}
    policy = rr.get("policy") or {}
    top = [(x.get("rank"), x.get("fact_id"), x.get("text"), x.get("rerank_score"))
           for x in (rr.get("results") or [])]
    top_texts = [x[2] or "" for x in top]
    s = {
        "status": r.get("status"), "elapsed_s": r.get("elapsed_s"), "ok": rr.get("ok"),
        "error": rr.get("error"), "device": policy.get("device"),
        "keep_both": policy.get("keep_both"), "ephemeral": policy.get("ephemeral"),
        "llama_swap_running": policy.get("llama_swap_running"),
        "gpu_at_policy": (policy.get("gpu") or {}).get("used_mib"),
        "gpu_free_at_policy": (policy.get("gpu") or {}).get("free_mib"),
        "ram_at_policy": (policy.get("ram") or {}).get("used_gb"),
        "policy_reason": policy.get("reason"),
        "loaded_phases": rr.get("loaded_phases"),
        "after_request_unloaded": rr.get("after_request_unloaded"),
        "timings_ms": rr.get("timings_ms"), "candidate_count": rr.get("candidate_count"),
        "graph_paths_count": len(rr.get("graph_paths") or []),
        "embedding_model": rr.get("embedding_model"), "rerank_model": rr.get("rerank_model"),
        "top": top, "peak": r.get("peak"),
    }
    if expect is not None:
        s["expected"] = expect
        s["top1_hit"] = bool(top_texts and expect.lower() in top_texts[0].lower())
        s["top3_hit"] = any(expect.lower() in (t or "").lower() for t in top_texts)
        s["expected_rank"] = next((x[0] for x in top if expect.lower() in (x[2] or "").lower()), None)
    return s


def search(query, k=3, session="phase9-mem", timeout=300, sample=True, interval=0.25):
    r = p.svc_call(MEMORY_URL, "/tools/memory_search",
                   {"query": query, "k": k, "session": session}, timeout=timeout,
                   sample=sample, interval=interval)
    return r


def run_recall_block(log, session, expect_queries, sample_first=True, check_stats_each=False):
    out = []
    all_load_history = []
    for qid, qtext, expect in expect_queries:
        runs = []
        for run_i in range(1, 4):
            r = search(qtext, session=session, sample=(sample_first and run_i == 1))
            s = summarize_search(r, expect)
            s["run"] = run_i
            runs.append(s)
            st = stats_memory()
            lh = load_history_since(st, 2)
            if check_stats_each:
                s["child_loads"] = lh
            all_load_history.extend(lh)
            log.log(f"  {qid} run {run_i}: status={s['status']} top1={s['top1_hit']} rank={s['expected_rank']} "
                    f"elapsed={s['elapsed_s']}s device={s['device']} keep_both={s['keep_both']} "
                    f"ephemeral={s['ephemeral']} timings={s['timings_ms']} "
                    f"cand={s['candidate_count']} unloaded_after={s['after_request_unloaded']} peak={s['peak']}")
        out.append({"id": qid, "query": qtext, "expected": expect, "runs": runs,
                    "top1_hits": sum(1 for x in runs if x.get("top1_hit")),
                    "top3_hits": sum(1 for x in runs if x.get("top3_hit")),
                    "mean_elapsed_s": round(sum(x["elapsed_s"] for x in runs) / len(runs), 3),
                    "mean_embed_ms": round(sum((((x["timings_ms"] or {}).get("embed")) or 0) for x in runs) / len(runs), 2),
                    "mean_rerank_ms": round(sum((((x["timings_ms"] or {}).get("rerank")) or 0) for x in runs) / len(runs), 2),
                    "mean_db_graph_ms": round(sum((((x["timings_ms"] or {}).get("db_and_graph")) or 0) for x in runs) / len(runs), 2),
                    "mean_total_ms": round(sum((((x["timings_ms"] or {}).get("total")) or 0) for x in runs) / len(runs), 2)})
    return out, all_load_history


def recall_summary(queries):
    total_runs = sum(len(q["runs"]) for q in queries)
    hits = sum(q["top1_hits"] for q in queries)
    top3 = sum(q["top3_hits"] for q in queries)
    walls = [x["elapsed_s"] for q in queries for x in q["runs"]]
    return {"queries": len(queries), "runs_per_query": 3, "total_runs": total_runs,
            "top1_hits": hits, "top3_hits": top3,
            "top1_score": f"{hits}/{total_runs}", "top3_score": f"{top3}/{total_runs}",
            "all_top1": all(q["top1_hits"] == 3 for q in queries),
            "all_top3": all(q["top3_hits"] == 3 for q in queries),
            "wall_first_s": walls[0] if walls else None,
            "wall_warm_min_s": round(min(walls[1:]), 3) if len(walls) > 1 else None,
            "wall_warm_max_s": round(max(walls[1:]), 3) if len(walls) > 1 else None,
            "wall_warm_mean_s": round(sum(walls[1:]) / len(walls[1:]), 3) if len(walls) > 1 else None}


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


def tool_events_summary(chat):
    out = []
    for e in chat.get("events") or []:
        r = e.get("response") or {}
        pol = r.get("policy") or {}
        ev = {"round": e.get("round"), "tool": e.get("tool"), "arguments": e.get("arguments"),
              "http_status": e.get("http_status"), "elapsed_s": e.get("elapsed_s"), "ok": e.get("ok"),
              "device": pol.get("device"), "keep_both": pol.get("keep_both"), "ephemeral": pol.get("ephemeral"),
              "gpu_at_policy": (pol.get("gpu") or {}).get("used_mib"),
              "gpu_free_at_policy": (pol.get("gpu") or {}).get("free_mib"),
              "ram_at_policy": (pol.get("ram") or {}).get("used_gb"),
              "llama_swap_running": pol.get("llama_swap_running"),
              "loaded_phases": r.get("loaded_phases"),
              "after_request_unloaded": r.get("after_request_unloaded"),
              "timings_ms": r.get("timings_ms"),
              "top_texts": [x.get("text") for x in (r.get("results") or [])][:3]}
        out.append(ev)
    return out


def chat_rounds_summary(chat):
    return [{"round": rd.get("round"), "status": rd.get("status"), "elapsed_s": rd.get("elapsed_s"),
             "content": (rd.get("content") or "")[:200], "reasoning_chars": rd.get("reasoning_chars"),
             "finish_reason": rd.get("finish_reason"), "tool_calls": rd.get("tool_calls")}
            for rd in (chat.get("rounds") or [])]


def cleanup_all(service, graph=None, jspace=None, swap=None):
    out = {}
    if service is not None:
        try:
            out["memory_stop"] = service.stop()
        except Exception as e:
            out["memory_stop_error"] = f"{type(e).__name__}: {e}"
    out["addons"] = p.stop_everything(graph, jspace)
    if swap is not None:
        try:
            out["swap_stop"] = swap.stop()
        except Exception as e:
            out["swap_stop_error"] = f"{type(e).__name__}: {e}"
    return out


# ------------------------------------------------------------------ sections
def section_recall():
    log = p.Tee(p.LOGS / "phase9-mem-recall.txt")
    res = {"started": p.now()}
    swap = graph = jspace = memory = None
    tmp = None
    try:
        res["live_db_before"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        c.kill_all()
        time.sleep(1.0)
        tmp = temp_memory("recall")
        res["temp_memory"] = {k: str(v) if isinstance(v, Path) else v for k, v in tmp.items()}
        log.log(f"=== Phase 9 Part 2A recall (Mode A + J-Space + graph live) started {p.now()} ===")
        log.log(f"build b13435 (0c93da0d7); live DB sha256={res['live_db_before']['sha256']} bytes={res['live_db_before']['bytes']}")
        res["idle"] = p.snapshot()
        swap = c.Swap(p.LOGS / "phase9-mem-swap-recall.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a_baseline"] = p.snapshot()
        log.log(f"Mode A baseline: gpu={res['mode_a_baseline']['gpu']} ram={res['mode_a_baseline']['ram']} "
                f"running={res['mode_a_baseline']['running']}")

        graph = p.graph_service("phase9-mem-recall-graph.stdout.log")
        res["graph_start"] = graph.start()
        jspace = p.jspace_service("phase9-mem-recall-jspace.stdout.log")
        res["jspace_start"] = jspace.start()
        res["after_addons_start"] = p.snapshot()
        log.log(f"graph start={res['graph_start']['start_s']}s jspace start={res['jspace_start']['start_s']}s "
                f"gpu={res['after_addons_start']['gpu']} ram={res['after_addons_start']['ram']}")

        graph_cycles = []
        for i in range(1, 4):
            r = p.svc_call(GRAPH_URL, "/tools/graph_search",
                           {"query": "Where is the collection that the Orchid Room keeps?", "hops": 2},
                           timeout=30, sample=True, interval=0.1)
            rr = r["response"] or {}
            cyc = {"run": i, "status": r["status"], "elapsed_s": r["elapsed_s"],
                   "best_path": (rr.get("best_path") or {}).get("display"), "peak": r.get("peak")}
            graph_cycles.append(cyc)
            log.log(f"  graph cycle {i}: status={cyc['status']} path={cyc['best_path']!r} elapsed={cyc['elapsed_s']}s")
        res["graph_cycles"] = graph_cycles

        js_cycles = []
        for i in range(1, 4):
            t0 = time.perf_counter()
            o = p.http_request("POST", JSPACE_URL + "/tools/jspace_open",
                               {"task": f"Phase 9 memory recall check cycle {i}: plan a short task."}, timeout=30)
            ws = (o[1] or {}).get("workspace") if isinstance(o[1], dict) else None
            w1 = p.http_request("POST", JSPACE_URL + "/tools/jspace_write_step",
                                {"workspace": ws, "text": "Step 1: list the goal."}, timeout=30)
            w2 = p.http_request("POST", JSPACE_URL + "/tools/jspace_write_step",
                                {"workspace": ws, "text": "Step 2: write the answer."}, timeout=30)
            rd = p.http_request("POST", JSPACE_URL + "/tools/jspace_read", {"workspace": ws}, timeout=30)
            cyc = {"run": i, "workspace": ws, "statuses": [o[0], w1[0], w2[0], rd[0]],
                   "steps": (rd[1] or {}).get("step_count") if isinstance(rd[1], dict) else None,
                   "elapsed_s": round(time.perf_counter() - t0, 3)}
            js_cycles.append(cyc)
            log.log(f"  J-Space cycle {i}: statuses={cyc['statuses']} steps={cyc['steps']} elapsed={cyc['elapsed_s']}s")
        res["jspace_cycles"] = js_cycles
        res["after_addon_cycles"] = p.snapshot()

        memory = p.memory_service(tmp["cfg"], "phase9-mem-recall-service.stdout.log")
        res["memory_start"] = memory.start()
        res["after_memory_start"] = p.snapshot()
        log.log(f"memory service start={res['memory_start']['start_s']}s gpu={res['after_memory_start']['gpu']} "
                f"ram={res['after_memory_start']['ram']}")

        queries, load_history = run_recall_block(log, "phase9-mem-recall", RECALL_QUERIES)
        res["queries"] = queries
        res["summary"] = recall_summary(queries)
        res["load_history"] = load_history_since({"load_history": load_history}, 8)
        res["child_startup_s"] = child_starts_from_history(load_history)
        res["stats"] = stats_memory()
        res["after_recall"] = p.snapshot()
        # one graph check after recall to prove it stayed live
        r = p.svc_call(GRAPH_URL, "/tools/graph_search", {"query": "Where is the Cabinet 9?", "hops": 2},
                       timeout=30, sample=False)
        res["graph_check_after_recall"] = {"status": r["status"], "elapsed_s": r["elapsed_s"],
                                           "best_path": ((r["response"] or {}).get("best_path") or {}).get("display")}
        log.log("recall summary: " + json.dumps(res["summary"]))
        log.log(f"child startup load_s: {json.dumps(res['child_startup_s'])}")
        log.log(f"after recall: gpu={res['after_recall']['gpu']} ram={res['after_recall']['ram']}")

        snaps = [res["idle"], res["mode_a_baseline"], res["after_addons_start"],
                 res["after_addon_cycles"], res["after_memory_start"], res["after_recall"]]
        peaks = [x.get("peak") for q in queries for x in q["runs"]] + [g.get("peak") for g in graph_cycles]
        pg, pr = collect_peaks(snaps, peaks)
        res["budget"] = {"baseline_gpu_mib": (res["mode_a_baseline"]["gpu"] or {}).get("used_mib"),
                         "baseline_ram_gb": (res["mode_a_baseline"]["ram"] or {}).get("used_gb"),
                         "peak_gpu_mib": pg, "peak_ram_gb": pr, "gpu_mark_mib": 11250, "ram_limit_gb": 19.2,
                         "gpu_ok": pg is not None and pg <= 11250, "ram_ok": pr is not None and pr <= 19.2}
        res["summary"].update({
            "graph_cycles_ok": all(g["status"] == 200 and g["best_path"] == "Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9" for g in graph_cycles),
            "jspace_cycles_ok": all(g["statuses"] == [200, 200, 200, 200] and g["steps"] == 2 for g in js_cycles),
            "graph_live_after_recall": res["graph_check_after_recall"]["status"] == 200,
            "budget_gpu_ok": res["budget"]["gpu_ok"], "budget_ram_ok": res["budget"]["ram_ok"],
            "live_db_unchanged": None,
        })
        res["summary"]["pass"] = bool(res["summary"]["all_top1"] and res["summary"]["all_top3"]
                                      and res["summary"]["graph_cycles_ok"] and res["summary"]["jspace_cycles_ok"]
                                      and res["summary"]["graph_live_after_recall"]
                                      and res["budget"]["gpu_ok"] and res["budget"]["ram_ok"])
        log.log("budget: " + json.dumps(res["budget"]))
        log.log("summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("RECALL ERROR: " + res["error"])
        import traceback
        log.log(traceback.format_exc()[-1500:])
    finally:
        res["cleanup"] = cleanup_all(memory, graph, jspace, swap)
        if tmp is not None:
            res["temp_removed"] = remove_temp(tmp)
        res["live_db_after"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        res["live_db_unchanged"] = res["live_db_after"]["sha256"] == res["live_db_before"]["sha256"]
        if isinstance(res.get("summary"), dict):
            res["summary"]["live_db_unchanged"] = res["live_db_unchanged"]
            res["summary"]["pass"] = bool(res["summary"].get("pass") and res["live_db_unchanged"])
        res["finished"] = p.now()
        log.log(f"live DB unchanged={res['live_db_unchanged']} temp_removed={res.get('temp_removed')} "
                f"cleanup={json.dumps((res.get('cleanup') or {}).get('addons', {}).get('final'))}")
        log.log(f"=== Phase 9 Part 2A recall done {p.now()} ===")
        p.write_json(p.LOGS / "phase9-mem-recall.json", res)
        log.close()


def section_long261k():
    log = p.Tee(p.LOGS / "phase9-mem-long261k.txt")
    res = {"started": p.now()}
    swap = memory = None
    tmp = None
    try:
        res["live_db_before"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        c.kill_all()
        time.sleep(1.0)
        tmp = temp_memory("long261k")
        log.log(f"=== Phase 9 Part 2A 261k prompt + memory pair (Mode D) started {p.now()} ===")
        res["idle"] = p.snapshot()
        swap = c.Swap(p.LOGS / "phase9-mem-swap-long261k.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_256k"] = c.timed_load("bubba-4b-256k", 8081, max_tokens=8, prompt="Reply with OK.", timeout=420)
        res["warm_slot_256k"] = c.timed_load("bubba-slot-256k", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_d_baseline"] = p.snapshot()
        log.log(f"Mode D baseline: gpu={res['mode_d_baseline']['gpu']} ram={res['mode_d_baseline']['ram']} "
                f"running={res['mode_d_baseline']['running']}")

        memory = p.memory_service(tmp["cfg"], "phase9-mem-long261k-service.stdout.log")
        res["memory_start"] = memory.start()
        res["after_memory_start"] = p.snapshot()

        # load the pair with one real search, capture child startup + policy
        pre = search("What is the launch code?", session="phase9-mem-long-pre", timeout=300, sample=True)
        res["pre_search"] = summarize_search(pre, "cedar-42")
        res["pre_search_stats"] = stats_memory()
        res["child_startup_pre_s"] = child_starts_from_history(load_history_since(res["pre_search_stats"], 4))
        res["pair_state_before_prompt"] = p.snapshot()
        log.log(f"pre-search: status={res['pre_search']['status']} top1={res['pre_search']['top1_hit']} "
                f"device={res['pre_search']['device']} keep_both={res['pre_search']['keep_both']} "
                f"ephemeral={res['pre_search']['ephemeral']} loaded={res['pre_search']['loaded_phases']} "
                f"timings={res['pre_search']['timings_ms']} elapsed={res['pre_search']['elapsed_s']}s "
                f"child_startup={json.dumps(res['child_startup_pre_s'])}")
        log.log(f"pair loaded before prompt: {json.dumps((res['pre_search_stats'].get('loaded') or {}))} "
                f"gpu={res['pair_state_before_prompt']['gpu']} ram={res['pair_state_before_prompt']['ram']}")

        # build the 261k long-read prompt with the same text/method as Phase 2/4/9 long-read rows
        prompt = c.build_prompt_for_ctx(262144, log=log, base=f"http://{p.HOST}:8081", max_tokens=128, margin=1024)
        res["prompt"] = {k: prompt[k] for k in ("n_paras", "template_tokens", "prompt_chars", "target_tokens")}
        log.log(f"prompt built: template_tokens={prompt['template_tokens']} chars={prompt['prompt_chars']}")

        body = {"model": "bubba-4b-256k", "messages": prompt["messages"], "temperature": 0, "seed": 42,
                "max_tokens": 128, "ignore_eos": True, "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": False}}
        smp = p.Sampler(interval=0.3)
        smp.start()
        t0 = time.perf_counter()
        st, resp, el = p.http_request("POST", c.FRONT + "/v1/chat/completions", body, timeout=900)
        smp.stop()
        run = {"http_status": st, "elapsed_s": el, "peak": smp.summary()}
        if st == 200 and isinstance(resp, dict):
            ch = (resp.get("choices") or [{}])[0]
            msg = ch.get("message") or {}
            run.update({"finish_reason": ch.get("finish_reason"), "content": (msg.get("content") or "")[:400],
                        "usage": resp.get("usage"), "timings": resp.get("timings")})
        else:
            run["error"] = str(resp)[:600]
        res["run"] = run
        res["after_prompt"] = p.snapshot()
        res["stats_after_prompt"] = stats_memory()
        log.log(f"261k run: status={st} wall={el}s peak={run['peak']} usage={json.dumps(run.get('usage'))} "
                f"tok/s={(run.get('timings') or {}).get('predicted_per_second')} "
                f"prompt_tok/s={(run.get('timings') or {}).get('prompt_per_second')} "
                f"finish={run.get('finish_reason')} answer={run.get('content')!r}")
        log.log(f"after prompt: gpu={res['after_prompt']['gpu']} ram={res['after_prompt']['ram']} "
                f"memory_loaded={json.dumps((res['stats_after_prompt'].get('loaded') or {}))}")

        # check service log for monitor idle unload during the long prompt
        svc_log = p.LOGS / "phase9-mem-long261k-service.stdout.log"
        svc_text = svc_log.read_text(encoding="utf-8", errors="replace") if svc_log.exists() else ""
        res["idle_unload_seen"] = "idle for more than" in svc_text
        res["monitor_lines"] = [ln for ln in svc_text.splitlines() if "monitor" in ln or "stopped" in ln][-10:]

        post = search("What is the launch code?", session="phase9-mem-long-post", timeout=300, sample=True)
        res["post_search"] = summarize_search(post, "cedar-42")
        res["post_search_stats"] = stats_memory()
        res["child_startup_post_s"] = child_starts_from_history(load_history_since(res["post_search_stats"], 4))
        log.log(f"post-search: status={res['post_search']['status']} top1={res['post_search']['top1_hit']} "
                f"device={res['post_search']['device']} loaded={res['post_search']['loaded_phases']} "
                f"timings={res['post_search']['timings_ms']} elapsed={res['post_search']['elapsed_s']}s "
                f"child_startup={json.dumps(res['child_startup_post_s'])}")
        log.log(f"idle unload seen during long prompt: {res['idle_unload_seen']}; monitor lines={res['monitor_lines']}")

        res["after_all"] = p.snapshot()
        snaps = [res["idle"], res["mode_d_baseline"], res["after_memory_start"], res["pair_state_before_prompt"],
                 res["after_prompt"], res["after_all"]]
        peaks = [res["pre_search"].get("peak"), run.get("peak"), res["post_search"].get("peak")]
        pg, pr = collect_peaks(snaps, peaks)
        base_gpu = (res["mode_d_baseline"]["gpu"] or {}).get("used_mib")
        base_ram = (res["mode_d_baseline"]["ram"] or {}).get("used_gb")
        res["budget"] = {
            "baseline_gpu_mib": base_gpu, "baseline_ram_gb": base_ram,
            "peak_gpu_mib": pg, "peak_ram_gb": pr,
            "gpu_mark_mib": 11250, "card_mib": 12288, "ram_limit_gb": 19.2,
            "gpu_margin_to_mark_mib": (11250 - pg) if pg is not None else None,
            "gpu_free_card_mib": (12288 - pg) if pg is not None else None,
            "ram_margin_gb": round(19.2 - pr, 2) if pr is not None else None,
        }
        res["budget"]["gpu_ok"] = pg is not None and pg <= 11250
        res["budget"]["ram_ok"] = pr is not None and pr <= 19.2
        tim = run.get("timings") or {}
        res["summary"] = {
            "run_http_200": st == 200,
            "prompt_tokens_template": prompt["template_tokens"],
            "prompt_tokens_usage": (run.get("usage") or {}).get("prompt_tokens"),
            "output_tokens": (run.get("usage") or {}).get("completion_tokens"),
            "wall_s": el,
            "tok_s": tim.get("predicted_per_second"),
            "prompt_tok_s": tim.get("prompt_per_second"),
            "pair_policy": res["pre_search"]["device"],
            "pair_keep_both": res["pre_search"]["keep_both"],
            "pair_loaded_before_prompt": bool(res["pre_search_stats"].get("loaded")),
            "idle_unload_during_prompt": res["idle_unload_seen"],
            "pre_search_top1": res["pre_search"]["top1_hit"],
            "post_search_top1": res["post_search"]["top1_hit"],
            "child_startup_pre_s": res["child_startup_pre_s"],
            "child_startup_post_s": res["child_startup_post_s"],
            "gpu_ok": res["budget"]["gpu_ok"], "ram_ok": res["budget"]["ram_ok"],
        }
        res["summary"]["pass"] = bool(res["summary"]["run_http_200"] and res["summary"]["pre_search_top1"]
                                      and res["summary"]["post_search_top1"] and res["budget"]["gpu_ok"]
                                      and res["budget"]["ram_ok"] and prompt["template_tokens"] >= 260000)
        log.log("budget: " + json.dumps(res["budget"]))
        log.log("summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("LONG261K ERROR: " + res["error"])
        import traceback
        log.log(traceback.format_exc()[-1500:])
    finally:
        res["cleanup"] = cleanup_all(memory, None, None, swap)
        if tmp is not None:
            res["temp_removed"] = remove_temp(tmp)
        res["live_db_after"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        res["live_db_unchanged"] = res["live_db_after"]["sha256"] == res["live_db_before"]["sha256"]
        res["finished"] = p.now()
        log.log(f"live DB unchanged={res['live_db_unchanged']} temp_removed={res.get('temp_removed')} "
                f"cleanup={json.dumps((res.get('cleanup') or {}).get('addons', {}).get('final'))}")
        log.log(f"=== Phase 9 Part 2A 261k prompt done {p.now()} ===")
        p.write_json(p.LOGS / "phase9-mem-long261k.json", res)
        log.close()


def build_distractors():
    """112 facts in 8 families x 14 variants. All differ from the 6 target answers
    (no cedar-42, blue drawer, Sunday, 8443, RTX 3060, monitoring station, launch code, lab key)."""
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    fam1_words = ["amber", "basil", "cobalt", "dune", "ember", "flint", "grove", "hazel", "iris", "jade", "kestrel", "larch", "moss", "opal"]
    fam2_rooms = ["attic", "cellar", "pantry", "study", "garage", "shed", "tower", "cabin", "lodge", "vault", "chapel", "barn", "dock", "mill"]
    fam2_colors = ["red", "green", "yellow", "white", "black", "gray", "silver", "gold", "purple", "orange", "brown", "pink", "teal", "bronze"]
    fam2_places = ["hallway", "workshop", "office", "closet", "porch", "lobby", "gallery", "basement", "corridor", "library", "studio", "attic", "shed", "desk"]
    fam3_devices = ["furnace", "pump", "compressor", "heater", "turbine", "kiln", "oven", "dryer", "chiller", "fan", "blower", "mixer", "press", "lathe"]
    fam3_fuels = ["diesel", "natural gas", "kerosene", "coal", "wood", "pellets", "ethanol", "biodiesel", "steam", "solar", "electric", "charcoal", "oil", "biomass"]
    fam4_names = ["Falcon", "Heron", "Osprey", "Merlin", "Kestrel", "Lark", "Swift", "Wren", "Finch", "Robin", "Starling", "Raven", "Sparrow", "Swallow"]
    fam4_purposes = ["status", "admin", "metrics", "backup", "sync", "log", "test", "debug", "cache", "queue", "relay", "audit", "data", "health"]
    fam5_gpus = ["RTX 2080", "RTX 3050", "GTX 1660", "RX 6600", "RTX 4070", "Arc A750", "RX 580", "GTX 1080", "RTX 2060", "RX 5700", "Quadro P1000", "T4", "A2000", "L4"]
    fam5_places = ["east cabinet", "west shelf", "north closet", "south bench", "media room", "test desk", "storage bin", "archive box", "tape library", "tool chest", "cold room", "parts bin", "top shelf", "back room"]
    fam6_devices = ["pressure gauge", "flow meter", "humidity probe", "thermometer", "anemometer", "barometer", "gas sensor", "level sensor", "power meter", "vibration probe", "light sensor", "thermostat", "tachometer", "voltmeter"]
    fam6_readings = ["temperature", "pressure", "flow", "humidity", "wind", "current", "voltage", "level", "vibration", "light", "power", "gas", "speed", "torque"]
    fam6_stations = ["control desk", "weather post", "gate house", "pump room", "east office", "west bench", "south kiosk", "north booth", "yard board", "dock post", "field box", "roof unit", "boiler room", "test rig"]
    fam7_teams = ["design", "research", "build", "test", "deploy", "safety", "supply", "audit", "media", "legal", "finance", "support", "sales", "training"]
    fam7_rooms = ["Fern Hall", "Spruce Hall", "Willow Hall", "Laurel Hall", "Hazel Hall", "Ivy Hall", "Linden Hall", "Magnolia Hall", "Poplar Hall", "Rowan Hall", "Sycamore Hall", "Thorn Hall", "Alder Hall", "Beech Hall"]
    fam7_topics = ["budget", "safety", "schedule", "design", "quality", "supply", "audit", "testing", "training", "media", "travel", "policy", "staffing", "release"]
    fam8_items = ["cable", "bolt", "filter", "gasket", "bearing", "fuse", "valve", "hose", "clamp", "spring", "washer", "seal", "relay", "switch"]
    fam8_units = ["boxes", "coils", "packs", "spools", "bags", "trays", "rolls", "pairs", "cases", "crates", "tubs", "bundles", "sleeves", "kits"]
    fam8_places = ["stockroom", "annex", "loft", "mezzanine", "back bay", "cold store", "tool cage", "loading dock", "upper shelf", "lower bin", "side rack", "rear case", "north wall", "south bay"]
    out = []
    for n in range(14):
        out.append(f"The spare access code is {fam1_words[n]}-{n + 10}.")
        out.append(f"The {fam2_rooms[n]} key hangs on the {fam2_colors[n]} hook in the {fam2_places[n]}.")
        out.append(f"The {fam3_devices[n]} runs on {fam3_fuels[n]} and starts every {days[n % 6]} at {5 + n:02d}:00.")
        out.append(f"Service {fam4_names[n]} listens on port {8101 + n} for the {fam4_purposes[n]} console.")
        out.append(f"The spare {fam5_gpus[n]} is kept in the {fam5_places[n]}.")
        out.append(f"The {fam6_devices[n]} sends {fam6_readings[n]} readings to the {fam6_stations[n]}.")
        out.append(f"The {fam7_teams[n]} team meets in {fam7_rooms[n]} on {days[n % 6]} at {8 + (n % 9):02d}:30 to review the {fam7_topics[n]} plan.")
        out.append(f"Note {n + 1}: the {fam8_items[n]} has {12 + n} {fam8_units[n]} in the {fam8_places[n]}.")
    assert len(out) == 112 and len(set(out)) == 112
    banned = ["cedar-42", "blue drawer", "sunday", "8443", "rtx 3060", "monitoring station", "launch code", "lab key"]
    for t in out:
        low = t.lower()
        for b in banned:
            assert b not in low, (b, t)
    return out


def section_large_set():
    log = p.Tee(p.LOGS / "phase9-mem-large-set.txt")
    res = {"started": p.now()}
    memory = None
    tmp = None
    try:
        res["live_db_before"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        c.kill_all()
        time.sleep(1.0)
        tmp = temp_memory("large-set")
        distractors = build_distractors()
        res["size_choice"] = {
            "target_facts_total": 120,
            "live_db_facts": 8,
            "new_distractor_facts": len(distractors),
            "why": "120 facts = 10x the retrieval candidate cap (candidate_k=12). 112 new facts in 8 families x 14 "
                   "variants (codes, keys, generators, ports, GPUs, sensors, meetings, stock) share the wording "
                   "style of the 6 target facts but never contain a target answer token, so vector search and "
                   "rerank must separate the right fact from close distractors."}
        res["distractors_sample"] = distractors[:4] + distractors[-2:]
        log.log(f"=== Phase 9 Part 2A larger retrieval set (120 facts) started {p.now()} ===")
        log.log("size choice: " + json.dumps(res["size_choice"]))
        res["idle"] = p.snapshot()
        memory = p.memory_service(tmp["cfg"], "phase9-mem-large-set-service.stdout.log")
        res["memory_start"] = memory.start()
        res["after_memory_start"] = p.snapshot()

        # save 112 distractors (GPU pair per policy; no swap running -> GPU)
        smp = p.Sampler(interval=0.3)
        smp.start()
        t0 = time.perf_counter()
        save_status = {}
        first_save = None
        for i, text in enumerate(distractors):
            st, r, el = p.http_request("POST", MEMORY_URL + "/tools/memory_save",
                                       {"text": text, "facts": [text], "session": "phase9-large-set",
                                        "source": "phase9-large-test"}, timeout=180)
            ok = st == 200 and isinstance(r, dict) and r.get("ok")
            save_status["ok" if ok else "fail"] = save_status.get("ok" if ok else "fail", 0) + 1
            if i == 0:
                first_save = {"status": st, "elapsed_s": el, "ok": r.get("ok") if isinstance(r, dict) else None,
                              "policy_device": ((r or {}).get("policy") or {}).get("device") if isinstance(r, dict) else None,
                              "loaded_during": (r or {}).get("loaded_during") if isinstance(r, dict) else None,
                              "timings_ms": (r or {}).get("timings_ms") if isinstance(r, dict) else None}
        save_wall = round(time.perf_counter() - t0, 2)
        smp.stop()
        res["saves"] = {"count": len(distractors), "status_counts": save_status, "total_wall_s": save_wall,
                        "first_save": first_save, "peak": smp.summary()}
        res["stats_after_saves"] = stats_memory()
        res["child_startup_s"] = child_starts_from_history(load_history_since(res["stats_after_saves"], 8))
        log.log(f"saves: {json.dumps(res['saves'])}")
        log.log(f"stats after saves: counts={json.dumps(res['stats_after_saves'].get('counts'))} "
                f"child_startup={json.dumps(res['child_startup_s'])}")

        queries, load_history = run_recall_block(log, "phase9-mem-large-set", RECALL_QUERIES)
        res["queries"] = queries
        res["summary"] = recall_summary(queries)
        res["child_startup_all_s"] = child_starts_from_history(load_history)
        res["stats_after_searches"] = stats_memory()
        res["after_searches"] = p.snapshot()
        snaps = [res["idle"], res["after_memory_start"], res["after_searches"]]
        peaks = [res["saves"].get("peak")] + [x.get("peak") for q in queries for x in q["runs"]]
        pg, pr = collect_peaks(snaps, peaks)
        res["budget"] = {"baseline_gpu_mib": (res["idle"].get("gpu") or {}).get("used_mib"),
                         "baseline_ram_gb": (res["idle"].get("ram") or {}).get("used_gb"),
                         "peak_gpu_mib": pg, "peak_ram_gb": pr, "ram_limit_gb": 19.2,
                         "gpu_ok": pg is not None and pg <= 12288, "ram_ok": pr is not None and pr <= 19.2}
        emb_ms = [((x.get("timings_ms") or {}).get("embed")) for q in queries for x in q["runs"]]
        rr_ms = [((x.get("timings_ms") or {}).get("rerank")) for q in queries for x in q["runs"]]
        res["summary"].update({
            "facts_after_saves": (res["stats_after_saves"].get("counts") or {}).get("facts"),
            "candidate_count_values": sorted(set(x.get("candidate_count") for q in queries for x in q["runs"] if x.get("candidate_count") is not None)),
            "embed_ms_min_max": [min([v for v in emb_ms if v is not None] or [None]), max([v for v in emb_ms if v is not None] or [None])],
            "rerank_ms_min_max": [min([v for v in rr_ms if v is not None] or [None]), max([v for v in rr_ms if v is not None] or [None])],
            "budget_gpu_ok": res["budget"]["gpu_ok"], "budget_ram_ok": res["budget"]["ram_ok"]})
        res["summary"]["pass"] = bool(res["summary"]["all_top1"] and res["summary"]["all_top3"]
                                      and res["saves"]["status_counts"].get("fail", 0) == 0
                                      and res["budget"]["gpu_ok"] and res["budget"]["ram_ok"])
        log.log("recall summary: " + json.dumps(res["summary"]))
        log.log("budget: " + json.dumps(res["budget"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("LARGE SET ERROR: " + res["error"])
        import traceback
        log.log(traceback.format_exc()[-1500:])
    finally:
        res["cleanup"] = cleanup_all(memory, None, None, None)
        if tmp is not None:
            res["temp_removed"] = remove_temp(tmp)
        res["live_db_after"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        res["live_db_unchanged"] = res["live_db_after"]["sha256"] == res["live_db_before"]["sha256"]
        res["finished"] = p.now()
        log.log(f"live DB unchanged={res['live_db_unchanged']} temp_removed={res.get('temp_removed')} "
                f"cleanup={json.dumps((res.get('cleanup') or {}).get('addons', {}).get('final'))}")
        log.log(f"=== Phase 9 Part 2A larger retrieval set done {p.now()} ===")
        p.write_json(p.LOGS / "phase9-mem-large-set.json", res)
        log.close()


def section_mode_tool_chat(tag, mode_name, models, model_chat, save_code, save_sentence, query_text,
                           swap_log, gpu_mark_mib, expect_ephemeral):
    log = p.Tee(p.LOGS / f"phase9-mem-{tag}.txt")
    res = {"started": p.now(), "mode": mode_name, "chat_model": model_chat}
    swap = memory = None
    tmp = None
    try:
        res["live_db_before"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        c.kill_all()
        time.sleep(1.0)
        tmp = temp_memory(tag)
        log.log(f"=== Phase 9 Part 2A memory tool chat {mode_name} started {p.now()} ===")
        res["idle"] = p.snapshot()
        swap = c.Swap(p.LOGS / swap_log)
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["loads"] = []
        for model, port in models:
            r = c.timed_load(model, port, max_tokens=8, prompt="Reply with OK.", timeout=420)
            res["loads"].append({"model": model, "load_to_ready_s": r.get("load_to_ready_s"),
                                 "status": r.get("status"), "running": r.get("running")})
            log.log(f"load {model}: ready={r.get('load_to_ready_s')}s status={r.get('status')} running={r.get('running')}")
        res["baseline"] = p.snapshot()
        log.log(f"baseline: gpu={res['baseline']['gpu']} ram={res['baseline']['ram']} running={res['baseline']['running']}")

        memory = p.memory_service(tmp["cfg"], f"phase9-mem-{tag}-service.stdout.log")
        res["memory_start"] = memory.start()
        tools = p.get_tools(MEMORY_URL)
        res["tools"] = [t["function"]["name"] for t in tools]

        sess_a = p.run_tool_chat(
            model_chat,
            [{"role": "system", "content": MEM_SYSTEM},
             {"role": "user", "content": f"Remember this fact for later: {save_sentence}"}],
            tools, p.MEMORY_TOOL_PATHS, MEMORY_URL, thinking=False, cache_prompt=False,
            max_rounds=4, max_tokens=256, timeout=900, session=f"p9-{tag}-save",
            tag=f"p9-{tag}-save", sample=True)
        res["session_a"] = {"events": tool_events_summary(sess_a), "rounds": chat_rounds_summary(sess_a),
                            "final_content": sess_a.get("final_content"), "elapsed_s": sess_a.get("elapsed_s"),
                            "peak": sess_a.get("peak"), "error": sess_a.get("error"),
                            "tool_call_count": sess_a.get("tool_call_count")}
        res["stats_after_save"] = stats_memory()
        res["child_startup_save_s"] = child_starts_from_history(load_history_since(res["stats_after_save"], 4))
        log.log(f"Session A (save): {json.dumps(res['session_a']['events'])}")
        log.log(f"  final={res['session_a']['final_content']!r} elapsed={res['session_a']['elapsed_s']}s "
                f"peak={res['session_a']['peak']} child_startup={json.dumps(res['child_startup_save_s'])} "
                f"loaded_now={json.dumps((res['stats_after_save'].get('loaded') or {}))}")

        sess_b = p.run_tool_chat(
            model_chat,
            [{"role": "system", "content": MEM_SYSTEM},
             {"role": "user", "content": f"{query_text} Search your memory and answer."}],
            tools, p.MEMORY_TOOL_PATHS, MEMORY_URL, thinking=False, cache_prompt=False,
            max_rounds=4, max_tokens=256, timeout=900, session=f"p9-{tag}-search",
            tag=f"p9-{tag}-search", sample=True)
        res["session_b"] = {"events": tool_events_summary(sess_b), "rounds": chat_rounds_summary(sess_b),
                            "final_content": sess_b.get("final_content"), "elapsed_s": sess_b.get("elapsed_s"),
                            "peak": sess_b.get("peak"), "error": sess_b.get("error"),
                            "tool_call_count": sess_b.get("tool_call_count")}
        res["stats_after_search"] = stats_memory()
        res["child_startup_search_s"] = child_starts_from_history(load_history_since(res["stats_after_search"], 4))
        log.log(f"Session B (search): {json.dumps(res['session_b']['events'])}")
        log.log(f"  final={res['session_b']['final_content']!r} elapsed={res['session_b']['elapsed_s']}s "
                f"peak={res['session_b']['peak']} child_startup={json.dumps(res['child_startup_search_s'])} "
                f"loaded_now={json.dumps((res['stats_after_search'].get('loaded') or {}))}")

        res["after_chats"] = p.snapshot()
        ev_a = res["session_a"]["events"]
        ev_b = res["session_b"]["events"]
        final_a = (res["session_a"]["final_content"] or "").lower()
        final_b = (res["session_b"]["final_content"] or "").lower()
        save_called = any(e["tool"] == "memory_save" for e in ev_a)
        search_called = any(e["tool"] == "memory_search" for e in ev_b)
        tool_has_code = any(save_code in " ".join(e.get("top_texts") or []).lower() for e in ev_b)
        res["checks"] = {
            "save_called": save_called, "search_called": search_called,
            "tool_result_has_code": tool_has_code,
            "session_a_final_has_code": save_code in final_a,
            "answer_has_code": save_code in final_b,
            "no_errors": not sess_a.get("error") and not sess_b.get("error"),
            "all_memory_calls_200": all(e.get("http_status") == 200 for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS),
        }
        if expect_ephemeral:
            res["checks"]["ephemeral_true_on_every_call"] = all(e.get("ephemeral") is True for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS)
            res["checks"]["unloaded_after_each_request"] = all(bool(e.get("after_request_unloaded")) for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS)
            res["checks"]["pair_gone_after_chats"] = (res["stats_after_search"].get("loaded") == {})
        else:
            res["checks"]["ephemeral_false_on_every_call"] = all(e.get("ephemeral") is False for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS)
            res["checks"]["pair_stayed_resident"] = all(not e.get("after_request_unloaded") for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS)
            res["checks"]["pair_kept_loaded_after_chats"] = bool((res["stats_after_search"].get("loaded") or {}))

        short = c.front_chat(model_chat, "Reply with the word ready.", max_tokens=8, thinking=False, timeout=300)
        res["short_chat"] = {"status": short.get("status"), "elapsed_s": short.get("elapsed_s"),
                             "content": short.get("content")}
        log.log(f"short chat after chats: status={res['short_chat']['status']} elapsed={res['short_chat']['elapsed_s']}s "
                f"content={res['short_chat']['content']!r}")
        res["after_short_chat"] = p.snapshot()

        snaps = [res["idle"], res["baseline"], res["after_chats"], res["after_short_chat"]]
        peaks = [res["session_a"].get("peak"), res["session_b"].get("peak")]
        pg, pr = collect_peaks(snaps, peaks)
        base_gpu = (res["baseline"].get("gpu") or {}).get("used_mib")
        base_ram = (res["baseline"].get("ram") or {}).get("used_gb")
        res["budget"] = {"baseline_gpu_mib": base_gpu, "baseline_ram_gb": base_ram,
                         "peak_gpu_mib": pg, "peak_ram_gb": pr, "gpu_mark_mib": gpu_mark_mib,
                         "card_mib": 12288, "ram_limit_gb": 19.2,
                         "gpu_margin_to_mark_mib": (gpu_mark_mib - pg) if pg is not None else None,
                         "gpu_free_card_mib": (12288 - pg) if pg is not None else None,
                         "ram_margin_gb": round(19.2 - pr, 2) if pr is not None else None}
        res["budget"]["gpu_ok"] = pg is not None and pg <= gpu_mark_mib
        res["budget"]["ram_ok"] = pr is not None and pr <= 19.2
        res["checks"]["budget_ok"] = bool(res["budget"]["gpu_ok"] and res["budget"]["ram_ok"])
        res["pass"] = all(res["checks"].values())
        res["summary"] = {
            "pass": res["pass"], "checks": res["checks"], "budget": res["budget"],
            "session_a_wall_s": res["session_a"]["elapsed_s"], "session_b_wall_s": res["session_b"]["elapsed_s"],
            "save_tool_elapsed_s": [e["elapsed_s"] for e in ev_a if e.get("tool") == "memory_save"],
            "search_tool_elapsed_s": [e["elapsed_s"] for e in ev_b if e.get("tool") == "memory_search"],
            "policy_devices": sorted(set([e.get("device") for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS])),
            "policy_keep_both": sorted(set([str(e.get("keep_both")) for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS])),
            "policy_ephemeral": sorted(set([str(e.get("ephemeral")) for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS])),
            "loaded_phases": [e.get("loaded_phases") for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS],
            "timings_ms": [e.get("timings_ms") for e in ev_a + ev_b if e.get("tool") in p.MEMORY_TOOL_PATHS],
            "child_startup_save_s": res["child_startup_save_s"],
            "child_startup_search_s": res["child_startup_search_s"],
        }
        log.log("summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["pass"] = False
        log.log(f"{tag.upper()} ERROR: " + res["error"])
        import traceback
        log.log(traceback.format_exc()[-1500:])
    finally:
        res["cleanup"] = cleanup_all(memory, None, None, swap)
        if tmp is not None:
            res["temp_removed"] = remove_temp(tmp)
        res["live_db_after"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        res["live_db_unchanged"] = res["live_db_after"]["sha256"] == res["live_db_before"]["sha256"]
        res["finished"] = p.now()
        log.log(f"live DB unchanged={res['live_db_unchanged']} temp_removed={res.get('temp_removed')} "
                f"cleanup={json.dumps((res.get('cleanup') or {}).get('addons', {}).get('final'))}")
        log.log(f"=== Phase 9 Part 2A memory tool chat {mode_name} done {p.now()} ===")
        p.write_json(p.LOGS / f"phase9-mem-{tag}.json", res)
        log.close()


def section_mode_c():
    section_mode_tool_chat(
        tag="mode-c", mode_name="Mode C (Ornith 262k, on-demand CPU pair)",
        models=[("bubba-9b-long", 8083)], model_chat="bubba-9b-long",
        save_code="coral-58", save_sentence="the lighthouse door code is coral-58.",
        query_text="What is the lighthouse door code?",
        swap_log="phase9-mem-swap-mode-c.log", gpu_mark_mib=12288, expect_ephemeral=True)


def section_mode_d():
    section_mode_tool_chat(
        tag="mode-d", mode_name="Mode D (4B 256k + slot, final-config memory policy)",
        models=[("bubba-4b-256k", 8081), ("bubba-slot-256k", 8082)], model_chat="bubba-4b-256k",
        save_code="fjord-64", save_sentence="the observatory annex door code is fjord-64.",
        query_text="What is the observatory annex door code?",
        swap_log="phase9-mem-swap-mode-d.log", gpu_mark_mib=11250, expect_ephemeral=False)


def section_seq_cpu():
    log = p.Tee(p.LOGS / "phase9-mem-seq-cpu.txt")
    res = {"started": p.now()}
    memory = None
    tmp = None
    try:
        res["live_db_before"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        c.kill_all()
        time.sleep(1.0)
        tmp = temp_memory("seq-cpu", overrides={"gpu_min_free_mib": 999999, "ram_limit_gb": 1.0})
        log.log(f"=== Phase 9 Part 2A sequential CPU (full fact set) started {p.now()} ===")
        log.log("forced temporary config only (final config unchanged): gpu_min_free_mib=999999, ram_limit_gb=1.0")
        res["forced_config"] = tmp["overrides"]
        res["idle"] = p.snapshot()
        memory = p.memory_service(tmp["cfg"], "phase9-mem-seq-cpu-service.stdout.log")
        res["memory_start"] = memory.start()

        # one save -> 9-fact candidate set (8 live facts + 1 new)
        save = p.svc_call(MEMORY_URL, "/tools/memory_save",
                          {"text": "The test bench is on the second floor.",
                           "facts": ["The test bench is on the second floor."],
                           "session": "phase9-seq-cpu-save", "source": "phase9-seq-cpu-test"},
                          timeout=300, sample=True, interval=0.3)
        sr = save.get("response") or {}
        st_save = stats_memory()
        res["save"] = {"status": save["status"], "ok": sr.get("ok"), "device": (sr.get("policy") or {}).get("device"),
                       "keep_both": (sr.get("policy") or {}).get("keep_both"),
                       "ephemeral": (sr.get("policy") or {}).get("ephemeral"),
                       "loaded_phases": sr.get("loaded_phases"),
                       "after_request_unloaded": bool(sr.get("after_request_unloaded")),
                       "timings_ms": sr.get("timings_ms"), "elapsed_s": save["elapsed_s"], "peak": save.get("peak"),
                       "child_startup": load_history_since(st_save, 2),
                       "loaded_after": st_save.get("loaded")}
        log.log(f"save: ok={sr.get('ok')} device={res['save']['device']} keep_both={res['save']['keep_both']} "
                f"loaded_phases={res['save']['loaded_phases']} after_unload={res['save']['after_request_unloaded']} "
                f"timings={res['save']['timings_ms']} elapsed={res['save']['elapsed_s']}s "
                f"child_startup={json.dumps(res['save']['child_startup'])} peak={res['save']['peak']}")
        res["loaded_after_save"] = st_save.get("loaded")
        res["counts_after_save"] = st_save.get("counts")

        queries, all_history = run_recall_block(log, "phase9-mem-seq-cpu", RECALL_QUERIES,
                                                sample_first=True, check_stats_each=True)
        res["queries"] = queries
        res["summary"] = recall_summary(queries)
        res["child_startup_each_search_s"] = [
            {h.get("key"): h.get("load_s") for h in (q["runs"][0].get("child_loads") or [])} for q in queries]
        res["child_startup_values_s"] = child_starts_from_history(all_history)
        seq_ok = all(
            s.get("device") == "cpu" and s.get("keep_both") is False and s.get("ephemeral") is False
            and (s.get("loaded_phases") or {}).get("embed") == {"embed": "cpu"}
            and (s.get("loaded_phases") or {}).get("rerank") == {"rerank": "cpu"}
            and bool(s.get("after_request_unloaded"))
            for q in queries for s in q["runs"])
        save_one = (res["save"]["loaded_phases"] == {"embed": {"embed": "cpu"}}
                    and res["save"]["after_request_unloaded"] and res["save"]["device"] == "cpu")
        # extra check: the saved 9th fact is findable in the same sequential mode
        extra = search("Where is the test bench?", session="phase9-mem-seq-cpu-extra", sample=True)
        extra_s = summarize_search(extra, "second floor")
        res["extra_search"] = extra_s
        log.log(f"extra search (9th fact): top1={extra_s['top1_hit']} elapsed={extra_s['elapsed_s']}s "
                f"loaded={extra_s['loaded_phases']} timings={extra_s['timings_ms']}")
        res["child_startup_extra_s"] = child_starts_from_history(load_history_since(stats_memory(), 2))
        res["stats_after"] = stats_memory()
        res["after_all"] = p.snapshot()
        snaps = [res["idle"], res["after_all"]]
        peaks = [res["save"].get("peak")] + [x.get("peak") for q in queries for x in q["runs"]] + [extra_s.get("peak")]
        pg, pr = collect_peaks(snaps, peaks)
        res["budget"] = {"baseline_gpu_mib": (res["idle"].get("gpu") or {}).get("used_mib"),
                         "baseline_ram_gb": (res["idle"].get("ram") or {}).get("used_gb"),
                         "peak_gpu_mib": pg, "peak_ram_gb": pr, "ram_limit_gb": 19.2,
                         "gpu_ok": pg is not None and pg <= 12288, "ram_ok": pr is not None and pr <= 19.2}
        walls = [x["elapsed_s"] for q in queries for x in q["runs"]]
        res["summary"].update({
            "sequential_one_at_a_time_all_searches": seq_ok,
            "save_one_at_a_time": save_one,
            "extra_9th_fact_top1": extra_s["top1_hit"],
            "facts_after_save": (res["stats_after"].get("counts") or {}).get("facts"),
            "search_wall_s_min_max": [round(min(walls), 3), round(max(walls), 3)],
            "search_wall_s_mean": round(sum(walls) / len(walls), 3),
            "budget_gpu_ok": res["budget"]["gpu_ok"], "budget_ram_ok": res["budget"]["ram_ok"]})
        res["summary"]["pass"] = bool(seq_ok and save_one and res["summary"]["all_top1"]
                                      and res["summary"]["all_top3"] and extra_s["top1_hit"]
                                      and res["budget"]["gpu_ok"] and res["budget"]["ram_ok"])
        log.log("child startup values (s): " + json.dumps(res["child_startup_values_s"]))
        log.log("recall summary: " + json.dumps(res["summary"]))
        log.log("budget: " + json.dumps(res["budget"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("SEQ CPU ERROR: " + res["error"])
        import traceback
        log.log(traceback.format_exc()[-1500:])
    finally:
        res["cleanup"] = cleanup_all(memory, None, None, None)
        if tmp is not None:
            res["temp_removed"] = remove_temp(tmp)
        res["live_db_after"] = {"bytes": LIVE_DB.stat().st_size, "sha256": sha256(LIVE_DB)}
        res["live_db_unchanged"] = res["live_db_after"]["sha256"] == res["live_db_before"]["sha256"]
        res["finished"] = p.now()
        log.log(f"live DB unchanged={res['live_db_unchanged']} temp_removed={res.get('temp_removed')} "
                f"cleanup={json.dumps((res.get('cleanup') or {}).get('addons', {}).get('final'))}")
        log.log(f"=== Phase 9 Part 2A sequential CPU done {p.now()} ===")
        p.write_json(p.LOGS / "phase9-mem-seq-cpu.json", res)
        log.close()


SECTIONS = {"recall": section_recall, "long261k": section_long261k, "large_set": section_large_set,
            "mode_c": section_mode_c, "mode_d": section_mode_d, "seq_cpu": section_seq_cpu}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in SECTIONS:
        raise SystemExit(f"usage: phase9_memory.py <{'|'.join(SECTIONS)}>")
    SECTIONS[sys.argv[1]]()


if __name__ == "__main__":
    main()
