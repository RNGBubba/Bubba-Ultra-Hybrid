#!/usr/bin/env python3
"""Phase 2 Bubba 4B benchmarks: 4k, 32k, 128k, 256k (q8_0 KV), plain and 256k MTP.

Runs one server at a time on CUDA, 3 runs per point, cache_prompt=false (full prefill each run),
max_tokens=128 with ignore_eos=true, temperature 0, thinking off. All runs kept.
Saves logs/phase2-benchmarks.json and logs/phase2-benchmarks.txt plus each full response.
"""
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase2_common import (  # noqa: E402
    LOGS, TMP, MODEL_4B, MTP_4B, Server, Tee, now, gpu_mem, ram_status,
    request_json, write_json, stop_all_llama, llama_process_count,
)

OUT_TXT = LOGS / "phase2-benchmarks.txt"
OUT_JSON = LOGS / "phase2-benchmarks.json"
RESP_DIR = LOGS / "bench-responses"
RESP_DIR.mkdir(exist_ok=True)
log = Tee(OUT_TXT)

PARAS = [
    "Paragraph {i}. The archive records observations about weather, rivers, libraries, bridges, and long journeys across the valley. A cafe\u0301 near the river serves tea while readers compare their notes carefully.",
    "Entry {i}. On a bright morning, the survey team measured the depth of the stream, counted birds along the bank, and wrote a short report for the next visitor. Every page keeps the date and place.",
    "Note {i}. The library keeps maps, letters, and ledgers in boxes on the upper floor. A researcher who opens box {i} should wear gloves, keep the papers in order, and return them before noon.",
    "Record {i}. Travelers crossing the old stone bridge often stop to watch the water. The keeper writes each arrival in a book and marks the weather with a small symbol in the margin.",
    "Section {i}. A careful summary should name the main subject, give two supporting facts, and stop. Long lists of details hide the point, so write one clear sentence in plain words.",
    "Journal {i}. The garden behind the house has apple trees, a low wall, and a bench under the shade. In autumn the leaves fall on the path and the gardener sweeps them into a pile.",
    "Memo {i}. When the wind rises, the boats stay near the harbor and the sailors check the ropes. The harbor master records the tide and posts a notice beside the wooden gate.",
    "Chapter {i}. A good reader asks who, what, where, and when. The answers sit in the text, not in the reader's memory. The next paragraph repeats the lesson with a new example.",
]
QUESTION = "Question: What is the main topic of this document? Answer in one short sentence."

SYSTEM_MSG = "You are a careful reading assistant. Read the document and answer the question at the end."


def build_doc(n_paras):
    return "\n\n".join(PARAS[i % len(PARAS)].format(i=i + 1) for i in range(n_paras))


def build_messages(n_paras):
    return [
        {"role": "system", "content": SYSTEM_MSG},
        {"role": "user", "content": build_doc(n_paras) + "\n\n" + QUESTION},
    ]


def count_prompt_tokens(messages):
    st, tpl, _ = request_json("POST", "/apply-template", {"messages": messages}, timeout=120)
    if st != 200 or not isinstance(tpl, dict) or "prompt" not in tpl:
        raise RuntimeError(f"apply-template failed HTTP {st}: {str(tpl)[:300]}")
    prompt = tpl["prompt"]
    st2, tok, _ = request_json("POST", "/tokenize", {
        "content": prompt, "add_special": True, "parse_special": True
    }, timeout=180)
    if st2 != 200 or not isinstance(tok, dict) or "tokens" not in tok:
        raise RuntimeError(f"tokenize failed HTTP {st2}: {str(tok)[:300]}")
    return len(tok["tokens"]), len(prompt), prompt


