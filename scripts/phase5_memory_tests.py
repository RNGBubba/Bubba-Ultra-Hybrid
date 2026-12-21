#!/usr/bin/env python3
"""Phase 5 memory tests: recall, router rules 3/6, Mode A + GPU pair, Mode B Ornith
tool path (CPU/RAM policy), Mode D 256k + memory pair budget, Mode C on-demand pair.

Run one section at a time:  python -B scripts/phase5_memory_tests.py <section>
Sections: recall | mode_a | mode_b | mode_d | mode_c
Evidence: logs/phase5-<section>.txt and logs/phase5-<section>.json
"""
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p  # noqa: E402
import phase3_common as c  # noqa: E402

SERVICE = p.SERVICE_URL
TOOL_PATHS = {"memory_save": "/tools/memory_save", "memory_search": "/tools/memory_search",
              "memory_get": "/tools/memory_get", "graph_lookup": "/tools/graph_lookup"}

RECALL_FACTS = [
    {"text": "The launch code is cedar-42.", "triples": [["Launch Code", "is", "cedar-42"]],
     "entities": ["Launch Code", "cedar-42"], "session": "recall-1", "source": "recall-test"},
    {"text": "mrbubba keeps the lab key in the blue drawer.", "entities": ["mrbubba", "lab key"],
     "session": "recall-1", "source": "recall-test"},
    {"text": "The backup generator runs on propane and starts every Sunday at 06:00.",
     "entities": ["backup generator"], "session": "recall-1", "source": "recall-test"},
    {"text": "Project Nightingale uses port 8443 for the internal dashboard.",
     "triples": [["Project Nightingale", "uses_port", "8443"]],
     "entities": ["Project Nightingale", "8443"], "session": "recall-2", "source": "recall-test"},
    {"text": "The spare GPU is an RTX 3060 stored in the server rack.",
     "entities": ["RTX 3060", "server rack"], "session": "recall-2", "source": "recall-test"},
    {"text": "The RTX 3060 card sends heat readings to the monitoring station.",
     "triples": [["RTX 3060", "connected_to", "monitoring station"]],
     "entities": ["RTX 3060", "monitoring station"], "session": "recall-2", "source": "recall-test"},
]

RECALL_QUERIES = [
    ("q1", "What is the launch code?", "cedar-42"),
    ("q2", "Where does mrbubba keep the lab key?", "blue drawer"),
    ("q3", "When does the backup generator start?", "Sunday"),
    ("q4", "Which port does Project Nightingale use?", "8443"),
    ("q5", "Which GPU is stored in the server rack?", "RTX 3060"),
    ("q6", "What does the RTX 3060 connect to?", "monitoring station"),
]

SYSTEM_TOOLS = (
    "You are Bubba, a helpful assistant with long-term memory tools. "
    "When the user asks you to remember or save something, call memory_save with the exact fact. "
    "When the user asks about something saved before, call memory_search first and answer from the tool result. "
    "Answer in one short sentence."
)


class Tee:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(self.path, "w", encoding="utf-8")

    def log(self, msg):
        line = str(msg)
        print(line, flush=True)
        self.f.write(line + "\n")
        self.f.flush()

    def close(self):
        try:
            self.f.close()
        except Exception:
            pass


