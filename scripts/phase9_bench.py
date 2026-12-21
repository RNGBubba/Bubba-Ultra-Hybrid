#!/usr/bin/env python3
"""Phase 9 long-read speed rows on the final build (llama.cpp b13435).

Same method as phase2_benchmarks.py (Bubba 4B) and phase4_ornith_bench.py (Ornith):
direct llama-server.exe, one model load at a time, GPU/CUDA only, q8_0 KV, -fa on,
long-read prompt near the context limit (ctx - 1024 target), 128 forced output tokens
(ignore_eos=true), cache_prompt=false, temperature 0, seed 42, thinking off,
3 runs per point, all runs kept. MTP points add the same flags as Phase 2/3/4.

Points:
  model 4b     : plain-4k, mtp-4k, plain-32k, mtp-32k, plain-128k, mtp-128k,
                 plain-256k, mtp-256k  (4B MTP head = mtp-Qwen3.5-4B-Q4_0.gguf)
  model ornith : plain-4k, mtp-4k, plain-32k, mtp-32k, plain-128k, mtp-128k,
                 plain-256k, mtp-256k  (in-file MTP layer, --spec-draft-n-max 2;
                 the 256k MTP point is a fit attempt; a load failure is kept as fit_failed)

Evidence: logs/phase9-bench-4b.txt/.json or logs/phase9-bench-ornith.txt/.json,
logs/bench-responses/phase9-{model}-{label}-run{n}.json,
logs/phase9-server-{model}-{label}.log.
"""
import argparse
import hashlib
import json
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402

RESP_DIR = c.LOGS / "bench-responses"
RESP_DIR.mkdir(exist_ok=True)
ORNITH = c.MODELS / "Ornith-1.5-9B-Q4_K_M.gguf"
MTP_4B = c.MODELS / "mtp-Qwen3.5-4B-Q4_0.gguf"
FATAL_RX = re.compile(
    r"failed to allocate|out of memory|out of device memory|CUDA error|cudaMalloc failed|"
    r"alloc.*failed|failed.*alloc|terminate called|std::bad_alloc|GGML_ASSERT", re.I)
ERR_RX = re.compile(r"\b(error|failed|fatal|abort|exception)\b", re.I)

log = None


def out_paths(model_key):
    return (c.LOGS / f"phase9-bench-{model_key}.txt", c.LOGS / f"phase9-bench-{model_key}.json")


def server_base(model_key):
    return "http://127.0.0.1:8081" if model_key == "4b" else "http://127.0.0.1:8083"


def model_path(model_key):
    return c.MODEL_4B if model_key == "4b" else ORNITH


def model_alias(model_key):
    return "bubba-4b" if model_key == "4b" else "bubba-9b"


def mtp_flags(model_key):
    if model_key == "4b":
        return ["--spec-type", "draft-mtp", "--spec-draft-model", str(MTP_4B),
                "--spec-draft-n-max", "3", "--spec-draft-type-k", "q8_0", "--spec-draft-type-v", "q8_0"]
    return ["--spec-type", "draft-mtp", "--spec-draft-n-max", "2"]


def log_scan(path):
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception as e:
        return {"error": str(e), "error_lines": [], "build_lines": [], "buffer_lines": []}
    err_lines = [ln.strip()[:240] for ln in lines if ERR_RX.search(ln) and "unused tensor" not in ln]
    build_lines = [ln.strip()[:240] for ln in lines if "build 13435" in ln]
    keys = ("CUDA0 model buffer", "CUDA0 KV buffer", "CUDA0 RS buffer", "CUDA0 compute buffer",
            "draft model", "draft-mtp", "draft KV", "h_nextn", "model loaded", "n_ctx", "offloaded")
    buf = [ln.strip()[:240] for ln in lines
           if any(k.lower() in ln.lower() for k in keys) or "KV self size" in ln]
    return {"error_lines": err_lines[:30], "build_lines": build_lines[:2], "buffer_lines": buf[:40],
            "log_tail": [ln.strip()[:240] for ln in lines[-25:]]}