def build_prompt_for_ctx(ctx_size, max_tokens=128, margin=1024):
    target = ctx_size - margin  # leave 1024 tokens for template delta + output + safety
    # sample 40 paragraphs
    sample_n = 40
    sample_msgs = build_messages(sample_n)
    sample_tokens, sample_len, _ = count_prompt_tokens(sample_msgs)
    empty_tokens, empty_len, _ = count_prompt_tokens(build_messages(0))
    sample_doc_tokens = max(1, sample_tokens - empty_tokens)
    # chars per paragraph
    para_chars = sum(len(PARAS[i % len(PARAS)].format(i=i + 1)) + 2 for i in range(sample_n))
    tokens_per_para = sample_doc_tokens / sample_n
    tokens_per_char = (sample_doc_tokens) / max(1, sample_len - empty_len)
    n_paras = max(1, int((target - empty_tokens) / tokens_per_para))
    best = None
    for attempt in range(1, 7):
        msgs = build_messages(n_paras)
        ntok, plen, prompt = count_prompt_tokens(msgs)
        log.log(f"  prompt fit try {attempt}: paras={n_paras}, template_tokens={ntok}, "
                f"chars={plen}, target={target}")
        best = {"n_paras": n_paras, "template_tokens": ntok, "prompt_chars": plen, "target": target}
        if ntok > target:
            reduce = max(1, int((ntok - target) / tokens_per_para) + 1)
            n_paras = max(1, n_paras - reduce)
        elif ntok < target - 80:
            add = max(1, int((target - 20 - ntok) / tokens_per_para))
            n_paras += add
        else:
            break
    msgs = build_messages(n_paras)
    ntok, plen, prompt = count_prompt_tokens(msgs)
    msg_blob = json.dumps(msgs, ensure_ascii=False)
    return {
        "messages": msgs,
        "n_paras": n_paras,
        "template_tokens": ntok,
        "prompt_chars": plen,
        "target_tokens": target,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "messages_sha256": hashlib.sha256(msg_blob.encode("utf-8")).hexdigest(),
        "doc_chars_without_template": len(build_doc(n_paras)),
    }


