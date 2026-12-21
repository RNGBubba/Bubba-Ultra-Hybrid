#!/usr/bin/env python3
"""Build markdown tables for the Phase 4 Ornith rows from the JSON evidence and server logs."""
import json
import re
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
ROOT = bp.ROOT
LOGS = ROOT / "logs"
ORDER = ["off-4k", "draft-mtp-4k", "off-32k", "draft-mtp-32k", "off-128k", "draft-mtp-128k",
         "off-256k", "draft-mtp-256k"]


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def pct(new, base):
    if new in (None, 0) or base in (None, 0):
        return "—"
    return f"{(new - base) / base * 100.0:+.1f}%"


def fmt(x, n=2):
    return f"{x:.{n}f}" if isinstance(x, (int, float)) else "—"


def main():
    b = load(LOGS / "phase4-ornith-bench.json")
    pts = b.get("points", {})
    off = {}
    print("### SPEED ROWS ###")
    print("| Mode | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Mean tok/s | Min–max | Prompt tok/s (mean) | Wall time mean (s) | Whole-GPU used max (MiB) | RAM used max (GB) | Draft acceptance (draft n / accepted) | Vs off tok/s | Vs off wall | Vs 50 tok/s floor |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for label in ORDER:
        p = pts.get(label)
        if not p or p.get("status") not in ("ok",):
            if p:
                print(f"<!-- {label}: status={p.get('status')} runs={len(p.get('runs', []))} -->")
            continue
        mode, short = label.rsplit("-", 1)
        s = p["summary"]
        runs = p["runs"]
        tps = [r["timings"]["predicted_per_second"] for r in runs]
        ctx = p["ctx_size"]
        offlabel = f"off-{short}"
        o = (pts.get(offlabel) or {}).get("summary") or {}
        if mode == "off":
            off[short] = s
            acc = "—"
            vs_t = "—"
            vs_w = "—"
        else:
            dn = s.get("draft_n_first")
            da = s.get("draft_accepted_first")
            acc = f"{s['draft_accept_rate_mean'] * 100:.2f}% ({dn} / {da})" if dn is not None else "—"
            vs_t = pct(s["predicted_tps_mean"], o.get("predicted_tps_mean"))
            vs_w = pct(s["wall_s_mean"], o.get("wall_s_mean"))
        if ctx <= 32768:
            floor = "**PASS**" if s["predicted_tps_mean"] >= 50.0 else "**FAIL** (below 50)"
        else:
            floor = "Below 50 (floor not set here; open in plan §10)"
        name = "Plain" if mode == "off" else "MTP (draft-mtp)"
        print(f"| {name} | {short} | q8_0 | {p['prompt']['template_tokens']} | 128 | "
              f"{tps[0]:.2f} | {tps[1]:.2f} | {tps[2]:.2f} | **{s['predicted_tps_mean']:.2f}** | "
              f"{s['predicted_tps_min']:.2f}–{s['predicted_tps_max']:.2f} | {s['prompt_tps_mean']:.1f} | "
              f"{s['wall_s_mean']:.2f} | {s['gpu_used_mib_max']} | {s['ram_used_gb_max']:.2f} | {acc} | {vs_t} | {vs_w} | {floor} |")
    print()
    print("### SUMMARY LINES ###")
    for label in ORDER:
        p = pts.get(label)
        if not p:
            continue
        srv = p.get("server") or {}
        print(f"{label}: status={p.get('status')} load={srv.get('load_seconds_to_health')}s "
              f"gpu_load={(srv.get('gpu_after_load') or {}).get('used_mib')} "
              f"ram_load={(srv.get('ram_after_load') or {}).get('used_gb')} "
              f"gpu_max={(p.get('summary') or {}).get('gpu_used_mib_max')} started={p.get('started')} finished={p.get('finished')}")
    print()
    print("### BUFFER ROWS ###")
    print("| Point | Model buffer | KV buffer | Draft KV | RS | Compute | h_nextn | Whole-GPU used max |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for label in ORDER:
        p = pts.get(label)
        if not p or p.get("status") != "ok":
            continue
        logp = LOGS / f"phase4-server-ornith-{label}.log"
        text = logp.read_text(encoding="utf-8", errors="replace")
        model = re.search(r"load_tensors:\s+CUDA0 model buffer size =\s+([\d.]+) MiB", text)
        kv = re.findall(r"llama_kv_cache:\s+CUDA0 KV buffer size =\s+([\d.]+) MiB", text)
        rs = re.search(r"llama_memory_recurrent:\s+CUDA0 RS buffer size =\s+([\d.]+) MiB", text)
        comp = re.search(r"sched_reserve:\s+CUDA0 compute buffer size =\s+([\d.]+) MiB", text)
        hn = re.search(r"h_nextn buffer size =\s+([\d.]+) MiB", text)
        mode, short = label.rsplit("-", 1)
        name = "Plain" if mode == "off" else "MTP"
        main_kv = kv[0] if kv else None
        draft_kv = kv[1] if len(kv) > 1 else None
        print(f"| {name} {short} | {model.group(1) if model else '—'} | {main_kv or '—'} | {draft_kv or '—'} | "
              f"{rs.group(1) if rs else '—'} | {comp.group(1) if comp else '—'} | {hn.group(1) if hn else '—'} | "
              f"{p['summary']['gpu_used_mib_max']} |")
    print()
    print("### MTP VS OFF ###")
    for short in ("4k", "32k", "128k", "256k"):
        o = (pts.get(f"off-{short}") or {}).get("summary") or {}
        m = (pts.get(f"draft-mtp-{short}") or {}).get("summary") or {}
        if o and m:
            print(f"{short}: tok/s {pct(m['predicted_tps_mean'], o['predicted_tps_mean'])}; "
                  f"prompt {pct(m['prompt_tps_mean'], o['prompt_tps_mean'])}; "
                  f"wall {pct(m['wall_s_mean'], o['wall_s_mean'])}; "
                  f"gpu {pct(m['gpu_used_mib_max'], o['gpu_used_mib_max'])}; "
                  f"accept {m['draft_accept_rate_mean'] * 100:.1f}%")
        elif o and not m:
            print(f"{short}: MTP not measured")
    print()
    print("state:", b.get("final_state") or "running", "updated:", b.get("updated"))


if __name__ == "__main__":
    main()