def start_server(model_key, ctx, mtp, log_path):
    c.kill_all()
    time.sleep(1.0)
    gpu_before = c.gpu_mem()
    ram_before = c.ram_status()
    port = 8081 if model_key == "4b" else 8083
    args = [str(c.SERVER_BIN), "--host", c.HOST, "--port", str(port),
            "--model", str(model_path(model_key)), "--alias", model_alias(model_key),
            "--ctx-size", str(ctx), "--n-gpu-layers", "99", "-lv", "4", "--jinja",
            "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"]
    if mtp:
        args += mtp_flags(model_key)
    logf = open(log_path, "w", encoding="utf-8", errors="replace")
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    t0 = time.perf_counter()
    p = subprocess.Popen(args, cwd=str(c.ROOT), stdout=logf, stderr=subprocess.STDOUT, creationflags=creation)
    base = server_base(model_key)
    fatal_seen = None
    while time.perf_counter() - t0 < 360:
        if p.poll() is not None:
            logf.close()
            scan = log_scan(log_path)
            return {"ok": False, "error": f"server exited early code={p.returncode} after {round(time.perf_counter()-t0,2)}s",
                    "exit_code": p.returncode, "log_path": str(log_path), "scan": scan,
                    "gpu_before": gpu_before, "ram_before": ram_before,
                    "gpu_after_fail": c.gpu_mem(), "ram_after_fail": c.ram_status()}
        try:
            txt = Path(log_path).read_text(encoding="utf-8", errors="replace")
        except Exception:
            txt = ""
        m = FATAL_RX.search(txt)
        if m:
            fatal_seen = m.group(0)
            # give the process a moment to exit on its own, then stop it
            for _ in range(10):
                if p.poll() is not None:
                    break
                time.sleep(0.5)
            if p.poll() is None:
                try:
                    p.terminate()
                    p.wait(timeout=5)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
            break
        st, _b, _e = c.http_request("GET", base + "/health", timeout=2)
        if st == 200:
            load_s = round(time.perf_counter() - t0, 3)
            return {"ok": True, "proc": p, "logf": logf, "load_seconds_to_health": load_s,
                    "gpu_before": gpu_before, "ram_before": ram_before,
                    "gpu_after_load": c.gpu_mem(), "ram_after_load": c.ram_status(),
                    "log_path": str(log_path), "server_log": str(log_path),
                    "flags": mtp_flags(model_key) if mtp else []}
        time.sleep(0.3)
    try:
        logf.close()
    except Exception:
        pass
    if p.poll() is None:
        try:
            p.terminate()
            p.wait(timeout=5)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
    scan = log_scan(log_path)
    err = (f"server did not become healthy ({'fatal: ' + fatal_seen if fatal_seen else 'health timeout'}) "
           f"after {round(time.perf_counter()-t0,2)}s")
    return {"ok": False, "error": err, "exit_code": p.poll(), "log_path": str(log_path), "scan": scan,
            "gpu_before": gpu_before, "ram_before": ram_before,
            "gpu_after_fail": c.gpu_mem(), "ram_after_fail": c.ram_status()}


def stop_server(srv):
    p = srv.get("proc")
    if p is not None:
        try:
            p.terminate()
            p.wait(timeout=8)
        except Exception:
            try:
                p.kill()
                p.wait(timeout=5)
            except Exception:
                pass
    lf = srv.get("logf")
    if lf is not None:
        try:
            lf.close()
        except Exception:
            pass
    c.kill_all()
    time.sleep(2.0)
    return {"gpu": c.gpu_mem(), "ram": c.ram_status(),
            "llama_swap_processes": c.swap_count(), "llama_server_processes": c.llama_server_count()}


