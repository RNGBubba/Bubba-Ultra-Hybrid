#!/usr/bin/env python3
"""Summarize Phase 4 JSON evidence into markdown-ready tables for the vault."""
import json
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
ROOT = bp.ROOT
LOGS = ROOT / "logs"


def load(name):
    p = LOGS / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def pct(new, base):
    if new is None or base in (None, 0):
        return ""
    return f"{(new - base) / base * 100.0:+.1f}%"


def main():
    sysd = load("phase4-system.json")
    print("== CONFIG ==")
    print(sysd.get("generate", {}).get("validate_out"))
    print("checks:", json.dumps(sysd.get("config_checks")))
    print("\n== SYSTEM LOADS ==")
    rows = [
        ("cold_load_bubba_4b", "bubba-4b"), ("cold_load_bubba_slot", "bubba-slot"),
        ("swap_a_to_b_1_bubba_9b", "bubba-9b"), ("swap_a_to_b_2_bubba_4b_coding", "bubba-4b-coding"),
        ("swap_b_to_a_1_bubba_4b", "bubba-4b (return)"), ("swap_b_to_a_2_bubba_slot", "bubba-slot (return)"),
        ("swap_a_to_c_bubba_9b_long", "bubba-9b-long"),
        ("swap_c_to_a_1_bubba_4b", "bubba-4b (return)"), ("swap_c_to_a_2_bubba_slot", "bubba-slot (return)"),
    ]
    for key, label in rows:
        v = sysd.get(key) or {}
        print(f"{label}: ready={v.get('load_to_ready_s')} wall={v.get('request_wall_s')} "
              f"gpu={(v.get('gpu_after') or {}).get('used_mib')} ram={(v.get('ram_after') or {}).get('used_gb')} "
              f"running={v.get('running')} status={v.get('status')}")
    for key in ("mode_a_gpu", "mode_b_gpu", "mode_c_gpu", "after_b_to_a_gpu", "after_c_to_a_gpu", "after_unload_gpu"):
        print(key, sysd.get(key))
    for key in ("mode_a_ram", "mode_b_ram", "mode_c_ram"):
        print(key, (sysd.get(key) or {}).get("used_gb"))
    a2b = (sysd.get("swap_a_to_b_1_bubba_9b", {}).get("load_to_ready_s") or 0) + (sysd.get("swap_a_to_b_2_bubba_4b_coding", {}).get("load_to_ready_s") or 0)
    b2a = (sysd.get("swap_b_to_a_1_bubba_4b", {}).get("load_to_ready_s") or 0) + (sysd.get("swap_b_to_a_2_bubba_slot", {}).get("load_to_ready_s") or 0)
    c2a = (sysd.get("swap_c_to_a_1_bubba_4b", {}).get("load_to_ready_s") or 0) + (sysd.get("swap_c_to_a_2_bubba_slot", {}).get("load_to_ready_s") or 0)
    print("swap sums: A->B", round(a2b, 3), "B->A", round(b2a, 3),
          "A->C", sysd.get("swap_a_to_c_bubba_9b_long", {}).get("load_to_ready_s"), "C->A", round(c2a, 3))
    rs = sysd.get("router_suite") or {}
    print("router:", rs.get("fixed_pass"), "/", rs.get("fixed_total"), rs.get("extra_pass"), "/", rs.get("extra_total"))
    ms = [r["actual"]["slot"].get("model_ms") for r in rs.get("rows", []) if r.get("actual", {}).get("slot", {}).get("model_ms") is not None]
    if ms:
        print("router ms min/mean/max:", min(ms), round(sum(ms) / len(ms), 1), max(ms))
    print("reach normal ok:", sysd.get("reach_normal_ok"), "reach coding ok:", sysd.get("reach_coding_ok"))
    print("stop:", json.dumps(sysd.get("stop")))

    print("\n== PREFLIGHT ==")
    pf = load("phase4-preflight.json")
    print("server:", json.dumps(pf.get("server")))
    for k, v in (pf.get("checks") or {}).items():
        if k == "24737_load":
            print(k, "pass=", v.get("pass"), "error_lines=", len(v.get("error_lines", [])), "unused=", v.get("unused_tensor_warnings"))
        else:
            print(k, "pass=", v.get("pass"))
            for n, r in (v.get("requests") or {}).items():
                print("   ", n, "http", r.get("http_status"), "finish", r.get("finish_reason"), "valid", r.get("valid_weather_call"),
                      "xml", r.get("xml_tool_call_in_text"), "reason", r.get("reasoning_chars"), "comp", r.get("completion_tokens"),
                      "cache_n", r.get("cache_n"), "elapsed", r.get("elapsed_s"))

    print("\n== CODING ==")
    for fname in ("phase4-coding-task-cap4096.json", "phase4-coding-task.json"):
        d = load(fname)
        if not d:
            continue
        print(fname, "passed=", d.get("passed"), "server_load=", (d.get("server") or {}).get("load_s"))
        for a in d.get("attempts", []):
            print("  attempt", a.get("attempt"), "thinking", a.get("thinking"), "max_tokens", a.get("max_tokens"),
                  "finish", a.get("finish_reason"), "elapsed", a.get("elapsed_s"), "reasoning_chars", a.get("reasoning_chars"),
                  "code_lines", a.get("code_lines"), "tests_passed", a.get("tests_passed"),
                  "usage", (a.get("usage") or {}).get("completion_tokens"),
                  "tps", round((a.get("timings") or {}).get("predicted_per_second", 0) or 0, 2))
            for ln in a.get("test_summary", []):
                if ln.startswith("FAIL") or ln.startswith("SUMMARY"):
                    print("     ", ln)

    print("\n== BENCH ==")
    b = load("phase4-ornith-bench.json")
    for label in ("off-4k", "draft-mtp-4k", "off-32k", "draft-mtp-32k", "off-128k", "draft-mtp-128k", "off-256k", "draft-mtp-256k"):
        p = (b.get("points") or {}).get(label)
        if not p:
            continue
        s = p.get("summary") or {}
        runs = [round(r["timings"]["predicted_per_second"], 2) for r in p.get("runs", []) if isinstance(r.get("timings"), dict)]
        pruns = [round(r["timings"]["prompt_per_second"], 1) for r in p.get("runs", []) if isinstance(r.get("timings"), dict)]
        print(label, "status", p.get("status"), "ctx", p.get("ctx_size"), "runs", runs, "prompt_runs", pruns)
        print("   summary", json.dumps(s), "load_s", (p.get("server") or {}).get("load_seconds_to_health"),
              "prompt_tokens", (p.get("prompt") or {}).get("template_tokens"),
              "gpu_load", ((p.get("server") or {}).get("gpu_after_load") or {}).get("used_mib"),
              "ram_load", ((p.get("server") or {}).get("ram_after_load") or {}).get("used_gb"))
        if p.get("error"):
            print("   error", p["error"])
    # pct vs off
    for ctx in ("4k", "32k", "128k", "256k"):
        off = ((b.get("points") or {}).get(f"off-{ctx}") or {}).get("summary") or {}
        mtp = ((b.get("points") or {}).get(f"draft-mtp-{ctx}") or {}).get("summary") or {}
        if off and mtp:
            print(f"{ctx}: tok/s {pct(mtp.get('predicted_tps_mean'), off.get('predicted_tps_mean'))}, "
                  f"prompt {pct(mtp.get('prompt_tps_mean'), off.get('prompt_tps_mean'))}, "
                  f"wall {pct(mtp.get('wall_s_mean'), off.get('wall_s_mean'))}, "
                  f"gpu {pct(mtp.get('gpu_used_mib_max'), off.get('gpu_used_mib_max'))}")


if __name__ == "__main__":
    main()