class Service:
    def __init__(self, log_name, config=None):
        self.log_name = log_name
        self.config = config
        self.proc = None
        self.logf = None

    def start(self, timeout=30):
        self.logf = open(p.LOGS / self.log_name, "w", encoding="utf-8")
        cmd = [sys.executable, "-B", str(p.ROOT / "scripts/memory_service.py")]
        if self.config:
            cmd += ["--config", str(self.config)]
        self.proc = subprocess.Popen(
            cmd, cwd=str(p.ROOT), stdout=self.logf, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            st, body, _e = p.http_request("GET", SERVICE + "/health", timeout=1.5)
            if st == 200:
                return {"start_s": round(time.perf_counter() - t0, 3), "health": body}
            if self.proc.poll() is not None:
                raise RuntimeError(f"memory service exited code={self.proc.returncode}: {p.tail(p.LOGS / self.log_name, 15)}")
            time.sleep(0.1)
        raise RuntimeError("memory service health timeout: " + "\n".join(p.tail(p.LOGS / self.log_name, 15)))

    def stop(self):
        st, body, _e = p.http_request("POST", SERVICE + "/admin/shutdown", {}, timeout=15)
        try:
            self.proc.wait(timeout=15)
        except Exception:
            self.proc.kill()
        if self.logf:
            try:
                self.logf.close()
            except Exception:
                pass
        time.sleep(0.4)
        return {"shutdown_status": st, "exit_code": self.proc.returncode, "body": body}


class Sampler(threading.Thread):
    def __init__(self, interval=0.4):
        super().__init__(daemon=True)
        self.interval = interval
        self.stop_event = threading.Event()
        self.samples = []
        self.t0 = time.perf_counter()

    def run(self):
        while not self.stop_event.is_set():
            g = p.gpu_mem() or {}
            r = p.ram_status() or {}
            self.samples.append({"t": round(time.perf_counter() - self.t0, 2),
                                 "gpu_used_mib": g.get("used_mib"), "ram_used_gb": r.get("used_gb")})
            self.stop_event.wait(self.interval)

    def stop(self):
        self.stop_event.set()
        self.join(timeout=5)

    def summary(self):
        gv = [s["gpu_used_mib"] for s in self.samples if s["gpu_used_mib"] is not None]
        rv = [s["ram_used_gb"] for s in self.samples if s["ram_used_gb"] is not None]
        return {"samples": len(self.samples),
                "gpu_max_mib": max(gv) if gv else None, "gpu_min_mib": min(gv) if gv else None,
                "ram_max_gb": max(rv) if rv else None, "ram_min_gb": min(rv) if rv else None}


def jreq(method, url, body=None, timeout=180):
    return p.http_request(method, url, body, timeout=timeout)


def svc_call(path, body, timeout=180, sample=True, method="POST"):
    smp = Sampler() if sample else None
    if smp:
        smp.start()
    st, resp, el = jreq(method, SERVICE + path, body, timeout=timeout)
    if smp:
        smp.stop()
    out = {"status": st, "elapsed_s": el, "response": resp}
    if smp:
        out["peak"] = smp.summary()
    return out


def summary_search(res):
    r = res.get("response") or {}
    policy = r.get("policy") or {}
    return {
        "status": res.get("status"), "elapsed_s": res.get("elapsed_s"),
        "ok": r.get("ok"), "error": r.get("error"),
        "device": policy.get("device"), "keep_both": policy.get("keep_both"),
        "ephemeral": policy.get("ephemeral"), "llama_swap_running": policy.get("llama_swap_running"),
        "gpu_at_policy": (policy.get("gpu") or {}).get("used_mib"),
        "ram_at_policy": (policy.get("ram") or {}).get("used_gb"),
        "loaded_phases": r.get("loaded_phases"), "after_request_unloaded": r.get("after_request_unloaded"),
        "timings_ms": r.get("timings_ms"), "candidate_count": r.get("candidate_count"),
        "graph_paths_count": len(r.get("graph_paths") or []),
        "top": [(x.get("rank"), x.get("fact_id"), x.get("text"), x.get("rerank_score")) for x in (r.get("results") or [])],
        "peak": res.get("peak"),
    }


def warm_model(model_id, upstream_port, prompt="Reply with OK.", max_tokens=4, timeout=300):
    r = c.timed_load(model_id, upstream_port, max_tokens=max_tokens, prompt=prompt, timeout=timeout)
    return {"model": r.get("model"), "load_to_ready_s": r.get("load_to_ready_s"),
            "request_wall_s": r.get("request_wall_s"), "status": r.get("status"),
            "reply": r.get("reply"), "running": r.get("running"),
            "gpu": r.get("gpu_after"), "ram": r.get("ram_after")}


def snapshot():
    return {"time": p.now(), "gpu": p.gpu_mem(), "ram": p.ram_status(),
            "running": [r.get("model") for r in (c.swap_running() or [])],
            "llama_server": c.llama_server_count() if callable(c.llama_server_count) else None}


def get_tools():
    st, body, _e = jreq("GET", SERVICE + "/tools", timeout=10)
    if st != 200 or not isinstance(body, dict):
        raise RuntimeError(f"GET /tools failed {st}: {body}")
    return body.get("tools") or []


def run_tool_chat(model, messages, tools, max_rounds=4, max_tokens=256, timeout=900, session="", tag=""):
    transcript = [dict(m) for m in messages]
    res = {"model": model, "tag": tag, "session": session, "rounds": [], "started": p.now()}
    events = []
    smp = Sampler()
    smp.start()
    t0 = time.perf_counter()
    final = None
    try:
        for r in range(max_rounds):
            body = {"model": model, "messages": transcript, "tools": tools, "tool_choice": "auto",
                    "temperature": 0, "seed": 42, "max_tokens": max_tokens,
                    "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}}
            st, resp, el = jreq("POST", c.FRONT + "/v1/chat/completions", body, timeout=timeout)
            rd = {"round": r + 1, "status": st, "elapsed_s": el}
            if st != 200 or not isinstance(resp, dict):
                rd["error"] = str(resp)[:600]
                res["rounds"].append(rd)
                break
            choice = (resp.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            rd["content"] = msg.get("content") or ""
            rd["reasoning_chars"] = len(msg.get("reasoning_content") or "")
            rd["finish_reason"] = choice.get("finish_reason")
            rd["usage"] = resp.get("usage")
            tcs = msg.get("tool_calls") or []
            rd["tool_calls"] = []
            if not tcs:
                transcript.append({"role": "assistant", "content": msg.get("content") or ""})
                final = msg.get("content") or ""
                res["rounds"].append(rd)
                break
            transcript.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": tcs})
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
                path = TOOL_PATHS.get(name)
                if path:
                    st2, r2, el2 = jreq("POST", SERVICE + path, args, timeout=180)
                else:
                    st2, r2, el2 = 400, {"ok": False, "error": f"unknown tool {name}"}, 0.0
                ev = {"round": r + 1, "tool": name, "arguments": args, "status": st2, "elapsed_s": el2,
                      "ok": r2.get("ok") if isinstance(r2, dict) else None,
                      "policy_device": ((r2 or {}).get("policy") or {}).get("device") if isinstance(r2, dict) else None,
                      "policy_keep_both": ((r2 or {}).get("policy") or {}).get("keep_both") if isinstance(r2, dict) else None,
                      "policy_ephemeral": ((r2 or {}).get("policy") or {}).get("ephemeral") if isinstance(r2, dict) else None,
                      "after_request_unloaded": bool((r2 or {}).get("after_request_unloaded")) if isinstance(r2, dict) else None,
                      "timings_ms": (r2 or {}).get("timings_ms") if isinstance(r2, dict) else None,
                      "result_preview": json.dumps(r2, ensure_ascii=False)[:500] if isinstance(r2, dict) else str(r2)[:300]}
                if name == "memory_search" and isinstance(r2, dict):
                    ev["top_texts"] = [x.get("text") for x in (r2.get("results") or [])][:3]
                if name == "memory_save" and isinstance(r2, dict):
                    ev["fact_ids"] = r2.get("fact_ids")
                rd["tool_calls"].append({"name": name, "arguments": args})
                events.append(ev)
                transcript.append({"role": "tool", "tool_call_id": tc.get("id"),
                                   "content": json.dumps(r2, ensure_ascii=False)[:4000]})
            res["rounds"].append(rd)
        else:
            final = res["rounds"][-1].get("content") if res["rounds"] else ""
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
    smp.stop()
    res["elapsed_s"] = round(time.perf_counter() - t0, 2)
    res["peak"] = smp.summary()
    res["events"] = events
    res["final_content"] = final
    res["finished"] = p.now()
    return res


def stop_everything(service):
    out = {}
    try:
        if service is not None:
            out["service_stop"] = service.stop()
    except Exception as e:
        out["service_stop_error"] = f"{type(e).__name__}: {e}"
    try:
        out["swap_unload"] = c.unload_all() if c.health_ok(8080, 0.5) else None
    except Exception as e:
        out["swap_unload_error"] = f"{type(e).__name__}: {e}"
    c.kill_all()
    time.sleep(1.0)
    out["final"] = {"gpu": p.gpu_mem(), "ram": p.ram_status(),
                    "llama_server": c.llama_server_count(), "llama_swap": c.swap_count()}
    return out


def wait_idle_health(port, timeout=20):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        st, _b, _e = p.http_request("GET", f"http://127.0.0.1:{port}/health", timeout=1)
        if st == 200:
            return True
        time.sleep(0.1)
    return False


# ------------------------------------------------------------------ sections
def section_recall():
    log = Tee(p.LOGS / "phase5-recall.txt")
    res = {"started": p.now(), "facts": RECALL_FACTS, "queries": []}
    service = None
    try:
        c.kill_all()
        time.sleep(1.0)
        service = Service("phase5-recall-service.stdout.log")
        res["service_start"] = service.start()
        res["before_gpu"] = p.gpu_mem()
        res["before_ram"] = p.ram_status()
        log.log(f"=== Phase 5 recall test started {p.now()} ===")
        log.log(f"service start: {json.dumps(res['service_start'])}")
        log.log(f"before: gpu={res['before_gpu']} ram={res['before_ram']}")
        saves = []
        for i, f in enumerate(RECALL_FACTS):
            r = svc_call("/tools/memory_save", f, timeout=180, sample=(i == 0))
            rr = r.get("response") or {}
            s = {"status": r["status"], "elapsed_s": r["elapsed_s"], "ok": rr.get("ok"),
                 "fact_ids": rr.get("fact_ids"), "raw_id": rr.get("raw_id"), "episode_id": rr.get("episode_id"),
                 "summary_id": rr.get("summary_id"), "entities": rr.get("entities"),
                 "device": (rr.get("policy") or {}).get("device"),
                 "loaded_during": rr.get("loaded_during"), "timings_ms": rr.get("timings_ms"),
                 "error": rr.get("error")}
            saves.append(s)
            log.log(f"  save {i + 1}: ok={s['ok']} facts={s['fact_ids']} device={s['device']} "
                    f"elapsed={s['elapsed_s']}s embed_ms={(s['timings_ms'] or {}).get('embed')} err={s['error']}")
        res["saves"] = saves
        # check six tiers + graph
        st, stats, _e = jreq("GET", SERVICE + "/stats", timeout=30)
        res["stats"] = {"status": st, "counts": (stats or {}).get("counts"), "six_tiers": (stats or {}).get("six_tiers"),
                        "graph": (stats or {}).get("graph"), "db_bytes": (stats or {}).get("db_bytes"),
                        "manager_loaded": ((stats or {}).get("manager") or {}).get("loaded"),
                        "load_history": ((stats or {}).get("manager") or {}).get("load_history")}
        log.log(f"stats counts: {json.dumps(res['stats']['counts'])} db_bytes={res['stats']['db_bytes']}")
        log.log(f"six tiers: {sorted((res['stats']['six_tiers'] or {}).keys())}")
        st, gl, _e = jreq("POST", SERVICE + "/tools/graph_lookup", {"entity": "mrbubba", "hops": 2}, timeout=30)
        res["graph_lookup_mrbubba"] = {"status": st, "nodes": len((gl or {}).get("nodes") or []),
                                       "edges": len((gl or {}).get("edges") or []),
                                       "paths": (gl or {}).get("paths", [])[:10],
                                       "facts": [f.get("text") for f in ((gl or {}).get("facts") or [])]}
        log.log(f"graph_lookup mrbubba: nodes={res['graph_lookup_mrbubba']['nodes']} edges={res['graph_lookup_mrbubba']['edges']} "
                f"paths={len(res['graph_lookup_mrbubba']['paths'])} facts={res['graph_lookup_mrbubba']['facts']}")
        st, gl2, _e = jreq("POST", SERVICE + "/tools/graph_lookup", {"entity": "RTX 3060", "hops": 2}, timeout=30)
        res["graph_lookup_rtx"] = {"status": st, "nodes": len((gl2 or {}).get("nodes") or []),
                                   "paths": (gl2 or {}).get("paths", [])[:10],
                                   "facts": [f.get("text") for f in ((gl2 or {}).get("facts") or [])]}
        log.log(f"graph_lookup RTX 3060: nodes={res['graph_lookup_rtx']['nodes']} paths={len(res['graph_lookup_rtx']['paths'])} facts={res['graph_lookup_rtx']['facts']}")

        queries_out = []
        for qid, qtext, expect in RECALL_QUERIES:
            runs = []
            for run_i in range(3):
                r = svc_call("/tools/memory_search", {"query": qtext, "k": 3, "session": "recall-search"},
                             timeout=180, sample=(run_i == 0))
                s = summary_search(r)
                top_texts = [t[2] for t in s["top"]]
                top1 = (s["top"][0][2] if s["top"] else "") or ""
                s["run"] = run_i + 1
                s["expected"] = expect
                s["top1_hit"] = expect.lower() in top1.lower()
                s["any_top3_hit"] = any(expect.lower() in (t or "").lower() for t in top_texts)
                s["expected_rank"] = next((t[0] for t in s["top"] if expect.lower() in ((t[2] or "").lower())), None)
                runs.append(s)
                log.log(f"  {qid} run {run_i + 1}: ok={s['ok']} top1_hit={s['top1_hit']} rank={s['expected_rank']} "
                        f"elapsed={s['elapsed_s']}s timings={s['timings_ms']} gpu={s['gpu_at_policy']} ram={s['ram_at_policy']} "
                        f"device={s['device']} loaded={s['loaded_phases']} top={[(t[0], t[2]) for t in s['top']]}")
            queries_out.append({"id": qid, "query": qtext, "expected": expect, "runs": runs,
                                "top1_hits": sum(1 for x in runs if x["top1_hit"]),
                                "top3_hits": sum(1 for x in runs if x["any_top3_hit"]),
                                "mean_elapsed_s": round(sum(x["elapsed_s"] for x in runs) / len(runs), 3),
                                "mean_embed_ms": round(sum(((x["timings_ms"] or {}).get("embed") or 0) for x in runs) / len(runs), 2),
                                "mean_rerank_ms": round(sum(((x["timings_ms"] or {}).get("rerank") or 0) for x in runs) / len(runs), 2),
                                "mean_total_timings_ms": round(sum(((x["timings_ms"] or {}).get("total") or 0) for x in runs) / len(runs), 2)})
        res["queries"] = queries_out
        st, stats2, _e = jreq("GET", SERVICE + "/stats", timeout=30)
        res["stats_after"] = {"counts": (stats2 or {}).get("counts"), "db_bytes": (stats2 or {}).get("db_bytes")}
        res["summary"] = {
            "queries": len(queries_out),
            "runs_per_query": 3,
            "top1_hits": sum(q["top1_hits"] for q in queries_out),
            "top3_hits": sum(q["top3_hits"] for q in queries_out),
            "total_runs": sum(len(q["runs"]) for q in queries_out),
            "all_top1": all(q["top1_hits"] == 3 for q in queries_out),
            "all_top3": all(q["top3_hits"] == 3 for q in queries_out),
        }
        log.log("recall summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("RECALL ERROR: " + res["error"])
    finally:
        res["cleanup"] = stop_everything(service)
        res["finished"] = p.now()
        log.log("cleanup: " + json.dumps(res["cleanup"]["final"]))
        log.log(f"=== Phase 5 recall test done {p.now()} ===")
        p.write_json(p.LOGS / "phase5-recall.json", res)
        log.close()


def section_mode_a():
    log = Tee(p.LOGS / "phase5-mode-a.txt")
    res = {"started": p.now()}
    swap = None
    service = None
    try:
        c.kill_all()
        time.sleep(1.0)
        log.log(f"=== Phase 5 Mode A + GPU memory pair test started {p.now()} ===")
        res["idle_gpu"] = p.gpu_mem()
        res["idle_ram"] = p.ram_status()
        swap = c.Swap(p.LOGS / "phase5-swap-mode-a.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = warm_model("bubba-4b", 8081)
        res["warm_slot"] = warm_model("bubba-slot", 8082, prompt="Say OK.")
        res["mode_a_baseline"] = snapshot()
        log.log(f"Mode A baseline: gpu={res['mode_a_baseline']['gpu']} ram={res['mode_a_baseline']['ram']} running={res['mode_a_baseline']['running']}")

        service = Service("phase5-mode-a-service.stdout.log")
        res["service_start"] = service.start()
        # Router rules 3 and 6 with the real slot model.
        router_out = {}
        for tag in ("r03", "x02"):
            cmd = [sys.executable, "-B", str(p.ROOT / "scripts/router.py"),
                   "--prompt-file", str(p.ROOT / "config/router-fixed-prompts.json"), "--tag", tag]
            r = subprocess.run(cmd, cwd=str(p.ROOT), capture_output=True, text=True, timeout=120)
            try:
                parsed = json.loads(r.stdout)
            except Exception:
                parsed = {"raw_stdout": r.stdout[:800], "stderr": r.stderr[:400]}
            router_out[tag] = {"exit": r.returncode, "rule": parsed.get("rule"), "mode": parsed.get("mode"),
                               "address": parsed.get("address"), "available": parsed.get("available"),
                               "targets": parsed.get("targets"), "slot_label": parsed.get("slot_label"),
                               "slot_reply": (parsed.get("slot") or {}).get("reply"),
                               "reason": parsed.get("reason"),
                               "memory_service": parsed.get("memory_service")}
            log.log(f"router {tag}: exit={r.returncode} rule={router_out[tag]['rule']} mode={router_out[tag]['mode']} "
                    f"address={router_out[tag]['address']} available={router_out[tag]['available']} "
                    f"slot_label={router_out[tag]['slot_label']!r}")
        res["router_rules_3_6"] = router_out

        # Pair loading + searches on GPU beside Mode A (3 runs x 3 queries).
        queries = []
        for qid, qtext, expect in [("q1", "What is the launch code?", "cedar-42"),
                                   ("q4", "Which port does Project Nightingale use?", "8443"),
                                   ("q6", "What does the RTX 3060 connect to?", "monitoring station")]:
            runs = []
            for i in range(3):
                r = svc_call("/tools/memory_search", {"query": qtext, "k": 3, "session": "mode-a-search"},
                             timeout=180, sample=(i == 0))
                s = summary_search(r)
                top1 = (s["top"][0][2] if s["top"] else "") or ""
                s["run"] = i + 1
                s["top1_hit"] = expect.lower() in top1.lower()
                runs.append(s)
                log.log(f"  search {qid} run {i + 1}: ok={s['ok']} hit={s['top1_hit']} elapsed={s['elapsed_s']}s "
                        f"device={s['device']} keep_both={s['keep_both']} ephemeral={s['ephemeral']} "
                        f"timings={s['timings_ms']} loaded={s['loaded_phases']} peak={s['peak']}")
            queries.append({"id": qid, "query": qtext, "expected": expect, "runs": runs,
                            "hits": sum(1 for x in runs if x["top1_hit"])})
        res["searches"] = queries
        st, stats, _e = jreq("GET", SERVICE + "/stats", timeout=30)
        res["stats_with_pair"] = {"counts": (stats or {}).get("counts"),
                                  "manager_loaded": ((stats or {}).get("manager") or {}).get("loaded"),
                                  "load_history": ((stats or {}).get("manager") or {}).get("load_history")}
        res["after_pair_load"] = snapshot()
        log.log(f"after pair load: gpu={res['after_pair_load']['gpu']} ram={res['after_pair_load']['ram']} running={res['after_pair_load']['running']}")

        # Memory tool path through 4B: Session A saves, new Session B searches and answers.
        tools = get_tools()
        sess_a = run_tool_chat(
            "bubba-4b",
            [{"role": "system", "content": SYSTEM_TOOLS},
             {"role": "user", "content": "Remember this fact for later: the greenhouse door code is maple-77."}],
            tools, session="tool-4b-save", tag="4b-save")
        log.log(f"4B Session A: events={[(e['tool'], e['arguments']) for e in sess_a['events']]} final={sess_a.get('final_content')!r} elapsed={sess_a['elapsed_s']}s peak={sess_a['peak']} error={sess_a.get('error')}")
        sess_b = run_tool_chat(
            "bubba-4b",
            [{"role": "system", "content": SYSTEM_TOOLS},
             {"role": "user", "content": "What is the greenhouse door code? Search your memory and answer."}],
            tools, session="tool-4b-search", tag="4b-search")
        final_b = (sess_b.get("final_content") or "")
        log.log(f"4B Session B: events={[(e['tool'], e['arguments'], e.get('top_texts')) for e in sess_b['events']]} final={final_b!r} elapsed={sess_b['elapsed_s']}s peak={sess_b['peak']} error={sess_b.get('error')}")
        search_called = any(e["tool"] == "memory_search" for e in sess_b["events"])
        res["tool_4b"] = {
            "session_a": sess_a, "session_b": sess_b,
            "save_called": any(e["tool"] == "memory_save" for e in sess_a["events"]),
            "search_called": search_called,
            "answer_has_code": "maple-77" in final_b.lower(),
            "tool_result_has_code": any("maple-77" in " ".join(e.get("top_texts") or []).lower() for e in sess_b["events"]),
        }
        res["tool_4b"]["pass"] = bool(res["tool_4b"]["save_called"] and res["tool_4b"]["search_called"]
                                       and res["tool_4b"]["answer_has_code"])
        log.log("4B tool path: " + json.dumps({k: res["tool_4b"][k] for k in ("save_called", "search_called", "answer_has_code", "tool_result_has_code", "pass")}))
        res["after_tools"] = snapshot()
        res["after_tools_gpu"] = p.gpu_mem()
        log.log(f"after tools: gpu={res['after_tools_gpu']} ram={p.ram_status()} running={res['after_tools']['running']}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("MODE A ERROR: " + res["error"])
    finally:
        if swap is not None:
            try:
                res["swap_unload"] = c.unload_all() if c.health_ok(8080, 0.5) else None
            except Exception as e:
                res["swap_unload_error"] = str(e)
        res["cleanup"] = stop_everything(service)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        res["finished"] = p.now()
        log.log("cleanup: " + json.dumps(res["cleanup"]["final"]))
        log.log(f"=== Phase 5 Mode A test done {p.now()} ===")
        p.write_json(p.LOGS / "phase5-mode-a.json", res)
        log.close()


def section_mode_b():
    log = Tee(p.LOGS / "phase5-mode-b.txt")
    res = {"started": p.now()}
    swap = None
    service = None
    try:
        c.kill_all()
        time.sleep(1.0)
        log.log(f"=== Phase 5 Mode B (Ornith) memory tool test started {p.now()} ===")
        res["idle_gpu"] = p.gpu_mem()
        res["idle_ram"] = p.ram_status()
        swap = c.Swap(p.LOGS / "phase5-swap-mode-b.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_9b"] = warm_model("bubba-9b", 8083, timeout=300)
        res["warm_4b_coding"] = warm_model("bubba-4b-coding", 8081)
        res["mode_b_baseline"] = snapshot()
        log.log(f"Mode B baseline: gpu={res['mode_b_baseline']['gpu']} ram={res['mode_b_baseline']['ram']} running={res['mode_b_baseline']['running']}")

        service = Service("phase5-mode-b-service.stdout.log")
        res["service_start"] = service.start()

        r = svc_call("/tools/memory_search", {"query": "What is the launch code?", "k": 3, "session": "mode-b-search"},
                     timeout=240, sample=True)
        s = summary_search(r)
        top1 = (s["top"][0][2] if s["top"] else "") or ""
        s["top1_hit"] = "cedar-42" in top1.lower()
        res["direct_search"] = s
        log.log(f"direct search (Mode B): ok={s['ok']} hit={s['top1_hit']} elapsed={s['elapsed_s']}s device={s['device']} "
                f"keep_both={s['keep_both']} ephemeral={s['ephemeral']} loaded_phases={s['loaded_phases']} "
                f"after_unload={bool(s['after_request_unloaded'])} timings={s['timings_ms']} peak={s['peak']}")

        tools = get_tools()
        sess_a = run_tool_chat(
            "bubba-9b",
            [{"role": "system", "content": SYSTEM_TOOLS},
             {"role": "user", "content": "Remember this fact for later: the observatory door code is birch-31."}],
            tools, session="tool-ornith-save", tag="ornith-save", timeout=900)
        log.log(f"Ornith Session A: events={[(e['tool'], e['arguments'], e.get('policy_device'), e.get('after_request_unloaded')) for e in sess_a['events']]} final={sess_a.get('final_content')!r} elapsed={sess_a['elapsed_s']}s peak={sess_a['peak']} error={sess_a.get('error')}")
        sess_b = run_tool_chat(
            "bubba-9b",
            [{"role": "system", "content": SYSTEM_TOOLS},
             {"role": "user", "content": "What is the observatory door code? Search your memory and answer."}],
            tools, session="tool-ornith-search", tag="ornith-search", timeout=900)
        final_b = (sess_b.get("final_content") or "")
        log.log(f"Ornith Session B: events={[(e['tool'], e['arguments'], e.get('top_texts'), e.get('policy_device'), e.get('after_request_unloaded')) for e in sess_b['events']]} final={final_b!r} elapsed={sess_b['elapsed_s']}s peak={sess_b['peak']} error={sess_b.get('error')}")
        res["tool_ornith"] = {
            "session_a": sess_a, "session_b": sess_b,
            "save_called": any(e["tool"] == "memory_save" for e in sess_a["events"]),
            "search_called": any(e["tool"] == "memory_search" for e in sess_b["events"]),
            "answer_has_code": "birch-31" in final_b.lower(),
            "tool_result_has_code": any("birch-31" in " ".join(e.get("top_texts") or []).lower() for e in sess_b["events"]),
        }
        res["tool_ornith"]["pass"] = bool(res["tool_ornith"]["save_called"] and res["tool_ornith"]["search_called"]
                                           and res["tool_ornith"]["answer_has_code"])
        log.log("Ornith tool path: " + json.dumps({k: res["tool_ornith"][k] for k in ("save_called", "search_called", "answer_has_code", "tool_result_has_code", "pass")}))
        res["after_tools"] = snapshot()
        st, stats, _e = jreq("GET", SERVICE + "/stats", timeout=30)
        res["stats"] = {"counts": (stats or {}).get("counts"),
                        "load_history": ((stats or {}).get("manager") or {}).get("load_history"),
                        "loaded": ((stats or {}).get("manager") or {}).get("loaded")}
        log.log(f"after tools: gpu={res['after_tools']['gpu']} ram={res['after_tools']['ram']} running={res['after_tools']['running']} loaded={res['stats']['loaded']}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("MODE B ERROR: " + res["error"])
    finally:
        if swap is not None:
            try:
                res["swap_unload"] = c.unload_all() if c.health_ok(8080, 0.5) else None
            except Exception as e:
                res["swap_unload_error"] = str(e)
        res["cleanup"] = stop_everything(service)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        res["finished"] = p.now()
        log.log("cleanup: " + json.dumps(res["cleanup"]["final"]))
        log.log(f"=== Phase 5 Mode B test done {p.now()} ===")
        p.write_json(p.LOGS / "phase5-mode-b.json", res)
        log.close()


def section_mode_d():
    log = Tee(p.LOGS / "phase5-mode-d.txt")
    res = {"started": p.now()}
    swap = None
    service = None
    try:
        c.kill_all()
        time.sleep(1.0)
        log.log(f"=== Phase 5 Mode D (256k) + CPU/RAM memory pair budget test started {p.now()} ===")
        res["idle_gpu"] = p.gpu_mem()
        res["idle_ram"] = p.ram_status()
        swap = c.Swap(p.LOGS / "phase5-swap-mode-d.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_256k"] = warm_model("bubba-4b-256k", 8081, timeout=420, prompt="Reply with OK.")
        res["warm_slot_256k"] = warm_model("bubba-slot-256k", 8082, prompt="Say OK.", timeout=300)
        res["mode_d_baseline"] = snapshot()
        log.log(f"Mode D baseline: gpu={res['mode_d_baseline']['gpu']} ram={res['mode_d_baseline']['ram']} running={res['mode_d_baseline']['running']}")

        service = Service("phase5-mode-d-service.stdout.log")
        res["service_start"] = service.start()

        runs = []
        for i in range(3):
            r = svc_call("/tools/memory_search", {"query": "What is the launch code?", "k": 3, "session": "mode-d-search"},
                         timeout=240, sample=True)
            s = summary_search(r)
            top1 = (s["top"][0][2] if s["top"] else "") or ""
            s["run"] = i + 1
            s["top1_hit"] = "cedar-42" in top1.lower()
            runs.append(s)
            log.log(f"  Mode D search run {i + 1}: ok={s['ok']} hit={s['top1_hit']} elapsed={s['elapsed_s']}s device={s['device']} "
                    f"keep_both={s['keep_both']} ephemeral={s['ephemeral']} loaded_phases={s['loaded_phases']} "
                    f"after_unload={bool(s['after_request_unloaded'])} timings={s['timings_ms']} peak={s['peak']}")
        extra = []
        for qtext, expect in [("Which port does Project Nightingale use?", "8443"),
                              ("What does the RTX 3060 connect to?", "monitoring station")]:
            r = svc_call("/tools/memory_search", {"query": qtext, "k": 3, "session": "mode-d-search"},
                         timeout=240, sample=True)
            s = summary_search(r)
            top1 = (s["top"][0][2] if s["top"] else "") or ""
            s["expected"] = expect
            s["top1_hit"] = expect.lower() in top1.lower()
            extra.append({"query": qtext, **s})
            log.log(f"  Mode D extra search {qtext!r}: ok={s['ok']} hit={s['top1_hit']} elapsed={s['elapsed_s']}s peak={s['peak']}")
        res["searches"] = runs
        res["extra_searches"] = extra

        # Short chat through the 256k model to confirm it still answers while the pair stays loaded.
        chat = c.front_chat("bubba-4b-256k", "Reply with the word ready.", max_tokens=8, thinking=False, timeout=300)
        res["short_chat_mode_d"] = {"status": chat.get("status"), "elapsed_s": chat.get("elapsed_s"),
                                    "content": chat.get("content"), "finish_reason": chat.get("finish_reason"),
                                    "error": chat.get("error")}
        log.log(f"  Mode D short chat: status={chat.get('status')} elapsed={chat.get('elapsed_s')}s content={chat.get('content')!r}")
        res["after_all"] = snapshot()
        st, stats, _e = jreq("GET", SERVICE + "/stats", timeout=30)
        res["stats"] = {"counts": (stats or {}).get("counts"),
                        "loaded": ((stats or {}).get("manager") or {}).get("loaded"),
                        "load_history": ((stats or {}).get("manager") or {}).get("load_history")}
        peaks_gpu = [x.get("peak", {}).get("gpu_max_mib") for x in runs if x.get("peak")]
        peaks_ram = [x.get("peak", {}).get("ram_max_gb") for x in runs if x.get("peak")]
        res["budget"] = {"vram_limit_mib": 11250, "ram_limit_gb": 19.2,
                         "gpu_peak_mib": max([v for v in peaks_gpu if v is not None], default=None),
                         "ram_peak_gb": max([v for v in peaks_ram if v is not None], default=None)}
        res["budget"]["gpu_ok"] = res["budget"]["gpu_peak_mib"] is not None and res["budget"]["gpu_peak_mib"] <= 11250
        res["budget"]["ram_ok"] = res["budget"]["ram_peak_gb"] is not None and res["budget"]["ram_peak_gb"] <= 19.2
        log.log("budget: " + json.dumps(res["budget"]))
        log.log(f"after all: gpu={res['after_all']['gpu']} ram={res['after_all']['ram']} running={res['after_all']['running']} loaded={res['stats']['loaded']}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("MODE D ERROR: " + res["error"])
    finally:
        if swap is not None:
            try:
                res["swap_unload"] = c.unload_all() if c.health_ok(8080, 0.5) else None
            except Exception as e:
                res["swap_unload_error"] = str(e)
        res["cleanup"] = stop_everything(service)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        res["finished"] = p.now()
        log.log("cleanup: " + json.dumps(res["cleanup"]["final"]))
        log.log(f"=== Phase 5 Mode D test done {p.now()} ===")
        p.write_json(p.LOGS / "phase5-mode-d.json", res)
        log.close()


def section_mode_c():
    log = Tee(p.LOGS / "phase5-mode-c.txt")
    res = {"started": p.now()}
    swap = None
    service = None
    try:
        c.kill_all()
        time.sleep(1.0)
        log.log(f"=== Phase 5 Mode C on-demand memory pair test started {p.now()} ===")
        res["idle_gpu"] = p.gpu_mem()
        res["idle_ram"] = p.ram_status()
        swap = c.Swap(p.LOGS / "phase5-swap-mode-c.log")
        swap.start()
        res["swap_start_s"] = swap.start_s

        # Transition safety: load Mode A, run a search so the pair is GPU-resident, then switch to Mode C.
        res["warm_4b"] = warm_model("bubba-4b", 8081)
        res["warm_slot"] = warm_model("bubba-slot", 8082, prompt="Say OK.")
        service = Service("phase5-mode-c-service.stdout.log")
        res["service_start"] = service.start()
        pre = svc_call("/tools/memory_search", {"query": "What is the launch code?", "k": 2, "session": "mode-c-pretest"},
                       timeout=180, sample=True)
        res["pre_swap_search"] = summary_search(pre)
        res["pre_swap_state"] = snapshot()
        log.log(f"pre-swap (Mode A + GPU pair): device={res['pre_swap_search']['device']} gpu={res['pre_swap_state']['gpu']} ram={res['pre_swap_state']['ram']} loaded={res['pre_swap_search']['loaded_phases']}")
        t_swap0 = time.perf_counter()
        smp = Sampler(interval=0.3)
        smp.start()
        load_c = c.timed_load("bubba-9b-long", 8083, max_tokens=8, timeout=420, prompt="Reply with OK.")
        smp.stop()
        res["swap_to_mode_c"] = {"load": {"model": load_c.get("model"), "load_to_ready_s": load_c.get("load_to_ready_s"),
                                         "request_wall_s": load_c.get("request_wall_s"), "status": load_c.get("status"),
                                         "reply": load_c.get("reply")},
                                 "elapsed_s": round(time.perf_counter() - t_swap0, 2),
                                 "peak": smp.summary()}
        time.sleep(1.2)
        st, stats_after_swap, _e = jreq("GET", SERVICE + "/stats", timeout=30)
        res["after_swap"] = {"gpu": p.gpu_mem(), "ram": p.ram_status(),
                             "running": [r.get("model") for r in (c.swap_running() or [])],
                             "memory_loaded": ((stats_after_swap or {}).get("manager") or {}).get("loaded"),
                             "ports_8085_8086": port_listeners()}
        log.log(f"swap to Mode C: load_to_ready={load_c.get('load_to_ready_s')}s status={load_c.get('status')} peak={res['swap_to_mode_c']['peak']}")
        log.log(f"after swap: gpu={res['after_swap']['gpu']} ram={res['after_swap']['ram']} running={res['after_swap']['running']} memory_loaded={res['after_swap']['memory_loaded']} listeners={res['after_swap']['ports_8085_8086']}")
        res["mode_c_baseline"] = snapshot()
        log.log(f"Mode C baseline: gpu={res['mode_c_baseline']['gpu']} ram={res['mode_c_baseline']['ram']} running={res['mode_c_baseline']['running']}")

        runs = []
        for i in range(3):
            r = svc_call("/tools/memory_search", {"query": "What is the launch code?", "k": 3, "session": "mode-c-search"},
                         timeout=300, sample=True)
            s = summary_search(r)
            top1 = (s["top"][0][2] if s["top"] else "") or ""
            s["run"] = i + 1
            s["top1_hit"] = "cedar-42" in top1.lower()
            runs.append(s)
            gaps = {"time": p.now(), "gpu": p.gpu_mem(), "ram": p.ram_status(),
                    "running": [x.get("model") for x in (c.swap_running() or [])],
                    "memory_loaded": service_loaded(), "listeners": port_listeners(),
                    "llama_server": c.llama_server_count()}
            s["after_gap"] = gaps
            log.log(f"  Mode C search run {i + 1}: ok={s['ok']} hit={s['top1_hit']} elapsed={s['elapsed_s']}s device={s['device']} "
                    f"keep_both={s['keep_both']} ephemeral={s['ephemeral']} loaded_phases={s['loaded_phases']} "
                    f"after_unload={bool(s['after_request_unloaded'])} timings={s['timings_ms']} peak={s['peak']}")
            log.log(f"    gap after run {i + 1}: gpu={gaps['gpu']} ram={gaps['ram']} running={gaps['running']} "
                    f"memory_loaded={gaps['memory_loaded']} listeners={gaps['listeners']} llama_server={gaps['llama_server']}")
        res["searches"] = runs
        # Short chat with Ornith after memory requests to confirm Mode C still answers.
        chat = c.front_chat("bubba-9b-long", "Reply with the word ready.", max_tokens=8, thinking=False, timeout=300)
        res["short_chat_mode_c"] = {"status": chat.get("status"), "elapsed_s": chat.get("elapsed_s"),
                                    "content": chat.get("content"), "finish_reason": chat.get("finish_reason"),
                                    "error": chat.get("error")}
        log.log(f"  Mode C short chat: status={chat.get('status')} elapsed={chat.get('elapsed_s')}s content={chat.get('content')!r}")
        res["after_all"] = snapshot()
        gaps_present = [bool(x["after_request_unloaded"]) for x in runs]
        peaks_gpu = [x.get("peak", {}).get("gpu_max_mib") for x in runs if x.get("peak")]
        peaks_ram = [x.get("peak", {}).get("ram_max_gb") for x in runs if x.get("peak")]
        res["summary"] = {
            "unloaded_after_every_request": all(gaps_present),
            "gpu_peak_mib": max([v for v in peaks_gpu if v is not None], default=None),
            "ram_peak_gb": max([v for v in peaks_ram if v is not None], default=None),
            "baseline_gpu_mib": (res["mode_c_baseline"]["gpu"] or {}).get("used_mib"),
            "baseline_ram_gb": (res["mode_c_baseline"]["ram"] or {}).get("used_gb"),
            "top1_hits": sum(1 for x in runs if x["top1_hit"]),
        }
        res["summary"]["gpu_ok"] = res["summary"]["gpu_peak_mib"] is not None and res["summary"]["gpu_peak_mib"] <= 12288
        res["summary"]["ram_ok"] = res["summary"]["ram_peak_gb"] is not None and res["summary"]["ram_peak_gb"] <= 19.2
        log.log("summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("MODE C ERROR: " + res["error"])
    finally:
        if swap is not None:
            try:
                res["swap_unload"] = c.unload_all() if c.health_ok(8080, 0.5) else None
            except Exception as e:
                res["swap_unload_error"] = str(e)
        res["cleanup"] = stop_everything(service)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        res["finished"] = p.now()
        log.log("cleanup: " + json.dumps(res["cleanup"]["final"]))
        log.log(f"=== Phase 5 Mode C test done {p.now()} ===")
        p.write_json(p.LOGS / "phase5-mode-c.json", res)
        log.close()


def section_seq_cpu():
    """Exercise the sequential CPU branch (one child server at a time).

    Uses a temporary config with gpu_min_free_mib forced high (so the policy picks CPU)
    and ram_limit_gb 1.0 (so keep_both is False: embed stops before rerank starts).
    Temporary DB lives in memory/_seq and is removed after the test."""
    log = Tee(p.LOGS / "phase5-seq-cpu.txt")
    res = {"started": p.now()}
    service = None
    tmpdir = p.MEMORY_DIR / "_seq"
    cfg_path = p.LOGS / "phase5-seq-cpu-config.json"
    try:
        c.kill_all()
        time.sleep(1.0)
        if tmpdir.exists():
            shutil.rmtree(tmpdir)
        tmpdir.mkdir(parents=True, exist_ok=True)
        cfg = json.loads(p.MEMORY_JSON.read_text(encoding="utf-8"))
        cfg["service"]["data_dir"] = str(tmpdir).replace("/", "\\")
        cfg["service"]["database"] = str(tmpdir / "seq.db").replace("/", "\\")
        cfg["service"]["gpu_min_free_mib"] = 999999
        cfg["service"]["ram_limit_gb"] = 1.0
        cfg["service"]["port"] = 8084
        cfg_path.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
        log.log(f"=== Phase 5 sequential CPU search test started {p.now()} ===")
        res["idle_gpu"] = p.gpu_mem()
        res["idle_ram"] = p.ram_status()
        res["forced_config"] = {"gpu_min_free_mib": 999999, "ram_limit_gb": 1.0}
        service = Service("phase5-seq-cpu-service.stdout.log", config=str(cfg_path))
        res["service_start"] = service.start()
        save = svc_call("/tools/memory_save", {
            "text": "The test bench is on the second floor.",
            "facts": ["The test bench is on the second floor."],
            "session": "seq-cpu", "source": "seq-cpu-test"}, timeout=180, sample=True)
        rs = save.get("response") or {}
        sp = rs.get("policy") or {}
        res["save"] = {"status": save.get("status"), "ok": rs.get("ok"), "device": sp.get("device"),
                       "keep_both": sp.get("keep_both"), "ephemeral": sp.get("ephemeral"),
                       "loaded_phases": rs.get("loaded_phases"),
                       "after_request_unloaded": bool(rs.get("after_request_unloaded")),
                       "timings_ms": rs.get("timings_ms"), "peak": save.get("peak")}
        log.log(f"save: ok={rs.get('ok')} device={sp.get('device')} keep_both={sp.get('keep_both')} "
                f"loaded_phases={rs.get('loaded_phases')} after_unload={bool(rs.get('after_request_unloaded'))} "
                f"timings={rs.get('timings_ms')} peak={save.get('peak')}")
        runs = []
        for i in range(3):
            r = svc_call("/tools/memory_search", {"query": "Where is the test bench?", "k": 2, "session": "seq-cpu-search"},
                         timeout=300, sample=(i == 0))
            s = summary_search(r)
            top1 = (s["top"][0][2] if s["top"] else "") or ""
            s["run"] = i + 1
            s["top1_hit"] = "second floor" in top1.lower()
            runs.append(s)
            log.log(f"  search run {i + 1}: ok={s['ok']} hit={s['top1_hit']} elapsed={s['elapsed_s']}s device={s['device']} "
                    f"keep_both={s['keep_both']} ephemeral={s['ephemeral']} loaded_phases={s['loaded_phases']} "
                    f"after_unload={bool(s['after_request_unloaded'])} timings={s['timings_ms']} peak={s['peak']} "
                    f"top={[(t[0], t[2]) for t in s['top']]}")
        res["searches"] = runs
        seq_ok = all(
            (s["device"] == "cpu" and s["keep_both"] is False and s["ephemeral"] is False
             and (s["loaded_phases"] or {}).get("embed") == {"embed": "cpu"}
             and (s["loaded_phases"] or {}).get("rerank") == {"rerank": "cpu"}
             and bool(s["after_request_unloaded"]))
            for s in runs)
        res["summary"] = {
            "sequential_one_at_a_time_in_all_searches": seq_ok,
            "top1_hits": sum(1 for s in runs if s["top1_hit"]),
            "runs": len(runs),
            "save_one_at_a_time": bool(res["save"]["loaded_phases"] == {"embed": {"embed": "cpu"}}
                                       and res["save"]["after_request_unloaded"]),
            "all_pass": bool(seq_ok and all(s["top1_hit"] for s in runs) and res["save"]["ok"]),
        }
        log.log("summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("SEQ CPU ERROR: " + res["error"])
    finally:
        res["cleanup"] = stop_everything(service)
        try:
            if tmpdir.exists():
                shutil.rmtree(tmpdir)
            if cfg_path.exists():
                cfg_path.unlink()
            res["temp_removed"] = not tmpdir.exists() and not cfg_path.exists()
        except Exception as e:
            res["temp_remove_error"] = str(e)
        res["finished"] = p.now()
        log.log("cleanup: " + json.dumps(res["cleanup"]["final"]))
        log.log(f"=== Phase 5 sequential CPU search test done {p.now()} ===")
        p.write_json(p.LOGS / "phase5-seq-cpu.json", res)
        log.close()


def port_listeners():
    import re
    try:
        r = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=15)
    except Exception:
        return {}
    out = {}
    for line in r.stdout.splitlines():
        m = re.match(r"\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)", line)
        if m and int(m.group(1)) in (8084, 8085, 8086):
            out[m.group(1)] = m.group(2)
    return out


def service_loaded():
    st, body, _e = p.http_request("GET", SERVICE + "/stats", timeout=5)
    if st == 200 and isinstance(body, dict):
        return ((body.get("manager") or {}).get("loaded")) or {}
    return None


SECTIONS = {"recall": section_recall, "mode_a": section_mode_a, "mode_b": section_mode_b,
            "mode_d": section_mode_d, "mode_c": section_mode_c, "seq_cpu": section_seq_cpu}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in SECTIONS:
        raise SystemExit(f"usage: phase5_memory_tests.py <{'|'.join(SECTIONS)}>")
    SECTIONS[sys.argv[1]]()


if __name__ == "__main__":
    main()
