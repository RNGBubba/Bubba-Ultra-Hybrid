#!/usr/bin/env python3
"""Phase 9 Mode D with MTP fit/speed test (4B at 256k + MTP head + slot router).

The final config keeps bubba-4b-256k plain (no MTP flags), so this test loads the
Mode D paired set directly with the same flags each entry uses in config/llama-swap.yaml,
plus the 4B MTP head flags from Phase 2/3:
  port 8081: Qwen3.5-4B-Q4_K_M, ctx 262144, q8_0 KV, -fa on, --spec-type draft-mtp,
             --spec-draft-model mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3,
             --spec-draft-type-k q8_0 --spec-draft-type-v q8_0
  port 8082: Qwen3.5-0.8B-Q4_K_M, ctx 4096, q8_0 KV, -fa on, alias bubba-slot-256k
Records load times, whole-GPU VRAM, RAM, fit against the 11250 MiB usable mark and
12288 MiB card total, then 3 short chat runs on the 4B (max_tokens 64, ignore_eos
true, cache_prompt false, thinking off) and one chat on the slot model.
No config edits. Evidence: logs/phase9-mode-d-mtp.txt/.json,
logs/phase9-server-moded-*.log, logs/bench-responses/phase9-moded-*.json.
"""
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase9_preflight as pf  # noqa: E402
import phase3_common as c  # noqa: E402

OUT_TXT = c.LOGS / "phase9-mode-d-mtp.txt"
OUT_JSON = c.LOGS / "phase9-mode-d-mtp.json"
SLOT_08 = c.MODELS / "Qwen3.5-0.8B-Q4_K_M.gguf"
MTP_FLAGS = ["-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "--spec-type", "draft-mtp",
             "--spec-draft-model", str(c.MTP_4B), "--spec-draft-n-max", "3",
             "--spec-draft-type-k", "q8_0", "--spec-draft-type-v", "q8_0"]
log = None


