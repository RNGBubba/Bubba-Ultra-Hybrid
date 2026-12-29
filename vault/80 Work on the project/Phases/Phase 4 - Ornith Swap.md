---
aliases:
  - phase-4
  - phase-4-ornith
---

# Phase 4 - Ornith Swap

Status: done (2026-12-18 vault date; machine log times 2026-12-17 20:33–21:21). Phase 4 of GamePlan draft 4. **Phase 9 final-build re-check (Part 1, 2026-12-19):** Ornith rows and pre-flight were measured again on the exact final build. Where numbers differ, the final-build numbers in [[Benchmarks]] (Phase 9 section) and [[Phase 9 - Log]] replace the Phase 4 numbers as the current record. In particular, Ornith 32k plain is **42.32** tok/s median (FAIL, below 50; Phase 4 mean 43.31) and 32k MTP is **50.79** (PASS, narrow). Ornith 256k MTP is now measured on the final build: it fits tightly (whole-GPU max 11787 MiB, 501 MiB card free) but is much slower than plain at 256k (7.99 vs 18.00 tok/s median). The Phase 4 numbers below stay as the Phase 4 history.
Part: Phases. Folder: `80 Work on the project\Phases\`.
Log: [[Phase 4 - Log]]. Evidence: `<project folder>\logs\phase4-*`; config snapshots `<project folder>\config\phase4-snapshots\`.

## Goal

Add Bubba 9B (Ornith-1.5-9B) as the coding sidecar: entries and groups in the generated llama-swap config, real router targets, swap tests (Mode B short, Mode C long), Ornith speed rows at 4k–256k with MTP on/off, one hard coding task, Ornith bug checks, the router reach test, the open decision and plan fixes, and a clean stop.

## Plan item → result

| Plan item (draft 4, §7 Phase 4; hand-off points 1–6) | Result |
| --- | --- |
| 1. Ornith entries `bubba-9b`, `bubba-9b-long` on port 8083; groups `coding-short` (Mode B) and `ornith-long` (Mode C), generator-driven; each ID in one group | **Done.** `config\ornith.json` + `config\drafter.json` → `scripts\phase3_slot_config.py` → `config\llama-swap.yaml` (7 models, 4 groups, valid; `logs\phase4-config-gen.txt`). |
| 1. Router B/C targets real IDs, `available: true` | **Done.** Mode B `["bubba-4b-coding", "bubba-9b"]`, Mode C `["bubba-9b-long"]`, `available: True`; suite 10/10 + 4/4 PASS. |
| 2. Swaps and swap-back (Mode A → B, A → C), cold loads, swap times | **Done** through llama-swap: A→B 10.100 s, B→A 8.185 s, A→C 5.738 s, C→A 8.123 s; cold 4B 5.293 s, slot 2.317 s, `bubba-9b` 5.794 s, `bubba-4b-coding` 4.306 s, `bubba-9b-long` 5.738 s. |
| 2. Ornith tok/s at 4k, 32k, 128k, 256k, q8_0 KV, 3 runs each, all kept; MTP on/off | **Done for 4k, 32k, 128k plain and MTP and for 256k plain**; 256k MTP **not run** (draft KV 1024 MiB at 262144 would not fit). Rows in [[Benchmarks]]. |
| 2. One hard coding task | **Done; FAIL** — thinking on: 0/16 (all budget spent on reasoning, even 8192 tokens); thinking off: 103 lines, 15.8 s, **10/16**. |
| 2. Ornith bug checks #32348, #20837, #20861, #24737 | **All PASS** at 4k, q8_0 KV, build 13435 ([[Llama.cpp Pre-flight]]). |
| 3. Router reaches Ornith for a coding prompt and stays on 4B for a normal prompt | **Both PASS** (reach normal ok, reach coding ok). |
| 4. Keep Mode D plain; do not test MTP + slot at 256k | **Kept.** `bubba-4b-256k` stays plain; no MTP + slot test at 256k. |
| 5. Record the 32k MTP trade-off as an open decision and the Phase 3 plan fixes | **Done:** [[Open Decision - 32k MTP Trade-off and Plan Fixes]] (plus Phase 4 plan fixes). |
| 6. If time is left: 4B 32k–256k short-chat / code-task / tool-call rows | **Not done** — still missing. |
| Clean stop | Done: 0 `llama-swap.exe`, 0 `llama-server.exe`, 0 ports 8080–8085 listening; GPU 544 MiB after the final check, 586 MiB in the clean-stop check (desktop drift), RAM 8.45 GB (`logs\phase4-clean-stop.txt`). |

## What changed

- `config\ornith.json` (new): Ornith GGUF, port 8083, base flags, MTP flags, entries `bubba-9b` (32768, MTP **on**) and `bubba-9b-long` (262144, MTP **off**).
- `scripts\phase3_slot_config.py`: extended into the single generator for both config files (`--ornith-mtp on|off`, `--ornith-config`); now renders 7 models and 4 groups.
- `config\llama-swap.yaml`: regenerated (generated file, no hand edits); snapshot `config\phase4-snapshots\llama-swap-final.yaml`; diff `logs\phase4-config-diff.txt`.
- `scripts\router.py`: Mode B/C targets real IDs with `available: True`.
- `scripts\phase3_common.py`: `Tee` gained `append=False` (used by the benchmark log).
- New scripts: `phase4_system.py`, `phase4_preflight.py`, `phase4_coding_task.py`, `phase4_ornith_bench.py`, `phase4_final_check.py`, `phase4_summarize.py`, `phase4_tables.py`.
- Backup before edits: `backups\slot4\2026-12-18\`; `backups\README.md` updated.

## Results at a glance

### Swaps, cold loads and VRAM (through llama-swap; system test, Ornith MTP off)

| Swap | Load to ready | Budget |
| --- | --- | --- |
| Mode A → Mode B | **10.100 s** (5.794 + 4.306) | 30 s (plan §4.3) |
| Mode B → Mode A | **8.185 s** (5.874 + 2.311) | 30 s |
| Mode A → Mode C | **5.738 s** | 30 s |
| Mode C → Mode A | **8.123 s** (5.839 + 2.284) | 30 s |

| Mode | Loaded set | Whole GPU | RAM |
| --- | --- | --- | --- |
| A | `bubba-4b` (32k, 4B MTP) + `bubba-slot` (0.8B, 4k) | 5780 MiB (6508 free) | 12.66 GB |
| B | `bubba-4b-coding` (plain 32k) + `bubba-9b` (Ornith 32k) | 10371 MiB (1917 free); with final Ornith MTP on: 10733 MiB whole GPU (1555 MiB free), RAM 17.6 GB (final check with `bubba-9b` MTP on: load 5.721 s for `bubba-9b`, 4.307 s for `bubba-4b-coding`) | 16.42 GB |
| C | `bubba-9b-long` (Ornith 262144 ctx, q8_0 KV) | 11339 MiB (949 free), tight | 13.29 GB |

Full step-by-step table: [[Phase 4 - Log]], [[Server and Ports]].

### Ornith speed (full table, method and all runs in [[Benchmarks]])

| Ctx | Plain tok/s (mean) | MTP tok/s (mean) | MTP vs plain | Plain wall (s) | MTP wall (s) | 50 floor plain / MTP |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | 51.44 | 61.73 | +20.0% | 4.18 | 3.93 (shorter) | PASS / PASS |
| 32k | 43.31 | 51.56 | +19.0% | 21.72 | 23.11 (longer) | **FAIL** / PASS |
| 128k | 26.74 | 29.93 | +11.9% | 116.18 | 128.77 (longer) | Below 50 / Below 50 |
| 256k | 18.11 | not run | — | 316.77 | — | Below 50 / not tested |

### MTP result and final setting

- **128k:** MTP gives **29.93** tok/s vs 26.74 plain (**+11.9%** output); prompt reading 1045.5 vs 1168.6 tok/s (-10.5%); whole request 128.77 s vs 116.17 s (**+10.8%, longer**); whole GPU 9300 vs 8611 MiB (+689); acceptance 60.0% (115 / 69 in run 1).
- **256k plain:** 18.11 tok/s (runs 17.64, 18.30, 18.37), prompt 844.1 tok/s, wall 316.77 s, whole GPU 11537 MiB, RAM 14.35 GB.
- **256k MTP: not run.** The draft KV buffer grows with context (measured 16 MiB at 4k, 128 MiB at 32k, 512 MiB at 128k), so at 262144 it would be 1024 MiB, plus 144 MiB model buffer, 32 MiB `h_nextn` and 16 MiB RS. Mode C plain already uses 11339 MiB whole GPU of 12288 MiB; MTP would not fit on the 12 GB card. Kept off for `bubba-9b-long`.
- **Final setting (in `config\ornith.json`):** `bubba-9b` MTP **on** (Mode B, 32768): at 32k plain is 43.31 (below the 50 floor) and MTP is 51.56 (passes), and at 4k MTP is +20.0% output with a 6.0% shorter wall. Costs: +219 MiB (4k) to +349 MiB (32k) VRAM and a 6.4% longer wall at 32k long-read. `bubba-9b-long` MTP **off** (Mode C, 262144): MTP would not fit at 256k. This follows the plan rule "keep drafting only if it is faster at 4k and 32k" (output is faster at both, and 32k passes the floor only with MTP). mrbubba can switch either entry in `config\ornith.json` and rerun `python -B <project folder>\scripts\phase3_slot_config.py`.

### Bug checks, coding task, routing

- **Bug checks on Ornith (4k, direct server, build 13435):** #24737, #20837, #32348, #20861 all **PASS**. Tool calls valid 6/6, no XML, cache reused (`cache_n` 303 / 301). Details: [[Llama.cpp Pre-flight]].
- **Hard coding task:** **FAIL**. Default thinking: 4096, 4096 and 8192 tokens all spent on reasoning, no code (0/16). Thinking off: 103 lines in 15.8 s, 806 tokens, 51.99 tok/s, **10/16 tests passed** (cycle message misses the task name; `critical_path` uses a list inside `@lru_cache`; tie-break batching not covered by tests). Details: [[Phase 4 - Log]].
- **Routing:** suite 10/10 fixed + 4/4 extra PASS (65.1–119.7 ms, mean 82.5 ms). Normal prompt r01 → Mode A, stayed on `bubba-4b` + `bubba-slot` (no Ornith process). Heavy coding prompt r07 → Mode B, request to `bubba-9b` swapped Mode A out and Ornith answered, then `bubba-4b-coding` loaded beside it. Both reach checks True.

## Open decision and plan fixes

- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]: open for mrbubba — keep `draft-mtp` on Bubba 4B (output +25.5–27.7%, whole request +6.7% at 32k long-read) or set `drafting.mode = "off"`. The same note holds the Phase 3 and Phase 4 plan fixes (separate 4B MTP head file, Mode A 32k context, two IDs per shared-port model, 2B/0.8B default thinking, Mode B at 32k, Ornith in-file MTP layer, coding budget counts reasoning).
- For Ornith the Phase 4 choice is recorded in the config: MTP **on** for `bubba-9b` (32k floor passes only with MTP: 43.31 → 51.56) and **off** for `bubba-9b-long` (MTP draft KV at 262144 would be 1024 MiB; would not fit). mrbubba can change each entry in `config\ornith.json` and rerun the generator.

## Deviations from the plan wording

- Mode B entries run 32768 context (not 4k): rule 4 sends heavy coding up to 32k to Mode B.
- `bubba-4b-coding` is plain 4B (no drafter slot, no MTP head) so Mode B fits.
- `bubba-9b-long` runs 262144 context, covering 128k and 256k requests in Mode C.
- Mode C whole GPU 11339 MiB is 89 MiB over the 11250 MiB whole-GPU mark used earlier; whole GPU includes ~500 MiB desktop apps, net model use is 10837 MiB over the 502 MiB idle baseline. Fits tight (949 MiB free of 12288 MiB).
- Mode B RAM is 17.60 GB in the final config (Ornith MTP on; 16.42 GB with MTP off), 91.7% of the 19.2 GB limit.
- 256k MTP not run; 4B 32k–256k short-chat/code-task/tool-call rows not done; coding task third attempt (thinking off + test feedback) not run.

## What Phase 5 (memory) needs

> **Done in Phase 5 (2026-12-18):** the pair gate passed for Mode A (+1950 MiB whole GPU, +2.06 GB RAM); the memory service runs on 8084 with six linked tiers, graph and Graph RAG and on-demand child servers on 8085/8086; beside Mode B/C/D the pair runs on CPU/RAM (RAM +~2 GB; unloaded after each request beside Mode C); router rules 3 and 6 return the service address with `available: true`; 4B and Ornith memory tool paths and the Mode D 256k budget test passed. The text below is the Phase 4 hand-off record; current results are in [[Phase 5 - Log]] and [[Phase 5 - Memory Gate and Service]].

- **Free VRAM at load time:** Mode A uses 5780 MiB whole GPU (6508 free) — that is the room for the memory pair (embedding + reranker). Mode B leaves 1555 MiB in the final config (1917 MiB with Ornith MTP off) and Mode C leaves 949 MiB: the memory pair must not be kept resident beside Mode C, and beside Mode B only if the pair fits in about 1.5 GB. Phase 1 load checks (4k, one at a time): `Qwen3-Embedding-0.6B-Q8_0.gguf` 1701 MiB whole GPU, `qwen3-reranker-0.6b-q8_0.gguf` 1707 MiB, idle 497 MiB (about 1.2 GB above idle each). Phase 5 must measure the pair alone at 4k first, then decide whether it stays loaded during swaps or loads on demand.
- **RAM:** Mode B is already at 17.60 GB in the final config (16.42 GB with MTP off) of the 19.2 GB limit; the pair's CPU/RAM mode at 256k must stay inside the limit.
- **Port and config:** tool services (memory, J-Space, graph, tool router) belong on 8084 per plan §4.1; they are not in the llama-swap model groups today, and the generator has no section for them yet. Memory needs a config file like `drafter.json` and `ornith.json`.
- **Router:** rules 3 and 6 (memory tool flag / memory needed) already exist in `scripts\router.py` with `available: false` for the memory service; Phase 5 should set its real address and `available: true`, and check the tool-call path with the memory tool schema on 4B (and 9B if memory is reachable from Mode B).
- **Open for mrbubba:** the 4B 32k MTP trade-off; the long-context floor (Ornith 128k and 256k are below 50 tok/s, like 4B).

## Links

- [[Phase 4 - Log]]
- [[Ornith - Bubba 9B]]
- [[Server and Ports]]
- [[Fresh Project - Stack]]
- [[Memory Overview]]
- [[Phase 5 - Memory Gate and Service]]
- [[Index]]

## Related notes

- [[Phase 3 - Drafter Slot and Router]]
- [[Phase 3 - Log]]
- [[Main Brain - Bubba 4B]]
- [[Drafter Slot]]
- [[Benchmarks]]
- [[Llama.cpp Pre-flight]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Words List]]