def summarize(runs, gpu_load_mib):
    ok = [r for r in runs if r.get("http_status") == 200 and isinstance(r.get("timings"), dict)
          and r["timings"].get("predicted_per_second") is not None]
    if not ok:
        return None
    tps = [r["timings"]["predicted_per_second"] for r in ok]
    ptps = [r["timings"].get("prompt_per_second") for r in ok if r["timings"].get("prompt_per_second") is not None]
    acc = [r["draft_accept_rate"] for r in ok if r.get("draft_accept_rate") is not None]
    med = statistics.median(tps)
    return {
        "ok_runs": len(ok),
        "tps_runs": [round(x, 3) for x in tps],
        "tps_median": round(med, 3),
        "tps_mean": round(statistics.mean(tps), 3),
        "tps_min": round(min(tps), 3),
        "tps_max": round(max(tps), 3),
        "prompt_tps_runs": [round(x, 1) for x in ptps],
        "prompt_tps_median": round(statistics.median(ptps), 1) if ptps else None,
        "wall_s_runs": [r["elapsed_s"] for r in ok],
        "wall_s_median": round(statistics.median([r["elapsed_s"] for r in ok]), 2),
        "prompt_tokens": (ok[0].get("usage") or {}).get("prompt_tokens"),
        "completion_tokens": (ok[0].get("usage") or {}).get("completion_tokens"),
        "gpu_used_mib_max": max(max((r.get("gpu_after") or {}).get("used_mib", 0) for r in ok), gpu_load_mib or 0),
        "ram_used_gb_max": max((r.get("ram_after") or {}).get("used_gb", 0) for r in ok),
        "draft_n_first": ok[0]["timings"].get("draft_n"),
        "draft_accepted_first": ok[0]["timings"].get("draft_n_accepted"),
        "draft_accept_rate_mean": round(statistics.mean(acc), 4) if acc else None,
        "floor_50_met": bool(med >= 50.0),
        "floor_result": "PASS" if med >= 50.0 else "FAIL",
    }


