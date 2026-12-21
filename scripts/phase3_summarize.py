#!/usr/bin/env python3
"""Summarize Phase 3 acceptance JSON into tables for the vault and report."""
import json
import sys
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
ROOT = bp.ROOT
ACC = ROOT / "logs/phase3-acceptance.json"
EXTRA = ROOT / "logs/phase3-extra-bench.json"


def pct(new, base):
    if new is None or base in (None, 0):
        return None
    return round((new - base) / base * 100.0, 1)


def main():
    d = json.loads(ACC.read_text(encoding="utf-8"))
    print("== SYSTEM TESTS ==")
    for key, v in d.get("drafters", {}).items():
        s = v.get("system", {})
        print(f"\n--- {key} ---")
        print("system error:", s.get("error"))
        for name in ("cold_load_bubba_4b", "cold_load_bubba_slot", "cold_load_bubba_4b_256k",
                     "cold_load_bubba_slot_256k", "swap_back_load_bubba_4b", "swap_back_load_bubba_slot"):
            x = s.get(name) or {}
            print(f"  {name}: ready={x.get('load_to_ready_s')}s wall={x.get('request_wall_s')}s "
                  f"status={x.get('status')} gpu={ (x.get('gpu_after') or {}).get('used_mib')} "
                  f"reply={x.get('reply')!r} error={x.get('error')}")
        print("  mode A gpu:", (s.get("mode_a_gpu") or {}).get("used_mib"),
              "ram:", (s.get("mode_a_ram") or {}).get("used_gb"),
              "running:", [r.get("model") for r in (s.get("mode_a_running") or [])])
        print("  mode A chat:", {k: s.get("mode_a_chat", {}).get(k) for k in ("status", "content", "elapsed_s", "error")})
        print("  mode E gpu (4B 256k alone):", (s.get("mode_e_gpu") or {}).get("used_mib"))
        print("  mode D gpu:", (s.get("mode_d_gpu") or {}).get("used_mib"),
              "ram:", (s.get("mode_d_ram") or {}).get("used_gb"),
              "running:", [r.get("model") for r in (s.get("mode_d_running") or [])])
        print("  mode D chat:", {k: s.get("mode_d_chat", {}).get(k) for k in ("status", "content", "elapsed_s", "error")})
        print("  after swap back gpu:", (s.get("after_swap_back_gpu") or {}).get("used_mib"))
        r = s.get("router") or {}
        print("  router fixed:", r.get("fixed_pass"), "/", r.get("fixed_total"),
              "extra:", r.get("extra_pass"), "/", r.get("extra_total"))
        ms = r.get("fixed_model_ms") or []
        if ms:
            print("  router model_ms min/mean/max:", min(ms), round(sum(ms) / len(ms), 1), max(ms))
        t = s.get("slot_toggle") or {}
        print("  slot toggle pass:", t.get("pass"),
              {k: (v.get("content"), v.get("reasoning_chars"), v.get("completion_tokens"), v.get("status"))
               for k, v in (t.get("calls") or {}).items()})
        print("  stop:", {k: s.get("stop", {}).get(k) for k in ("llama_swap_processes", "llama_server_processes")}
              if s.get("stop") else None)

    print("\n== DRAFT SPEED TABLE ==")
    hdr = ("drafter", "ctx", "mode", "runs tok/s", "mean", "prompt tok/s", "wall s", "gpu max",
           "ram max", "accept", "draft_n/acc", "vs off tok/s %", "vs off wall %")
    print(" | ".join(hdr))
    winners = {}
    for key, v in d.get("drafters", {}).items():
        pts = v.get("draft_points") or {}
        for ctx in (4096, 32768):
            base = pts.get(f"p3-{key}-off-{ctx // 1024}k", {}).get("summary") or {}
            for mode in ("off", "draft-simple", "draft-mtp"):
                lbl = f"p3-{key}-{mode}-{ctx // 1024}k"
                p = pts.get(lbl, {})
                s = p.get("summary") or {}
                runs = [round(r["timings"]["predicted_per_second"], 2) for r in p.get("runs", [])
                        if isinstance(r.get("timings"), dict)]
                print(" | ".join(str(x) for x in (
                    key, f"{ctx // 1024}k", mode, runs, s.get("predicted_tps_mean"),
                    s.get("prompt_tps_mean"), s.get("wall_s_mean"), s.get("gpu_used_mib_max"),
                    s.get("ram_used_gb_max"), s.get("draft_accept_rate_mean"),
                    f"{s.get('draft_n_first')}/{s.get('draft_accepted_first')}" if mode != "off" else "-",
                    pct(s.get("predicted_tps_mean"), base.get("predicted_tps_mean")) if mode != "off" else 0,
                    pct(s.get("wall_s_mean"), base.get("wall_s_mean")) if mode != "off" else 0,
                )))
                if ctx == 4096 and mode != "off" and p.get("status") == "ok":
                    winners.setdefault(key, {})[mode] = (
                        pct(s.get("predicted_tps_mean"), base.get("predicted_tps_mean")),
                        pct(s.get("wall_s_mean"), base.get("wall_s_mean")),
                    )
    print("\nwinners (4k):", json.dumps(winners))

    if EXTRA.exists():
        e = json.loads(EXTRA.read_text(encoding="utf-8"))
        print("\n== EXTRA 4B 4k ROWS ==")
        for lbl, p in (e.get("points") or {}).items():
            s = p.get("summary") or {}
            runs = [round(r["timings"]["predicted_per_second"], 2) for r in p.get("runs", [])
                    if isinstance(r.get("timings"), dict)]
            print(lbl, p.get("status"), runs, json.dumps(s),
                  "valid_tool_calls=" + str(p.get("valid_tool_calls")) if "valid_tool_calls" in p else "")


if __name__ == "__main__":
    sys.exit(main())
