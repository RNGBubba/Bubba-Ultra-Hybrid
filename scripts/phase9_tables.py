#!/usr/bin/env python3
"""Phase 9 evidence reader: prints Markdown tables from logs/phase9-*.json.

Read-only helper: every number it prints comes from the saved Phase 9 JSON logs.
Run: python -B scripts/phase9_tables.py
"""
import json
import sys
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
ROOT = bp.ROOT
LOGS = ROOT / "logs"


def load(name):
    p = LOGS / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def fmt(v, nd=2):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def bench_table(name, title):
    d = load(name)
    print(f"\n### {title} ({name})\n")
    if not d:
        print("(missing)")
        return
    print("| Point | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Draft accept | Vs 50 tok/s floor |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for label, p in d.get("points", {}).items():
        s = p.get("summary") or {}
        runs = s.get("tps_runs") or []
        while len(runs) < 3:
            runs.append(None)
        if p.get("status") in ("fit_failed", "load_failed", "failed") and not s:
            print(f"| {label} | {p.get('ctx_size')} | q8_0 | — | — | — | — | — | **LOAD FAILED** | — | — | — | — | — | **FAIL (does not fit)** |")
            print(f"  - error: {p.get('error')}")
            continue
        acc = s.get("draft_accept_rate_mean")
        acc_s = "—" if acc is None else f"{acc*100:.2f}% ({s.get('draft_n_first')} draft / {s.get('draft_accepted_first')} accepted)"
        floor = f"**{s.get('floor_result')}**"
        print(f"| {label} | {p.get('ctx_size')} | q8_0 | {s.get('prompt_tokens')} | {s.get('completion_tokens')} | "
              f"{fmt(runs[0],3)} | {fmt(runs[1],3)} | {fmt(runs[2],3)} | **{fmt(s.get('tps_median'),3)}** | "
              f"{fmt(s.get('prompt_tps_median'),1)} | {fmt(s.get('wall_s_median'),2)} | {s.get('gpu_used_mib_max')} | "
              f"{fmt(s.get('ram_used_gb_max'),2)} | {acc_s} | {floor} |")
    for label, p in d.get("points", {}).items():
        if p.get("status") in ("fit_failed", "load_failed", "failed") and not (p.get("summary")):
            print(f"\n- {label} load failure detail: {p.get('error')}")
            for ln in (p.get("scan", {}).get("error_lines") or [])[:6]:
                print("  - LOG: " + ln)


def prompts_table(name, title):
    d = load(name)
    print(f"\n### {title} ({name})\n")
    if not d:
        print("(missing)")
        return
    print("| Workload | n_ctx | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Vs 50 tok/s floor |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for short, ctx in d.get("contexts", {}).items():
        for label, p in (ctx.get("points") or {}).items():
            s = p.get("summary") or {}
            runs = s.get("tps_runs") or []
            while len(runs) < 3:
                runs.append(None)
            extra = ""
            if "valid_tool_calls" in s:
                extra = f" ({s.get('valid_tool_calls')}/3 valid tool calls)"
            print(f"| {p.get('workload')} | {p.get('ctx_size')} | {s.get('prompt_tokens')} | {s.get('completion_tokens')} | "
                  f"{fmt(runs[0],3)} | {fmt(runs[1],3)} | {fmt(runs[2],3)} | **{fmt(s.get('tps_median'),3)}** | "
                  f"{fmt(s.get('prompt_tps_median'),1)} | {fmt(s.get('wall_s_median'),2)} | {s.get('gpu_used_mib_max')} | "
                  f"{fmt(s.get('ram_used_gb_max'),2)} | **{s.get('floor_result')}**{extra} |")


def preflight_summary():
    d = load("phase9-preflight.json")
    print("\n### Pre-flight (phase9-preflight.json)\n")
    if not d:
        print("(missing)")
        return
    c4 = d.get("checks", {}).get("4b_functional", {})
    for k, v in (c4.get("checks") or {}).items():
        if k == "32348_edge_greeting_required":
            for tkey, tv in v.items():
                print(f"- 4B #32348 EDGE greeting required {tkey}: r1_call={tv.get('cache_on_r1_call')} r2_call={tv.get('cache_on_r2_call')} "
                      f"nocache_call={tv.get('nocache_call')} cache_reused={tv.get('cache_reused_on_second')} "
                      f"finish={[r.get('finish_reason') for r in tv.get('requests', [])]} cache_n={[r.get('cache_n') for r in tv.get('requests', [])]}")
        elif isinstance(v, dict) and "pass" in v:
            print(f"- 4B {k}: pass={v.get('pass')}")
    img = d.get("checks", {}).get("4b_image", {})
    print(f"- 4B image: pass={img.get('pass')} content={img.get('content')!r} gpu_after={img.get('gpu_after')}")
    for key in ("20833_bubba-0.8b", "20833_bubba-2b"):
        s = d.get("checks", {}).get(key, {})
        calls = s.get("calls", {})
        print(f"- {key}: toggle_pass={s.get('toggle_pass')} default_thinks={s.get('default_thinks')} "
              f"off={calls.get('off', {}).get('content')!r}/{calls.get('off', {}).get('reasoning_chars')} "
              f"on={calls.get('on', {}).get('content')!r}/{calls.get('on', {}).get('reasoning_chars')} "
              f"default={calls.get('default', {}).get('content')!r}/{calls.get('default', {}).get('reasoning_chars')}")
    orn = d.get("checks", {}).get("ornith", {})
    for k, v in (orn.get("checks") or {}).items():
        if k == "32348_edge_greeting_required":
            for tkey, tv in v.items():
                print(f"- Ornith #32348 EDGE greeting required {tkey}: r1_call={tv.get('cache_on_r1_call')} r2_call={tv.get('cache_on_r2_call')} "
                      f"nocache_call={tv.get('nocache_call')} cache_reused={tv.get('cache_reused_on_second')} "
                      f"finish={[r.get('finish_reason') for r in tv.get('requests', [])]} cache_n={[r.get('cache_n') for r in tv.get('requests', [])]}")
        elif isinstance(v, dict) and "pass" in v:
            print(f"- Ornith {k}: pass={v.get('pass')}")
    l21919 = d.get("checks", {}).get("21919_long_prompt", {})
    print(f"- #21919 long prompt: pass={l21919.get('pass')} points={[(k, v.get('pass')) for k, v in (l21919.get('points') or {}).items()]}")
    print(f"- idle before: {d.get('gpu_idle_before')} ram={d.get('ram_idle_before')}; final: {d.get('final_state')}")


def router_swap():
    d = load("phase9-router-swap.json")
    print("\n### Router + swap (phase9-router-swap.json)\n")
    if not d:
        print("(missing)")
        return
    rs = d.get("router_suite", {})
    ls = rs.get("latency_stats", {})
    print(f"- router: fixed {rs.get('fixed_pass')}/{rs.get('fixed_total')} extra {rs.get('extra_pass')}/{rs.get('extra_total')} all_pass={rs.get('all_pass')}")
    print(f"- router latency fixed: min={ls.get('fixed_min_ms')} median={ls.get('fixed_median_ms')} mean={ls.get('fixed_mean_ms')} max={ls.get('fixed_max_ms')} over100={ls.get('fixed_over_100')}")
    print(f"- router latency all 14: min={ls.get('all_min_ms')} median={ls.get('all_median_ms')} mean={ls.get('all_mean_ms')} max={ls.get('all_max_ms')} over100={ls.get('all_over_100')}")
    print(f"- decide wall ms: min={ls.get('decide_min_ms')} median={ls.get('decide_median_ms')} max={ls.get('decide_max_ms')}")
    for r in rs.get("rows", []):
        print(f"  - {r['tag']} {r['group']}: pass={r['pass']} slot_ms={r.get('slot_model_ms')} model={r.get('slot_label')} reply={r.get('slot_reply')!r}")
    for key in ("cold_load_bubba_4b", "cold_load_bubba_slot", "swap_a_to_b_1_bubba_9b", "swap_a_to_b_2_bubba_4b_coding",
                "swap_b_to_a_1_bubba_4b", "swap_b_to_a_2_bubba_slot", "swap_a_to_c_bubba_9b_long",
                "swap_c_to_a_1_bubba_4b", "swap_c_to_a_2_bubba_slot"):
        s = d.get(key, {})
        print(f"- {key}: ready={s.get('load_to_ready_s')}s wall={s.get('request_wall_s')}s status={s.get('status')} "
              f"gpu={(s.get('gpu_after') or {}).get('used_mib')} MiB ram={(s.get('ram_after') or {}).get('used_gb')} GB reply={str(s.get('reply'))[:60]!r}")
    print(f"- mode A gpu={d.get('mode_a_gpu')} ram={d.get('mode_a_ram')} running={d.get('mode_a_running')}")
    print(f"- mode B gpu={d.get('mode_b_gpu')} ram={d.get('mode_b_ram')} running={d.get('mode_b_running')}")
    print(f"- after B->A gpu={d.get('after_b_to_a_gpu')} ram={d.get('after_b_to_a_ram')} running={d.get('after_b_to_a_running')}")
    print(f"- mode C gpu={d.get('mode_c_gpu')} ram={d.get('mode_c_ram')} running={d.get('mode_c_running')}")
    print(f"- after C->A gpu={d.get('after_c_to_a_gpu')} ram={d.get('after_c_to_a_ram')} running={d.get('after_c_to_a_running')}")
    print(f"- swap sums: {d.get('swap_sums')} pass={d.get('swap_sums_pass')}")
    print(f"- unload: {d.get('unload_end')}; stop={d.get('stop')}")


def moded():
    d = load("phase9-mode-d-mtp.json")
    print("\n### Mode D + MTP (phase9-mode-d-mtp.json)\n")
    if not d:
        print("(missing)")
        return
    print(f"- fit={d.get('fit')} fit_check={d.get('fit_check')}")
    if d.get("error"):
        print(f"- error={d.get('error')}")
        for ln in (d.get("scan_4b", {}).get("error_lines") or [])[:8]:
            print("  - LOG: " + ln)
    print(f"- server_4b load={((d.get('server_4b') or {}).get('load_s'))}s gpu={((d.get('server_4b') or {}).get('gpu_after_load'))} "
          f"slot load={((d.get('server_slot') or {}).get('load_s'))}s gpu={(d.get('server_slot') or {}).get('gpu_after_load')}")
    print(f"- gpu_both={d.get('gpu_both')} ram_both={d.get('ram_both')}")
    for r in d.get("runs", []):
        t = r.get("timings") or {}
        print(f"  - run {r.get('run')}: HTTP {r.get('http_status')} wall={r.get('elapsed_s')}s tok/s={t.get('predicted_per_second')} "
              f"prompt_tok/s={t.get('prompt_per_second')} draft={t.get('draft_n_accepted')}/{t.get('draft_n')} "
              f"gpu={(r.get('gpu_after') or {}).get('used_mib')} ram={(r.get('ram_after') or {}).get('used_gb')}")
    print(f"- summary={d.get('summary')}")
    print(f"- slot_chat={d.get('slot_chat')}")
    print(f"- final_state={d.get('final_state')}")


if __name__ == "__main__":
    bench_table("phase9-bench-4b.json", "Bubba 4B long-read rows (final build)")
    bench_table("phase9-bench-ornith.json", "Ornith long-read rows (final build)")
    prompts_table("phase9-prompts-4b.json", "Bubba 4B prompt-type rows (final build)")
    prompts_table("phase9-prompts-ornith.json", "Ornith prompt-type rows (final build)")
    preflight_summary()
    router_swap()
    moded()
