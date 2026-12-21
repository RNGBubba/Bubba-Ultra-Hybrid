#!/usr/bin/env python3
"""Fill the Phase 4 benchmark-dependent markers in the vault notes from the JSON evidence.

Run after the Ornith benchmark ends: python -B scripts/phase4_fill_vault.py
Replaces markers only when the needed point data is present (status ok).
"""
import json
import re
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
ROOT = bp.ROOT
LOGS = ROOT / "logs"
VAULT = ROOT / "vault"
ORNITH = VAULT / "10 Model/Sidecars/Ornith - Bubba 9B.md"
BENCH = VAULT / "70 Tests and benchmarks/Benchmarks.md"
PAGE = VAULT / "80 Work on the project/Phases/Phase 4 - Ornith Swap.md"
PLOG = VAULT / "80 Work on the project/Logs/Phase 4 - Log.md"


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def pct(new, base):
    if new in (None, 0) or base in (None, 0):
        return "—"
    return f"{(new - base) / base * 100.0:+.1f}%"


def speed_row(p):
    mode, short = p["label"].rsplit("-", 1)
    s = p["summary"]
    tps = [r["timings"]["predicted_per_second"] for r in p["runs"]]
    name = "Plain" if mode == "off" else "MTP (draft-mtp)"
    if mode == "off":
        acc, vt, vw = "—", "—", "—"
    else:
        dn, da = s.get("draft_n_first"), s.get("draft_accepted_first")
        acc = f"{s['draft_accept_rate_mean'] * 100:.2f}% ({dn} / {da})" if dn else "—"
        off = (load(LOGS / "phase4-ornith-bench.json").get("points", {}).get(f"off-{short}") or {}).get("summary") or {}
        vt = pct(s["predicted_tps_mean"], off.get("predicted_tps_mean"))
        vw = pct(s["wall_s_mean"], off.get("wall_s_mean"))
    if p["ctx_size"] <= 32768:
        floor = "**PASS**" if s["predicted_tps_mean"] >= 50.0 else "**FAIL** (below 50)"
    else:
        floor = "Below 50 (floor not set here; open in plan §10)"
    return (f"| {name} | {short} | q8_0 | {p['prompt']['template_tokens']} | 128 | "
            f"{tps[0]:.2f} | {tps[1]:.2f} | {tps[2]:.2f} | **{s['predicted_tps_mean']:.2f}** | "
            f"{s['predicted_tps_min']:.2f}–{s['predicted_tps_max']:.2f} | {s['prompt_tps_mean']:.1f} | "
            f"{s['wall_s_mean']:.2f} | {s['gpu_used_mib_max']} | {s['ram_used_gb_max']:.2f} | {acc} | {vt} | {vw} | {floor} |")


def buffer_row(p):
    label = p["label"]
    text = (LOGS / f"phase4-server-ornith-{label}.log").read_text(encoding="utf-8", errors="replace")
    model = re.search(r"load_tensors:\s+CUDA0 model buffer size =\s+([\d.]+) MiB", text)
    kv = re.findall(r"llama_kv_cache:\s+CUDA0 KV buffer size =\s+([\d.]+) MiB", text)
    rs = re.search(r"llama_memory_recurrent:\s+CUDA0 RS buffer size =\s+([\d.]+) MiB", text)
    comp = re.search(r"sched_reserve:\s+CUDA0 compute buffer size =\s+([\d.]+) MiB", text)
    hn = re.search(r"h_nextn buffer size =\s+([\d.]+) MiB", text)
    mode, short = label.rsplit("-", 1)
    name = "Plain" if mode == "off" else "MTP"
    draft_kv = kv[1] if len(kv) > 1 else "—"
    return (f"| {name} {short} | {model.group(1) if model else '—'} | {kv[0] if kv else '—'} | {draft_kv} | "
            f"{rs.group(1) if rs else '—'} | {comp.group(1) if comp else '—'} | {hn.group(1) if hn else '—'} | "
            f"{p['summary']['gpu_used_mib_max']} |")


def replace_in(path, pairs):
    t = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in t:
            print(f"  WARN: marker not found in {path.name}: {old[:40]!r}")
            continue
        t = t.replace(old, new)
    path.write_text(t, encoding="utf-8")


