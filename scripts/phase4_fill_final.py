#!/usr/bin/env python3
"""Fill the final-config-check markers in the vault notes from logs/phase4-final-check.json."""
import json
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


def replace_in(path, pairs):
    t = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in t:
            print(f"  WARN: marker not found in {path.name}: {old[:48]!r}")
            continue
        t = t.replace(old, new)
    path.write_text(t, encoding="utf-8")


def main():
    f = json.loads((LOGS / "phase4-final-check.json").read_text(encoding="utf-8"))
    if f.get("error"):
        raise SystemExit(f"final check has an error: {f['error']}")
    b_gpu = f["mode_b_gpu"]
    b_ram = f["mode_b_ram"]
    chat = f.get("mode_b_9b_chat", {})
    tim = chat.get("timings") or {}
    gen = f.get("generate", {})
    r9 = f["swap_to_b_9b"]
    rc = f["swap_to_b_4b_coding"]
    r4 = f["back_to_a_4b"]
    rs = f["back_to_a_slot"]
    a_gpu = f["mode_a_gpu"]
    a_ram = f["mode_a_ram"]
    b_text = (f"{b_gpu['used_mib']} MiB whole GPU ({b_gpu['free_mib']} MiB free), RAM {b_ram['used_gb']} GB "
              f"(final check with `bubba-9b` MTP on: load {r9['load_to_ready_s']} s for `bubba-9b`, "
              f"{rc['load_to_ready_s']} s for `bubba-4b-coding`)")
    b_short = f"{b_gpu['used_mib']} MiB whole GPU ({b_gpu['free_mib']} MiB free), RAM {b_ram['used_gb']} GB"
    mtp_final = (
        "`bubba-9b`: **MTP on**; `bubba-9b-long`: **MTP off**. Why: at 32k Ornith plain is 43.31 tok/s (below the 50 floor) and MTP is 51.56 "
        "(PASS); at 4k MTP is +20.0% output and the wall is 6.0% shorter. `bubba-9b-long` runs 262144 context: MTP draft KV there would be "
        "1024 MiB (16 MiB per 4k of context: 16/128/512 MiB measured at 4k/32k/128k) plus 144 MiB model, 32 MiB `h_nextn`, 16 MiB RS, and "
        "Mode C plain already uses 11339 MiB whole GPU of 12288 MiB. Generated config valid: `config is valid: 7 model(s), 0 peer(s)` "
        f"(`{gen.get('validate_out')}`); snapshots `config\\phase4-snapshots\\ornith-final.json` and `llama-swap-final.yaml`; diff `logs\\phase4-config-diff.txt`.")
    final_bm = (
        f"config regenerated and valid (7 models); Mode A loaded (4b {f['mode_a_4b']['load_to_ready_s']} s + slot {f['mode_a_slot']['load_to_ready_s']} s, "
        f"{a_gpu['used_mib']} MiB whole GPU, RAM {a_ram['used_gb']} GB); swap A→B with MTP on: `bubba-9b` ready {r9['load_to_ready_s']} s "
        f"(status {r9['status']}), then `bubba-4b-coding` {rc['load_to_ready_s']} s → Mode B **{b_text}**; chat `7 * 6` on `bubba-9b`: "
        f"HTTP {chat.get('status')}, {chat.get('content')!r}, {chat.get('elapsed_s')} s, draft_n={tim.get('draft_n')}, accepted={tim.get('draft_n_accepted')}; "
        f"swap back B→A: {r4['load_to_ready_s']} s + {rs['load_to_ready_s']} s → {f['after_back_gpu']['used_mib']} MiB; unload {f['unload'].get('unload_s')} s; "
        f"stop: {f['final_processes']['llama_swap']} llama-swap, {f['final_processes']['llama_server']} llama-server, GPU "
        f"{(f['stop'].get('gpu_after_stop') or {}).get('used_mib')} MiB (`logs\\phase4-final-check.txt` / `.json`).")
    not_done = (
        "Ornith 256k with MTP (the draft KV at 262144 would be 1024 MiB; it would not fit on the 12 GB card, so it was not run); "
        "Ornith short-chat, code-task and tool-call speed rows; 4B 32k–256k short-chat, code-task and tool-call rows; a third coding attempt "
        "(thinking off with the test output as feedback); Mode D with MTP (kept plain per the Phase 4 instruction); Ornith MTP + drafter slot at 256k.")
    log_final = "\n".join([
        "Final config check (`scripts\\phase4_final_check.py`; `logs\\phase4-final-check.txt` / `.json`, `logs\\phase4-swap-final.log`), run after the benchmark with the final `config\\ornith.json` (`bubba-9b` MTP on, `bubba-9b-long` MTP off):",
        "",
        f"- Config regenerated from `drafter.json` + `ornith.json`: `{gen.get('validate_out')}` (7 models, 0 peers); `drafter.json` hash unchanged (`d4e7b256…`), `ornith.json` hash `a75ad7a2…`.",
        f"- Mode A loaded: `bubba-4b` ready {f['mode_a_4b']['load_to_ready_s']} s, `bubba-slot` {f['mode_a_slot']['load_to_ready_s']} s; whole GPU {a_gpu['used_mib']} MiB, RAM {a_ram['used_gb']} GB.",
        f"- Swap A → B with MTP on: `bubba-9b` ready {r9['load_to_ready_s']} s (HTTP {r9['status']}, reply {r9.get('reply')!r}); chat `7 * 6` → {chat.get('content')!r} in {chat.get('elapsed_s')} s with `draft_n={tim.get('draft_n')}`, accepted {tim.get('draft_n_accepted')} (MTP working in Mode B); then `bubba-4b-coding` ready {rc['load_to_ready_s']} s (HTTP {rc['status']}). **Mode B final: {b_text}.**",
        f"- Swap back B → A: `bubba-4b` {r4['load_to_ready_s']} s + `bubba-slot` {rs['load_to_ready_s']} s → {f['after_back_gpu']['used_mib']} MiB whole GPU. Unload all {f['unload'].get('unload_s')} s. Stop: {f['final_processes']['llama_swap']} `llama-swap.exe`, {f['final_processes']['llama_server']} `llama-server.exe`, GPU {(f['stop'].get('gpu_after_stop') or {}).get('used_mib')} MiB.",
        "",
        "## What Phase 5 (memory) needs — hand-off",
        "",
        "- **VRAM room:** the memory pair (embedding + reranker) must be measured alone first (plan Phase 5). Phase 1 load checks at 4k: embedding 1701 MiB and reranker 1707 MiB whole GPU each (idle 497), about 1.2 GB above idle each. Mode A leaves 6508 MiB whole GPU free (5780 used) — room for the pair. Mode B final leaves " + f"{b_gpu['free_mib']} MiB free" + " — tight for a resident pair. Mode C leaves 949 MiB free — the pair should not stay resident beside Ornith Mode C; Phase 5 must decide on-demand loading or accept swapping. Tool services belong on port 8084 (plan §4.1) and are not part of the llama-swap model groups or the generator yet.",
        "- **RAM:** Mode B is the highest RAM point measured so far (16.42 GB with plain Ornith of the 19.2 GB limit; final " + f"{b_ram['used_gb']} GB" + "). The pair's CPU/RAM mode at 256k must stay inside 19.2 GB.",
        "- **Router:** rules 3 and 6 (memory tool flag / memory needed) already exist with `available: false`; Phase 5 must add the memory service address, set `available: true`, and test the memory tool call path (tool calls on 4B and Ornith are clean: #20837 and #32348 pass on both).",
        "- **Open for mrbubba:** 4B 32k MTP trade-off ([[Open Decision - 32k MTP Trade-off and Plan Fixes]]); long-context 50 tok/s floor (Ornith 128k 26.74 plain, 256k " + "(see section 5)" + "; below 50 like 4B).",
        "- **Config files to follow the pattern:** `config\\drafter.json` (slot) and `config\\ornith.json` (sidecar) are both read by `scripts\\phase3_slot_config.py`; a memory service config belongs in a similar file.",
    ])
    replace_in(ORNITH, [
        ("<!-- P4_FINAL_MODE_B -->", b_short),
        ("<!-- P4_MODE_B_FINAL -->", b_text),
        ("<!-- P4_MODEB_TIGHT -->", f"{b_gpu['free_mib']} MiB free of 12288 MiB whole GPU, RAM {b_ram['used_gb']} GB"),
        ("<!-- P4_NOT_DONE -->", not_done),
    ])
    replace_in(BENCH, [("<!-- P4_MODE_B_FINAL -->", b_text), ("<!-- P4_FINAL_BM -->", final_bm)])
    replace_in(PAGE, [("<!-- P4_MODE_B_FINAL -->", b_text)])
    replace_in(PLOG, [("<!-- MTP_FINAL -->", mtp_final), ("<!-- FINAL_AND_PHASE5 -->", log_final)])
    print("final fill done")


if __name__ == "__main__":
    main()