def run_point(model_key, label, ctx, mtp, n_runs, results, out_txt):
    point = {"label": label, "model": model_key, "ctx_size": ctx, "kv_type": "q8_0", "flash_attn": "on",
             "mtp": mtp, "started": c.now(), "runs": [], "status": "starting"}
    results["points"][label] = point
    log.log(f"\n=== POINT {model_key} {label}: ctx={ctx}, KV=q8_0, fa=on, mtp={mtp}, runs={n_runs} ===")
    srv_log = c.LOGS / f"phase9-server-{model_key}-{label}.log"
    srv = None
    try:
        srv = start_server(model_key, ctx, mtp, srv_log)
        if not srv.get("ok"):
            point["status"] = "fit_failed" if "allocate" in (srv.get("error") or "").lower() or srv.get("scan", {}).get("error_lines") else "load_failed"
            point["fit"] = False
            point["error"] = srv.get("error")
            point["exit_code"] = srv.get("exit_code")
            point["server_log"] = str(srv_log)
            point["scan"] = srv.get("scan")
            point["gpu_before"] = srv.get("gpu_before")
            point["ram_before"] = srv.get("ram_before")
            point["gpu_after_fail"] = srv.get("gpu_after_fail")
            point["ram_after_fail"] = srv.get("ram_after_fail")
            log.log(f"[{label}] LOAD FAILED: {point['error']}")
            for ln in (srv.get("scan", {}).get("error_lines") or [])[:8]:
                log.log("  LOG-ERR: " + ln)
            for ln in (srv.get("scan", {}).get("log_tail") or [])[-6:]:
                log.log("  LOG-TAIL: " + ln)
            return point
        point["fit"] = True
        scan = log_scan(srv_log)
        point["server"] = {k: srv[k] for k in ("load_seconds_to_health", "gpu_before", "gpu_after_load",
                                               "ram_before", "ram_after_load", "server_log", "flags")}
        point["server"]["build_lines"] = scan["build_lines"]
        point["server"]["buffer_lines"] = scan["buffer_lines"]
        point["server"]["error_lines"] = scan["error_lines"]
        gpu_load_mib = (srv["gpu_after_load"] or {}).get("used_mib", 0)
        log.log(f"[{label}] loaded in {srv['load_seconds_to_health']}s; gpu_before={(srv['gpu_before'] or {}).get('used_mib')} "
                f"gpu_after_load={gpu_load_mib} MiB ram_after_load={(srv['ram_after_load'] or {}).get('used_gb')} GB")
        for ln in scan["buffer_lines"][:12]:
            log.log("  LOG: " + ln)
        base = server_base(model_key)
        prompt = c.build_prompt_for_ctx(ctx, log=log, base=base)
        point["prompt"] = {k: v for k, v in prompt.items() if k != "messages"}
        point["prompt"]["messages_sha256"] = hashlib.sha256(
            json.dumps(prompt["messages"], ensure_ascii=False).encode("utf-8")).hexdigest()
        log.log(f"[{label}] prompt tokens={prompt['template_tokens']}, paras={prompt['n_paras']}, chars={prompt['prompt_chars']}")
        time.sleep(0.5)
        for run_idx in range(1, n_runs + 1):
            body = {"model": model_alias(model_key), "messages": prompt["messages"], "temperature": 0,
                    "seed": 42, "max_tokens": 128, "ignore_eos": True, "cache_prompt": False,
                    "chat_template_kwargs": {"enable_thinking": False}}
            t0 = time.perf_counter()
            st, resp, _e = c.http_request("POST", base + "/v1/chat/completions", body, timeout=3600)
            elapsed = round(time.perf_counter() - t0, 3)
            timing = resp.get("timings") if isinstance(resp, dict) else None
            usage = resp.get("usage") if isinstance(resp, dict) else None
            choice = (resp.get("choices") or [{}])[0] if isinstance(resp, dict) else {}
            entry = {"run": run_idx, "http_status": st, "elapsed_s": elapsed,
                     "finish_reason": choice.get("finish_reason"), "usage": usage, "timings": timing,
                     "gpu_after": c.gpu_mem(), "ram_after": c.ram_status(),
                     "llama_processes": c.llama_server_count(),
                     "server_alive": srv["proc"].poll() is None if srv.get("proc") else None}
            if isinstance(timing, dict):
                dn = timing.get("draft_n")
                da = timing.get("draft_n_accepted")
                entry["draft_accept_rate"] = round(da / dn, 4) if dn else None
            if st != 200:
                entry["error"] = str(resp)[:600]
            point["runs"].append(entry)
            c.write_json(RESP_DIR / f"phase9-{model_key}-{label}-run{run_idx}.json",
                         {"http_status": st, "elapsed_s": elapsed,
                          "request_meta": {"model": model_key, "ctx_size": ctx, "mtp": mtp, "kv": "q8_0",
                                           "prompt_tokens": prompt["template_tokens"]},
                          "response": resp})
            c.write_json(out_json_paths(model_key)[1], results)
            if st == 200 and isinstance(timing, dict):
                log.log(f"[{label}] run {run_idx}: HTTP 200 wall={elapsed}s prompt_tok={timing.get('prompt_per_second', 0):.1f}/s "
                        f"output_tok={timing.get('predicted_per_second', 0):.3f}/s predicted_n={timing.get('predicted_n')} "
                        f"prompt={usage.get('prompt_tokens') if usage else None} completion={usage.get('completion_tokens') if usage else None} "
                        f"draft_n={timing.get('draft_n')} accepted={timing.get('draft_n_accepted')} cache_n={timing.get('cache_n')} "
                        f"gpu={(entry['gpu_after'] or {}).get('used_mib')} MiB ram={(entry['ram_after'] or {}).get('used_gb')} GB")
            else:
                log.log(f"[{label}] run {run_idx}: HTTP {st} wall={elapsed}s error={entry.get('error')}")
            time.sleep(0.5)
        point["summary"] = summarize(point["runs"], gpu_load_mib)
        point["status"] = ("ok" if point["summary"] and point["summary"]["ok_runs"] == n_runs
                           else ("partial" if point["summary"] else "failed"))
        log.log(f"[{label}] status={point['status']} summary={json.dumps(point['summary'])}")
    except Exception as e:
        point["status"] = "failed"
        point["error"] = f"{type(e).__name__}: {e}"
        log.log(f"[{label}] POINT ERROR: {point['error']}")
    finally:
        if srv and srv.get("ok"):
            point["stop"] = stop_server(srv)
            log.log(f"[{label}] stopped: {json.dumps(point['stop'])}")
        else:
            c.kill_all()
            time.sleep(1.0)
        point["finished"] = c.now()
        c.write_json(out_json_paths(model_key)[1], results)
    return point