def point_run(label, ctx_size, mtp=False, n_runs=3):
    log.log(f"\n=== POINT {label}: ctx={ctx_size}, KV=q8_0, mtp={mtp}, runs={n_runs} ===")
    extra = ["-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on"]
    if mtp:
        extra += [
            "--spec-type", "draft-mtp",
            "--spec-draft-model", str(MTP_4B),
            "--spec-draft-n-max", "3",
            "--spec-draft-type-k", "q8_0",
            "--spec-draft-type-v", "q8_0",
        ]
    srv = Server(f"bench-{label}", ctx_size=ctx_size, extra_args=extra,
                 log_path=LOGS / f"phase2-server-bench-{label}.log", timeout=360)
    point = {
        "label": label, "ctx_size": ctx_size, "kv_type": "q8_0", "flash_attn": "on",
        "mtp": mtp, "mtp_flags": extra[4:] if mtp else [], "started": now(),
        "runs": [], "status": "starting",
    }
    srv_started = False
    try:
        srv.start()
        srv_started = True
        info = srv.info()
        point["server"] = info
        point["gpu_after_load"] = gpu_mem()
        point["ram_after_load"] = ram_status()
        log.log(f"server loaded in {info['load_seconds_to_health']} s; "
                f"gpu_before={info['gpu_before']} gpu_after_load={point['gpu_after_load']} "
                f"ram_after_load={point['ram_after_load']}")
        for h in info["highlights"]:
            if any(k in h for k in ("CUDA0 KV", "CUDA0 model buffer", "RS buffer", "compute buffer",
                                     "draft model", "draft-mtp", "loaded multimodal", "error", "failed",
                                     "n_ctx ", "offloaded")):
                log.log("  LOG: " + h[:280])
        prompt_info = build_prompt_for_ctx(ctx_size)
        point["prompt"] = {k: v for k, v in prompt_info.items() if k != "messages"}
        log.log(f"prompt ready: template_tokens={prompt_info['template_tokens']}, "
                f"paras={prompt_info['n_paras']}, chars={prompt_info['prompt_chars']}, "
                f"sha256={prompt_info['prompt_sha256'][:16]}")
        time.sleep(1)
        for run_idx in range(1, n_runs + 1):
            body = {
                "model": "bubba-4b",
                "messages": prompt_info["messages"],
                "temperature": 0,
                "seed": 42,
                "max_tokens": 128,
                "ignore_eos": True,
                "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": False},
            }
            log.log(f"[{label}] run {run_idx}/{n_runs} sending ({prompt_info['prompt_chars']} prompt chars)...")
            t0 = time.perf_counter()
            try:
                st, resp, elapsed = request_json("POST", "/v1/chat/completions", body, timeout=2400)
            except Exception as e:
                elapsed = time.perf_counter() - t0
                point["runs"].append({
                    "run": run_idx, "http_status": None, "error": f"{type(e).__name__}: {e}",
                    "elapsed_s": round(elapsed, 2),
                    "gpu_after": gpu_mem(), "ram_after": ram_status(),
                    "llama_processes": llama_process_count(),
                    "server_alive": srv.proc.poll() is None if srv.proc else None,
                })
                log.log(f"[{label}] run {run_idx} ERROR after {elapsed:.1f}s: {type(e).__name__}: {e}")
                write_json(OUT_JSON, {"points": {label: point}})
                break
            timing = resp.get("timings") if isinstance(resp, dict) else None
            usage = resp.get("usage") if isinstance(resp, dict) else None
            error_field = resp.get("error") if isinstance(resp, dict) else (resp if isinstance(resp, str) else None)
            choice = (resp.get("choices") or [{}])[0] if isinstance(resp, dict) else {}
            message = choice.get("message", {}) if isinstance(choice, dict) else {}
            entry = {
                "run": run_idx,
                "http_status": st,
                "elapsed_s": round(elapsed, 3),
                "finish_reason": choice.get("finish_reason"),
                "usage": usage,
                "timings": timing,
                "content_excerpt": (message.get("content") or "")[:300],
                "reasoning_chars": len(message.get("reasoning_content") or ""),
                "error": error_field if st != 200 else None,
                "gpu_after": gpu_mem(),
                "ram_after": ram_status(),
                "llama_processes": llama_process_count(),
                "server_alive": srv.proc.poll() is None if srv.proc else None,
            }
            if isinstance(timing, dict):
                dn = timing.get("draft_n")
                da = timing.get("draft_n_accepted")
                entry["draft_accept_rate"] = round(da / dn, 4) if dn else None
            point["runs"].append(entry)
            write_json(RESP_DIR / f"{label}-run{run_idx}.json", {
                "http_status": st, "elapsed_s": entry["elapsed_s"],
                "request_meta": {"ctx_size": ctx_size, "mtp": mtp, "kv": "q8_0",
                                 "prompt_template_tokens": prompt_info["template_tokens"]},
                "response": resp,
            })
            if st == 200 and isinstance(timing, dict):
                log.log(f"[{label}] run {run_idx}: HTTP 200, wall={elapsed:.1f}s, "
                        f"prompt_tokens={(usage or {}).get('prompt_tokens')}, completion={(usage or {}).get('completion_tokens')}, "
                        f"prompt_tps={timing.get('prompt_per_second'):.1f}, predicted_tps={timing.get('predicted_per_second'):.2f}, "
                        f"predicted_n={timing.get('predicted_n')}, draft_n={timing.get('draft_n')}, "
                        f"draft_accepted={timing.get('draft_n_accepted')}, cache_n={timing.get('cache_n')}, "
                        f"gpu_used={entry['gpu_after'].get('used_mib')} MiB, ram_used={entry['ram_after'].get('used_gb')} GB")
            else:
                log.log(f"[{label}] run {run_idx}: HTTP {st}, wall={elapsed:.1f}s, error={str(error_field)[:500]}")
            write_json(OUT_JSON, {"points": {label: point}})
            time.sleep(1)
        ok_runs = [r for r in point["runs"] if r.get("http_status") == 200 and isinstance(r.get("timings"), dict)]
        if ok_runs:
            tps = [r["timings"].get("predicted_per_second") for r in ok_runs if r["timings"].get("predicted_per_second") is not None]
            ptps = [r["timings"].get("prompt_per_second") for r in ok_runs if r["timings"].get("prompt_per_second") is not None]
            point["summary"] = {
                "ok_runs": len(ok_runs),
                "predicted_tps_mean": round(statistics.mean(tps), 3) if tps else None,
                "predicted_tps_min": round(min(tps), 3) if tps else None,
                "predicted_tps_max": round(max(tps), 3) if tps else None,
                "prompt_tps_mean": round(statistics.mean(ptps), 1) if ptps else None,
                "prompt_tokens_first": (ok_runs[0].get("usage") or {}).get("prompt_tokens"),
                "completion_tokens_first": (ok_runs[0].get("usage") or {}).get("completion_tokens"),
                "wall_s_mean": round(statistics.mean([r["elapsed_s"] for r in ok_runs]), 2),
                "gpu_used_mib_max": max((r.get("gpu_after") or {}).get("used_mib", 0) for r in ok_runs),
                "ram_used_gb_max": max((r.get("ram_after") or {}).get("used_gb", 0) for r in ok_runs),
                "draft_accept_rate_mean": (round(statistics.mean([r["draft_accept_rate"] for r in ok_runs if r.get("draft_accept_rate") is not None]), 4)
                                           if any(r.get("draft_accept_rate") is not None for r in ok_runs) else None),
                "floor_50_met": bool(statistics.mean(tps) >= 50.0) if tps else None,
            }
            point["status"] = "ok" if len(ok_runs) == n_runs else "partial"
        else:
            point["status"] = "failed"
        point["finished"] = now()
    except Exception as e:
        point["status"] = "failed"
        point["error"] = f"{type(e).__name__}: {e}"
        point["finished"] = now()
        log.log(f"[{label}] POINT ERROR: {type(e).__name__}: {e}")
    finally:
        if srv_started:
            after = srv.stop()
            point["stop"] = after
            log.log(f"[{label}] stopped: {json.dumps(after)}")
        else:
            stop_all_llama()
        write_json(OUT_JSON, {"points": {label: point}})
        try:
            log.log(f"[{label}] point status={point.get('status')} summary={json.dumps(point.get('summary'))}")
        except Exception:
            pass
    return label, point