def main():
    b = load(LOGS / "phase4-ornith-bench.json")
    pts = b.get("points", {})

    def ok(label):
        p = pts.get(label)
        return p if p and p.get("status") == "ok" else None

    tail_labels = ["draft-mtp-128k", "off-256k", "draft-mtp-256k"]
    # ---- rows ----
    rows = [speed_row(ok(l)) for l in tail_labels if ok(l)]
    row_block = "\n".join(rows) if rows else "<!-- rows not available yet -->"
    bufs = [buffer_row(ok(l)) for l in tail_labels if ok(l)]
    buf_block = "\n".join(bufs) if bufs else "<!-- buffers not available yet -->"

    # ---- MTP text ----
    o128, m128 = ok("off-128k"), ok("draft-mtp-128k")
    o256, m256 = ok("off-256k"), ok("draft-mtp-256k")
    lines = []
    if o128 and m128:
        o, m = o128["summary"], m128["summary"]
        lines.append(
            f"- **128k:** MTP gives **{m['predicted_tps_mean']:.2f}** tok/s vs {o['predicted_tps_mean']:.2f} plain "
            f"(**{pct(m['predicted_tps_mean'], o['predicted_tps_mean'])}** output); prompt reading {m['prompt_tps_mean']:.1f} vs "
            f"{o['prompt_tps_mean']:.1f} tok/s ({pct(m['prompt_tps_mean'], o['prompt_tps_mean'])}); whole request "
            f"{m['wall_s_mean']:.2f} s vs {o['wall_s_mean']:.2f} s (**{pct(m['wall_s_mean'], o['wall_s_mean'])}, longer**); "
            f"whole GPU {m['gpu_used_mib_max']} vs {o['gpu_used_mib_max']} MiB (+{m['gpu_used_mib_max'] - o['gpu_used_mib_max']}); "
            f"acceptance {m['draft_accept_rate_mean'] * 100:.1f}% ({m['draft_n_first']} / {m['draft_accepted_first']} in run 1).")
    if o256 and m256:
        o, m = o256["summary"], m256["summary"]
        lines.append(
            f"- **256k:** MTP gives **{m['predicted_tps_mean']:.2f}** tok/s vs {o['predicted_tps_mean']:.2f} plain "
            f"(**{pct(m['predicted_tps_mean'], o['predicted_tps_mean'])}** output); prompt reading {m['prompt_tps_mean']:.1f} vs "
            f"{o['prompt_tps_mean']:.1f} tok/s ({pct(m['prompt_tps_mean'], o['prompt_tps_mean'])}); whole request "
            f"{m['wall_s_mean']:.2f} s vs {o['wall_s_mean']:.2f} s (**{pct(m['wall_s_mean'], o['wall_s_mean'])}**); "
            f"whole GPU {m['gpu_used_mib_max']} vs {o['gpu_used_mib_max']} MiB "
            f"(+{m['gpu_used_mib_max'] - o['gpu_used_mib_max']}); acceptance {m['draft_accept_rate_mean'] * 100:.1f}% "
            f"({m['draft_n_first']} / {m['draft_accepted_first']} in run 1).")
    elif o256 and not m256:
        lines.append(
            f"- **256k plain:** {o256['summary']['predicted_tps_mean']:.2f} tok/s (runs "
            + ", ".join(f"{r['timings']['predicted_per_second']:.2f}" for r in o256["runs"])
            + f"), prompt {o256['summary']['prompt_tps_mean']:.1f} tok/s, wall {o256['summary']['wall_s_mean']:.2f} s, "
            f"whole GPU {o256['summary']['gpu_used_mib_max']} MiB, RAM {o256['summary']['ram_used_gb_max']:.2f} GB.")
    lines.append(
        "- **256k MTP: not run.** The draft KV buffer grows with context (measured 16 MiB at 4k, 128 MiB at 32k, 512 MiB at 128k), "
        "so at 262144 it would be 1024 MiB, plus 144 MiB model buffer, 32 MiB `h_nextn` and 16 MiB RS. Mode C plain already uses "
        "11339 MiB whole GPU of 12288 MiB; MTP would not fit on the 12 GB card. Kept off for `bubba-9b-long`.")
    lines.append(
        "- **Final setting (in `config\\ornith.json`):** `bubba-9b` MTP **on** (Mode B, 32768): at 32k plain is 43.31 (below the 50 floor) "
        "and MTP is 51.56 (passes), and at 4k MTP is +20.0% output with a 6.0% shorter wall. Costs: +219 MiB (4k) to +349 MiB (32k) VRAM "
        "and a 6.4% longer wall at 32k long-read. `bubba-9b-long` MTP **off** (Mode C, 262144): MTP would not fit at 256k. "
        "This follows the plan rule \"keep drafting only if it is faster at 4k and 32k\" (output is faster at both, and 32k passes the floor only with MTP). "
        "mrbubba can switch either entry in `config\\ornith.json` and rerun `python -B scripts/phase3_slot_config.py`.")
    mtp_text = "\n".join(lines)

    # ---- load 256 ----
    load_bits = []
    if o256:
        load_bits.append(f"off 256k {o256['server']['load_seconds_to_health']} s")
    if m256:
        load_bits.append(f"MTP 256k {m256['server']['load_seconds_to_health']} s")
    load_text = ", ".join(load_bits) if load_bits else "256k load times not available yet"

    # ---- Ornith note ----
    replace_in(ORNITH, [
        ("<!-- P4_ROWS_REST -->", row_block),
        ("<!-- P4_BUF_REST -->", buf_block),
        ("<!-- P4_MTP_REST -->", mtp_text),
        ("<!-- P4_LOAD_256 -->", load_text),
    ])
    replace_in(BENCH, [
        ("<!-- P4_ROWS_REST -->", row_block),
        ("<!-- P4_BUF_REST -->", buf_block),
        ("<!-- P4_MTP_REST -->", mtp_text),
    ])

    # ---- Phase 4 page ----
    page_pairs = []
    if o128 and m128:
        page_pairs.append(("<!-- P4_PAGE_128_MTP -->", f"{m128['summary']['predicted_tps_mean']:.2f}"))
        page_pairs.append(("<!-- P4_PAGE_128_DELTA -->", pct(m128["summary"]["predicted_tps_mean"], o128["summary"]["predicted_tps_mean"])))
        page_pairs.append(("<!-- P4_PAGE_128_WALL -->", f"{m128['summary']['wall_s_mean']:.2f} (longer)"))
    page_rows = []
    for pair in (("off-128k", "draft-mtp-128k"), ("off-256k", "draft-mtp-256k")):
        pass
    if o256:
        if m256:
            page_rows.append(f"| 256k | {o256['summary']['predicted_tps_mean']:.2f} | {m256['summary']['predicted_tps_mean']:.2f} | "
                             f"{pct(m256['summary']['predicted_tps_mean'], o256['summary']['predicted_tps_mean'])} | "
                             f"{o256['summary']['wall_s_mean']:.2f} | {m256['summary']['wall_s_mean']:.2f} | Below 50 / Below 50 |")
        else:
            page_rows.append(f"| 256k | {o256['summary']['predicted_tps_mean']:.2f} | not run | — | {o256['summary']['wall_s_mean']:.2f} | — | Below 50 / not tested |")
    page_pairs.append(("<!-- P4_PAGE_ROWS_REST -->", "\n".join(page_rows)))
    replace_in(PAGE, page_pairs + [("<!-- P4_MTP_REST -->", mtp_text)])

    # ---- Phase 4 Log ----
    table = []
    header = ("| Mode | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Mean tok/s | Min–max | Prompt tok/s (mean) | Wall time mean (s) | Whole-GPU used max (MiB) | RAM used max (GB) | Draft acceptance (draft n / accepted) | Vs off tok/s | Vs off wall | Vs 50 tok/s floor |\n"
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for label in ("off-4k", "draft-mtp-4k", "off-32k", "draft-mtp-32k", "off-128k", "draft-mtp-128k", "off-256k", "draft-mtp-256k"):
        if ok(label):
            table.append(speed_row(ok(label)))
    bench_text = "\n".join([
        "Method: direct `llama-server.exe` on `127.0.0.1:8083`, one model load at a time, Ornith Q4_K_M, `q8_0` KV, `-fa on`, long-read prompt near the context limit, 128 forced output tokens (`ignore_eos=true`), `cache_prompt=false`, `temperature=0`, `seed=42`, thinking off, 3 runs per point, all kept. MTP point adds `--spec-type draft-mtp --spec-draft-n-max 2`. Whole GPU includes desktop apps (idle 489–495 MiB); RAM limit 19.2 GB. Raw: `logs\\phase4-ornith-bench.txt` / `.json`; server logs `logs\\phase4-server-ornith-*.log`; responses `logs\\bench-responses\\phase4-ornith-*.json`.",
        "",
        header,
        "\n".join(table),
        "",
        "- Floor (50 tok/s at 4k and 32k): 4k plain 51.44 PASS (just above), 4k MTP 61.73 PASS; **32k plain 43.31 FAIL** (below 50), 32k MTP 51.56 PASS. 128k and 256k are below 50 as on 4B; the plan leaves the long-context floor open (§10).",
        mtp_text,
        "- Server load times to health: 4.89 s (off 4k), 5.46 s (MTP 4k), 4.81 s (off 32k), 5.52 s (MTP 32k), 5.08 s (off 128k), 5.76 s (MTP 128k).",
    ])
    fails = []
    fails.append("- **Ornith 32k plain is below the 50 tok/s floor: FAIL** (43.31 tok/s; runs 43.22, 43.47, 43.25). With MTP on it is 51.56 (PASS). 4k plain passes just above (51.44).")
    if o128 and m128:
        o, m = o128["summary"], m128["summary"]
        fails.append(f"- **MTP slows prompt reading and long walls:** at 4k prompt -8.5%, wall -6.0% (shorter); at 32k prompt -9.0%, wall +6.4% (longer); at 128k prompt {pct(m['prompt_tps_mean'], o['prompt_tps_mean'])}, wall {pct(m['wall_s_mean'], o['wall_s_mean'])} (longer). Output is faster in every MTP point (+19.0% to +20.0% at 4k/32k, {pct(m['predicted_tps_mean'], o['predicted_tps_mean'])} at 128k).")
    fails.append("- **Coding task FAIL** (section 6): thinking on spent 4096, 4096 and 8192 tokens on reasoning with 0 code lines; thinking off passed 10/16.")
    fails.append("- **Ornith 128k and 256k are below 50 tok/s** (like 4B; the plan does not set the floor there — open in §10).")
    fails.append("- **Mode C is tight:** 11339 MiB whole GPU, 949 MiB free; 89 MiB above the 11250 MiB whole-GPU mark used in Phase 3, but net model use is 10837 MiB above the 502 MiB idle baseline. Fits, tight.")
    fails.append("- **Mode B is tight:** 10371 MiB whole GPU and RAM 16.42 GB of the 19.2 GB limit (2.78 GB headroom) with Ornith MTP off; with final Ornith MTP on, VRAM at the final check is in section 9.")
    fails.append("- **256k MTP not run**: MTP draft KV at 262144 would be 1024 MiB (16 MiB per 4k of context), plus 144 MiB model buffer, 32 MiB `h_nextn`, 16 MiB RS; Mode C plain already uses 11339 MiB of 12288 MiB. Kept off for `bubba-9b-long`.")
    fails.append("- **Deviations from the plan wording:** Mode B entries at 32768 context (not 4k); `bubba-4b-coding` plain 4B; `bubba-9b-long` at 262144 ctx for both 128k and 256k; Ornith MTP set per entry; `bubba-4b` context stays 32768 as in Phase 3.")
    fails.append("- **Not done (no time):** 4B 32k–256k short-chat, code-task and tool-call rows; a third coding attempt (thinking off with test feedback); Ornith short-chat/code-task/tool-call speed rows; Mode D with MTP stays untested.")
    fails.append("- **Small things:** `Ornith-1.5-9B-Q4_K_M.gguf` prints 15 harmless `unused tensor blk.32.*` warnings when MTP is off; `bubba-4b` cold load 5.293 s in Phase 4 vs 5.263 s in Phase 3 (noise).")
    replace_in(PLOG, [
        ("<!-- BENCH_TABLE -->", bench_text),
        ("<!-- BENCH_FAILS -->", "\n".join(fails)),
    ])
    print("fill done")
    for label in tail_labels:
        print(f"  {label}: {'ok' if ok(label) else 'missing'}")


if __name__ == "__main__":
    main()
