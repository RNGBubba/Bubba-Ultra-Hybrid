# Phase 4 - Log

Plain words: [[Words List]].

Status: done (2026-12-18 vault date; machine log times 2026-12-17 20:33–21:21). Phase 4 of GamePlan draft 4: Ornith swap. **Phase 9 final-build re-check (Part 1, 2026-12-19):** Ornith rows and pre-flight were measured again on the exact final build. Where numbers differ, the final-build numbers in [[Benchmarks]] (Phase 9 section) and [[Phase 9 - Log]] replace the Phase 4 numbers as the current record. In particular, Ornith 32k plain is **42.32** tok/s median on the final build (FAIL, below 50; Phase 4 mean was 43.31) and 32k MTP is **50.79** (PASS, narrow). Ornith 256k MTP is now measured on the final build: it fits tightly (whole-GPU max 11787 MiB, 501 MiB card free) but is much slower than plain at 256k (7.99 vs 18.00 tok/s median). The Phase 4 numbers below stay as the Phase 4 history.
Part: Logs. Folder: `80 Work on the project\Logs\`.
Page: [[Phase 4 - Ornith Swap]]. Evidence: `<project folder>\logs\phase4-*`, config snapshots `<project folder>\config\phase4-snapshots\`.

## 1. What the plan asked and what happened

| Plan item (draft 4, §7 Phase 4) | Result |
| --- | --- |
| Add Ornith entries `bubba-9b`, `bubba-9b-long` on port 8083; groups `coding-short` (Mode B) and `ornith-long` (Mode C), from the config tool | Done. `config\ornith.json` (new) + `config\drafter.json` → `scripts\phase3_slot_config.py` → `config\llama-swap.yaml`: 7 models, 4 groups, `llama-swap -validate` exit 0 (`logs\phase4-config-gen.txt`). |
| Router B/C targets real IDs, `available: true`; one group per model ID | Done. `scripts\router.py`: B `["bubba-4b-coding","bubba-9b"]`, C `["bubba-9b-long"]`, `available: True`. Suite 10/10 + 4/4 PASS. |
| Mode A → B and back, Mode A → C and back: swaps, cold loads | Done through llama-swap; all under 30 s (section 4). |
| Ornith tok/s at 4k, 32k, 128k, 256k, q8_0 KV, 3 runs each, MTP on/off | 4k, 32k, 128k, 256k plain and MTP rows: see section 5 and [[Benchmarks]] (256k MTP: see section 5). |
| One hard coding task | Done on Ornith; **FAIL** (section 6). |
| Ornith bug checks #32348, #20837, #20861, #24737 | All PASS on Ornith at 4k q8_0 (section 7, [[Llama.cpp Pre-flight]]). |
| Router reaches Ornith for a coding prompt, stays on 4B for a normal prompt | Both PASS (section 4). |
| Mode D plain; do not test MTP + slot at 256k | Kept: `bubba-4b-256k` is still plain; no MTP + slot test at 256k was run. |
| Open decision (32k MTP trade-off) and plan fixes in the vault | Done: [[Open Decision - 32k MTP Trade-off and Plan Fixes]]. |
| If time is left: 4B 32k–256k short-chat / code-task / tool-call rows | **Not done** — no time (Ornith rows and bug checks used the session). Still missing. |
| Clean stop | Done; see section 8. |

## 2. Config changes (generator-driven, no hand edit of the YAML)

- Backup before edits: `backups\slot4\2026-12-18\` (31 vault files + config folder), log `logs\phase4-backup.txt`; `backups\README.md` updated.
- `config\drafter.json`: unchanged (`drafter.model = bubba-0.8b`, `drafting.mode = draft-mtp`).
- `config\ornith.json` (new): Ornith GGUF path, port 8083, base flags (`--n-gpu-layers 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on`), MTP flags (`--spec-type draft-mtp --spec-draft-n-max 2`), entries `bubba-9b` (ctx 32768) and `bubba-9b-long` (ctx 262144), each with its own `mtp` switch.
- `scripts\phase3_slot_config.py` (kept name, single generator): reads both JSON files and writes `config\llama-swap.yaml`. New flags `--ornith-mtp on|off` (test override) and `--ornith-config`. Template now: 7 models (`bubba-4b`, `bubba-4b-256k`, `bubba-4b-coding`, `bubba-slot`, `bubba-slot-256k`, `bubba-9b`, `bubba-9b-long`), 4 groups (`main-4k`, `main-256k`, `coding-short`, `ornith-long`), each model ID in one group only, `swap: false`, `exclusive: true`.
- `bubba-4b-coding` (new, plain 4B at 32768, no drafter and no MTP) joins `coding-short` with `bubba-9b`, so Mode B = 4B plain + Ornith without the drafter slot. Why: rule 4 sends heavy coding ≤32k to Mode B, so both servers need 32k context; adding the MTP head to the 4B in Mode B would add about 0.5 GB to an already tight pair.
- Router `scripts\router.py`: Mode B targets `["bubba-4b-coding", "bubba-9b"]`, Mode C `["bubba-9b-long"]`, `available: True`; notes removed.
- Snapshots: `config\phase4-snapshots\ornith-initial.json`, `llama-swap-phase4-initial.yaml`, `drafter-phase4.json`; final snapshots and the diff vs the Phase 3 config: `logs\phase4-config-diff.txt`.
- Final Ornith MTP setting in `config\ornith.json`: `bubba-9b`: **MTP on**; `bubba-9b-long`: **MTP off**. Why: at 32k Ornith plain is 43.31 tok/s (below the 50 floor) and MTP is 51.56 (PASS); at 4k MTP is +20.0% output and the wall is 6.0% shorter. `bubba-9b-long` runs 262144 context: MTP draft KV there would be 1024 MiB (16 MiB per 4k of context: 16/128/512 MiB measured at 4k/32k/128k) plus 144 MiB model, 32 MiB `h_nextn`, 16 MiB RS, and Mode C plain already uses 11339 MiB whole GPU of 12288 MiB. Generated config valid: `config is valid: 7 model(s), 0 peer(s)` (`config is valid: 7 model(s), 0 peer(s)`); snapshots `config\phase4-snapshots\ornith-final.json` and `llama-swap-final.yaml`; diff `logs\phase4-config-diff.txt`.

## 3. What was found about Ornith (Bubba 9B)

- File `<project folder>\models\Ornith-1.5-9B-Q4_K_M.gguf`: 5,780,090,816 bytes, 442 tensors, 33 blocks, 15 `blk.32.*` tensors and `nextn_predict_layers = 1` — the MTP layer is **inside the same GGUF**. No separate draft file is needed. With MTP off, the loader prints 15 `unused tensor blk.32.* ... ignoring` warnings (harmless; load and health pass).
- MTP flags that work: `--spec-type draft-mtp --spec-draft-n-max 2` (no `--spec-draft-model`). Log lines: `creating MTP draft context against the target model '...Ornith-1.5-9B-Q4_K_M.gguf'`, `adding speculative implementation 'draft-mtp'`, `h_nextn buffer size = 32.06 MiB`, draft KV 16.00 MiB at 4k (128.00 MiB at 32k).
- Buffers at 4k, q8_0 KV, `-fa on` (server log, MiB): plain — model 4812.25 (+545.62 CPU mapped), main KV 68.00, RS 201.00, compute 100.11. MTP — model 4956.24 (+144.0), main KV 68.00, draft KV 16.00, RS 216.82, `h_nextn` 32.06, compute 100.11. Whole GPU after load 5804 MiB plain (idle 501), 6027 MiB in the MTP smoke.
- Smoke MTP chat (`logs\phase4-smoke-ornith-mtp.log`): `42`, `draft_n=2`, accepted 2, 55.46 tok/s (smoke only, not a row).

## 4. System test: cold loads, swaps and router reach (through llama-swap)

Run `scripts\phase4_system.py` 2026-12-17 20:40:08–20:40:59 (`logs\phase4-system.txt` / `.json`, `logs\phase4-swap-system.log`). Build 13435, llama-swap v284. The system test ran with Ornith MTP off (the initial `ornith.json` state); the final-config check is in section 9.

| Step | Load to ready (s) | Wall (s) | Whole GPU (MiB) | RAM (GB) | Running after |
| --- | --- | --- | --- | --- | --- |
| Start llama-swap front | 0.535 | — | 480 idle | 7.62 | — |
| Cold `bubba-4b` (32k, 4B MTP) | 5.293 | 5.401 | 5062 | 11.69 | bubba-4b |
| Cold `bubba-slot` (0.8B, 4k) → Mode A | 2.317 | 2.385 | 5780 (6508 free) | 12.66 | bubba-4b, bubba-slot |
| Mode A chat (`bubba-4b`, "What is 2 + 2?") | — | 0.123 | 5778 | — | reply `4` |
| Swap A → B: request `bubba-9b` (Ornith 32k; stops Mode A) | 5.794 | 6.150 | 6412 | 13.04 | bubba-9b |
| Swap A → B: request `bubba-4b-coding` → Mode B | 4.306 | 4.364 | 10371 (1917 free) | 16.42 | bubba-4b-coding, bubba-9b |
| Mode B chats | — | 0.136 / 0.108 | 10371 | — | `bubba-9b` → `42`; `bubba-4b-coding` → `4` |
| Swap B → A: request `bubba-4b` | 5.874 | 5.992 | 4984–5747 | 11.68 | bubba-4b |
| Swap B → A: request `bubba-slot` | 2.311 | 2.354 | 5747 (6541 free) | 12.65 | bubba-4b, bubba-slot |
| Mode A chat after return | — | 0.099 | 5747 | — | reply `4` |
| Swap A → C: request `bubba-9b-long` (Ornith 262144 ctx; stops Mode A) | 5.738 | 5.821 | 11339 (949 free) | 13.29 | bubba-9b-long |
| Mode C chat (`bubba-9b-long`, "What is 2 + 2?") | — | 0.097 | 11339 | — | reply `4` |
| Swap C → A: request `bubba-4b`, then `bubba-slot` | 5.839 + 2.284 | 5.941 / 2.343 | 5750 (6538 free) | 12.65 | bubba-4b, bubba-slot |
| Unload all (`POST /api/models/unload`) | 0.051 | — | 506 | 7.58 | none |

- Swap times (load to ready): A → B 10.100 s (5.794 + 4.306), B → A 8.185 s (5.874 + 2.311), A → C 5.738 s, C → A 8.123 s (5.839 + 2.284). Budget 30 s (plan §4.3).
- Whole GPU: Mode A 5780 MiB (6508 free), RAM 12.66 GB; Mode B 10371 MiB (1917 free), RAM 16.42 GB; Mode C 11339 MiB (949 free), RAM 13.29 GB. RAM limit 19.2 GB: Mode B is the highest at 16.42 GB (2.78 GB below the limit).
- Mode C and the "11.0 GB usable" mark: 11339 MiB whole GPU is 89 MiB above 11250 MiB, but whole GPU includes about 500 MiB of desktop apps; net model use is 10837 MiB above the 502 MiB idle baseline. It loaded and answered; tight.
- Router suite with Ornith targets live: fixed 10/10, extra 4/4 PASS; slot time 65.1–119.7 ms (mean 82.5 ms). r07 → B `[bubba-4b-coding, bubba-9b]`, available True; r08 → C `[bubba-9b-long]`, available True. Decisions appended to `logs\router-decisions.jsonl`.
- Reach normal (r01): decision Mode A; front chat stayed on `[bubba-4b, bubba-slot]` (5761 MiB), reply "The capital of France is **Paris**...". ok=True.
- Reach coding (r07): decision Mode B; the request to `bubba-9b` unloaded Mode A, loaded Ornith (5.794 s) and answered with an `add` function; `bubba-4b-coding` then loaded beside it (4.306 s); chats 7 × 6 → 42 and 2 + 2 → 4. ok=True.

## 5. Ornith speed rows

Method: direct `llama-server.exe` on `127.0.0.1:8083`, one model load at a time, Ornith Q4_K_M, `q8_0` KV, `-fa on`, long-read prompt near the context limit, 128 forced output tokens (`ignore_eos=true`), `cache_prompt=false`, `temperature=0`, `seed=42`, thinking off, 3 runs per point, all kept. MTP point adds `--spec-type draft-mtp --spec-draft-n-max 2`. Whole GPU includes desktop apps (idle 489–495 MiB); RAM limit 19.2 GB. Raw: `logs\phase4-ornith-bench.txt` / `.json`; server logs `logs\phase4-server-ornith-*.log`; responses `logs\bench-responses\phase4-ornith-*.json`.

| Mode | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Mean tok/s | Min–max | Prompt tok/s (mean) | Wall time mean (s) | Whole-GPU used max (MiB) | RAM used max (GB) | Draft acceptance (draft n / accepted) | Vs off tok/s | Vs off wall | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Plain | 4k | q8_0 | 3056 | 128 | 51.54 | 50.82 | 51.96 | **51.44** | 50.82–51.96 | 1808.4 | 4.18 | 5808 | 13.10 | — | — | — | **PASS** |
| MTP (draft-mtp) | 4k | q8_0 | 3056 | 128 | 61.62 | 62.22 | 61.35 | **61.73** | 61.35–62.22 | 1654.9 | 3.93 | 6027 | 13.32 | 48.82% (127 / 62) | +20.0% | -6.0% | **PASS** |
| Plain | 32k | q8_0 | 31687 | 128 | 43.22 | 43.47 | 43.25 | **43.31** | 43.22–43.47 | 1691.4 | 21.72 | 6457 | 13.19 | — | — | — | **FAIL** (below 50) |
| MTP (draft-mtp) | 32k | q8_0 | 31687 | 128 | 51.63 | 51.97 | 51.07 | **51.56** | 51.07–51.97 | 1538.4 | 23.11 | 6806 | 13.38 | 56.30% (119 / 67) | +19.0% | +6.4% | **PASS** |
| Plain | 128k | q8_0 | 130015 | 128 | 26.86 | 26.96 | 26.39 | **26.74** | 26.39–26.96 | 1168.6 | 116.17 | 8611 | 13.30 | — | — | — | Below 50 (floor not set here; open in plan §10) |
| MTP (draft-mtp) | 128k | q8_0 | 130015 | 128 | 30.33 | 30.25 | 29.22 | **29.93** | 29.22–30.33 | 1045.5 | 128.77 | 9300 | 13.52 | 60.00% (115 / 69) | +11.9% | +10.8% | Below 50 (floor not set here; open in plan §10) |
| Plain | 256k | q8_0 | 261085 | 128 | 17.64 | 18.30 | 18.37 | **18.11** | 17.64–18.37 | 844.1 | 316.77 | 11537 | 14.35 | — | — | — | Below 50 (floor not set here; open in plan §10) |

- Floor (50 tok/s at 4k and 32k): 4k plain 51.44 PASS (just above), 4k MTP 61.73 PASS; **32k plain 43.31 FAIL** (below 50), 32k MTP 51.56 PASS. 128k and 256k are below 50 as on 4B; the plan leaves the long-context floor open (§10).
- **128k:** MTP gives **29.93** tok/s vs 26.74 plain (**+11.9%** output); prompt reading 1045.5 vs 1168.6 tok/s (-10.5%); whole request 128.77 s vs 116.17 s (**+10.8%, longer**); whole GPU 9300 vs 8611 MiB (+689); acceptance 60.0% (115 / 69 in run 1).
- **256k plain:** 18.11 tok/s (runs 17.64, 18.30, 18.37), prompt 844.1 tok/s, wall 316.77 s, whole GPU 11537 MiB, RAM 14.35 GB.
- **256k MTP: not run.** The draft KV buffer grows with context (measured 16 MiB at 4k, 128 MiB at 32k, 512 MiB at 128k), so at 262144 it would be 1024 MiB, plus 144 MiB model buffer, 32 MiB `h_nextn` and 16 MiB RS. Mode C plain already uses 11339 MiB whole GPU of 12288 MiB; MTP would not fit on the 12 GB card. Kept off for `bubba-9b-long`.
- **Final setting (in `config\ornith.json`):** `bubba-9b` MTP **on** (Mode B, 32768): at 32k plain is 43.31 (below the 50 floor) and MTP is 51.56 (passes), and at 4k MTP is +20.0% output with a 6.0% shorter wall. Costs: +219 MiB (4k) to +349 MiB (32k) VRAM and a 6.4% longer wall at 32k long-read. `bubba-9b-long` MTP **off** (Mode C, 262144): MTP would not fit at 256k. This follows the plan rule "keep drafting only if it is faster at 4k and 32k" (output is faster at both, and 32k passes the floor only with MTP). mrbubba can switch either entry in `config\ornith.json` and rerun `python -B <project folder>\scripts\phase3_slot_config.py`.
- Server load times to health: 4.89 s (off 4k), 5.46 s (MTP 4k), 4.81 s (off 32k), 5.52 s (MTP 32k), 5.08 s (off 128k), 5.76 s (MTP 128k).

## 6. Hard coding task on Ornith

Script `scripts\phase4_coding_task.py`; task text in `logs\phase4-coding-task.json`; hidden tests inside the script (16 tests: `schedule` order, tie-break, missing dependency, unknown dependency, cycles, empty, large random DAG, types; `critical_path` chain, diamond, parallel, empty, bad durations). Thinking default on, temperature 0, seed 42, direct llama-server on 8083 at 32768 ctx, q8_0 KV, Ornith Q4_K_M. No fix turn is shown in the table except the final attempt (the script allows one fix turn); a third attempt was not run.

| Run / attempt | Thinking | max_tokens | Finish | Elapsed (s) | Reasoning chars | Code lines | Tests | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| First run, attempt 1 (`-cap4096`) | default (on) | 4096 | length | 78.0 | 16,885 | 0 | 0/16 | `logs\phase4-coding-task-cap4096.json`; all 4096 tokens were reasoning, no code. |
| First run, attempt 2 (`-cap4096`) | default (on) | 4096 | length | 80.0 | 17,076 | 0 | 0/16 | Same; kept as evidence. |
| Second run, attempt 1 | default (on) | 8192 | length | 162.6 | 33,527 | 0 | 0/16 | Cap raised; thinking used all 8192 tokens, no code. |
| Second run, attempt 2 | **off** | 4096 | stop | 15.8 | 0 | 103 | **10/16** | 806 completion tokens, 51.99 tok/s; `logs\phase4-coding-task\attempt2\`. |

Result: **FAIL** (`passed: false`). With thinking off the model wrote a 103-line module in 15.8 s and passed 10 of 16 tests. The 6 failures:

- `t_cycle_with_tail`: the `CycleError` message is "task graph contains a cycle" and does not name a task in the cycle (the test expects the name `b`).
- `t_critical_path_diamond`, `t_critical_path_parallel`, `t_critical_path_bad_durations`, `t_critical_path_chain`, `t_types`: `TypeError: unhashable type: 'list'` — `critical_path` passes tuples of `(name, list_of_deps)` into an `@functools.lru_cache` function, and a list cannot be hashed.
- Not covered by the tests but seen in the code: `schedule` appends all ready tasks in one batch, so the alphabetical tie-break can break when two tasks become ready together.
- What this says: Ornith with default thinking spends its whole budget reasoning on this task (even 8192 tokens) and writes no code; with thinking off it writes working code fast but has two real bugs. A third attempt with thinking off and the test output as feedback was not run (time).

## 7. Bug checks on Ornith (direct server, 4k, q8_0 KV)

`scripts\phase4_preflight.py`, 20:41:17–20:41:38, `logs\phase4-preflight.txt` / `.json`, server log `logs\phase4-server-preflight.log`. Load 4.838 s, whole GPU 5804 MiB, 0 error lines, 15 unused `blk.32` warnings. Details in [[Llama.cpp Pre-flight]].

| Check | Result | What was seen |
| --- | --- | --- |
| #24737 GGUF load | PASS | Loaded to health; 0 error/fail lines; 15 `unused tensor blk.32.*` warnings (the in-file MTP layer when MTP is off). |
| #20837 tool call (XML leakage) | PASS | 6 requests (thinking off/on × cache off/on ×2): HTTP 200, `finish_reason=tool_calls`, valid `get_weather({"city":"Paris"})` 6/6, no XML in text, `cache_n` 303 (off) / 301 (on). Thinking on: 70 reasoning chars, 45 completion tokens; off: 26 tokens. |
| #32348 tool call with `tool_choice=required` and cache reuse | PASS | Same 6-request matrix: HTTP 200, valid tool call 6/6, no XML, `cache_n` 303 (off) / 301 (on). |
| #20861 thinking on/off | PASS | Both HTTP 200 with `finish_reason=stop`: thinking on 1.301 s, thinking off 1.330 s; both answered "Answer: 8 ... eight planets" (no crash). |

## 8. FAILs, slow points, deviations, and clean stop

- **Ornith 32k plain is below the 50 tok/s floor: FAIL** (43.31 tok/s; runs 43.22, 43.47, 43.25). With MTP on it is 51.56 (PASS). 4k plain passes just above (51.44).
- **MTP slows prompt reading and long walls:** at 4k prompt -8.5%, wall -6.0% (shorter); at 32k prompt -9.0%, wall +6.4% (longer); at 128k prompt -10.5%, wall +10.8% (longer). Output is faster in every MTP point (+19.0% to +20.0% at 4k/32k, +11.9% at 128k).
- **Coding task FAIL** (section 6): thinking on spent 4096, 4096 and 8192 tokens on reasoning with 0 code lines; thinking off passed 10/16.
- **Ornith 128k and 256k are below 50 tok/s** (like 4B; the plan does not set the floor there — open in §10).
- **Mode C is tight:** 11339 MiB whole GPU, 949 MiB free; 89 MiB above the 11250 MiB whole-GPU mark used in Phase 3, but net model use is 10837 MiB above the 502 MiB idle baseline. Fits, tight.
- **Mode B is tight:** 10371 MiB whole GPU and RAM 16.42 GB of the 19.2 GB limit (2.78 GB headroom) with Ornith MTP off; with final Ornith MTP on, VRAM at the final check is in section 9.
- **256k MTP not run**: MTP draft KV at 262144 would be 1024 MiB (16 MiB per 4k of context), plus 144 MiB model buffer, 32 MiB `h_nextn`, 16 MiB RS; Mode C plain already uses 11339 MiB of 12288 MiB. Kept off for `bubba-9b-long`.
- **Deviations from the plan wording:** Mode B entries at 32768 context (not 4k); `bubba-4b-coding` plain 4B; `bubba-9b-long` at 262144 ctx for both 128k and 256k; Ornith MTP set per entry; `bubba-4b` context stays 32768 as in Phase 3.
- **Not done (no time):** 4B 32k–256k short-chat, code-task and tool-call rows; a third coding attempt (thinking off with test feedback); Ornith short-chat/code-task/tool-call speed rows; Mode D with MTP stays untested.
- **Small things:** `Ornith-1.5-9B-Q4_K_M.gguf` prints 15 harmless `unused tensor blk.32.*` warnings when MTP is off; `bubba-4b` cold load 5.293 s in Phase 4 vs 5.263 s in Phase 3 (noise).

Clean stop after the system test: unload 0.051 s; 0 `llama-swap.exe`, 0 `llama-server.exe`; GPU 506 MiB; RAM 7.58 GB. Final clean stop after the benchmark and the final config check: `logs\phase4-clean-stop.txt`.

## 9. Final config check and what Phase 5 needs

Final config check (`scripts\phase4_final_check.py`; `logs\phase4-final-check.txt` / `.json`, `logs\phase4-swap-final.log`), run after the benchmark with the final `config\ornith.json` (`bubba-9b` MTP on, `bubba-9b-long` MTP off):

- Config regenerated from `drafter.json` + `ornith.json`: `config is valid: 7 model(s), 0 peer(s)`; `drafter.json` hash unchanged (`d4e7b256…`), `ornith.json` hash `a75ad7a2…`.
- Mode A loaded: `bubba-4b` ready 5.321 s, `bubba-slot` 2.3 s; whole GPU 5810 MiB, RAM 13.51 GB.
- Swap A → B with MTP on: `bubba-9b` ready 5.721 s (HTTP 200, reply '```python\ndef add(a, b):\n    return a + b\n```'); chat `7 * 6` → '42' in 0.119 s with `draft_n=2`, accepted 2 (MTP working in Mode B); then `bubba-4b-coding` ready 4.307 s (HTTP 200). **Mode B final: 10733 MiB whole GPU (1555 MiB free), RAM 17.6 GB (final check with `bubba-9b` MTP on: load 5.721 s for `bubba-9b`, 4.307 s for `bubba-4b-coding`).**
- Swap back B → A: `bubba-4b` 5.865 s + `bubba-slot` 2.317 s → 5789 MiB whole GPU. Unload all 0.052 s. Stop: 0 `llama-swap.exe`, 0 `llama-server.exe`, GPU 544 MiB.

## What Phase 5 (memory) needs — hand-off

> **Phase 5 finished this hand-off (2026-12-18).** The gate passed for Mode A; the memory service runs on 8084 (`config\memory.json`, `scripts\memory_service.py`) with six linked tiers, unified graph and Graph RAG. The pair does NOT fit on the GPU beside Mode B or Mode C; it runs on CPU/RAM there and unloads after each request beside Mode C. Router rules 3 and 6 now return address `http://127.0.0.1:8084` and `available: true`. The notes below are kept as the Phase 4 hand-off record; see [[Phase 5 - Log]] and [[Phase 5 - Memory Gate and Service]].