def main():
    log.log(f"=== Phase 2 benchmarks started {now()} ===")
    log.log(f"build b13435 (0c93da0d7); model={MODEL_4B}; mtp head={MTP_4B}")
    all_results = {"started": now(), "build": "b13435 (0c93da0d7)",
                   "model": str(MODEL_4B), "mtp_head": str(MTP_4B),
                   "method": {
                       "endpoint": "/v1/chat/completions",
                       "temperature": 0, "seed": 42, "max_tokens": 128,
                       "ignore_eos": True, "cache_prompt": False,
                       "thinking": "off (chat_template_kwargs enable_thinking=false)",
                       "runs_per_point": 3,
                       "kv_type": "q8_0", "flash_attn": "on",
                       "vram_measure": "nvidia-smi memory.used (whole GPU, includes desktop apps)",
                   },
                   "points": {}}
    stop_all_llama()
    log.log(f"pre-run state: gpu={gpu_mem()}, ram={ram_status()}, procs={llama_process_count()}")
    plan = [
        ("256k-plain", 262144, False),
        ("256k-mtp", 262144, True),
        ("128k-plain", 131072, False),
        ("32k-plain", 32768, False),
        ("4k-plain", 4096, False),
    ]
    for label, ctx, mtp in plan:
        _, point = point_run(label, ctx, mtp=mtp, n_runs=3)
        all_results["points"][label] = point
        write_json(OUT_JSON, all_results)
    all_results["finished"] = now()
    all_results["final_state"] = {
        "gpu": gpu_mem(), "ram": ram_status(), "llama_server_processes": llama_process_count()
    }
    write_json(OUT_JSON, all_results)
    log.log("\n=== SUMMARY ===")
    for label, _, _ in plan:
        p = all_results["points"].get(label, {})
        s = p.get("summary") or {}
        log.log(f"{label}: status={p.get('status')} runs={len(p.get('runs', []))} "
                f"tps_mean={s.get('predicted_tps_mean')} min={s.get('predicted_tps_min')} max={s.get('predicted_tps_max')} "
                f"gpu_max={s.get('gpu_used_mib_max')} prompt_tps={s.get('prompt_tps_mean')} "
                f"floor50={s.get('floor_50_met')} accept={s.get('draft_accept_rate_mean')}")
    log.log(f"final state: {json.dumps(all_results['final_state'])}")
    log.log(f"=== Phase 2 benchmarks done {now()} ===")
    log.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log.log(f"FATAL: {type(e).__name__}: {e}")
        stop_all_llama()
        log.log(f"after fatal cleanup: gpu={gpu_mem()} procs={llama_process_count()}")
        log.close()
        raise