def out_json_paths(model_key):
    return out_paths(model_key)


def main():
    global log
    ap = argparse.ArgumentParser(description="Phase 9 long-read speed rows (4B or Ornith)")
    ap.add_argument("--model", required=True, choices=("4b", "ornith"))
    ap.add_argument("--only", default=None, help="comma list of labels, e.g. plain-4k,mtp-4k")
    ap.add_argument("--order", default=None, help="comma list of labels in run order")
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()
    model_key = args.model
    out_txt, out_json = out_paths(model_key)
    log = c.Tee(out_txt, append=True)
    default_order = ["plain-256k", "mtp-256k", "plain-128k", "mtp-128k",
                     "plain-32k", "mtp-32k", "plain-4k", "mtp-4k"]
    if args.order:
        labels = [s.strip() for s in args.order.split(",") if s.strip()]
    elif args.only:
        labels = [s.strip() for s in args.only.split(",") if s.strip()]
    else:
        labels = default_order
    log.log(f"\n=== Phase 9 long-read bench started {c.now()} model={model_key} labels={labels} ===")
    c.kill_all()
    time.sleep(1.0)
    if out_json.exists():
        results = json.loads(out_json.read_text(encoding="utf-8"))
    else:
        results = {"started": c.now(), "build": "b13435 (0c93da0d7)", "model_key": model_key,
                   "engine": "llama.cpp prebuilt Windows CUDA 13.5",
                   "method": {
                       "direct_server": True, "port": 8081 if model_key == "4b" else 8083,
                       "kv": "q8_0", "flash_attn": "on", "temperature": 0, "seed": 42,
                       "max_tokens": 128, "ignore_eos": True, "cache_prompt": False,
                       "thinking": "off", "runs_per_point": args.runs,
                       "prompt": "long-read document near ctx limit (phase2_benchmarks method)",
                       "vram": "nvidia-smi memory.used whole GPU (includes desktop apps)",
                       "ram": "Windows used RAM (GlobalMemoryStatusEx), limit 19.2 GB",
                   },
                   "gpu_idle_before": c.gpu_mem(), "points": {}}
    results.setdefault("sessions", []).append({"started": c.now(), "labels": labels,
                                               "gpu_idle_before": c.gpu_mem(), "ram_idle_before": c.ram_status()})
    log.log(f"idle before: gpu={c.gpu_mem()} ram={c.ram_status()}")
    for label in labels:
        mode, short = label.rsplit("-", 1)
        ctx = int(short.replace("k", "")) * 1024
        mtp = mode == "mtp"
        run_point(model_key, label, ctx, mtp, args.runs, results, out_txt)
        c.write_json(out_json, results)
    results["updated"] = c.now()
    results["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                              "llama_swap_processes": c.swap_count(),
                              "llama_server_processes": c.llama_server_count()}
    c.write_json(out_json, results)
    log.log("\n=== SUMMARY ===")
    for label in labels:
        p = results["points"].get(label, {})
        s = p.get("summary") or {}
        log.log(f"{model_key} {label}: status={p.get('status')} tps_runs={s.get('tps_runs')} median={s.get('tps_median')} "
                f"floor50={s.get('floor_result')} gpu_max={s.get('gpu_used_mib_max')} ram_max={s.get('ram_used_gb_max')} "
                f"prompt_tps={s.get('prompt_tps_median')} wall_med={s.get('wall_s_median')} accept={s.get('draft_accept_rate_mean')}"
                + (f" error={p.get('error')}" if p.get("error") else ""))
    log.log(f"=== Phase 9 long-read bench pass done {c.now()} final={json.dumps(results['final_state'])} ===")
    log.close()


if __name__ == "__main__":
    main()
