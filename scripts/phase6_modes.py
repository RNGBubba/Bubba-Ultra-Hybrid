#!/usr/bin/env python3
"""Phase 6 mode budget checks: J-Space service beside Modes A, B, C and D.

For each mode: load the mode through llama-swap, measure the baseline without
J-Space, start the J-Space service on 127.0.0.1:8087, run 3 direct J-Space
tool cycles, then (to cover the full add-on load) start the memory service on a
temporary copy of memory.db and run one search with the pair, while J-Space
stays live. Samples VRAM/RAM and checks the limits.

Modes:
  A = bubba-4b + bubba-slot
  B = bubba-9b + bubba-4b-coding
  C = bubba-9b-long
  D = bubba-4b-256k + bubba-slot-256k

Evidence: logs/phase6-modes.txt/.json.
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

OUT_TXT = p.LOGS / "phase6-modes.txt"
OUT_JSON = p.LOGS / "phase6-modes.json"
TMP_DIR = p.ROOT / "memory/_phase6_modes"
TMP_DB = TMP_DIR / "memory.db"
TMP_CFG = p.LOGS / "phase6-modes-memory-config.json"
MEM_URL = "http://127.0.0.1:8084"

MODES = [
    {"key": "A", "name": "Mode A (4B 32k MTP + 0.8B slot)",
     "loads": [("bubba-4b", 8081), ("bubba-slot", 8082)],
     "gpu_mark_mib": 11250},
    {"key": "B", "name": "Mode B (Ornith 32k MTP + 4B plain)",
     "loads": [("bubba-9b", 8083), ("bubba-4b-coding", 8081)],
     "gpu_mark_mib": 11250},
    {"key": "C", "name": "Mode C (Ornith 262k)",
     "loads": [("bubba-9b-long", 8083)],
     "gpu_mark_mib": 12288},
    {"key": "D", "name": "Mode D (4B 256k + 0.8B slot router)",
     "loads": [("bubba-4b-256k", 8081), ("bubba-slot-256k", 8082)],
     "gpu_mark_mib": 11250},
]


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


def snapshot():
    return {"time": p.now(), "gpu": p.gpu_mem(), "ram": p.ram_status(),
            "running": [r.get("model") for r in (p.c.swap_running() or [])],
            "llama_server": p.c.llama_server_count(), "llama_swap": p.c.swap_count()}


def main():
    log = p.c.Tee(OUT_TXT)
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
        res["idle_gpu"] = p.gpu_mem()
        res["idle_ram"] = p.ram_status()
        log.log(f"=== Phase 6 J-Space mode budget checks started {p.now()} ===")
        log.log(f"temp memory copy: {TMP_DB} bytes={TMP_DB.stat().st_size}; live DB will not be changed")
        swap = p.c.Swap(p.LOGS / "phase6-swap-modes.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        for mode in MODES:
            mk = mode["key"]
            mres = {"key": mk, "name": mode["name"], "gpu_mark_mib": mode["gpu_mark_mib"]}
            jspace = None
            memory = None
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
                mres["baseline"] = snapshot()
                log.log(f"  baseline (no J-Space): gpu={mres['baseline']['gpu']} ram={mres['baseline']['ram']} "
                        f"running={mres['baseline']['running']}")

                jspace = p.Service(f"phase6-mode-{mk}-jspace.stdout.log")
                mres["jspace_start"] = jspace.start()
                mres["after_jspace_start"] = snapshot()
                log.log(f"  J-Space start: {mres['jspace_start']['start_s']}s gpu={mres['after_jspace_start']['gpu']} "
                        f"ram={mres['after_jspace_start']['ram']}")

                cycles = []
                for i in range(1, 4):
                    smp = p.Sampler()
                    smp.start()
                    t0 = time.perf_counter()
                    o = p.http_request("POST", p.SERVICE_URL + "/tools/jspace_open",
                                       {"task": f"Mode {mk} budget cycle {i}: plan a short task."}, timeout=30)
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
                    cycles.append(cyc)
                    log.log(f"    J-Space cycle {i}: statuses={cyc['statuses']} steps={cyc['steps']} "
                            f"elapsed={cyc['elapsed_s']}s peak={cyc['peak']}")
                mres["jspace_cycles"] = cycles
                mres["after_jspace_cycles"] = snapshot()
                log.log(f"  after J-Space cycles: gpu={mres['after_jspace_cycles']['gpu']} "
                        f"ram={mres['after_jspace_cycles']['ram']}")

                memory = MemoryService(TMP_CFG, f"phase6-mode-{mk}-memory.stdout.log")
                mres["memory_start"] = memory.start()
                search = p.svc_call(MEM_URL, "/tools/memory_search",
                                    {"query": "What is the launch code?", "k": 3,
                                     "session": f"phase6-mode-{mk}"}, timeout=240, sample=True, interval=0.25)
                sr = search.get("response") or {}
                top = [(x.get("rank"), x.get("fact_id"), x.get("text"), x.get("rerank_score"))
                       for x in (sr.get("results") or [])]
                mres["memory_search_with_jspace"] = {
                    "status": search["status"], "elapsed_s": search["elapsed_s"], "ok": sr.get("ok"),
                    "device": (sr.get("policy") or {}).get("device"),
                    "keep_both": (sr.get("policy") or {}).get("keep_both"),
                    "ephemeral": (sr.get("policy") or {}).get("ephemeral"),
                    "loaded_phases": sr.get("loaded_phases"),
                    "after_request_unloaded": sr.get("after_request_unloaded"),
                    "timings_ms": sr.get("timings_ms"),
                    "peak": search.get("peak"),
                    "top": top, "top1_hit": bool(top and "cedar-42" in ((top[0][2] or "").lower())),
                }
                log.log(f"  memory search beside Mode {mk} + J-Space: status={search['status']} "
                        f"elapsed={search['elapsed_s']}s device={mres['memory_search_with_jspace']['device']} "
                        f"ephemeral={mres['memory_search_with_jspace']['ephemeral']} "
                        f"unloaded_after={mres['memory_search_with_jspace']['after_request_unloaded']} "
                        f"timings={mres['memory_search_with_jspace']['timings_ms']} "
                        f"peak={search.get('peak')} top1={mres['memory_search_with_jspace']['top1_hit']}")
                mres["after_memory_search"] = snapshot()
                log.log(f"  after memory search: gpu={mres['after_memory_search']['gpu']} "
                        f"ram={mres['after_memory_search']['ram']}")
                mres["memory_stop"] = memory.stop()
                memory = None
                time.sleep(0.3)
                mres["after_memory_stop"] = snapshot()

                # Budget numbers: include baseline, J-Space start, all cycles, memory search peak and after state.
                gv = []
                rv = []
                for key in ("baseline", "after_jspace_start", "after_jspace_cycles", "after_memory_search", "after_memory_stop"):
                    g = mres[key]["gpu"].get("used_mib")
                    r = mres[key]["ram"].get("used_gb")
                    if g is not None:
                        gv.append(g)
                    if r is not None:
                        rv.append(r)
                for c in cycles:
                    pk = c.get("peak") or {}
                    if pk.get("gpu_max_mib") is not None:
                        gv.append(pk["gpu_max_mib"])
                    if pk.get("ram_max_gb") is not None:
                        rv.append(pk["ram_max_gb"])
                pk = mres["memory_search_with_jspace"].get("peak") or {}
                if pk.get("gpu_max_mib") is not None:
                    gv.append(pk["gpu_max_mib"])
                if pk.get("ram_max_gb") is not None:
                    rv.append(pk["ram_max_gb"])
                peak_gpu = max(gv)
                peak_ram = max(rv)
                bg = mres["baseline"]["gpu"].get("used_mib")
                br = mres["baseline"]["ram"].get("used_gb")
                ag = mres["after_jspace_start"]["gpu"].get("used_mib")
                ar = mres["after_jspace_start"]["ram"].get("used_gb")
                mres["budget"] = {
                    "baseline_gpu_mib": bg, "baseline_ram_gb": br,
                    "jspace_delta_gpu_mib": (ag - bg) if None not in (bg, ag) else None,
                    "jspace_delta_ram_gb": round(ar - br, 3) if None not in (br, ar) else None,
                    "peak_gpu_mib": peak_gpu, "peak_ram_gb": peak_ram,
                    "gpu_mark_mib": mode["gpu_mark_mib"],
                    "gpu_margin_to_mark_mib": mode["gpu_mark_mib"] - peak_gpu,
                    "gpu_free_card_mib": 12288 - peak_gpu,
                    "ram_limit_gb": 19.2,
                    "ram_margin_gb": round(19.2 - peak_ram, 2),
                    "jspace_cycles_ok": all(c["statuses"] == [200, 200, 200, 200] and c["steps"] == 2 for c in cycles),
                    "memory_search_top1": mres["memory_search_with_jspace"]["top1_hit"],
                }
                mres["budget"]["gpu_ok"] = peak_gpu <= mode["gpu_mark_mib"]
                mres["budget"]["ram_ok"] = peak_ram <= 19.2
                mres["budget"]["all_pass"] = bool(mres["budget"]["jspace_cycles_ok"]
                                                  and mres["budget"]["memory_search_top1"]
                                                  and mres["budget"]["gpu_ok"]
                                                  and mres["budget"]["ram_ok"])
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
                if jspace is not None:
                    try:
                        mres["jspace_stop"] = jspace.stop()
                    except Exception as e:
                        mres["jspace_stop_error"] = str(e)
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
        try:
            st, body, _e = p.http_request("POST", MEM_URL + "/admin/shutdown", {}, timeout=5)
            if st == 200:
                time.sleep(0.5)
        except Exception:
            pass
        res["cleanup"] = p.stop_everything(None, memory_shutdown=False)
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
        log.log("cleanup: " + json.dumps(res["cleanup"]["final"]))
        log.log(f"=== Phase 6 J-Space mode budget checks done {p.now()} ===")
        p.write_json(OUT_JSON, res)
        log.close()


if __name__ == "__main__":
    main()