- **VRAM room:** the memory pair (embedding + reranker) must be measured alone first (plan Phase 5). Phase 1 load checks at 4k: embedding 1701 MiB and reranker 1707 MiB whole GPU each (idle 497), about 1.2 GB above idle each. Mode A leaves 6508 MiB whole GPU free (5780 used) — room for the pair. Mode B final leaves 1555 MiB free — tight for a resident pair. Mode C leaves 949 MiB free — the pair should not stay resident beside Ornith Mode C; Phase 5 must decide on-demand loading or accept swapping. Tool services belong on port 8084 (plan §4.1) and are not part of the llama-swap model groups or the generator yet.
- **RAM:** Mode B is the highest RAM point measured so far (16.42 GB with plain Ornith of the 19.2 GB limit; final 17.6 GB). The pair's CPU/RAM mode at 256k must stay inside 19.2 GB.
- **Router:** rules 3 and 6 (memory tool flag / memory needed) already exist with `available: false`; Phase 5 must add the memory service address, set `available: true`, and test the memory tool call path (tool calls on 4B and Ornith are clean: #20837 and #32348 pass on both).
- **Open for mrbubba:** 4B 32k MTP trade-off ([[Open Decision - 32k MTP Trade-off and Plan Fixes]]); long-context 50 tok/s floor (Ornith 128k 26.74 plain / 29.93 MTP, 256k 18.11 plain; below 50 like 4B).
- **Config files to follow the pattern:** `config\drafter.json` (slot) and `config\ornith.json` (sidecar) are both read by `scripts\phase3_slot_config.py`; a memory service config belongs in a similar file.