def main():
    global log
    log = c.Tee(OUT_TXT)
    res = {"started": c.now(), "build": "b13435 (0c93da0d7)",
           "note": "Direct paired-set test; config/llama-swap.yaml keeps bubba-4b-256k plain (unchanged).",
           "gpu_idle_before": c.gpu_mem(), "ram_idle_before": c.ram_status(), "runs": []}
    log.log(f"=== Phase 9 Mode D with MTP test started {c.now()} ===")
    log.log(f"idle before: gpu={res['gpu_idle_before']} ram={res['ram_idle_before']}")
    c.kill_all()
    time.sleep(1.0)
    srv4 = None
    srvslot = None
    try:
        srv4 = pf.start_server("moded-4b-mtp-256k", c.MODEL_4B, "bubba-4b", 8081, 262144, MTP_FLAGS)
        if not srv4.get("ok"):
            res["fit"] = False
            res["error"] = srv4.get("error")
            res["scan_4b"] = srv4.get("scan")
            log.log(f"  4B 256k MTP load FAILED: {res['error']}")
            for ln in (srv4.get("scan", {}).get("error_lines") or [])[:10]:
                log.log("  LOG-ERR: " + ln)
            return
        res["server_4b"] = {k: srv4[k] for k in ("load_s", "gpu_before", "gpu_after_load", "ram_before",
                                                 "ram_after_load", "log_path", "extra_args")}
        res["server_4b"]["buffer_lines"] = srv4["scan"]["buffer_lines"]
        res["server_4b"]["error_lines"] = srv4["scan"]["error_lines"]
        log.log(f"  4B 256k MTP loaded in {srv4['load_s']}s; gpu={srv4['gpu_after_load']} ram={(srv4['ram_after_load'] or {}).get('used_gb')} GB")
        # Do not kill the 4B server that is already running beside the slot (kill_first=False).
        srvslot = pf.start_server("moded-slot-256k", SLOT_08, "bubba-slot-256k", 8082, 4096,
                                  ["-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"], kill_first=False)
        if not srvslot.get("ok"):
            res["fit"] = False
            res["error"] = "slot load failed: " + str(srvslot.get("error"))
            res["scan_slot"] = srvslot.get("scan")
            log.log("  SLOT load FAILED: " + str(srvslot.get("error")))
            for ln in (srvslot.get("scan", {}).get("error_lines") or [])[:10]:
                log.log("  LOG-ERR: " + ln)
            return
        res["server_slot"] = {k: srvslot[k] for k in ("load_s", "gpu_before", "gpu_after_load", "ram_before",
                                                      "ram_after_load", "log_path", "extra_args")}
        res["server_slot"]["error_lines"] = srvslot["scan"]["error_lines"]
        log.log(f"  slot 0.8B loaded in {srvslot['load_s']}s; gpu={srvslot['gpu_after_load']} ram={(srvslot['ram_after_load'] or {}).get('used_gb')} GB")
        if srv4.get("proc") is not None and srv4["proc"].poll() is not None:
            res["fit"] = False
            res["error"] = f"4B 256k MTP server exited after slot load (code={srv4['proc'].returncode})"
            log.log("  " + res["error"])
            return
        gpu_both = c.gpu_mem()
        ram_both = c.ram_status()
        used = (gpu_both or {}).get("used_mib", 0)
        total = (gpu_both or {}).get("total_mib", 12288)
        res["gpu_both"] = gpu_both
        res["ram_both"] = ram_both
        res["both_servers_alive"] = bool(srv4["proc"].poll() is None and srvslot["proc"].poll() is None)
        res["fit"] = bool(res["both_servers_alive"] and used > 8000)
        res["fit_check"] = {
            "whole_gpu_used_mib": used, "usable_mark_mib": 11250,
            "under_usable_mark": bool(used <= 11250),
            "margin_to_usable_mark_mib": 11250 - used,
            "card_total_mib": total, "card_free_mib": total - used,
            "ram_used_gb": (ram_both or {}).get("used_gb"),
            "ram_limit_gb": 19.2, "ram_under_limit": bool(((ram_both or {}).get("used_gb") or 99) <= 19.2),
            "llama_server_processes": c.llama_server_count(),
        }
        log.log(f"  MODE D + MTP loaded: gpu={gpu_both} ram={ram_both} fit={json.dumps(res['fit_check'])}")

        # 3 short-chat speed runs on the 4B at 256k context with MTP
        for run_idx in range(1, 4):
            body = {"model": "bubba-4b",
                    "messages": [{"role": "system", "content": "You are a helpful assistant. Answer in plain words."},
                                 {"role": "user", "content": "Explain in a few sentences why the sky is blue."}],
                    "temperature": 0, "seed": 42, "max_tokens": 64, "ignore_eos": True,
                    "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}}
            st, resp, el = pf.post(8081, body, f"moded-4b-256k-mtp-short-run{run_idx}", timeout=600)
            timing = resp.get("timings") if isinstance(resp, dict) else None
            usage = resp.get("usage") if isinstance(resp, dict) else None
            choice = (resp.get("choices") or [{}])[0] if isinstance(resp, dict) else {}
            entry = {"run": run_idx, "http_status": st, "elapsed_s": round(el, 3),
                     "finish_reason": choice.get("finish_reason"), "usage": usage, "timings": timing,
                     "gpu_after": c.gpu_mem(), "ram_after": c.ram_status()}
            if isinstance(timing, dict):
                dn = timing.get("draft_n"); da = timing.get("draft_n_accepted")
                entry["draft_accept_rate"] = round(da / dn, 4) if dn else None
            res["runs"].append(entry)
            log.log(f"  Mode D + MTP run {run_idx}: HTTP {st} wall={el}s "
                    + (f"output_tok={timing.get('predicted_per_second', 0):.3f}/s prompt_tok={timing.get('prompt_per_second', 0):.1f}/s "
                       f"predicted_n={timing.get('predicted_n')} draft_n={timing.get('draft_n')} accepted={timing.get('draft_n_accepted')} "
                       if isinstance(timing, dict) else f"error={str(resp)[:300]}")
                    + f" gpu={(entry['gpu_after'] or {}).get('used_mib')} MiB ram={(entry['ram_after'] or {}).get('used_gb')} GB")
            time.sleep(0.3)
        ok = [r for r in res["runs"] if r.get("http_status") == 200 and isinstance(r.get("timings"), dict)]
        if ok:
            tps = [r["timings"]["predicted_per_second"] for r in ok]
            res["summary"] = {
                "ok_runs": len(ok), "tps_runs": [round(x, 3) for x in tps],
                "tps_median": round(statistics.median(tps), 3),
                "tps_mean": round(statistics.mean(tps), 3),
                "prompt_tps_median": round(statistics.median([r["timings"].get("prompt_per_second", 0) for r in ok]), 1),
                "wall_s_median": round(statistics.median([r["elapsed_s"] for r in ok]), 2),
                "gpu_used_mib_max": max(max((r.get("gpu_after") or {}).get("used_mib", 0) for r in ok), used),
                "ram_used_gb_max": max((r.get("ram_after") or {}).get("used_gb", 0) for r in ok),
                "draft_accept_rate_mean": round(statistics.mean([r["draft_accept_rate"] for r in ok if r.get("draft_accept_rate") is not None]), 4)
                if any(r.get("draft_accept_rate") is not None for r in ok) else None,
                "floor_50_met": bool(statistics.median(tps) >= 50.0),
                "floor_result": "PASS" if statistics.median(tps) >= 50.0 else "FAIL",
                "note": "Short-chat prompt at 256k server context, 64 forced tokens; not a long-read row.",
            }
            log.log(f"  Mode D + MTP summary: {json.dumps(res['summary'])}")
        # slot model chat check
        st, resp, el = pf.post(8082, {"model": "bubba-slot-256k",
                                      "messages": [{"role": "user", "content": "What is 17 + 25? Answer with just the number."}],
                                      "temperature": 0, "max_tokens": 64, "cache_prompt": False,
                                      "chat_template_kwargs": {"enable_thinking": False}}, "moded-slot-chat")
        slot_content = ""
        if isinstance(resp, dict) and resp.get("choices"):
            slot_content = (resp["choices"][0].get("message") or {}).get("content", "")
        res["slot_chat"] = {"status": st, "elapsed_s": round(el, 2), "content": slot_content[:100]}
        log.log(f"  slot chat: HTTP {st} {el:.2f}s content={slot_content[:100]!r}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log(f"  MODE D ERROR: {res['error']}")
    finally:
        for name, s in (("slot_stop", srvslot), ("4b_stop", srv4)):
            if s and s.get("ok"):
                res[name] = pf.stop_server(s)
                log.log(f"  {name}: {json.dumps(res[name])}")
        c.kill_all(); time.sleep(1.0)
        res["finished"] = c.now()
        res["final_state"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                              "llama_swap_processes": c.swap_count(), "llama_server_processes": c.llama_server_count()}
        c.write_json(OUT_JSON, res)
        log.log(f"final state: {json.dumps(res['final_state'])}")
        log.log(f"=== Phase 9 Mode D with MTP test done {c.now()} ===")
        log.close()


if __name__ == "__main__":
    main()
