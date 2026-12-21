#!/usr/bin/env python3
"""Phase 6 memory-recall regression check with J-Space running beside Mode A.

Uses a temporary copy of the memory database (config/paths.json memory folder) and a temporary memory
service config on port 8084 so the live database is not changed. The J-Space
service runs on 8087 with the real config; llama-swap runs Mode A (4B + slot).

Evidence: logs/phase6-recall.txt/.json.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase6_common as p

OUT_TXT = p.LOGS / "phase6-recall.txt"
OUT_JSON = p.LOGS / "phase6-recall.json"
TMP_DIR = p.ROOT / "memory/_phase6_recall"
TMP_DB = TMP_DIR / "memory.db"
TMP_CFG = p.LOGS / "phase6-recall-memory-config.json"
SERVICE_LOGS = {"jspace": "phase6-recall-jspace-service.stdout.log",
                "memory": "phase6-recall-memory-service.stdout.log"}
MEM_URL = "http://127.0.0.1:8084"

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


class MemoryService:
    def __init__(self, config, log_name):
        self.config = Path(config)
        self.log_name = log_name
        self.proc = None
        self.logf = None

    def start(self, timeout=30):
        self.logf = open(p.LOGS / self.log_name, "w", encoding="utf-8")
        cmd = [sys.executable, "-B", str(p.ROOT / "scripts/memory_service.py"),
               "--config", str(self.config)]
        self.proc = subprocess.Popen(cmd, cwd=str(p.ROOT), stdout=self.logf, stderr=subprocess.STDOUT,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            st, body, _e = p.http_request("GET", MEM_URL + "/health", timeout=1.5)
            if st == 200:
                return {"start_s": round(time.perf_counter() - t0, 3), "health": body,
                        "gpu": p.gpu_mem(), "ram": p.ram_status()}
            if self.proc.poll() is not None:
                raise RuntimeError(f"memory service exited code={self.proc.returncode}: "
                                   + "\n".join(p.c.tail(p.LOGS / self.log_name, 15)))
            time.sleep(0.1)
        raise RuntimeError("memory service health timeout")

    def stop(self):
        st, body, _e = p.http_request("POST", MEM_URL + "/admin/shutdown", {}, timeout=15)
        try:
            self.proc.wait(timeout=15)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        if self.logf:
            try:
                self.logf.close()
            except Exception:
                pass
            self.logf = None
        time.sleep(0.5)
        return {"shutdown_status": st, "exit_code": self.proc.returncode if self.proc else None,
                "body": body}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(running=None):
    return {"time": p.now(), "gpu": p.gpu_mem(), "ram": p.ram_status(),
            "running": running if running is not None
            else [r.get("model") for r in (p.c.swap_running() or [])],
            "llama_server": p.c.llama_server_count(), "llama_swap": p.c.swap_count()}


def main():
    log = p.c.Tee(OUT_TXT)
    res = {"started": p.now()}
    swap = None
    jspace = None
    memory = None
    live_db = p.ROOT / "memory/memory.db"
    try:
        res["live_db_before"] = {"path": str(live_db),
                                 "bytes": live_db.stat().st_size,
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
                              "sha256": sha256(TMP_DB), "config": str(TMP_CFG),
                              "live_db_untouched_note": "all recall searches write only to the temp copy"}

        res["idle_gpu"] = p.gpu_mem()
        res["idle_ram"] = p.ram_status()
        log.log(f"=== Phase 6 memory recall regression + Mode A budget started {p.now()} ===")
        log.log(f"live DB sha256 before: {res['live_db_before']['sha256']} bytes={res['live_db_before']['bytes']}")
        swap = p.c.Swap(p.LOGS / "phase6-swap-recall.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = p.c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = p.c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a_baseline"] = snapshot()
        log.log(f"Mode A baseline: gpu={res['mode_a_baseline']['gpu']} ram={res['mode_a_baseline']['ram']} "
                f"running={res['mode_a_baseline']['running']}")

        jspace = p.Service(SERVICE_LOGS["jspace"])
        res["jspace_start"] = jspace.start()
        res["after_jspace_start"] = snapshot()
        log.log(f"J-Space start: {res['jspace_start']['start_s']}s gpu={res['after_jspace_start']['gpu']} "
                f"ram={res['after_jspace_start']['ram']}")

        # Three direct J-Space cycles in Mode A.
        js_cycles = []
        for i in range(1, 4):
            smp = p.Sampler()
            smp.start()
            t0 = time.perf_counter()
            o = p.http_request("POST", p.SERVICE_URL + "/tools/jspace_open",
                               {"task": f"Mode A budget cycle {i}: plan a short task."}, timeout=30)
            ws = (o[1] or {}).get("workspace") if isinstance(o[1], dict) else None
            w1 = p.http_request("POST", p.SERVICE_URL + "/tools/jspace_write_step",
                                {"workspace": ws, "text": "Step 1: list the goal."}, timeout=30)
            w2 = p.http_request("POST", p.SERVICE_URL + "/tools/jspace_write_step",
                                {"workspace": ws, "text": "Step 2: write the answer."}, timeout=30)
            rd = p.http_request("POST", p.SERVICE_URL + "/tools/jspace_read", {"workspace": ws}, timeout=30)
            smp.stop()
            cyc = {"run": i, "workspace": ws, "statuses": [o[0], w1[0], w2[0], rd[0]],
                   "elapsed_s": round(time.perf_counter() - t0, 3),
                   "steps": (rd[1] or {}).get("step_count") if isinstance(rd[1], dict) else None,
                   "peak": smp.summary()}
            js_cycles.append(cyc)
            log.log(f"  J-Space cycle {i}: statuses={cyc['statuses']} steps={cyc['steps']} "
                    f"elapsed={cyc['elapsed_s']}s peak={cyc['peak']}")
        res["jspace_cycles"] = js_cycles
        res["after_jspace_cycles"] = snapshot()
        log.log(f"after J-Space cycles: gpu={res['after_jspace_cycles']['gpu']} ram={res['after_jspace_cycles']['ram']}")

        memory = MemoryService(TMP_CFG, SERVICE_LOGS["memory"])
        res["memory_start"] = memory.start()
        res["after_memory_service_start"] = snapshot()
        log.log(f"memory service start: {res['memory_start']['start_s']}s gpu={res['after_memory_service_start']['gpu']} "
                f"ram={res['after_memory_service_start']['ram']}")

        # Recall regression: 6 planted facts x 3 runs on the temp copy.
        queries = []
        for qid, qtext, expect in RECALL_QUERIES:
            runs = []
            for run_i in range(1, 4):
                r = p.svc_call(MEM_URL, "/tools/memory_search",
                               {"query": qtext, "k": 3, "session": "phase6-recall"}, timeout=180,
                               sample=(run_i == 1), interval=0.25)
                rr = r.get("response") or {}
                top = [(x.get("rank"), x.get("fact_id"), x.get("text"),
                        x.get("rerank_score")) for x in (rr.get("results") or [])]
                top_texts = [x[2] or "" for x in top]
                top1 = top_texts[0] if top_texts else ""
                one = {"run": run_i, "status": r["status"], "elapsed_s": r["elapsed_s"],
                       "ok": rr.get("ok"), "device": (rr.get("policy") or {}).get("device"),
                       "keep_both": (rr.get("policy") or {}).get("keep_both"),
                       "ephemeral": (rr.get("policy") or {}).get("ephemeral"),
                       "timings_ms": rr.get("timings_ms"),
                       "peak": r.get("peak"), "top": top,
                       "top1_hit": expect.lower() in top1.lower(),
                       "top3_hit": any(expect.lower() in (t or "").lower() for t in top_texts),
                       "expected_rank": next((x[0] for x in top if expect.lower() in (x[2] or "").lower()), None)}
                runs.append(one)
                log.log(f"  {qid} run {run_i}: status={r['status']} hit={one['top1_hit']} rank={one['expected_rank']} "
                        f"elapsed={one['elapsed_s']}s device={one['device']} timings={one['timings_ms']} peak={one['peak']}")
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
        res["after_recall"] = snapshot()
        log.log(f"after recall: gpu={res['after_recall']['gpu']} ram={res['after_recall']['ram']}")

        # 4B tool path regression with both services live (memory service + J-Space service).
        mem_tools = p.get_tools(MEM_URL)
        tool_res = p.run_tool_chat(
            "bubba-4b",
            [{"role": "system", "content": MEM_SYSTEM},
             {"role": "user", "content": "What is the launch code? Search your memory and answer."}],
            mem_tools, p.MEMORY_TOOL_PATHS, MEM_URL,
            thinking=False, cache_prompt=False, max_rounds=4, max_tokens=256, timeout=300,
            session="phase6-recall-tool", tag="4b-memory-recall", sample=True)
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
            "search_called": search_called, "tool_top_texts": top_texts,
            "final": final, "answer_has_cedar42": "cedar-42" in final.lower(),
            "elapsed_s": tool_res.get("elapsed_s"), "peak": tool_res.get("peak"),
            "rounds": tool_res.get("rounds"), "events": ev,
        }
        res["tool_4b"]["pass"] = bool(search_called and "cedar-42" in final.lower()
                                      and any("cedar-42" in t.lower() for t in top_texts))
        log.log(f"4B memory tool regression: pass={res['tool_4b']['pass']} seq={res['tool_4b']['tool_sequence']} "
                f"final={final!r} elapsed={res['tool_4b']['elapsed_s']}s peak={res['tool_4b']['peak']}")

        res["after_all"] = snapshot()
        st, stats, _e = p.http_request("GET", MEM_URL + "/stats", timeout=30)
        res["memory_stats_temp"] = {"status": st, "counts": (stats or {}).get("counts"),
                                     "manager_loaded": ((stats or {}).get("manager") or {}).get("loaded")}
        st, jstats, _e = p.http_request("GET", p.SERVICE_URL + "/stats", timeout=30)
        res["jspace_stats"] = {"status": st, "workspaces": (jstats or {}).get("workspaces"),
                                "total_steps": (jstats or {}).get("total_steps"),
                                "data_bytes": (jstats or {}).get("data_bytes")}

        gv = [res["mode_a_baseline"]["gpu"].get("used_mib")]
        rv = [res["mode_a_baseline"]["ram"].get("used_gb")]
        for q in queries:
            for r in q["runs"]:
                pk = r.get("peak") or {}
                if pk.get("gpu_max_mib") is not None:
                    gv.append(pk["gpu_max_mib"])
                if pk.get("ram_max_gb") is not None:
                    rv.append(pk["ram_max_gb"])
        for key in ("after_jspace_cycles", "after_recall", "after_all"):
            if res[key]["gpu"].get("used_mib") is not None:
                gv.append(res[key]["gpu"]["used_mib"])
            if res[key]["ram"].get("used_gb") is not None:
                rv.append(res[key]["ram"]["used_gb"])
        if res["tool_4b"].get("peak"):
            pk = res["tool_4b"]["peak"]
            if pk.get("gpu_max_mib") is not None:
                gv.append(pk["gpu_max_mib"])
            if pk.get("ram_max_gb") is not None:
                rv.append(pk["ram_max_gb"])
        base_gpu = res["mode_a_baseline"]["gpu"].get("used_mib")
        base_ram = res["mode_a_baseline"]["ram"].get("used_gb")
        after_js_gpu = res["after_jspace_start"]["gpu"].get("used_mib")
        after_js_ram = res["after_jspace_start"]["ram"].get("used_gb")
        res["budget"] = {
            "gpu_limit_mark_mib": 11250, "gpu_card_mib": 12288, "ram_limit_gb": 19.2,
            "baseline_gpu_mib": base_gpu, "baseline_ram_gb": base_ram,
            "jspace_delta_gpu_mib": (after_js_gpu - base_gpu) if None not in (base_gpu, after_js_gpu) else None,
            "jspace_delta_ram_gb": round(after_js_ram - base_ram, 3) if None not in (base_ram, after_js_ram) else None,
            "peak_gpu_mib": max(v for v in gv if v is not None),
            "peak_ram_gb": max(v for v in rv if v is not None),
            "gpu_margin_to_11250_mib": 11250 - max(v for v in gv if v is not None),
            "gpu_free_card_mib": 12288 - max(v for v in gv if v is not None),
            "ram_margin_gb": round(19.2 - max(v for v in rv if v is not None), 2),
        }
        res["budget"]["gpu_ok"] = res["budget"]["peak_gpu_mib"] <= 11250
        res["budget"]["ram_ok"] = res["budget"]["peak_ram_gb"] <= 19.2
        log.log("budget: " + json.dumps(res["budget"]))
        res["summary"] = {
            "recall_all_top1": res["recall_summary"]["all_top1"],
            "recall_all_top3": res["recall_summary"]["all_top3"],
            "tool_4b_pass": res["tool_4b"]["pass"],
            "budget_gpu_ok": res["budget"]["gpu_ok"],
            "budget_ram_ok": res["budget"]["ram_ok"],
            "all_pass": bool(res["recall_summary"]["all_top1"] and res["recall_summary"]["all_top3"]
                             and res["tool_4b"]["pass"] and res["budget"]["gpu_ok"] and res["budget"]["ram_ok"]),
        }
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
        res["cleanup"] = p.stop_everything(jspace)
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
        res["live_db_unchanged"] = (res["live_db_after"]["sha256"] == res["live_db_before"]["sha256"])
        res["temp_removed"] = not TMP_DIR.exists() and not TMP_CFG.exists()
        res["finished"] = p.now()
        log.log(f"live DB unchanged: {res['live_db_unchanged']} sha256={res['live_db_after']['sha256']}")
        log.log("cleanup: " + json.dumps(res["cleanup"]["final"]))
        log.log(f"=== Phase 6 memory recall regression done {p.now()} ===")
        p.write_json(OUT_JSON, res)
        log.close()


if __name__ == "__main__":
    main()
