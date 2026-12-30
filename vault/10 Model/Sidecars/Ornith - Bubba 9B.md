# Ornith - Bubba 9B

Status: **Phase 4 tested; Phase 9 Part 1 re-checked 4k and 32k on the final build (2026-12-19)**. Phase 1 load check, Phase 2 GGUF facts, Phase 4 config entries, swaps, speed rows, MTP on/off, bug checks and coding task are below; Phase 9 results are in section 11.
Part: Model sidecar. Folder: `10 Model\Sidecars\`.
Also called: Bubba 9B, coding sidecar.

Bubba 9B is the coding sidecar. Its upstream model is Ornith-1.5-9B. It swaps in for heavy coding and agent work: multi-file code changes, tasks in a command-line terminal, and coding tasks that Bubba 4B fails after one retry. Swap-in means unloading a model from the GPU and loading another in its place; llama-swap groups do the swap. Plain words for the terms here are in [[Words List]].

## 1. Facts from the plan and what was measured

| Item | Plan (draft 4) | Measured on this PC (Phase 4, 2026-12-18) |
| --- | --- | --- |
| VRAM at 4k | 6.66 GB estimate | Whole GPU 5779–5804 MiB after load plain (idle ~500 includes desktop), 5808 MiB max in runs; **6027 MiB with MTP**. Server buffers 5181 MiB plain at 4k. Fits easily. |
| VRAM at 128k | 10.83 GB estimate (shared with 256k in the plan text) | Whole GPU 8507 MiB at load, 8611 MiB max plain; 9210 MiB at load with MTP. Fits, well under the 10.83 GB estimate. |
| VRAM at 256k | tight on the 11.0 GB usable VRAM estimate | Mode C entry at 262144 ctx through llama-swap: **11339 MiB whole GPU** (949 MiB free), RAM 13.29 GB — loads and answers, tight. See section 7. |
| Mode B (short context) | Bubba 4B + Ornith = 10.36 GB estimate, tight | **10371 MiB whole GPU** (1917 MiB free), RAM 16.42 GB with Ornith MTP off (system test); with the final MTP-on setting for `bubba-9b`: 10733 MiB whole GPU (1555 MiB free), RAM 17.6 GB |
| Mode C (long context) | Ornith alone | `bubba-9b-long` at 262144 ctx: 11339 MiB whole GPU, RAM 13.29 GB, swap 5.74 s. |
| Built-in MTP head | Test on/off in Phase 4 | The MTP layer is **inside the GGUF** (15 `blk.32.*` tensors); flags `--spec-type draft-mtp --spec-draft-n-max 2`, no draft file. Rows in section 4; result in section 5. |
| Licence | MIT | From the plan; keep the notice when renaming. |
| Vendor scores | Self-reported | Not used here. Only numbers measured on this PC are in this note. |
| Source | `<project folder>\GamePlan\01-gameplan.md` §3, §4.2, §7; `00-END-GOAL.md` D5 | — |

## 2. File, GGUF and MTP head

- File: `<project folder>\models\Ornith-1.5-9B-Q4_K_M.gguf`, 5,780,090,816 bytes (5.78 GB), Q4_K_M. Phase 1 load check: health 200, 5877 MiB whole GPU with fp16 KV, 0 error lines (`logs\phase1-load-ornith.log`).
- GGUF header: 442 tensors, 33 blocks, 15 `blk.32.*` tensors, `nextn_predict_layers = 1`. **The built-in MTP layer is in the same file.** No separate draft model is needed.
- With MTP off, the loader prints 15 `W model has unused tensor blk.32.<name>.weight ... -- ignoring` warnings. They are harmless: the load and health check pass (pre-flight #24737 PASS).
- MTP flags that work: `--spec-type draft-mtp --spec-draft-n-max 2` (no `--spec-draft-model`). Server log lines (`logs\phase4-smoke-ornith-mtp.log`): `creating MTP draft context against the target model '...Ornith-1.5-9B-Q4_K_M.gguf'`, `adding speculative implementation 'draft-mtp'`, `h_nextn buffer size = 32.06 MiB`, draft KV 16.00 MiB at 4k (128.00 MiB at 32k, 512.00 MiB at 128k).
- Smoke MTP chat (4k, not a row): answer `42`, `draft_n=2`, accepted 2, 55.46 tok/s. The MTP draft context adds 144.0 MiB model buffer, 16–512 MiB draft KV (grows with context), 15.8 MiB RS and 32.06 MiB `h_nextn`.

## 3. Config entries and groups (generated)

`config\ornith.json` (new in Phase 4) + `config\drafter.json` → `scripts\phase3_slot_config.py` → `config\llama-swap.yaml` (generated file, do not edit by hand). Validation: `config is valid: 7 model(s), 0 peer(s)` (`logs\phase4-config-gen.txt`).

| Model ID | Port | Context | Flags | Group | MTP (final) |
| --- | --- | --- | --- | --- | --- |
| `bubba-9b` | 8083 | 32768 | `--n-gpu-layers 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on` | `coding-short` (Mode B) | **on** (`--spec-type draft-mtp --spec-draft-n-max 2`) |
| `bubba-9b-long` | 8083 | 262144 | same | `ornith-long` (Mode C) | **off** |

- Why two IDs: llama-swap lets a model ID belong to one group only. Mode B (`coding-short`) and Mode C (`ornith-long`) are separate groups, so Ornith gets two IDs on the same port 8083; they never run at the same time.
- Why `bubba-4b-coding` is beside `bubba-9b`: Mode B is 4B plain (32k, no drafter slot, no MTP head) + Ornith short.
- Snapshots: `config\phase4-snapshots\ornith-initial.json`, `ornith-final.json`, `llama-swap-phase4-initial.yaml`, `llama-swap-final.yaml`; diff vs the Phase 3 config: `logs\phase4-config-diff.txt`.
- The one setting for the slot model stays in `config\drafter.json`; Ornith settings (path, port, flags, MTP flags, entries, MTP on/off) live in `config\ornith.json`.

## 4. Speed rows (Ornith Q4_K_M, `q8_0` KV, `-fa on`, 4k–256k, 3 runs each, all kept)

Method (same as the Phase 2/3 long-read rows): direct `llama-server.exe` on `127.0.0.1:8083`, one model load at a time, long-read prompt near the context limit, 128 forced output tokens (`ignore_eos=true`), `cache_prompt=false`, `temperature=0`, `seed=42`, thinking off. MTP point adds `--spec-type draft-mtp --spec-draft-n-max 2`. Whole-GPU VRAM includes desktop apps (idle 489–495 MiB in this run). RAM limit 19.2 GB. Exact per-run JSON: `logs\phase4-ornith-bench.json`; raw log `logs\phase4-ornith-bench.txt`; responses `logs\bench-responses\phase4-ornith-*.json`; server logs `logs\phase4-server-ornith-*.log`.

| Mode | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Mean tok/s | Min–max | Prompt tok/s (mean) | Wall time mean (s) | Whole-GPU used max (MiB) | RAM used max (GB) | Draft acceptance (draft n / accepted) | Vs off tok/s | Vs off wall | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Plain | 4k | q8_0 | 3056 | 128 | 51.54 | 50.82 | 51.96 | **51.44** | 50.82–51.96 | 1808.4 | 4.18 | 5808 | 13.10 | — | — | — | **PASS** |
| MTP (draft-mtp) | 4k | q8_0 | 3056 | 128 | 61.62 | 62.22 | 61.35 | **61.73** | 61.35–62.22 | 1654.9 | 3.93 | 6027 | 13.32 | 48.82% (127 / 62) | +20.0% | -6.0% | **PASS** |
| Plain | 32k | q8_0 | 31687 | 128 | 43.22 | 43.47 | 43.25 | **43.31** | 43.22–43.47 | 1691.4 | 21.72 | 6457 | 13.19 | — | — | — | **FAIL** (below 50) |
| MTP (draft-mtp) | 32k | q8_0 | 31687 | 128 | 51.63 | 51.97 | 51.07 | **51.56** | 51.07–51.97 | 1538.4 | 23.11 | 6806 | 13.38 | 56.30% (119 / 67) | +19.0% | +6.4% | **PASS** |
| Plain | 128k | q8_0 | 130015 | 128 | 26.86 | 26.96 | 26.39 | **26.74** | 26.39–26.96 | 1168.6 | 116.17 | 8611 | 13.30 | — | — | — | Below 50 (floor not set here; open in plan §10) |
| MTP (draft-mtp) | 128k | q8_0 | 130015 | 128 | 30.33 | 30.25 | 29.22 | **29.93** | 29.22–30.33 | 1045.5 | 128.77 | 9300 | 13.52 | 60.00% (115 / 69) | +11.9% | +10.8% | Below 50 (floor not set here; open in plan §10) |
| Plain | 256k | q8_0 | 261085 | 128 | 17.64 | 18.30 | 18.37 | **18.11** | 17.64–18.37 | 844.1 | 316.77 | 11537 | 14.35 | — | — | — | Below 50 (floor not set here; open in plan §10) |

- **Floor (plan §8: 50 tok/s at 4k and 32k only):** 4k plain 51.44 PASS (just above), 4k MTP 61.73 PASS; **32k plain 43.31 FAIL**, 32k MTP 51.56 PASS. So Ornith meets the floor at 4k plain and at 32k only with MTP on.
- **128k and 256k** are below 50 tok/s like 4B; the plan does not set the floor there (§10 open).
- **Server load times** to health: 4.89 s (off 4k), 5.46 s (MTP 4k), 4.81 s (off 32k), 5.52 s (MTP 32k), 5.08 s (off 128k), 5.76 s (MTP 128k); 256k: off 256k 5.131 s.
- **Workload limit (Phase 4):** these rows use the long-read prompt only. Short-chat, code-task and tool-call speed rows were not timed in Phase 4 (the 4k bug checks and the coding task are correctness checks, sections 8 and 9). **Phase 9 Part 1 measured them at 4k–256k (12/12 PASS; see [[Benchmarks]]).**

## 5. MTP on/off: result and final setting

- **128k:** MTP gives **29.93** tok/s vs 26.74 plain (**+11.9%** output); prompt reading 1045.5 vs 1168.6 tok/s (-10.5%); whole request 128.77 s vs 116.17 s (**+10.8%, longer**); whole GPU 9300 vs 8611 MiB (+689); acceptance 60.0% (115 / 69 in run 1).
- **256k plain:** 18.11 tok/s (runs 17.64, 18.30, 18.37), prompt 844.1 tok/s, wall 316.77 s, whole GPU 11537 MiB, RAM 14.35 GB.
- **256k MTP: not run in Phase 4.** The draft KV buffer grows with context (measured 16 MiB at 4k, 128 MiB at 32k, 512 MiB at 128k), so at 262144 it would be 1024 MiB, plus 144 MiB model buffer, 32 MiB `h_nextn` and 16 MiB RS. Mode C plain already uses 11339 MiB whole GPU of 12288 MiB; Phase 4 estimated it would not fit on the 12 GB card. Kept off for `bubba-9b-long`. **Phase 9 Part 1 update (2026-12-19):** the 256k MTP row finished on the final build: 3/3 runs, **7.99 tok/s median** (runs 7.993 / 7.983 / 8.251), whole-GPU max **11787 MiB** (501 MiB card free, 537 MiB over the 11250 mark), RAM 12.68 GB, acceptance 63.96% (111 / 71). It fits tightly but is much slower than plain 256k (18.00 tok/s; prompt 353.6 vs 846.5 tok/s). Kept off for `bubba-9b-long` (no tuning in Phase 9).
- **Final setting (in `config\ornith.json`):** `bubba-9b` MTP **on** (Mode B, 32768): at 32k plain is 43.31 (below the 50 floor) and MTP is 51.56 (passes), and at 4k MTP is +20.0% output with a 6.0% shorter wall. Costs: +219 MiB (4k) to +349 MiB (32k) VRAM and a 6.4% longer wall at 32k long-read. `bubba-9b-long` MTP **off** (Mode C, 262144): Phase 4 expected MTP not to fit at 256k; Phase 9 Part 1 measured that it fits tightly (11787 MiB whole GPU, 501 MiB card free) but is much slower than plain at 256k, so MTP stays off. This follows the plan rule "keep drafting only if it is faster at 4k and 32k" (output is faster at both, and 32k passes the floor only with MTP). mrbubba can switch either entry in `config\ornith.json` and rerun `python -B <project folder>\scripts\phase3_slot_config.py`.

## 6. VRAM buffers (from the server logs, MiB)

These buffer lines do not include the ~0.5 GB of desktop apps, so whole-GPU `nvidia-smi` used is higher.

| Point | Model buffer | Main KV | Draft KV | RS | Compute | h_nextn | Whole-GPU used max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Plain 4k | 4812.25 | 68.00 | — | 201.00 | 100.11 | — | 5808 |
| MTP 4k | 4956.24 | 68.00 | 16.00 | 216.82 | 100.11 | 32.06 | 6027 |
| Plain 32k | 4812.25 | 544.00 | — | 201.00 | 224.52 | — | 6457 |
| MTP 32k | 4956.24 | 544.00 | 128.00 | 216.82 | 224.52 | 32.06 | 6806 |
| Plain 128k | 4812.25 | 2176.00 | — | 201.00 | 706.02 | — | 8611 |
| MTP 128k | 4956.24 | 2176.00 | 512.00 | 216.82 | 706.02 | 32.06 | 9300 |
| Plain 256k | 4812.25 | 4352.00 | — | 201.00 | 1348.02 | — | 11537 |

- CPU-mapped copy of the model weights: 545.62 MiB in every load (same file).
- Whole GPU at 4k after load: 5779 MiB plain, 6009 MiB with MTP (idle ~490); pre-flight saw 5804 MiB. The difference to the buffer sum is desktop apps and CUDA context.
- Mode C at 262144 ctx through llama-swap (whole GPU): **11339 MiB, 949 MiB free**, RAM 13.29 GB. That is 89 MiB above the 11250 MiB whole-GPU mark used in Phase 3 for "11.0 GB usable", but whole GPU includes ~500 MiB of desktop apps; net model use is 10837 MiB above the 502 MiB idle baseline. It loaded in 5.738 s and answered. **Fits tight.**
- Mode B at 32768 ctx through llama-swap (plain Ornith + plain 4B): 10371 MiB whole GPU (1917 MiB free), RAM 16.42 GB (limit 19.2 GB; 2.78 GB headroom). With MTP on for `bubba-9b`: 10733 MiB whole GPU (1555 MiB free), RAM 17.6 GB (final check with `bubba-9b` MTP on: load 5.721 s for `bubba-9b`, 4.307 s for `bubba-4b-coding`)
- Why `bubba-9b-long` keeps MTP off: the draft KV buffer grows with context (16 MiB at 4k, 128 MiB at 32k, 512 MiB at 128k), so at 262144 it would be 1024 MiB, plus 144 MiB model, 32 MiB `h_nextn`, 16 MiB RS. Mode C plain already uses 11339 MiB of 12288 MiB whole GPU; the Phase 4 estimate was that MTP would not fit on the 12 GB card. **Phase 9 Part 1 update (2026-12-19):** the 256k MTP row finished; it fits tightly (whole-GPU max 11787 MiB, 501 MiB card free, 537 MiB over the 11250 mark; RAM 12.68 GB) but is much slower than plain at 256k (7.99 vs 18.00 tok/s output; 353.6 vs 846.5 tok/s prompt). `bubba-9b-long` stays plain (see section 11 and [[Phase 9 - Log]]).

## 7. Swaps and router reach (through llama-swap)

Details and full table: [[Server and Ports]], [[Phase 4 - Log]]. Evidence: `logs\phase4-system.txt` / `.json`, `logs\phase4-swap-system.log`.

- Cold loads (load to ready): `bubba-4b` 5.293 s, `bubba-slot` 2.317 s, `bubba-9b` 5.794 s, `bubba-4b-coding` 4.306 s, `bubba-9b-long` 5.738 s.
- Swaps: Mode A → B 10.100 s, B → A 8.185 s, A → C 5.738 s, C → A 8.123 s (all under the 30 s budget).
- Whole GPU: Mode A 5780 MiB (RAM 12.66 GB), Mode B 10371 MiB (RAM 16.42 GB), Mode C 11339 MiB (RAM 13.29 GB).
- Router: suite 10/10 fixed + 4/4 extra PASS; r07 (heavy coding ≤32k) → Mode B targets `[bubba-4b-coding, bubba-9b]`, r08 (heavy coding >32k) → Mode C target `[bubba-9b-long]`, both `available: true`. Reach: a normal prompt (r01) stayed on 4B in Mode A with no Ornith process; a heavy coding prompt (r07) sent to `bubba-9b` swapped Mode A out and Ornith answered with the `add` function.

## 8. Bug checks on Ornith (4k, direct server) — all PASS

Full rows and logs: [[Llama.cpp Pre-flight]]; `logs\phase4-preflight.txt` / `.json`, `logs\phase4-server-preflight.log`. Load 4.838 s, whole GPU 5804 MiB, 0 error lines, 15 unused `blk.32` warnings (MTP off).

| Check | Result | What was seen |
| --- | --- | --- |
| #24737 GGUF load | PASS | Loaded on CUDA with build 13435; 0 error lines; 15 `unused tensor blk.32.*` warnings. |
| #20837 tool call (XML leakage) | PASS | 6 requests (thinking off/on × cache off/on, 2 cache-on runs each): HTTP 200, `finish_reason=tool_calls`, valid `get_weather({"city":"Paris"})` 6/6, no XML in text; cache reused (`cache_n` 303 off, 301 on). Thinking on: 70 reasoning chars, 45 completion tokens; off: 26 tokens. |
| #32348 `tool_choice=required` with cache reuse | PASS | Same 6-request matrix with the realistic weather prompt: HTTP 200, valid tool call 6/6, no XML, `cache_n` 303 / 301. The unrelated-greeting edge case was not re-run on 9B. |
| #20861 thinking on/off (prefill) | PASS | Both HTTP 200, `finish_reason=stop`: thinking on 1.301 s, thinking off 1.330 s; both answered "Answer: 8 ... eight planets" (no 400 error). |

## 9. Hard coding task — FAIL (10/16 tests with thinking off)

Full table and failure list: [[Phase 4 - Log]]. Script `scripts\phase4_coding_task.py`, 32768 ctx, q8_0 KV, Ornith Q4_K_M, direct server on 8083.

- Thinking default on: used 4096 tokens (twice) and 8192 tokens of reasoning, 0 lines of code, `finish_reason=length` — 0/16 tests on all three thinking runs.
- Thinking off: 103 lines of code in 15.8 s (806 tokens, 51.99 tok/s), **10/16 tests passed**. Failures: `CycleError` message does not name a task in the cycle; `critical_path` passes lists inside an `@lru_cache` tuple (`TypeError: unhashable type: 'list'`, 5 tests); the alphabetical tie-break can break when two tasks become ready together (seen in code, not covered by the tests).
- Result: **FAIL**. With thinking off it is fast and close; with default thinking the output budget goes to reasoning.

## 10. What failed, was slower, or was not done

- **Ornith 32k plain 43.31 tok/s is below the 50 tok/s floor (FAIL).** With MTP on it is 51.56 (PASS). At 4k plain it passes only barely (51.44).
- **MTP slows prompt reading** (-8.5% at 4k; -9.0% at 32k; see section 5) and makes the 32k long-read request 6.4% longer in wall time, even though output is 19.0% faster.
- **Coding task FAIL** (section 9).
- **Mode C is tight:** 11339 MiB whole GPU, 949 MiB free (net 10837 MiB over idle). Fits, but little headroom for desktop apps.
- **Mode B is tight:** RAM 16.42 GB (system test, Ornith MTP off) / 17.60 GB (final config, MTP on) of the 19.2 GB limit; VRAM 1555 MiB free of 12288 MiB whole GPU in the final config.
- **Deviations:** Mode B entries use 32768 context (not 4k as the plan table says) so rule 4 requests fit; `bubba-4b-coding` is plain 4B; `bubba-9b-long` uses 262144 context for both 128k and 256k; Ornith MTP is on per entry, not global.
- **Not measured in Phase 4 (status after Phase 9 Part 1; section 11 holds the current list):** Ornith 256k with MTP (Phase 4 estimated it would not fit; Phase 9 Part 1 measured it: fits tightly at 11787 MiB whole GPU and is much slower than plain at 256k; see section 11); Ornith short-chat, code-task and tool-call speed rows (Phase 9 Part 1 measured them; see [[Benchmarks]]); 4B 32k–256k short-chat, code-task and tool-call rows (Phase 9 Part 1 measured them); a third coding attempt (thinking off with the test output as feedback); Mode D with MTP (kept plain per the Phase 4 instruction; Phase 9 Part 1 tested the paired set directly); Ornith MTP + drafter slot at 256k (still not run).

## 11. Phase 9 final-build re-check (Part 1, 2026-12-19)

Final-build long-read rows (all eight measured in Part 1, 2026-12-19; llama.cpp build 13435, `q8_0` KV, `-fa on`, 3 runs each, all kept; medians; full tables in [[Benchmarks]] and [[Phase 9 - Log]]):

| Context | Mode | Median tok/s | Runs (tok/s) | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Draft acceptance | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4k | plain | **51.10** | 50.980 / 51.126 / 51.097 | 1762.2 | 4.25 | 5787 | 11.25 | — | **PASS** (narrow) |
| 4k | MTP | **60.98** | 61.009 / 60.978 / 60.910 | 1625.5 | 3.98 | 5993 | 11.49 | 48.82% (127 draft / 62 accepted) | **PASS** |
| 32k | plain | **42.32** | 41.981 / 42.320 / 42.542 | 1645.1 | 22.31 | 6382 | 11.50 | — | **FAIL (below 50)** |
| 32k | MTP | **50.79** | 50.792 / 51.111 / 50.139 | 1500.3 | 23.70 | 6704 | 11.55 | 56.30% (119 draft / 67 accepted) | **PASS** (narrow) |
| 128k | plain | **27.11** | 27.194 / 27.110 / 27.062 | 1188.8 | 114.21 | 8376 | 10.55 | — | **FAIL (below 50; floor open §10)** |
| 128k | MTP | **30.32** | 30.279 / 30.402 / 30.318 | 1055.3 | 127.54 | 9088 | 10.79 | 60.00% (115 draft / 69 accepted) | **FAIL (below 50; floor open §10)** |
| 256k | plain | **18.00** | 17.941 / 18.009 / 17.998 | 846.5 | 315.79 | 11194 | 10.70 | — | **FAIL (below 50; floor open §10)** |
| 256k | MTP | **7.99** | 7.993 / 7.983 / 8.251 | 353.6 | 754.57 | 11787 | 12.68 | 63.96% (111 draft / 71 accepted) | **FAIL (below 50; floor open §10)** |

- **Open number re-checked: 32k plain is still below the 50 tok/s floor.** New median **42.32 tok/s** (FAIL; Phase 4 mean 43.31). With MTP on, 32k is **50.79** (PASS, just above 50; Phase 4 mean 51.56). At 4k plain 51.10 passes narrowly and 4k MTP 60.98 passes.
- **256k MTP full row (second session, 18:02–19:09):** loaded in 5.761 s (model 4956.24, main KV 4352.00, draft KV 1024.00 f16, RS 216.82, compute 1348.02, `h_nextn` 32.06 MiB; `n_ctx 262144`; `speculative decoding context initialized`), passed health and finished 3/3 runs. Whole-GPU max **11787 MiB** (501 MiB free of 12288; 537 MiB over the 11250 mark), RAM max 12.68 GB. It fits tightly but is **much slower than plain 256k**: 7.99 vs 18.00 tok/s output (-55.6%), 353.6 vs 846.5 tok/s prompt (-58.2%), 754.57 vs 315.79 s wall (2.39× longer); acceptance 63.96% (111 / 71). `bubba-9b-long` stays plain. The first 17:08 attempt (shell timeout at 45,079 tokens, 1093.1 tok/s) is kept as `logs/phase9-server-ornith-mtp-256k-attempt1.log`; the background rerun finished the row.
- **Prompt-type rows (final build, 2026-12-19):** short-chat, code-task and tool-call at 4k, 32k, 128k and 256k: 12/12 PASS, medians 53.1–54.0 tok/s, 3/3 valid tool calls on every row; whole GPU 5655–5659 MiB at 4k → 6255–6259 at 32k → 8369–8373 at 128k → 11187–11191 at 256k; RAM 10.44–10.89 GB. Output speed is flat across context; bigger context costs VRAM only.
- **Router and swaps (final config, 2026-12-19):** router suite 10/10 + 4/4 PASS, slowest call 83.4 ms (0 over 100 ms); swaps A→B 8.934 s, B→A 7.146 s, A→C 5.728 s, C→A 7.023 s (all under 30 s); Mode C (`bubba-9b-long`) 11187 MiB whole GPU, 1101 MiB card free, RAM 10.59 GB; Mode B 10542 MiB / 13.94 GB. Details in [[Phase 9 - Log]] section 8.
- **Second-session rows finished:** plain-128k 27.11, MTP-128k 30.32, plain-256k 18.00, MTP-256k 7.99 tok/s median (each 3 runs, all HTTP 200, all kept); all four are below 50 (FAIL against the mark; long-context floor open §10). MTP at 128k gives +11.8% output and +11.7% longer wall; at 256k it is slower in output and prompt.
- **Pre-flight on the final build (2026-12-19):** #24737, #20182, #20837, #32348 realistic prompt and #20861 PASS; **new finding:** the #32348 unrelated-greeting edge case with `tool_choice=required` returns **0 structured tool calls; thinking off wrote an XML `function_calls` block in text** (thinking on wrote prose with 0 structured tool calls) and hits 512 tokens with thinking off and on (cache on and off) — not a cache bug, but Ornith does not answer that edge prompt with a forced tool call. The detector that reported `xml_tool_call_in_text: false` was fixed in fix pass 1 (`scripts/phase9_preflight.py`). See [[Llama.cpp Pre-flight]].
- Evidence: `logs/phase9-bench-ornith.txt`, `logs/phase9-bench-ornith.json`, `logs/phase9-preflight.txt`, `logs/phase9-server-ornith-mtp-256k.log`, `logs/phase9-run-ornith-quick.out`, `logs/phase9-run-ornith-long.out`, `logs/phase9-server-ornith-mtp-256k-attempt1.log`.

## Related notes

- [[Main Brain - Bubba 4B]]
- [[Drafter Slot]]
- [[Server and Ports]]
- [[Benchmarks]]
- [[Llama.cpp Pre-flight]]
- [[Phase 4 - Ornith Swap]]
- [[Phase 4 - Log]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[Model Lineup and Front-Door IDs]]
- [[Modes and Context Budgets]]
- [[GGUF, KV Cache and Quantization]]
- [[Index]]
