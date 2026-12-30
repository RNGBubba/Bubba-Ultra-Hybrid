# Benchmarks

**Current navigation (pass 111, 2026-12-27):** Benchmarks is a section inside Settings, not a top-bar tab; sections below that say "08 Benchmarks tab" or "09 Benchmarks tab" keep the tab number of their date.

Vault batch 2 map (2026-12-29): [[Benchmarks Guide]], [[Public Benchmarks and Published Scores]], [[Public-Style Suites]], [[Diagnostic Benchmark Suites]], [[Words - Training, Benchmarks, Safety and Release]].

Status: **Phase 2, Phase 3, Phase 4, Phase 5, Phase 6, Phase 7 and Phase 8 rows done** (2026-12-18 vault date; machine log times 2026-12-17 19:03–19:37 for Phase 2 rows, 20:01–20:16 for Phase 3 rows, 20:40–21:21 for Phase 4 rows, 21:27–21:28 for the Phase 5 gate and 2026-12-18 09:43–09:50 for the Phase 5 service tests). Phase 1 load checks are kept below. Phase 3 added the drafter slot rows (0.8B and 2B × off / draft-simple / draft-mtp × 4k / 32k), Mode A/D/E VRAM and cold-load/swap times through llama-swap, router time, and the 4B 4k short-chat, code-task and tool-call rows. **Phase 4** added the Ornith (Bubba 9B) rows at 4k, 32k, 128k and 256k (MTP on and off at 4k/32k/128k, plain at 256k; 3 runs each, all kept; 256k MTP not run), Mode B/C swap and cold-load times through llama-swap, router reach, Ornith bug checks and the coding task. **Phase 5** added the memory pair gate rows (embed and rerank alone and together, GPU and CPU, 4k, 3 runs each, all kept) and the memory service search timings, VRAM and RAM in Modes A, B, C and D. **Phase 6** added the J-Space service tests: the multi-step tool matrix (4 thinking × cache variants, 3 runs each), the memory-recall regression with J-Space live, and VRAM/RAM in Modes A–D. **Phase 7** added graph service tests (correctness and service latency, not tok/s rows): the 3-note two-hop plan test with real 4B (3 runs), Graph RAG latency, recall and J-Space regression with graph live, and VRAM/RAM in Modes A–D with graph + J-Space + one memory search. **Phase 8** added website service tests (correctness and service latency, not tok/s rows): offline smoke, the live plan test (page/API/tool-loop chats for graph, memory, J-Space and plain; unload-all control), browser review, and VRAM/RAM in Modes A–D with the website + all three tool services + one memory search. **Phase 9 (final build) is complete: Parts 1, 2A, 2B and 3 are complete (2026-12-20), and the Part 2B J-Space fix is retested** (Part 1: 2026-12-19; 4B 4k/32k rows measured 2026-12-18 on a quiet GPU; Ornith 128k/256k rows measured in the second session from 18:02. Part 2A: memory rerun 2026-12-20, all six sections PASS. Part 2B: J-Space and graph rerun 2026-12-20, pre-fix record in section 12; Part 2B J-Space fix and final retest 2026-12-20, section 23; Part 3 2026-12-20, section 24). It reruns the rows and pre-flight on the exact final files; see the five Phase 9 sections below (Part 1, Part 2A, Part 2B, the Part 2B J-Space fix retest, and Part 3). This note is the plan's `benchmarks.md`; the plan folder is read-only in this build, so the rows live here (owner rule, 2026-12-18).

Part: Tests and benchmarks. Folder: `70 Tests and benchmarks\Benchmarks and proof\`.

## Source block: README scoreboard and test-PC numbers (added 2026-12-21)

The README scoreboard and chart numbers come from the Phase 2 benchmark log (`logs/phase2-benchmarks.txt`, machine log 2026-12-17, vault date 2026-12-18). The `logs/` folder is not in the public clone, so the key source lines are copied here (values from that log):

- 4k plain: `predicted_tps_mean` **74.729** (runs 73.957 / 75.36 / 74.86; log line `[4k-plain] ... summary={"ok_runs": 3, "predicted_tps_mean": 74.729, ... "floor_50_met": true}`).
- 32k plain: **57.898** (`floor_50_met: true`).
- 128k plain: **32.18**.
- 256k plain: **19.951**.
- 256k MTP: **24.219**.

Published base-model quality scores: a **model card** is the base-model maker's official page for a model, with the scores the maker published for it; a **published value** is a number copied from that page, not measured on this PC. Values below are published base-model values (Qwen3.5-4B and Gemma 3 cards, read 2026-12-17), not measured on this PC and never a Bubba 4B result. Cards, release dates and comparison links: Qwen3.5-4B card https://huggingface.co/Qwen/Qwen3.5-4B (release 2026-03-02) and Gemma 3 card https://ai.google.dev/gemma/docs/core/model_card_3 (release 2025-03-12), both read 2026-12-17; full table below. The Qwen3.5-4B Apache-2.0 licence text is stored in `LICENSES/models/Qwen3.5-4B-APACHE-2.0.txt` (fetched 2026-12-21). Gemma 3 4B is under the Gemma Terms of Use and is not shipped.

Test-PC numbers used in `README.md` and `START.md` (author's test PC, not requirements):

- **GPU:** NVIDIA GeForce RTX 3060, 12288 MiB. Source `logs/phase1-vram-idle-before.txt` (2026-12-17 18:37:37): `NVIDIA GeForce RTX 3060, 497 MiB, 12288 MiB, 8 %`; `logs/phase1-engine-devices.txt`: `CUDA0: NVIDIA GeForce RTX 3060 (12287 MiB, 11250 MiB free)`.
- **CPU and RAM:** Intel Core i5-6600K, 32 GB. Source `logs/phase1-engine-check-server.log` (2026-12-17): `Intel(R) Core(TM) i5-6600K CPU @ 3.50GHz (32708 MiB, 24636 MiB free)`; `logs/phase2-benchmarks.txt` (2026-12-17): `ram={'total_gb': 31.94, ...}`; `logs/phase1-vram-idle-before.txt`: `TotalVisibleMemorySize : 33493352` KB.
- **Windows 10 Home 64-bit, Python 3.15.2, NVIDIA-SMI 621.40 / CUDA driver version 13.5:** recorded in [[Phase 9 - Log]] section 15 (fix pass 2 record, 2026-12-21); Python 3.15.2 was checked live with `python --version` on 2026-12-21. No raw `nvidia-smi` driver line is saved in `logs/`; TODO (owner): save one if a public raw log is wanted.
- **Source links (read 2026-12-17 and 2026-12-21):** Qwen3.5-4B card https://huggingface.co/Qwen/Qwen3.5-4B ; Gemma 3 card https://ai.google.dev/gemma/docs/core/model_card_3 ; Gemma 4 licence (Ornith-1.5-9B upstream note) https://ai.google.dev/gemma/docs/gemma_4_license .

## What goes here

Only real measured numbers from this PC for speed and service rows. Model-card values in the comparison table below are labelled published base-model values, not measured on this PC and not a Bubba 4B result. Every measured row names: date, llama.cpp build, quant file, KV cache type, context size, tok/s (tokens per second: output speed), VRAM (GPU memory) and RAM (main memory). Keep all runs, including failed ones. Plain words for these terms are in [[Words List]].

Required rows from the plan (`<project folder>\GamePlan\00-END-GOAL.md` D1–D8; `01-gameplan.md` §7 Phase 9):

- Bubba 4B at 4k, 32k, 128k and 256k with `q8_0` KV cache; plain and MTP draft.
- Drafter slot with Bubba 0.8B and Bubba 2B; drafting off, a separate draft model, and built-in MTP.
- Ornith (Bubba 9B) at 4k, 32k, 128k and 256k with `q8_0` KV; MTP on and off.
- Memory pair VRAM change at 4k, and the pair on CPU/RAM at 256k.

## Like-sized model comparison (Bubba 4B measured speed; published base-model quality values)

Added 2026-12-21; updated 2026-12-26. The quality columns for Qwen3.5-4B and Gemma 3 4B are those **published base-model values** from their cards (cards and read date are defined above); they are not measured on this PC and are never a Bubba 4B result. Bubba 4B uses the published Qwen3.5-4B weights in the Q4_K_M GGUF file (as downloaded; quantized by its publisher); no Bubba 4B quality benchmark score exists yet, so its quality cells say `not measured on this PC`. Bubba 4B quality scores will be filled from a real public benchmark run on this PC. Our own measurements exist for speed and service rows only. Every number names its source and date; "not measured" means no number exists for this model here (nothing is invented).

| Metric | Bubba 4B | Qwen3.5-4B (published base-model value) | Gemma 3 4B (published base-model value) | Source | Source date | Retrieved date |
| --- | --- | --- | --- | --- | --- | --- |
| MMLU-Pro (model card) | not measured on this PC | 79.1 | 43.6% | Qwen3.5-4B card https://huggingface.co/Qwen/Qwen3.5-4B ; Gemma 3 card https://ai.google.dev/gemma/docs/core/model_card_3 | Qwen3.5-4B release 2026-03-02; Gemma 3 release 2025-03-12 | 2026-12-17 |
| GPQA Diamond (model card) | not measured on this PC | 76.2 | 30.8% | same | same | 2026-12-17 |
| LiveCodeBench v6 / LiveCodeBench (model card) | not measured on this PC | 55.8 (v6) | 12.6% | same | same | 2026-12-17 |
| TAU2-Bench (model card) | not measured on this PC | 79.9 | not measured | same (the Gemma 3 card has no TAU2-Bench number) | same | 2026-12-17 |
| BFCL-V4 (model card) | not measured on this PC | 50.3 | not measured | same (the Gemma 3 card has no BFCL-V4 number) | same | 2026-12-17 |
| AA-LCR (model card) | not measured on this PC | 57.0 | not measured | same (the Gemma 3 card has no AA-LCR number) | same | 2026-12-17 |
| LongBench v2 (model card) | not measured on this PC | 50.0 | not measured | same (the Gemma 3 card has no LongBench v2 number) | same | 2026-12-17 |
| Speed 4k long-read, output tok/s (RTX 3060 12 GB, b13435, Q4_K_M, q8_0 KV, 3-run mean) | 74.73 | not measured as a separate model on this PC (same weights as Bubba 4B) | not measured on this PC | `logs/phase2-benchmarks.txt` / `.json`; section 2 below | machine log 2026-12-17 (vault date 2026-12-18) | 2026-12-21 |
| Speed 32k long-read, output tok/s | 57.90 | not measured as a separate model on this PC (same weights as Bubba 4B) | not measured on this PC | same | machine log 2026-12-17 (vault date 2026-12-18) | 2026-12-21 |
| Speed 128k long-read, output tok/s | 32.18 | not measured as a separate model on this PC (same weights as Bubba 4B) | not measured on this PC | same | machine log 2026-12-17 (vault date 2026-12-18) | 2026-12-21 |
| Speed 256k long-read plain, output tok/s | 19.95 | not measured as a separate model on this PC (same weights as Bubba 4B) | not measured on this PC | same | machine log 2026-12-17 (vault date 2026-12-18) | 2026-12-21 |
| Speed 256k long-read MTP, output tok/s | 24.22 | not measured as a separate model on this PC (same weights as Bubba 4B) | not measured on this PC | same | machine log 2026-12-17 (vault date 2026-12-18) | 2026-12-21 |
| Licence (card label) | upstream Qwen3.5-4B: Apache-2.0 | Apache-2.0 | Gemma Terms of Use (not Apache 2.0) | model cards | cards read 2026-12-17 | 2026-12-17 |

## Phase 2 measured speed rows (Bubba 4B)

### Setup and method (read this before comparing numbers)

- **Build:** llama.cpp prebuilt Windows CUDA 13.5, `1.2.0-dev (build 13435, commit 0c93da0d7)`, Clang 22.1.8, release published 2026-12-17. Server log line: `build 13435 (0c93da0d7)`.
- **GPU and server:** RTX 3060 12 GB (`12287 MiB` reported; `11250 MiB free` at idle). Direct `llama-server.exe` on `127.0.0.1:8081`, one model load at a time, all layers on CUDA (`--n-gpu-layers 99`, `-lv 4`, `--jinja`). llama-swap was not used for these rows.
- **Model:** `<project folder>\models\Qwen3.5-4B-Q4_K_M.gguf` (3,032,091,584 bytes = 3.03 GB; Q4_K_M, ggml-org repo; SHA-256 starts `217002fa8008`).
- **KV cache and attention:** `q8_0` for K and V (`-ctk q8_0 -ctv q8_0`), flash attention on (`-fa on`), for all four contexts.
- **Request:** `POST /v1/chat/completions`; fixed synthetic long reading document (repeated paragraphs plus a question) sized near the context limit. Exact prompt tokens: 3058 (4k), 31689 (32k), 130017 (128k), 261087 (256k). Each prompt + 128 output tokens stays inside `n_ctx`; prompt SHA-256 values are in `logs/phase2-benchmarks.json`.
- **Sampling and cache:** `temperature=0`, `seed=42`, `max_tokens=128`, `ignore_eos=true` (forces exactly 128 output tokens), `cache_prompt=false` (full prompt processed every run), thinking off (`chat_template_kwargs: {"enable_thinking": false}`). **3 runs per point; all 3 kept.**
- **Workload limit (deviation from plan §8):** Plan §8 names a fixed prompt set of four prompt types: short chat, code task, tool call and long read. These first Phase 2 rows measure **one type only: long read** (a synthetic reading document plus a question near each context limit, with 128 forced output tokens). Short-chat, code-task and tool-call speed rows were **not measured in Phase 2**; 4k rows for those three types were added in Phase 3 (section 4 below), and 32k–256k for those types are still not measured. The 4k/32k floor result in this Phase 2 table applies to the long-read workload only. Chat and tool calls were checked for correctness in Phase 2, not timed as rows.
- **Speed definition:** `timings.predicted_per_second` from llama-server = output token generation speed only (prompt reading time is excluded). `prompt_per_second` is prompt reading (prefill) speed. Wall time is the whole HTTP request from Python (includes prompt reading and generation).
- **VRAM definition:** `nvidia-smi memory.used`, whole GPU, includes desktop apps that used 481–500 MiB at idle. "Whole-GPU used max" is the largest reading over the 3 runs. The plan's 11.0 GB usable VRAM matches the Phase 1 measurement of 11250 MiB free at idle.
- **RAM definition:** Windows total used RAM (OS wide), from `GlobalMemoryStatusEx`. Limit is 60% of 32 GB = 19.2 GB.
- **Date:** vault date 2026-12-18; machine log timestamps 2026-12-17 19:03–19:37.

### Speed rows (3 runs each, all kept)

| Point      | n_ctx  | KV                  | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Mean tok/s | Min–max     | Prompt tok/s (mean) | Wall time mean (s) | Whole-GPU used max (MiB) | RAM used max (GB) | Vs 50 tok/s floor                              |
| ---------- | ------ | ------------------- | ------------- | ------------- | ----------- | ----------- | ----------- | ---------- | ----------- | ------------------- | ------------------ | ------------------------ | ----------------- | ---------------------------------------------- |
| 4k plain   | 4096   | q8_0                | 3058          | 128           | 73.96       | 75.36       | 74.86       | **74.73**  | 73.96–75.36 | 2941.3              | 2.77               | 3830                     | 11.14             | **PASS**                                       |
| 32k plain  | 32768  | q8_0                | 31689         | 128           | 57.72       | 57.86       | 58.11       | **57.90**  | 57.72–58.11 | 2638.4              | 14.25              | 4448                     | 11.18             | **PASS**                                       |
| 128k plain | 131072 | q8_0                | 130017        | 128           | 32.21       | 32.15       | 32.18       | **32.18**  | 32.15–32.21 | 1588.4              | 85.96              | 6560                     | 11.30             | **Below 50** (floor not set at 128k; open §10) |
| 256k plain | 262144 | q8_0                | 261087        | 128           | 19.88       | 19.98       | 19.99       | **19.95**  | 19.88–19.99 | 1029.8              | 260.22             | 9388                     | 11.49             | **Below 50** (floor not set at 256k; open §10) |
| 256k MTP   | 262144 | q8_0 (main + draft) | 261087        | 128           | 24.31       | 24.13       | 24.22       | **24.22**  | 24.13–24.31 | 892.3               | 298.16             | 10382                    | 12.07             | **Below 50** (floor not set at 256k; open §10) |

Exact per-run values (not rounded) are in `logs/phase2-benchmarks.json`. Full responses are in `logs/bench-responses/<point>-run<n>.json`; raw text log is `logs/phase2-benchmarks.txt`; server logs are `logs/phase2-server-bench-*.log`.

The 50 tok/s floor in plan §8 applies at **4k and 32k only**: both rows pass. The 128k and 256k rows are shown against 50 tok/s for comparison, but the plan leaves the long-context floor question open (§10, open decision 1); they are below 50, not a plan-defined floor FAIL.

### MTP at 256k: what happened

The MTP test used the official separate head file `<project folder>\models\mtp-Qwen3.5-4B-Q4_0.gguf` (436,417,984 bytes = 0.436 GB, Q4_0, SHA-256 `ed8be990…`). The chosen main GGUF (`Qwen3.5-4B-Q4_K_M.gguf`) has **no MTP layer tensors** (0 tensors named `blk.32.*` / `nextn.*`; `block_count = 32`, no `nextn_predict_layers` key). The official repo ships the head as a separate file with 15 MTP tensors (`blk.32.*`, `block_count = 33`, `nextn_predict_layers = 1`). This is a correction to the plan text that says the built-in head needs no extra model file.

Server flags for the MTP point: `--spec-type draft-mtp --spec-draft-model <project folder>\models\mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0`. The server log shows `loading draft model`, `adding speculative implementation 'draft-mtp'`, draft model buffer 405.76 MiB, draft KV 544.00 MiB, `h_nextn` buffer 20.04 MiB.

| Metric (256k, 3-run mean unless noted) | Plain | MTP | Change |
| --- | --- | --- | --- |
| Output tok/s | 19.95 | 24.22 | **+21.4%** |
| Draft acceptance (each run) | — | 62.9% (83 accepted of 132 draft tokens) | — |
| Prompt reading tok/s | 1029.8 | 892.3 | **-13.4%** |
| Whole request wall time (s) | 260.22 | 298.16 | **+14.6% (longer)** |
| Whole-GPU used max (MiB) | 9388 | 10382 | **+994 MiB** |
| RAM used max (GB) | 11.49 | 12.07 | +0.58 |

So MTP made output tokens faster at 256k, but it made prompt reading slower and the whole request longer. For one long 261k-token prompt plus 128 output tokens, MTP did not save total time. This is a measured slowdown in prefill and whole-request time; record it, do not hide it. At 4k (smoke test only, not a benchmark row: 20 prompt tokens, `max_tokens=64`, answer cut at the limit) MTP gave 97.34 tok/s with 33/90 accepted draft tokens.

### VRAM breakdown from the server logs (measured, MiB)

These are the GPU buffer lines printed by llama-server at load. They do not include the ~0.5 GB of desktop apps, so whole-GPU `nvidia-smi` used is higher.

| Point | Model buffer | KV buffer | RS (recurrent state) | Compute buffer | Server buffer sum | Whole-GPU used max |
| --- | --- | --- | --- | --- | --- | --- |
| 4k plain | 2881.17 | 68.00 | 201.00 | 75.08 | 3225.25 | 3830 |
| 32k plain | 2881.17 | 544.00 | 201.00 | 215.52 | 3841.69 | 4448 |
| 128k plain | 2881.17 | 2176.00 | 201.00 | 697.02 | 5955.19 | 6560 |
| 256k plain | 2881.17 | 4352.00 | 201.00 | 1339.02 | 8773.19 | 9388 |
| 256k MTP | 2881.17 main + 405.76 draft | 4352.00 main + 544.00 draft | 222.09 | 1339.02 (shared) | plus h_nextn 20.04 | 10382 |

- **256k plain fit:** 9388 MiB whole GPU used, under 11.0 GB usable (11250 MiB free at idle). The server buffer sum is 8773 MiB = 9.20 GB (8.57 GiB), higher than the plan's 7.9 GB estimate. The main reason is the compute buffer: 1339 MiB at 256k, while the plan's estimate assumed about 0.8 GB total runtime overhead. It still fits, but the headroom is smaller than estimated.
- **256k MTP fit:** 10382 MiB whole GPU used, also under 11.0 GB usable. It leaves 1906 MiB of the card's 12288 MiB free (including desktop apps) at load/run time. Fits, but tight.
- **4k chat load with default fp16 KV (functional test, not a benchmark row):** 3899 MiB whole GPU used with 500 MiB idle (delta 3399 MiB), close to the 3.7 GB estimate.
- **Image (mmproj) at 4k with q8_0 KV:** 4419 MiB after load and 4445 MiB after the image question (whole GPU), about 593–615 MiB more than 4k text-only q8_0. The log shows `CUDA0 compute buffer size = 223.30 MiB` for the multimodal projector plus its weights.

### Floor and stretch goal comparison

- **50 tok/s floor (plan §8: floor at 4k and 32k only):** **met** at 4k (74.73 tok/s, long-read workload) and 32k (57.90 tok/s, long-read workload).
- **Below 50 at 128k and 256k:** 128k 32.18 tok/s (-35.6% vs 50), 256k plain 19.95 tok/s (-60.1%), 256k MTP 24.22 tok/s (-51.6%). Plan §8 does not set the floor at long context; §10 keeps the question open. These points are below 50, and mrbubba must decide whether 50 tok/s is hard at long context or soft there.
- **200–300 tok/s stretch goal at 256k:** **not met** (measured 19.95–24.22 tok/s).
- **Third-party 128k reference:** 32.7 tok/s (llama-bench, `q4_0` KV, RTX 3060 12 GB, experimental; `04-research-1.md` §5) is close to our 32.18, but uses a different KV type and tool and is outside data, not a direct comparison.
- **Open plan question (§10):** the real numbers show 4B holds 50 tok/s at 4k and 32k with q8_0 KV on this card, and cannot hold 50 at 128k or 256k. This keeps the long-context floor decision with mrbubba.

### Long-prompt tokenizer check (#21919), measured here

- **256k first:** a 261,087-token prompt passed 3 plain runs and 3 MTP runs (all HTTP 200, no crash, no stack overflow, server stayed alive). The tokenizer and server handled the long text.
- **Then 128k:** a 130,017-token prompt passed 3 runs (all HTTP 200).
- Build b13435 is after PR #22110 (merged 2026-05-14, released in b9148), which fixed #21919. Results and server logs: `logs/phase2-benchmarks.txt`, `logs/phase2-benchmarks.json`, `logs/phase2-server-bench-*.log`.

### Limits check

- **RAM:** highest reading 12.07 GB (256k MTP), under the 19.2 GB limit (60% of 32 GB). 256k plain max 11.49 GB; 128k 11.30 GB; 32k 11.18 GB; 4k 11.14 GB.
- **Disk:** all new files on the local drive. Model folder has 8 files, 12.71 GB total (Phase 1's 6 files 11.90 GB + mmproj 0.367 GB + MTP head 0.436 GB). the project drive showed 261G used, 1.6T free after Phase 2. The other drive was not used.
- **One model load at a time:** every benchmark and functional test loaded one model set (one 4B plain, one 4B + MTP head, or one 4B + projector), then stopped it before the next.

### Evidence paths and scripts

- Raw benchmark text: `<project folder>\logs\phase2-benchmarks.txt`; structured data: `<project folder>\logs\phase2-benchmarks.json`; per-run responses: `<project folder>\logs\bench-responses\`.
- Server logs: `<project folder>\logs\phase2-server-bench-4k-plain.log`, `-32k-plain.log`, `-128k-plain.log`, `-256k-plain.log`, `-256k-mtp.log`.
- Functional/pre-flight log: `<project folder>\logs\phase2-functional.txt` and `.json`; server logs `phase2-server-functional-4k.log`, `phase2-server-image-4k.log`, `phase2-server-mtp-smoke-4k.log`.
- Clean stop: `<project folder>\logs\phase2-clean-stop.txt`.
- Scripts: `<project folder>\scripts\phase2_common.py`, `phase2_functional.py`, `phase2_benchmarks.py`, `phase2_mtp_smoke.py`, `phase2_check_gguf.py`.

## Phase 3 measured rows: drafter slot, Mode A/D, router, extra 4B rows

Date: vault date 2026-12-18; machine log times 2026-12-17 20:05–20:16. Build `13435 (0c93da0d7)`. All numbers measured on GPU with CUDA. Evidence: `logs/phase3-acceptance.txt` / `.json`, `logs/phase3-summary.txt`, `logs/phase3-final-check.txt` / `.json`, `logs/phase3-extra-bench.json`, `logs/phase3-config-diff.txt`, `logs/phase3-clean-stop.txt`, server logs `logs/phase3-server-*.log`, responses `logs/bench-responses/phase3-*.json`.

### 1. Draft speed rows (4B Q4_K_M, q8_0 KV, `-fa on`, 4k and 32k, 3 runs each, all kept)

Method (same as Phase 2): direct `llama-server.exe` on `127.0.0.1:8081`, one model load at a time, long-read prompt near the context limit (3056 tokens at 4k; 31,687 at 32k), 128 forced output tokens (`ignore_eos=true`), `cache_prompt=false`, `temperature=0`, `seed=42`, thinking off. Draft flags added to the 4B command:

- `draft-simple`: `--spec-type draft-simple --spec-draft-model <slot GGUF> --spec-draft-n-max 3 --spec-draft-ngl 99 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0`, where the slot GGUF comes from `drafter.json` (`Qwen3.5-0.8B-Q4_K_M.gguf` or `Qwen3.5-2B-Q4_K_M.gguf`).
- `draft-mtp`: `--spec-type draft-mtp --spec-draft-model <project folder>\models\mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0`.

Whole-GPU VRAM includes desktop apps (idle 472–586 MiB in Phase 3). RAM is Windows used RAM from `GlobalMemoryStatusEx`; limit 19.2 GB.

| Drafter | n_ctx | KV | Mode | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Mean tok/s | Min–max | Prompt tok/s (mean) | Wall time mean (s) | Whole-GPU used max (MiB) | RAM used max (GB) | Draft acceptance (draft n / accepted) | Vs off tok/s | Vs off wall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bubba 0.8B | 4096 | q8_0 | off | 3056 | 128 | 75.05 | 75.55 | 74.96 | **75.19** | 74.96–75.55 | 3013.8 | 2.73 | 3822 | 11.18 | — | — | — |
| Bubba 0.8B | 4096 | q8_0 | draft-simple | 3056 | 128 | 39.90 | 40.12 | 39.85 | **39.96** | 39.85–40.12 | 2357.5 | 4.49 | 4436 | 11.91 | 43.31% (127 / 55) | **-46.9%** | +64.5% |
| Bubba 0.8B | 4096 | q8_0 | draft-mtp | 3056 | 128 | 95.50 | 96.49 | 96.10 | **96.03** | 95.50–96.49 | 2723.1 | 2.47 | 4292 | 11.73 | 39.66% (174 / 69) | **+27.7%** | **-9.5%** |
| Bubba 0.8B | 32768 | q8_0 | off | 31687 | 128 | 58.24 | 58.63 | 58.10 | **58.32** | 58.10–58.63 | 2651.3 | 14.18 | 4440 | 11.19 | — | — | — |
| Bubba 0.8B | 32768 | q8_0 | draft-simple | 31687 | 128 | 28.71 | 28.71 | 28.71 | **28.71** | 28.71–28.71 | 2040.7 | 20.01 | 5228 | 11.95 | 35.61% (132 / 47) | **-50.8%** | +41.1% |
| Bubba 0.8B | 32768 | q8_0 | draft-mtp | 31687 | 128 | 73.28 | 73.42 | 72.82 | **73.18** | 72.82–73.42 | 2374.0 | 15.13 | 4966 | 11.77 | 48.39% (155 / 75) | **+25.5%** | +6.7% |
| Bubba 2B | 4096 | q8_0 | off | 3056 | 128 | 75.78 | 74.85 | 74.63 | **75.09** | 74.63–75.78 | 3004.5 | 2.73 | 3822 | 11.11 | — | — | — |
| Bubba 2B | 4096 | q8_0 | draft-simple | 3056 | 128 | 36.70 | 36.57 | 36.50 | **36.59** | 36.50–36.70 | 2083.9 | 4.97 | 5152 | 12.56 | 46.34% (123 / 57) | **-51.3%** | +82.1% |
| Bubba 2B | 4096 | q8_0 | draft-mtp | 3056 | 128 | 95.83 | 97.03 | 96.47 | **96.45** | 95.83–97.03 | 2716.2 | 2.46 | 4292 | 11.66 | 39.66% (174 / 69) | **+28.4%** | **-9.9%** |
| Bubba 2B | 32768 | q8_0 | off | 31687 | 128 | 58.39 | 58.18 | 58.49 | **58.36** | 58.18–58.49 | 2650.8 | 14.18 | 4440 | 11.14 | — | — | — |
| Bubba 2B | 32768 | q8_0 | draft-simple | 31687 | 128 | 26.96 | 27.06 | 27.06 | **27.03** | 26.96–27.06 | 1834.0 | 22.03 | 5944 | 12.59 | 37.98% (129 / 49) | **-53.7%** | +55.4% |
| Bubba 2B | 32768 | q8_0 | draft-mtp | 31687 | 128 | 73.14 | 73.45 | 73.90 | **73.50** | 73.14–73.90 | 2369.1 | 15.16 | 4966 | 11.70 | 48.39% (155 / 75) | **+25.9%** | +6.9% |

Notes:

- **Winners:** `draft-mtp` with the separate MTP head for drafting (higher output tok/s at 4k and 32k; whole request shorter at 4k, 6.7–6.9% longer at 32k long-read because prefill is 10.5–10.6% slower). `draft-simple` is about half speed (-46.9% to -53.7%) and is not used. Bubba 0.8B wins the slot role (less VRAM, faster router, smaller draft-simple penalty). Final config: `drafter.model = bubba-0.8b`, `drafting.mode = draft-mtp`.
- **Tokenizer match:** main and draft logs show `vocab type = BPE`, `n_vocab = 248320`, `tokenizer.ggml.pre = qwen35`; draft model loaded; `adding speculative implementation 'draft-simple'`; `speculative decoding context initialized`; no mismatch message; `draft_n` > 0 and accepted > 0 in every draft-simple and draft-mtp run. Small difference: `padding_token_id` 248044 (4B) vs 248055 (0.8B/2B); did not stop speculation.
- **Final config smoke through llama-swap** (`logs/phase3-final-check.txt`): `bubba-4b` with MTP + `bubba-slot` (0.8B, 4k): cold 4B 5.263 s, slot 2.286 s; Mode A GPU **5792 MiB** (6496 free), RAM 12.59 GB; 64-token chat: HTTP 200, 105.76 tok/s predicted, `draft_n=79`, `draft_n_accepted=36` (45.6%), wall 0.666 s. Smoke only, not a benchmark row.
- **No 4B MTP row at 128k** was run; MTP at 256k (Phase 2) was 24.22 tok/s, wall +14.6%.

### 2. VRAM, cold load and swap times through llama-swap (Phase 3 acceptance)

Setup: `llama-swap.exe` v284 on `127.0.0.1:8080`, generated config from `drafter.json` (`drafting.mode: off` during acceptance; final MTP check noted above). One load at a time. Cold load = from sending the request that triggers the load until `/running` shows state `ready` and upstream `/health` is 200; wall = whole request time in brackets. `nvidia-smi memory.used` whole GPU; idle 472 MiB at start.

| Drafter | Mode A loaded (4B 32k + slot 4k) | Mode E (4B 256k alone) | Mode D loaded (4B 256k + slot router) | Cold 4B (32k) | Cold slot (4k) | Cold 4B-256k | Cold slot-256k | Swap back: 4B | Swap back: slot | Unload all | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bubba 0.8B | **5199 MiB** (7089 free), RAM 12.12 GB | 9368 MiB (2920 free) | **10131 MiB** (2157 free), RAM 12.34 GB | 4.293 s (wall 4.346 s) | 2.259 s (wall 2.34 s) | 4.276 s (wall 4.353 s) | 2.287 s (wall 2.341 s) | 4.741 s (wall 4.804 s) | 2.288 s (wall 2.338 s) | 0.05 s | **PASS** |
| Bubba 2B | **5919 MiB** (6369 free), RAM 12.78 GB | 9368 MiB (2920 free) | **10851 MiB** (1437 free), RAM 12.98 GB | 4.32 s (wall 4.355 s) | 2.272 s (wall 2.316 s) | 4.295 s (wall 4.371 s) | 2.338 s (wall 2.342 s) | 4.726 s (wall 4.80 s) | 2.306 s (wall 2.316 s) | 0.045 s | **PASS** |

- Mode A chat through the front returned `4` (0.092 s 0.8B; 0.08 s 2B); Mode D chat returned `4` (0.102 s 0.8B; 0.08 s 2B). Mode D router check with `bubba-slot-256k` returned label `long_reading`, mode D, targets `[bubba-4b-256k, bubba-slot-256k]` for both.
- Forward swap A → D was done as unload all + two cold loads = 6.61 s (0.8B: 0.05 + 4.276 + 2.287) / 6.68 s (2B: 0.045 + 4.295 + 2.338). Swap back D → A by triggering requests = 7.03 s (0.8B: 4.741 + 2.288) / 7.03 s (2B: 4.726 + 2.306). Budget in plan §4.3: 30 s. Note: files may be in the Windows file cache after earlier loads; these are real process-load times.
- Mode A estimate was 5.1 GB (0.8B) / 5.9 GB (2B); measured whole GPU 5199 / 5919 MiB (includes desktop apps). Mode D estimate was 9.3 GB / 10.1 GB; measured whole GPU 10131 / 10851 MiB. 2B Mode D is tight (1437 MiB left of 12288 MiB). Usable-VRAM check: 11.0 GB usable = 11250 MiB free at idle; both Mode D loads stay under it.
- Stop after each acceptance half: 0 `llama-swap.exe`, 0 `llama-server.exe`, GPU 472 MiB, RAM 7.54–7.6 GB.

### 2b. 4B at 128k + slot model (plan §4.2 note, added after audit)

Plan §4.2 note: "Both models at 128k: 4B 7.9 GB estimate + 0.8B 3.0 GB = ~10.9 GB estimate, tight. Test in Phase 3." Measured 2026-12-17 20:29 with direct `llama-server` (not through llama-swap; the generated config has no 128k entry): plain 4B at `--ctx-size 131072 -ngl 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on` on 8081, slot model at 4096 on 8082, one at a time; no speed row. Whole-GPU VRAM includes desktop apps (idle 482 MiB).

| Slot model | 4B 128k load to health (GPU after 4B) | Slot load to health | Both loaded whole GPU | RAM used | 4B chat (`What is 2 + 2?`, thinking off) | Router classify (100k-token prompt) | After stop |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bubba 0.8B | 3.516 s (6554 MiB) | 1.723 s | **7316 MiB** (4972 free) | 12.00 GB | HTTP 200, `4`, 0.097 s | label `long_output`, 120.8 ms, 3 tokens, 0 reasoning chars | GPU 477 MiB, 0 processes |
| Bubba 2B | 3.47 s (6557 MiB) | 2.268 s | **8038 MiB** (4250 free) | 12.71 GB | HTTP 200, `4`, 0.094 s | label `long_reading`, 141.9 ms, 3 tokens, 0 reasoning chars | GPU 475 MiB, 0 processes |

Both fit under 11250 MiB usable and well below the 10.9 GB estimate (Phase 2 measured 4B 128k alone at 6560 MiB whole GPU). Evidence: `logs/phase3-128k-slot.txt` / `.json`, server logs `logs/phase3-server-128k-4b-*.log`, `logs/phase3-server-128k-slot-*.log`.

### 3. Router time (slot model in non-thinking mode, 10 fixed prompts + 4 extra checks)

| Drafter | Fixed prompts | Extra rule checks | Slot reply time min–mean–max (ms) | Plan budget | Note |
| --- | --- | --- | --- | --- | --- |
| Bubba 0.8B | 10/10 PASS | 4/4 PASS | 63.5 – 72.2 – 101.3 | 100 ms or less added per request | Mean meets budget; one prompt (r01) 101.3 ms slightly over. |
| Bubba 2B | 10/10 PASS | 4/4 PASS | 87.0 – 96.4 – 121.5 | 100 ms or less added per request | Mean just under budget; several prompts over. |

Prompt list and per-prompt routes: [[Drafter Slot]]. The slot call includes the full classifier prompt (about 200 tokens) and HTTP overhead. Thinking toggle (#20833): explicit `enable_thinking:false` gave `42` in 3 tokens, 0 reasoning chars, both models; 0.8B default/on gave 609 reasoning chars / 224 tokens, 2B default/on 451 chars / 164 tokens.

### 4. Extra Bubba 4B 4k prompt-type rows (short chat, code task, tool call)

Method: direct `llama-server.exe` on 8081, 4k context (`n_ctx 4096`), 4B Q4_K_M, q8_0 KV, `-fa on`, `temperature=0`, `seed=42`, `max_tokens=128`, `cache_prompt=false`, thinking off, 3 runs each, all kept. These are the three other prompt types from plan §8 at 4k only (32k–256k for these types not measured yet). Tool-call row allows EOS (`ignore_eos=false`) because llama.cpp rejects `ignore_eos=true` with a tool grammar (HTTP 400 `EOG tokens cannot be banned when a grammar is set`); it ends at `finish_reason=tool_calls`. Raw: `logs/phase3-extra-bench.json`; server logs `logs/phase3-server-extra-*.log`; responses `logs/bench-responses/phase3-extra-*.json`.

| Prompt type | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Mean tok/s | Prompt tok/s (mean) | Wall time mean (s) | Whole-GPU used max (MiB) | RAM used max (GB) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Short chat | 4096 | q8_0 | 40 | 128 | 79.80 | 79.29 | 77.40 | **78.83** | 477.0 | 1.72 | 4028 | 11.15 | **PASS** |
| Code task | 4096 | q8_0 | 55 | 128 | 79.25 | 77.33 | 78.33 | **78.30** | 590.6 | 1.74 | 3892 | 11.16 | **PASS** |
| Tool call | 4096 | q8_0 | 307 | 26 | 79.38 | 79.88 | 80.38 | **79.88** | 1843.1 | 0.51 | 3895 | 11.07 | **PASS** |

- All three rows pass the 50 tok/s floor at 4k. Runs are 3/3 HTTP 200; tool-call runs returned 3/3 valid `get_weather({"city":"Paris"})` calls.
- Tool call has 26 output tokens (not 128) because EOS is allowed with the grammar; speed is from `timings.predicted_per_second`, so it is comparable, but the wall time is much shorter (0.51 s).
- Short-chat GPU max 4028 MiB includes desktop drift (load 4028, later runs 3923–3995 MiB).
- One failed try before the fix: tool-call with `ignore_eos=true` gave HTTP 400 on all 3 runs (`Failed to initialize samplers: EOG tokens cannot be banned when a grammar is set`). Recorded in `logs/phase3-extra-bench-failures.txt`; `failed_attempts` is in `logs/phase3-extra-bench.json`. Fixed (EOS allowed) and rerun; see [[Phase 3 - Log]].

## Phase 4 measured rows: Ornith (Bubba 9B), Mode B/C swaps, router reach, bug checks, coding task

Date: vault date 2026-12-18; machine log times 2026-12-17 20:40–21:21. Build `13435 (0c93da0d7)`, llama-swap v284 for swaps. Evidence: `logs\phase4-ornith-bench.txt` / `.json`, `logs\bench-responses\phase4-ornith-*.json`, `logs\phase4-server-ornith-*.log`, `logs\phase4-system.txt` / `.json`, `logs\phase4-preflight.txt` / `.json`, `logs\phase4-coding-task*.json` / `.txt`, `logs\phase4-final-check.txt` / `.json`, `logs\phase4-clean-stop.txt`.

### 1. Ornith speed rows (Q4_K_M, `q8_0` KV, `-fa on`, 4k–256k, plain and MTP, 3 runs each, all kept)

Method (same as the Phase 2/3 long-read rows): direct `llama-server.exe` on `127.0.0.1:8083`, one model load at a time, long-read prompt near the context limit (exact tokens in the table), 128 forced output tokens (`ignore_eos=true`), `cache_prompt=false`, `temperature=0`, `seed=42`, thinking off. Model `<project folder>\models\Ornith-1.5-9B-Q4_K_M.gguf`. MTP point adds `--spec-type draft-mtp --spec-draft-n-max 2` (Ornith has its own MTP layer inside the GGUF; no draft model file). Whole-GPU VRAM includes desktop apps (idle 489–495 MiB); RAM limit 19.2 GB.

| Mode | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Mean tok/s | Min–max | Prompt tok/s (mean) | Wall time mean (s) | Whole-GPU used max (MiB) | RAM used max (GB) | Draft acceptance (draft n / accepted) | Vs off tok/s | Vs off wall | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Plain | 4k | q8_0 | 3056 | 128 | 51.54 | 50.82 | 51.96 | **51.44** | 50.82–51.96 | 1808.4 | 4.18 | 5808 | 13.10 | — | — | — | **PASS** |
| MTP (draft-mtp) | 4k | q8_0 | 3056 | 128 | 61.62 | 62.22 | 61.35 | **61.73** | 61.35–62.22 | 1654.9 | 3.93 | 6027 | 13.32 | 48.82% (127 / 62) | +20.0% | -6.0% | **PASS** |
| Plain | 32k | q8_0 | 31687 | 128 | 43.22 | 43.47 | 43.25 | **43.31** | 43.22–43.47 | 1691.4 | 21.72 | 6457 | 13.19 | — | — | — | **FAIL** (below 50) |
| MTP (draft-mtp) | 32k | q8_0 | 31687 | 128 | 51.63 | 51.97 | 51.07 | **51.56** | 51.07–51.97 | 1538.4 | 23.11 | 6806 | 13.38 | 56.30% (119 / 67) | +19.0% | +6.4% | **PASS** |
| Plain | 128k | q8_0 | 130015 | 128 | 26.86 | 26.96 | 26.39 | **26.74** | 26.39–26.96 | 1168.6 | 116.17 | 8611 | 13.30 | — | — | — | Below 50 (floor not set here; open in plan §10) |
| MTP (draft-mtp) | 128k | q8_0 | 130015 | 128 | 30.33 | 30.25 | 29.22 | **29.93** | 29.22–30.33 | 1045.5 | 128.77 | 9300 | 13.52 | 60.00% (115 / 69) | +11.9% | +10.8% | Below 50 (floor not set here; open in plan §10) |
| Plain | 256k | q8_0 | 261085 | 128 | 17.64 | 18.30 | 18.37 | **18.11** | 17.64–18.37 | 844.1 | 316.77 | 11537 | 14.35 | — | — | — | Below 50 (floor not set here; open in plan §10) |

- **Floor (plan §8: 50 tok/s at 4k and 32k only):** 4k plain 51.44 PASS (just above), 4k MTP 61.73 PASS; **32k plain 43.31 FAIL** (below 50), 32k MTP 51.56 PASS. Ornith meets the floor at 4k plain and at 32k only with MTP on. 128k and 256k are below 50 like 4B; the plan leaves the long-context floor open (§10).
- **MTP vs off:**

- **128k:** MTP gives **29.93** tok/s vs 26.74 plain (**+11.9%** output); prompt reading 1045.5 vs 1168.6 tok/s (-10.5%); whole request 128.77 s vs 116.17 s (**+10.8%, longer**); whole GPU 9300 vs 8611 MiB (+689); acceptance 60.0% (115 / 69 in run 1).
- **256k plain:** 18.11 tok/s (runs 17.64, 18.30, 18.37), prompt 844.1 tok/s, wall 316.77 s, whole GPU 11537 MiB, RAM 14.35 GB.
- **256k MTP: not run in Phase 4.** The draft KV buffer grows with context (measured 16 MiB at 4k, 128 MiB at 32k, 512 MiB at 128k), so at 262144 it would be 1024 MiB, plus 144 MiB model buffer, 32 MiB `h_nextn` and 16 MiB RS. Mode C plain already uses 11339 MiB whole GPU of 12288 MiB; the Phase 4 estimate was that MTP would not fit on the 12 GB card. **Phase 9 Part 1 update:** the 256k MTP row finished on the final build on a quiet desktop (3 runs; **7.99 tok/s median**; whole-GPU max **11787 MiB**, 501 MiB card free, 537 MiB over the 11250 mark; **much slower than plain 256k** at 18.00 tok/s). It fits tightly but is not used; kept off for `bubba-9b-long` (no tuning in Phase 9). See the Phase 9 section and [[Phase 9 - Log]].
- **Final setting (in `config\ornith.json`):** `bubba-9b` MTP **on** (Mode B, 32768): at 32k plain is 43.31 (below the 50 floor) and MTP is 51.56 (passes), and at 4k MTP is +20.0% output with a 6.0% shorter wall. Costs: +219 MiB (4k) to +349 MiB (32k) VRAM and a 6.4% longer wall at 32k long-read. `bubba-9b-long` MTP **off** (Mode C, 262144): Phase 4 expected MTP not to fit at 256k; Phase 9 Part 1 measured that it fits tightly (11787 MiB whole GPU, 501 MiB card free) but is much slower than plain at 256k, so MTP stays off. This follows the plan rule "keep drafting only if it is faster at 4k and 32k" (output is faster at both, and 32k passes the floor only with MTP). mrbubba can switch either entry in `config\ornith.json` and rerun `python -B <project folder>\scripts\phase3_slot_config.py`.

- **Why `bubba-9b-long` keeps MTP off:** the draft KV buffer grows with context (16 MiB at 4k, 128 MiB at 32k, 512 MiB at 128k; measured in the server logs), so at 262144 ctx it is 1024 MiB plus 144 MiB model buffer, 32 MiB `h_nextn` and 16 MiB RS. Phase 4 estimated it would not fit (Mode C plain 11339 MiB whole GPU of 12288 MiB). **Phase 9 Part 1 measured the full row:** it fits tightly (whole-GPU max 11787 MiB, 501 MiB free, 537 MiB over the 11250 mark; RAM 12.68 GB) but is much slower than plain 256k (7.99 vs 18.00 tok/s output; 353.6 vs 846.5 tok/s prompt). MTP stays off (no tuning in Phase 9).
- **Workload limit (Phase 4):** long-read prompt only at the time; short-chat, code-task and tool-call speed rows for Ornith were not timed in Phase 4. **Phase 9 Part 1 measured them at 4k–256k (12/12 PASS; see the Phase 9 section).** The 4k bug checks and the coding task are correctness checks.

### 2. Ornith VRAM buffers (from the server logs, MiB)

| Point | Model buffer | Main KV | Draft KV | RS | Compute | h_nextn | Whole-GPU used max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Plain 4k | 4812.25 | 68.00 | — | 201.00 | 100.11 | — | 5808 |
| MTP 4k | 4956.24 | 68.00 | 16.00 | 216.82 | 100.11 | 32.06 | 6027 |
| Plain 32k | 4812.25 | 544.00 | — | 201.00 | 224.52 | — | 6457 |
| MTP 32k | 4956.24 | 544.00 | 128.00 | 216.82 | 224.52 | 32.06 | 6806 |
| Plain 128k | 4812.25 | 2176.00 | — | 201.00 | 706.02 | — | 8611 |
| MTP 128k | 4956.24 | 2176.00 | 512.00 | 216.82 | 706.02 | 32.06 | 9300 |
| Plain 256k | 4812.25 | 4352.00 | — | 201.00 | 1348.02 | — | 11537 |

- Server buffers do not include the ~0.5 GB of desktop apps. CPU-mapped copy of the model weights: 545.62 MiB.
- **Mode C (262144 ctx through llama-swap):** 11339 MiB whole GPU, 949 MiB free, RAM 13.29 GB. That is 89 MiB above the 11250 MiB whole-GPU mark used in Phase 3 for "11.0 GB usable", but whole GPU includes ~500 MiB of desktop apps (net model use 10837 MiB above the 502 MiB idle baseline). Load and answer work; tight. Log: `logs\phase4-swap-system.log`.
- **Mode B (32768 ctx Ornith + plain 4B through llama-swap, Ornith MTP off):** 10371 MiB whole GPU (1917 MiB free), RAM 16.42 GB (limit 19.2 GB). With the final MTP-on setting for `bubba-9b`: 10733 MiB whole GPU (1555 MiB free), RAM 17.6 GB (final check with `bubba-9b` MTP on: load 5.721 s for `bubba-9b`, 4.307 s for `bubba-4b-coding`).

### 3. Swaps, cold loads and router reach (through llama-swap)

| Step | Load to ready (s) | Wall (s) | Whole GPU (MiB) | RAM (GB) |
| --- | --- | --- | --- | --- |
| Cold `bubba-4b` (32k, 4B MTP) | 5.293 | 5.401 | 5062 | 11.69 |
| Cold `bubba-slot` (0.8B, 4k) → Mode A | 2.317 | 2.385 | 5780 (6508 free) | 12.66 |
| Swap A → B: `bubba-9b` (Ornith 32k, system test MTP off) | 5.794 | 6.150 | 6412 | 13.04 |
| Swap A → B: `bubba-4b-coding` → Mode B | 4.306 | 4.364 | 10371 (1917 free) | 16.42 |
| Swap B → A: `bubba-4b`, then `bubba-slot` | 5.874 + 2.311 | 5.992 / 2.354 | 5750 (6538 free) | 12.65 |
| Swap A → C: `bubba-9b-long` (Ornith 262144 ctx) | 5.738 | 5.821 | 11339 (949 free) | 13.29 |
| Swap C → A: `bubba-4b`, then `bubba-slot` | 5.839 + 2.284 | 5.941 / 2.343 | 5750 (6538 free) | 12.65 |
| Unload all | 0.051 | — | 506 | 7.58 |

- Swap sums (load to ready): A → B **10.100 s**, B → A **8.185 s**, A → C **5.738 s**, C → A **8.123 s**; budget 30 s. Cold loads of the Ornith entries: `bubba-9b` 5.794 s, `bubba-4b-coding` 4.306 s, `bubba-9b-long` 5.738 s. Full step table and chats: [[Phase 4 - Log]], [[Server and Ports]].
- Router with Ornith available: 10/10 fixed + 4/4 extra PASS; r07 → B `[bubba-4b-coding, bubba-9b]`, r08 → C `[bubba-9b-long]`, both `available: true`. Reach: normal prompt stayed on 4B (Mode A, no Ornith process); heavy coding prompt to `bubba-9b` swapped Mode A out and Ornith answered. Details: [[Phase 4 - Ornith Swap]].
- Final config check (after the benchmark): config regenerated and valid (7 models); Mode A loaded (4b 5.321 s + slot 2.3 s, 5810 MiB whole GPU, RAM 13.51 GB); swap A→B with MTP on: `bubba-9b` ready 5.721 s (status 200), then `bubba-4b-coding` 4.307 s → Mode B **10733 MiB whole GPU (1555 MiB free), RAM 17.6 GB (final check with `bubba-9b` MTP on: load 5.721 s for `bubba-9b`, 4.307 s for `bubba-4b-coding`)**; chat `7 * 6` on `bubba-9b`: HTTP 200, '42', 0.119 s, draft_n=2, accepted=2; swap back B→A: 5.865 s + 2.317 s → 5789 MiB; unload 0.052 s; stop: 0 llama-swap, 0 llama-server, GPU 544 MiB (`logs\phase4-final-check.txt` / `.json`)..

### 4. Ornith bug checks and coding task (summary; details in other notes)

- Bug checks on Ornith at 4k, q8_0 KV, build 13435: #24737 PASS, #20837 PASS, #32348 PASS, #20861 PASS ([[Llama.cpp Pre-flight]]).
- Hard coding task: **FAIL** — thinking on wrote no code within 4096, 4096 and 8192 tokens (log `logs\phase4-coding-task-cap4096.json` in the kept evidence set); thinking off wrote 103 lines in 15.8 s and passed 10/16 tests ([[Phase 4 - Log]]).

## Phase 5 measured rows: memory pair gate and memory service

### Setup and method

- **Build and hardware:** llama.cpp prebuilt Windows CUDA 13.5, `1.2.0-dev (build 13435, commit 0c93da0d7)`; RTX 3060 12 GB (12288 MiB total); 32 GB RAM (limit 19.2 GB).
- **Models:** `<project folder>\models\Qwen3-Embedding-0.6B-Q8_0.gguf` (639,150,592 bytes; Q8_0) and `<project folder>\models\qwen3-reranker-0.6b-q8_0.gguf` (639,153,184 bytes; Q8_0). Server flags: `--embedding` (embed) / `--rerank` (rerank), `--ctx-size 4096`, `-lv 4`, `-ctk q8_0 -ctv q8_0 -fa on`, `--n-gpu-layers 99` for GPU or `--device none --n-gpu-layers 0` for CPU.
- **Gate script:** `scripts\phase5_pair_bench.py`, run 2026-12-17 21:27:36–21:28:42 machine clock, one model load at a time per point, stopped between points, 3 runs each, all kept. Embed input: 128 tokens, output 1024 numbers. Rerank input: 6 documents, 568 total tokens per request.
- **Speed definition:** embed `tok/s` = 128 / wall time; rerank `tok/s` = usage total_tokens (568) / wall time. Wall time is the whole HTTP request from Python. Tok/s for these tiny requests is dominated by fixed overhead (0.02–0.09 s GPU, 0.5–3 s CPU), so read the wall times too.
- **VRAM/RAM definition:** whole-GPU `nvidia-smi memory.used` (includes desktop apps, 525–673 MiB in this run); Windows used RAM (limit 19.2 GB).
- **Date:** vault date 2026-12-18; machine log timestamps above.

### 1. Memory pair gate (4k context, q8_0 KV, `-fa on`, 3 runs each, all kept)

| Point | Load to health (s) | Whole GPU after load (MiB) | RAM after load (GB) | Whole-GPU max (MiB) | RAM max (GB) | tok/s run 1 | tok/s run 2 | tok/s run 3 | Mean tok/s | Wall mean (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GPU embed alone | 1.361 | 1522 (before 525) | 9.52 (before 8.46) | 1627 | 9.55 | 2169.49 | 3047.62 | 7529.41 | **4248.84** | 0.039 |
| GPU rerank alone | 1.320 | 1521 server `gpu_after_load` (point `loaded_gpu` 1582; `gpu_before` 626; `logs\phase5-pair-bench.json` point `alone_gpu_rerank`) | 9.52 (before 8.45) | 1646 | 9.56 | 8352.94 | 10518.52 | 7573.33 | **8814.93** | 0.066 |
| GPU pair: embed | 1.411 | 1628 | 10.55 | 2626 | 10.56 | 2370.37 | 2844.44 | 3121.95 | **2778.92** | 0.047 |
| GPU pair: rerank | 1.389 | 2623 (pair, before 673) | 10.55 (before 8.49) | 2599 | 10.56 | 6454.55 | 7780.82 | 7573.33 | **7269.57** | 0.079 |
| CPU embed alone | 1.051 | 643 (before 549) | 9.54 (before 8.48) | 643 | 9.56 | 234.0 | 231.05 | 147.3 | **204.12** | 0.657 |
| CPU rerank alone | 1.055 | 643 (before 549) | 9.55 (before 8.48) | 641 | 9.60 | 189.78 | 193.79 | 228.2 | **203.92** | 2.804 |
| CPU pair: embed | 1.031 | 645 | 10.53 | 738 | 10.55 | 234.0 | 233.15 | 154.78 | **207.31** | 0.641 |
| CPU pair: rerank | 1.071 | 738 (pair, before 552) | 10.53 (before 8.50) | 735 | 10.57 | 223.18 | 229.77 | 223.01 | **225.32** | 2.521 |

- **GPU pair delta: +1950 MiB whole GPU (2623 vs 673), +2.06 GB RAM (10.55 vs 8.49).** CPU pair delta: +2.03 GB RAM after pair load (10.53 vs 8.50; peak 10.57 = +2.07), +186 MiB GPU total (runtime overhead; 738 vs 552).
- Rerank top index 2 (the right document) in all 3 runs at every point.
- **Gate verdict: PASS for Mode A** (Mode A 5810 MiB + ~1950 = ~7760 MiB < 11250 MiB mark; measured together in the Mode A service test: 7690 MiB whole GPU). Pair does NOT fit resident on GPU beside Mode B final (10733 MiB, 1555 free) or Mode C (11339 MiB, 949 free); runs CPU/RAM there, unloaded after each request beside Mode C.
- Evidence: `logs\phase5-pair-bench.txt` / `.json`; `logs\phase5-server-pair-*.log`; `logs\bench-responses\phase5-pair-*.json`.

### 2. Memory service tests (through port 8084; 3 runs x 6 queries in recall; 3 runs x 3 queries in Mode A)

| Test | Device policy | Whole GPU peak / baseline (MiB) | RAM peak / baseline (GB) | Search wall (s) | Embed / rerank (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| Recall (no swap, GPU pair, 6 queries × 3) | GPU, both resident | 2501 / 490 (first search 1487 at policy check before rerank loaded; warm searches 2486–2501) | 8.58 / 6.51 | 1.18–2.65 (first 2.65 incl. loads; in-service total 1.06–2.23 s incl. old 0.8 s probe timeout) | 9–71 / 60–247 | **18/18 top-1**, 18/18 top-3 |
| Mode A + pair (3 queries × 3) | GPU, both resident | 7690 peak / 5688 baseline (+2002) | 13.94 peak / 11.60 baseline (pair loaded 13.69) | 0.38–0.45 warm (first 3.32 incl. loads); in-service total 255–320 ms | 9–27 / 64–77 | **9/9 top-1**; 4B tool path PASS |
| Mode B (Ornith) search + tool path | CPU, both resident when RAM allows, else one at a time | 10910 peak / 10633 baseline | 18.00 peak / 15.73 baseline | 7.54 direct; tool round 9.44; in-service total 6.7–7.5 s | 143 / 4274 | **PASS**; 1/1 direct top-1; Ornith answered birch-31 |
| Mode D (256k) + pair (5 searches) | CPU, both resident | 10337 peak / 10157 baseline | 13.32 peak in searches, 13.40 after all / 11.31 baseline | 3.96–7.09 (first incl. loads 1.095 + 1.042 s) | 45–67 / 3576–4421 | **5/5 top-1**; GPU peak ≤ 11250; RAM peak ≤ 19.2 |
| Sequential CPU (forced low RAM limit; 1 fact; 3 searches) | CPU, one child at a time (`keep_both` False) | 579 peak / 486 baseline | 7.71 peak / 6.65 baseline | 4.17–4.56 (each search loads embed, stops it, loads rerank, stops it) | 48–84 / 416–433 (1 candidate doc) | **3/3 top-1**; pair never loaded together; unloaded after each request |
| Mode C (Ornith long) + on-demand pair (3 searches) | CPU, unloaded after every request (`ephemeral`) | 11526 peak / 11344 baseline | 14.30 peak / 12.30 baseline | 7.54–8.49 | 50–64 / 3991–4330 | **3/3 top-1**; pair unloaded after each request; GPU peak ≤ 12288 |

- Mode A router lines: r03 → rule 3, x02 → rule 6, Mode A, address `http://127.0.0.1:8084`, `available: true`.
- Service tool path timings (model turns, thinking off): 4B save 1.56 s / search-answer 1.75 s (Mode A, GPU); Ornith save 3.12 s / search-answer 9.44 s (Mode B, CPU pair).
- Evidence: `logs\phase5-recall.*`, `logs\phase5-mode-a.*`, `logs\phase5-mode-b.*`, `logs\phase5-mode-d.*`, `logs\phase5-mode-c.*`, `logs\phase5-seq-cpu.*`, `logs\phase5-clean-stop.txt`. Details: [[Phase 5 - Log]], [[Embedding and Reranker]], [[Memory Overview]].

## Phase 6 measured rows: J-Space tool service and budgets

### Setup and method

- **Build and hardware:** llama.cpp prebuilt Windows CUDA 13.5, `1.2.0-dev (build 13435, commit 0c93da0d7)`; RTX 3060 12 GB (12288 MiB total); 32 GB RAM (limit 19.2 GB). J-Space itself uses no model and no GPU.
- **Service:** `scripts\jspace_service.py` on `127.0.0.1:8087`, Python standard library, workspaces as JSON files under `<project folder>\jspace\`, four tools (`jspace_open`, `jspace_write_step`, `jspace_read`, `jspace_list`). Config `config\jspace.json`.
- **Attach way:** client-side tools over `/v1/chat/completions` through llama-swap v284 on `127.0.0.1:8080`; Mode A loaded (`bubba-4b` 32k MTP + `bubba-slot` 0.8B), real `bubba-4b` model, `temperature=0`, `seed=42`, `max_tokens=1024`. Thinking set with `chat_template_kwargs.enable_thinking`; prompt cache set with `cache_prompt`.
- **Task:** multi-step workshop plan (pick smallest room for 24 from Oak 30 / Pine 18; 3 sessions × 12 seats; answer final room and total seats). The model saves numbered steps to J-Space, reads the workspace back, and a fresh conversation reads the same workspace id and answers from it.
- **Date:** vault date 2026-12-18; machine log times 10:13–10:20.
- **Speed definition:** wall time from Python for the whole tool-chat session (write session = open + writes + read + final answer; read-back session = read + final answer). These are not tok/s benchmark rows; they are tool-loop latency rows on the GPU model.

### 1. J-Space multi-step matrix (Mode A, real 4B, 4 variants × 3 runs, all kept)

| Variant (thinking / prompt cache) | Runs pass | Write tool calls (runs 1/2/3) | Read-back tool calls | Model rounds write + read | Write wall s (runs 1/2/3) | Write mean s | Read-back wall s (runs 1/2/3) | Read-back mean s | Write reasoning chars (runs) | Write cache_n max (runs) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| off / off | 3/3 | 5, 7, 5 | 1, 1, 1 | 8, 10, 8 | 6.02, 8.76, 5.90 | 6.89 | 1.31, 1.34, 1.25 | 1.30 | 0, 0, 0 | 0, 0, 0 |
| off / on | 3/3 | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 3.40, 3.42, 3.33 | 3.38 | 0.77, 0.76, 0.77 | 0.77 | 0, 0, 0 | 1859, 1848, 1859 |
| on / off | 3/3 | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 9.49, 14.69, 9.58 | 11.25 | 2.39, 2.25, 2.40 | 2.35 | 1622, 4203, 1658 | 0, 0, 0 |
| on / on | 3/3 | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 7.09, 7.22, 7.17 | 7.16 | 1.86, 1.85, 1.75 | 1.82 | 1679, 1651, 1666 | 1828, 1859, 1870 |

- **All 12 runs PASS:** saved workspace on the local drive had at least 2 steps (3 in most runs, 4 in off/off run 2) and contained Oak and 36; write answer and fresh read-back answer both gave Oak Room and 36 total seats. Cache off: `cache_n = 0` every round, no reuse. Cache on: reused after round 1 (`cache_n` 1848–1870 write, 674–731 read-back). No round hit `max_tokens=1024`; finish reasons were only `tool_calls` or `stop`.
- GPU whole-GPU max during the matrix was 5789 MiB; RAM peak in the last (on/on) group was **17.58 GB** after climbing from 11.96 GB in the first run across the 12 sequential chats (limit 19.2 GB; cause not isolated; RAM returned to 6.54 GB after cleanup). Clean stop: 0 llama processes, no listeners 8080–8087.
- Evidence: `logs\phase6-matrix.txt` / `.json`; router `logs\phase6-router.txt`.

### 2. Memory-recall regression with J-Space live (Mode A, temporary DB copy)

| Test | Whole GPU peak / baseline (MiB) | RAM peak / baseline (GB) | Wall (s) | In-service total (ms) | Result |
| --- | --- | --- | --- | --- | --- |
| Recall 6 queries × 3 runs, memory pair on GPU, J-Space live | 7748 / 5750 | 13.88 / 11.61 | 0.41–0.52 warm (first 3.63 incl. child load) | 280–389 warm (first 3502) | **18/18 top-1**, 18/18 top-3 |
| 4B memory tool path (one `memory_search`) | 7748 (same run) | 13.88 (same run) | 2.63 | — | PASS; final "The launch code is cedar-42." |

- Live DB SHA-256 before and after: `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`, 434,176 bytes; temp copy removed.
- Evidence: `logs\phase6-recall.txt` / `.json`.

### 3. J-Space VRAM and RAM budgets in Modes A–D (3 J-Space cycles + one one-shot memory search each, budget probe)

| Mode | Baseline GPU (MiB) | Baseline RAM (GB) | J-Space delta GPU (MiB) | J-Space delta RAM (GB) | Peak GPU (MiB) | GPU mark margin / card free (MiB) | Peak RAM (GB) | RAM margin (GB) | Memory search beside J-Space |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A (`bubba-4b` + `bubba-slot`) | 5730 | 11.62 | 0 | +0.02 | 7728 | 3522 to 11250 / 4560 | 13.62 | 5.58 | gpu, 3.563 s, top-1 |
| B (`bubba-9b` + `bubba-4b-coding`) | 10674 | 15.62 | 0 | +0.02 | 10859 | 391 to 11250 / 1429 | 17.61 | 1.59 | cpu, 7.317 s, rerank 4412 ms, top-1 |
| C (`bubba-9b-long`) | 11321 | 12.27 | 0 | +0.01 | 11510 | card total mark / 778 | 14.26 | 4.94 | cpu, 7.956 s, ephemeral (unloaded after), top-1 |
| D (`bubba-4b-256k` + `bubba-slot-256k`) | 10143 | 11.34 | 0 | +0.03 | 10318 | 932 to 11250 / 1970 | 13.35 | 5.85 | cpu, 7.308 s, rerank 4412 ms, top-1 |

- J-Space service start 0.513–0.524 s; 3 direct J-Space cycles of 4 requests each took 0.047–0.071 s per cycle, 2 steps saved, 0 MiB GPU change.
- Peak columns include one one-shot memory search (a budget probe, not a 3-run timing point) with the memory pair loaded by its normal policy (companion add-on); J-Space-only cost is 0 MiB GPU and +0.01–0.03 GB RAM. All four modes inside 11250 MiB (A, B, D), card total (C), and 19.2 GB RAM.
- Evidence: `logs\phase6-modes.txt` / `.json`; `logs\phase6-clean-stop.txt`.
- Details: [[Phase 6 - Log]], [[Phase 6 - J-Space and Tools]], [[J-Space]].

## Phase 7 measured rows: graph service, two-hop plan test, budgets with add-ons

### Setup and method

- **Build and hardware:** llama.cpp prebuilt Windows CUDA 13.5, `1.2.0-dev (build 13435, commit 0c93da0d7)`; RTX 3060 12 GB (12288 MiB total); 32 GB RAM (limit 19.2 GB). The graph service is Python standard library + SQLite; it uses no model and no GPU.
- **Service:** `scripts\graph_service.py` on `127.0.0.1:8088`, config `config\graph.json`, database `<project folder>\graph\graph.db` (tables notes, links, searches); four tools `graph_add_note`, `graph_add_link`, `graph_search`, `graph_get`. Graph RAG = lexical word-overlap seed search + link walk (default 2 hops, max 3) returning notes, paths, `best_path` and context.
- **Attach way:** client-side tools over `/v1/chat/completions` through llama-swap v284 on `127.0.0.1:8080`; real `bubba-4b` in Mode A (`bubba-4b` 32k MTP + `bubba-slot` 0.8B), thinking off, prompt cache off, `max_tokens=256`, `temperature=0`.
- **Test notes:** `Orchid Room` ("The Orchid Room keeps the seed collection.") —[keeps]→ `Hidden store` ("The hidden store is behind a locked door.") —[located_in]→ `Cabinet 9` ("Cabinet 9 is on the west wall.").
- **Question:** "Where is the collection that the Orchid Room keeps? Search the graph and show the linked path." Direct `hops=1` misses Cabinet 9; `hops=2` returns the path.
- **Date:** vault date 2026-12-18; machine log times 10:40–11:08 (including the post-audit fixes and rerun). These are correctness and service-latency checks, not tok/s speed rows; no new model speed row was measured in Phase 7.

### 1. Two-hop plan test (3 runs, all kept)

| Run | Tool calls (sequence) | Rounds | Wall (s) | Whole-GPU peak (MiB) | RAM peak (GB) | Answer check | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 (`graph_search`) | 2 | 2.17 | 5750 | 12.15 | Cabinet 9 on the west wall + linked path | PASS |
| 2 | 1 (`graph_search`) | 2 | 1.93 | 5746 | 12.41 | same | PASS |
| 3 | 1 (`graph_search`) | 2 | 1.98 | 5746 | 12.41 | same | PASS |

- Path: `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9`. Mode A baseline with graph live before the runs: GPU 5734 MiB, RAM 11.84 GB; graph service start 1.571 s after the DB reset, 0 MiB GPU delta. The post-audit rerun is shown; the first final pass also passed 3/3.
- Attempt 1 kept (`logs\phase7-plan-attempt1.txt` / `.json`): **0/3 runs passed the answer check** — all 3 gave the path but omitted "west wall"; the prompt was tightened and the rerun passed 3/3.

### 2. Service latency (not tok/s rows)

| Check | Result |
| --- | --- |
| Graph service start | 0.509–0.539 s in smoke, recall and modes (0.54 s in post-audit smoke); first start after a DB reset took 1.01 s and 1.571 s |
| Graph RAG search, warm | 0.022–0.051 s direct; 3 cycles in recall 0.074 / 0.024 / 0.031 s; first call after mode load 0.099–0.293 s |
| Note / link add (direct HTTP, plan test) | notes 0.025 / 0.029 / 0.051 s; links 0.025 / 0.052 s |
| Memory recall with graph + J-Space live (Mode A, 6 queries × 3, temp DB copy) | 18/18 top-1, 18/18 top-3; warm 0.35–0.44 s (first 3.49 s incl. child load); 4B memory tool 2.54 s |
| J-Space with graph live (Mode A) | 3 direct cycles 0.048–0.049 s; 4B task 5 write + 1 read-back calls, 3.46 s + 0.86 s |
| Graph selection regression (audit fix) | 7/7 checks PASS: best_path from best seed (Alpha) even when Gamma has a longer path; all seeds stay in notes with `max_paths=1`; path cap holds; `graph_get` elapsed_ms 0.11 > 0 (`logs\phase7-graph-logic-check.txt` / `.json`) |

### 3. VRAM and RAM budgets with graph + J-Space + one memory search (Modes A–D, all PASS)

Setup: each mode loaded through llama-swap; graph on 8088 and J-Space on 8087 live; one memory search per mode on a temporary copy of `memory.db` (normal GPU/CPU policy). Whole-GPU MiB from `nvidia-smi` (includes desktop apps); RAM from Windows `GlobalMemoryStatusEx`; limit 19.2 GB. Graph delta measured from baseline to after graph start (before J-Space start).

| Mode (loaded models) | Baseline GPU / RAM | Graph delta GPU / RAM | J-Space delta GPU / RAM | Peak GPU | GPU margin (to mark / card free) | Peak RAM | RAM margin | Memory search | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A: `bubba-4b` + `bubba-slot` | 5719 MiB / 11.64 GB | **0 MiB / +0.03 GB** | −1 (0) MiB / +0.02 GB | **7717 MiB** | 3533 MiB under 11250 / 4571 free | **13.68 GB** | 5.52 GB | gpu, 3.463 s, top-1 | PASS |
| B: `bubba-9b` + `bubba-4b-coding` | 10690 MiB / 15.66 GB | **0 MiB / +0.03 GB** | 0 MiB / +0.02 GB | **10879 MiB** | 371 MiB under 11250 / 1409 free | **17.68 GB** | 1.52 GB | cpu, 7.395 s, rerank 4454 ms, top-1 | PASS |
| C: `bubba-9b-long` | 11339 MiB / 12.33 GB | **0 MiB / +0.01 GB** | 0 MiB / +0.02 GB | **11527 MiB** | card total mark / 761 free | **14.34 GB** | 4.86 GB | cpu, 7.882 s, rerank 4347 ms, ephemeral, top-1 | PASS |
| D: `bubba-4b-256k` + `bubba-slot-256k` | 10160 MiB / 11.40 GB | **0 MiB / +0.01 GB** | 0 MiB / +0.02 GB | **10349 MiB** | 901 MiB under 11250 / 1939 free | **13.42 GB** | 5.78 GB | cpu, 7.155 s, rerank 3970 ms, top-1 | PASS |

- **Graph cost in all four modes: 0 MiB VRAM and +0.01–0.03 GB RAM.** Direct graph cycles in every mode returned the two-hop path (3/3).
- Tightest spots: Mode B RAM 17.68 GB (1.52 GB left) and GPU 10879 MiB (371 MiB under the 11250 mark; 1409 MiB card free); Mode C 11527 MiB (761 MiB card free, pair unloaded after the search).
- Recall script peak in Mode A was 7731 MiB / 15.10 GB (18 recall searches + 4B memory tool; higher RAM than the mode probe's 13.68 GB; cause not isolated; under 19.2 GB).
- Evidence: `logs\phase7-smoke.txt` / `.json`, `logs\phase7-plan.txt` / `.json`, `logs\phase7-plan-attempt1.txt` / `.json`, `logs\phase7-graph-logic-check.txt` / `.json`, `logs\phase7-router.txt`, `logs\phase7-recall.txt` / `.json`, `logs\phase7-modes.txt` / `.json`, `logs\phase7-clean-stop.txt`; details [[Phase 7 - Log]], [[Graph and Graph RAG]].

## Phase 8 measured rows: website service, tool-loop chats, budgets with website

### Setup and method

- **Build and hardware:** llama.cpp prebuilt Windows CUDA 13.5, `1.2.0-dev (build 13435, commit 0c93da0d7)`; RTX 3060 12 GB (12288 MiB total); 32 GB RAM (limit 19.2 GB). The website (`scripts\website_service.py`, config `config\website.json`) is Python standard library only; it starts no model, no `llama-server` child and uses no GPU.
- **Service:** `127.0.0.1:8089`; static files `<project folder>\website\` (4 files, 85,611 bytes after the tabs pass; 79,439 bytes after the look pass and audit polish; 79,194 bytes first look-pass build; 68,266 bytes first build); logs `logs\phase8-website-service.log`, `logs\phase8-website-requests.jsonl`; no external services or CDNs. Five tab panels (Overview, Chat, Models, Services, Graph) share one page and one API; the server, config and router are unchanged.
- **Tool loop:** client-side tools over `/v1/chat/completions` through llama-swap v284 on `127.0.0.1:8080`; schemas from each service `/tools`; calls to `POST <service>/tools/<name>`; priority memory 8084 > J-Space 8087 > graph 8088; thinking off; `cache_prompt: true`; max 8 rounds; max 1024 tokens; real `bubba-4b` in Mode A (`bubba-4b` 32k MTP + `bubba-slot` 0.8B).
- **Memory safety:** plan, modes and browser preview used a temporary copy of `memory.db` (removed after); the live DB SHA-256 stayed `6356f90e…` (434,176 bytes) and its counts did not change.
- **Date:** vault date 2026-12-18; machine log times 11:14–15:01 (original pass 11:14–11:48; audit rerun 12:05–12:40; look pass 12:50–14:04 including audit polish; tabs pass 14:14–15:01 including its audit fixes). Look-pass and tabs-pass checks were offline only (logic 20/20, smoke 31/31, clean stop, Chromium offline checks at 1280 px desktop and 375 px phone width); **no model was loaded and no GPU chat ran in the look pass or the tabs pass**. These are correctness and service-latency checks, not tok/s speed rows; no new model speed row was measured in Phase 8.
- **Whole-GPU readings:** `nvidia-smi memory.used` includes desktop apps and drifted −45 to +81 MiB across website starts. The website adds no CUDA process; `nvidia-smi --query-compute-apps` showed no `python.exe` before or after website start in any mode. During the post-audit reruns a desktop game (`TFTClient-Win64-Shipping.exe`, about 3.5–4.4 GB RAM and about 1.2 GB VRAM) was active; it raised baselines and made the Mode B/D absolute budget check fail (kept as failed run 3).

### 1. Website smoke (offline) and live plan test (Mode A, 3 services)

| Check | Result | Key numbers |
| --- | --- | --- |
| Offline smoke (tabs pass, exact final files 15:00–15:01) | **PASS 31/31** | rerun on the tabbed files after audit fixes (server unchanged): start **0.507 s**; `/api/status` offline **0.865 s**; 4 files 200 (index 15,431 B, CSS 38,118 B, JS 31,557 B, favicon 505 B; total **85,611 B**); no external refs; graph 3 notes/2 links/path read-only; offline chat & unload 503; bad input incl. malformed `tools` 400; Host/Origin/Content-Type guards; `data/` and traversal 404; shutdown exit 0; GPU **384 MiB** before and after (quiet desktop, no model load). Pre-audit tabs files 14:32: start 0.511 s, offline 0.861 s, 85,077 B, GPU 472 MiB (`phase8-smoke-tabs1.*`); earlier look-pass files 14:03: start 0.515 s, offline 0.863 s, 79,439 B, GPU 495 MiB |
| Offline smoke (look pass, historical final files 14:03) | **PASS 31/31** | rerun on redesigned files after marker `--cyan` → `--paper` and audit polish: start **0.515 s**; `/api/status` offline **0.863 s**; 4 files 200 (index 14,263 B, CSS 37,148 B, JS 27,523 B, favicon 505 B; total **79,439 B**); no external refs; graph 3 notes/2 links/path read-only; offline chat & unload 503; bad input incl. malformed `tools` 400; Host/Origin/Content-Type guards; `data/` and traversal 404; shutdown exit 0; GPU **495 MiB** before and after (quiet desktop, no model load). Earlier look-pass build 13:27: start 0.541 s, offline status 0.92 s, 79,194 B, GPU 1,635 MiB |
| Offline smoke (first build, exact final files 12:21) | **PASS 31/31** | earlier run on 68,266 B files: start 0.509 s; `/api/status` offline **0.89 s** (0.854–0.90 s across runs; was 4.307 s before parallel probes); page/CSS/JS (26,083 B)/favicon 200; no external refs; graph 3 notes/2 links/path read-only; offline chat & unload 503; bad input incl. malformed `tools` string 400; Host `evil.example` 403, strict Host tricks 403, bad Origin 403, good Origin allowed to 503 offline, bad/missing Content-Type 415, `/data/../index.html` and `/data/probe.txt` 404, traversal 404; shutdown exit 0; GPU 2003 MiB before and after (desktop game active) |
| Live plan (final run 12:35:49 on exact final files) | **PASS 19/19** | Mode A `bubba-4b` 7.469 s + `bubba-slot` 3.268 s; baseline 6036 MiB / 14.09 GB; services start graph 0.558 s, J-Space 0.546 s, memory 0.535 s; website start 0.7 s; website delta +5 MiB whole-GPU drift / 0.00 GB RAM, 0 Python GPU apps; `/api/status` online **0.085 s**; 7 models, running `bubba-4b` + `bubba-slot`, 3 panels online, graph path exact; unload-all 200 → `models_after` all 7 `unloaded`, running `[]`; peak during plan **8044 MiB / 18.01 GB** (inside the 19.2 GB RAM limit; desktop apps active); after unload 2785 MiB / 11.10 GB; live DB unchanged |
| Browser review (local Chromium 1280×720, live stack, desktop game active) | **PASS** | First load bug (`ReferenceError: loadStatus is not defined`) fixed earlier. Audit rerun: zero console errors; ALL SYSTEMS ONLINE; roles/telemetry OK; Graph quick prompt **9.055 s** (includes reloading `bubba-4b` after Unload; `graph_search` 1.05 s; 2 rounds; 2,959 tokens), Memory **6.159 s** (1 call; 3,987 tokens), J-Space **6.901 s** (5 calls; 6 rounds; 9,655 tokens; workspace `ws-20261218-121934-6613`), plain **1.604 s** (361 tokens; weak fact answer); Unload two-click flow OK (`0 / 7`, all 7 `unloaded`, toast, button resets); reload after label fix clean |

| Tabs-pass Chromium review (offline, local Chromium; 1280×720 desktop and 375 px phone width; exact final files) | **PASS (offline)** | real offline site, local service only, no model loads: five real tabs (01 Overview, 02 Chat, 03 Models, 04 Services, 05 Graph) with one visible panel at a time; first pass used real offline clicks through all five tabs on desktop and at 375 px content width; final files tested with DOM `.click()` on all five tabs and `KeyboardEvent` keydown dispatch on the focused tab because the preview input bridge did not fire after reopening; keys: ArrowRight wrap/advance, End, Home, ArrowLeft wrap, Space; all real tab changes push history; history back/forward from a focused Services panel returned Models → Chat → Overview and forward again with focus moving to the active tab; deep link `#models` on fresh load opened Models only, `#models` and `#graph` survived reload, `#nope` fell back to `#overview`; brand and hero links focused the target tab; skip link on Services stayed on Services and focused its panel; offline Memory prompt → handled 503 error bubble/toast (chat panel scrolled into view) then Clear restored empty `B`; Refresh toast "State refreshed.", graph Reload (3 nodes / 3 notes) and Unload disabled offline all worked; zero console errors on tab clicks/keys/history (one native 503 resource line only during the intentional offline chat test); desktop tabs 96.9/68.7/85.1/89.5/77.7 × 35 px, no overflow, Chat form bottom ≈715 px fits at 720 px, Models and Graph fit at 720 px, Services docH 770; phone 375 px content, scrollW 375 on every tab, topbar 150 px, five tabs 66.2 × 44 px in a 343 px row, no clipping; phone Chat lede hidden, panel 293–712, messages 220 px, input 574–642, Send 651–699, prompts 730–1068; 10 refreshed real offline screenshots in `logs\phase8-tabs-screenshots\` (5 desktop 1280×720, 5 phone 375×720 cropped from the 390-wide preview canvas; Freebuff preview badge overlay over the brand mark is not part of the site). Live plan/chats/modes not rerun. Pre-audit tabs logs 14:32–14:33 kept as `phase8-*-tabs1.*` |
| Look-pass Chromium review (look pass, historical; offline, local Chromium; 1280×720 desktop and 375 px phone width; audit-polished files) | **PASS (offline)** | real offline site: zero console errors, all sections rendered; DOM `.click()` checks on the look-pass build: Memory quick prompt → offline 503 error bubble/toast, Clear chat → empty state `B`, graph reload, Refresh toast, thinking switch toggled; phone layout: 375 px content, scrollW 375, nav 343=343, topbar static, Quick prompts above chat panel, settings below (docY 5025 / 5381 / 5898); layout checks at 900 (static, scroll-pad 8), 1024 (static, scroll-pad 8), 1101 (sticky 61 px, scroll-pad 62, nav 424=424), 1280 (sticky 61 px, no overflow). Real offline screenshots `desktop-offline-top.png` 1280×720 and `phone-offline-top.png` 375×720; sample-state preview screenshots (browser-only sample data, not live models) `desktop-preview-top.png` 1280×720, `desktop-preview-full.png` 1265×3963, `phone-preview-top/models/chat.png` 375×720, `phone-preview-full.png` 375×7653 in `logs\phase8-look-screenshots\`. Live quick prompts/Unload were not rerun in the look pass |

### 2. Tool-loop chat timings (single plan run, real `bubba-4b`, Mode A, thinking off; run 12:35:49 before the look pass)

| Chat | Tool calls | Rounds | Elapsed (s) | Result |
| --- | --- | --- | --- | --- |
| Graph two-hop | 1 (`graph_search`) | 2 | **2.049** | Cabinet 9 on the west wall + linked path |
| Memory | 1 (`memory_search`) | 2 | **7.276** | "The launch code is cedar-42." (first search loads the GPU memory pair) |
| J-Space | 7 (open, 3 writes, read, write, read) | 8 | **5.501** | Oak Room (30 seats), total 36; workspace `ws-20261218-123618-c491` saved on the local drive |
| Plain (`tool: none`) | 0 | 1 | **0.213** | `OK` |

- **Unload control (final plan):** `POST /api/models/unload` returned 200 with `ok: true`, `running: []`, `models_after` all 7 `unloaded`; `unload_s` 0.001 (first poll after the proxy answered). After unload GPU was 2785 MiB / RAM 11.10 GB (desktop + memory pair still loaded; memory service was then shut down with the stack).
- **Earlier loaded-desktop plan run (12:21, kept as `logs\phase8-plan-run5.*`):** 19/19 PASS, graph 1.955 s, memory 5.957 s, J-Space 6.248 s (workspace `ws-20261218-122156-bda0`), plain 0.273 s, peak 9259 MiB / 19.67 GB with `TFTClient-Win64-Shipping.exe` active (baseline 7248 MiB / 15.64 GB; over the 19.2 GB RAM line because of the game).
- **Browser live test (audit rerun, desktop game active):** zero console errors; all four quick prompts worked (Graph 9.055 s incl. model reload, Memory 6.159 s, J-Space 6.901 s with 5 calls and 6 rounds, plain 1.604 s; see browser row above). Two-click Unload worked in the page: first click armed, a forced status re-render kept the button enabled and still in confirm state, second click POSTed 200 and set 0/7 loaded with toast "All models unloaded.". After the plain-text mode-label fix, reload showed `Bubba 4B loaded (slot not loaded)` with a clean console.
- **Status latency online:** `/api/status?fresh=1` 0.085 s in the final plan (0.076 s at 12:21, 0.065 s in the 12:06 audit pass, 0.091 s in an earlier pass); 0.056–0.189 s mode cycles (latest run); offline 0.854–0.90 s; cached for 2 s.
- **Passes kept:** `logs\phase8-plan-run2.*` (11:29), `logs\phase8-plan-run3.*` (11:36), `logs\phase8-plan-run4.*` (12:06), `logs\phase8-plan-run5.*` (12:21) and final `logs\phase8-plan.*` (12:35:49 on exact final files: 2.049 / 7.276 / 5.501 / 0.213 s, status 0.085 s, peak 8044 MiB / 18.01 GB, 19/19 PASS). The quiet 11:48 pass (1.712 / 5.989 / 4.459 / 0.147 s, peak 7757 MiB / 16.04 GB) was overwritten by the 12:06 run.

### 3. VRAM and RAM budgets with website + all services + one memory search

**Post-audit final run 4 (12:37–12:40, exact final files, League of Legends/Riot client and other desktop apps active): 3/4 PASS.** Mode B failed only the RAM limit (peak 19.66 GB; baseline RAM was already 18.63 GB with the game client open); its GPU check passed, and A, C and D passed. `logs\phase8-modes.txt` / `.json` = run 4; run 4 is also copied to `logs\phase8-modes-run4.*`.

| Mode (run 4) | Baseline GPU / RAM | Website delta GPU / RAM | Cycles (s) | Peak GPU | GPU margin (to mark / card free) | Peak RAM | RAM margin | Memory search | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 5943 MiB / 13.51 GB | +3 MiB drift / +0.03 GB | 0.189 / 0.056 / 0.079 | **8170 MiB** | 3080 under 11250 / 4118 free | **16.18 GB** | 3.02 GB | gpu, 5.971 s, top-1 | PASS |
| B | 11125 MiB / 18.63 GB | −6 MiB drift / +0.03 GB | 0.128 / 0.063 / 0.097 | **11187 MiB** | 63 under 11250 / 1101 free | **19.66 GB** | **−0.46 GB (over)** | cpu, 15.778 s, rerank 9339 ms, top-1 | **FAIL (RAM)** |
| C | 11657 MiB / 14.92 GB | +3 MiB drift / +0.02 GB | 0.118 / 0.068 / 0.082 | **11810 MiB** | card total mark / 478 free | **16.97 GB** | 2.23 GB | cpu, 14.007 s, rerank 8856 ms, ephemeral, top-1 | PASS |
| D | 10449 MiB / 13.86 GB | 0 MiB / +0.02 GB | 0.114 / 0.056 / 0.064 | **10657 MiB** | 593 under 11250 / 1631 free | **15.90 GB** | 3.30 GB | cpu, 12.866 s, rerank 8077 ms, top-1 | PASS |

- Run 4 details: website start 0.552–0.695 s; 0 `python.exe` in GPU compute apps in every mode (compute-app counts A 13→13, B 15→15, C 14→14, D 15→15); all 3 cycles per mode returned 200 with the expected running IDs, all three services online and the exact two-hop path; memory search top-1 in every mode. Desktop load at that time: `LeagueClient` ~1.1 GB RAM, `vgc` ~1.0 GB, `RiotClientServices` ~0.5 GB, `LeagueClientUxRender` ~0.5 GB, `Riot Client` ~0.4 GB, Discord ~0.5 GB, plus Freebuff/Brave; idle RAM 8.3–8.5 GB (vs 6.97 GB quiet) and idle GPU 696–849 MiB (vs 510 MiB quiet). CPU memory searches were slower under this load (12.9–15.8 s; rerank 8.1–9.3 s) — memory policy, not the website.

**Earlier quiet-desktop pass (11:33, before the audit hardening): 4/4 PASS** (passing output overwritten by later runs). Table numbers below are from that pass; the audit fixes changed guards, UI, timestamps and tests, not service resource use.

Setup each mode: load through llama-swap; measure baseline; start graph (8088), J-Space (8087), memory service (8084, temp DB copy) and website (8089); record GPU compute-app list; run 3 website cycles (`/api/status?fresh=1` and `/api/graph` path check); run one memory search with the website live. Whole-GPU MiB from `nvidia-smi` (includes desktop apps); RAM from Windows `GlobalMemoryStatusEx`; limit 19.2 GB.

| Mode (loaded models) | Baseline GPU / RAM | Website delta GPU / RAM | Website cycles (s) | Peak GPU | GPU margin (to mark / card free) | Peak RAM | RAM margin | Memory search | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A: `bubba-4b` + `bubba-slot` | 5747 MiB / 12.01 GB | **0 MiB / +0.03 GB** | 0.128 / 0.099 / 0.111 | **7739 MiB** | 3511 MiB under 11250 / 4549 free | **14.07 GB** | 5.13 GB | gpu, 3.35 s, top-1 | PASS |
| B: `bubba-9b` + `bubba-4b-coding` | 10685 MiB / 16.02 GB | **−1 (0) MiB / +0.02 GB** | 0.122 / 0.098 / 0.111 | **10931 MiB** | 319 MiB under 11250 / 1357 free | **18.08 GB** | 1.12 GB | cpu, 7.198 s, rerank 3608 ms, top-1 | PASS |
| C: `bubba-9b-long` | 11340 MiB / 12.70 GB | **0 MiB / +0.03 GB** | 3 cycles 200 | **11529 MiB** | card total mark / 759 free | **14.77 GB** | 4.43 GB | cpu, 8.633 s, rerank 4479 ms, ephemeral, top-1 | PASS |
| D: `bubba-4b-256k` + `bubba-slot-256k` | 10157 MiB / 11.80 GB | **0 MiB / +0.02 GB** | 0.156 / 0.087 / 0.096 | **10347 MiB** | 903 MiB under 11250 / 1941 free | **13.85 GB** | 5.35 GB | cpu, 6.892 s, rerank 3872 ms, top-1 | PASS |

- **Website cost:** in run 4, 0–+5 MiB whole-GPU drift (no CUDA process; no `python.exe` in the compute-app list) and +0.02–+0.03 GB RAM. In the quiet pass, 0–−1 MiB drift and +0.02–0.03 GB RAM. Website start 0.552–0.695 s in run 4 (0.502–0.509 s quiet).
- **Kept mode runs:** run 1 (`logs\phase8-modes-run1.*`) failed only Mode C `website_light` on a −45 MiB whole-GPU drift; run 2 (`logs\phase8-modes-run2.*`) failed only Mode D on a +81 MiB drift (desktop apps); rule changed to website RAM delta ≤0.2 GB plus the GPU compute-app list; quiet 11:33 pass 4/4 (output overwritten). **Run 3** (`logs\phase8-modes-run3.*`, 12:08, final files, `TFTClient-Win64-Shipping.exe` active): 2/4 — A PASS (9343 MiB / 17.58 GB), C PASS (12023 MiB / 18.39 GB), B FAIL (baseline 11918 MiB / 19.84 GB, peak 11947 MiB / 20.99 GB; `gpu_ok` and `ram_ok` false), D FAIL (baseline 10829 MiB / 16.31 GB, peak 11528 MiB / 18.35 GB; `gpu_ok` false after +320 MiB desktop drift); website delta +0.01–0.03 GB RAM, 0 Python GPU apps. **Run 4** (`logs\phase8-modes-run4.*` = current `logs\phase8-modes.*`, 12:37–12:40, final files, League/Riot desktop apps active): 3/4 — only B FAIL on RAM (19.66 GB; baseline 18.63 GB; GPU passed at 11187 MiB); A, C and D PASS; website delta +0.02–0.03 GB RAM, 0 Python GPU apps, cycles and memory top-1 OK in all modes. No post-audit run has re-passed 4/4 because user apps were running; user apps were not closed.
- Tightest spots (quiet pass): Mode B RAM 18.08 GB of 19.2 GB (1.12 GB left) and GPU 10931 MiB (319 MiB under the 11250 mark; 1357 MiB card free); Mode C 11529 MiB (759 MiB card free, pair unloaded after the search). In run 4, Mode B peak RAM 19.66 GB (over by 0.46 GB from desktop apps), GPU 63 MiB under mark; Mode C 478 MiB card free.
- Recall/plan peaks for comparison: final plan run 4 (12:35) **8044 MiB / 18.01 GB** (inside 19.2 GB); quiet pre-audit pass at 11:48 (log overwritten) 7757 MiB / 16.04 GB; kept quiet passes `phase8-plan-run2/3` 7836 MiB / 16.10 GB and 7839 MiB / 16.05 GB; audit runs with apps active 9357 MiB / 19.53 GB (12:06) and 9259 MiB / 19.67 GB (12:21). The website itself adds 0–0.04 GB RAM across runs.
- Evidence: `logs\phase8-backup.txt`, `logs\phase8-config-gen.txt`, `logs\phase8-logic-check.txt` / `.json`, `logs\phase8-smoke.txt` / `.json`, `logs\phase8-plan.txt` / `.json`, `logs\phase8-plan-run2.*` through `logs\phase8-plan-run5.*`, `logs\phase8-modes-run1.*` through `logs\phase8-modes-run4.*` (the quiet 4/4 pass log was overwritten), `logs\phase8-clean-stop.txt`, `logs\phase8-website-service.log`, `logs\phase8-website-requests.jsonl`; look pass: `logs\phase8-look-backup.txt`, `logs\phase8-logic-check.txt` / `.json` (14:03:35), `logs\phase8-smoke.txt` / `.json` (14:03:35–14:03:47), `logs\phase8-clean-stop.txt` (14:04:05), first look-pass copies `logs\phase8-*-first-look.*`, pre-look copies `logs\phase8-*-pre-look.*`, `logs\phase8-look-screenshots\`; details [[Phase 8 - Log]] section 9, [[Trainer Website]].

## Phase 9 measured rows (final build, Part 1)

### Setup and method

- **Date:** machine date 2026-12-19 (4B 4k/32k rows measured 2026-12-18 15:19–15:21 before the pause; resumed pass 2026-12-19 17:04 onward; Ornith 128k/256k rows measured in a second quiet-desktop session from 18:02). **Build:** llama.cpp prebuilt Windows CUDA 13.5, `1.2.0-dev (build 13435, commit 0c93da0d7)`; llama-swap v284 for router and swaps. No config edits; final `config\llama-swap.yaml` unchanged.
- **Hardware / state:** RTX 3060 12 GB (12288 MiB), 32 GB RAM (limit 19.2 GB). Quiet desktop at start (no game process); idle whole-GPU 409–574 MiB, RAM baseline about 5.0–5.9 GB (lower than Phase 2's 11+ GB because fewer desktop apps were open). The second session started clean at 18:02 with idle whole GPU 351 MiB and RAM 4.96 GB. Whole-GPU VRAM includes desktop apps.
- **Method (long-read rows):** same as Phase 2/4: direct `llama-server.exe` on 8081 (4B) or 8083 (Ornith), one model load at a time, long-read prompt near the context limit, 128 forced output tokens (`ignore_eos=true`), `cache_prompt=false`, `temperature=0`, `seed=42`, thinking off, `q8_0` KV, `-fa on`, 3 runs per point, all kept. **Rows below show all runs and the median** (the Phase 2/4 tables used the 3-run mean; Phase 9 records both median and mean). MTP flags: 4B `--spec-type draft-mtp --spec-draft-model mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0`; Ornith `--spec-type draft-mtp --spec-draft-n-max 2`.
- **Floor rule:** plan §8 sets the 50 tok/s floor at 4k and 32k. Every row with a median under 50 is marked **FAIL** in this section (the long-context floor decision in plan §10 stays open; rows below 50 are marked FAIL against the 50 mark without changing the open decision).
- **Scripts:** `scripts/phase9_bench.py`, `phase9_prompts.py`, `phase9_preflight.py`, `phase9_router_swap.py`, `phase9_moded.py`, `phase9_tables.py` (new; reuse Phase 2/3/4 helpers and methods so old evidence logs stay unchanged). Full narrative: [[Phase 9 - Log]].

### 1. Bubba 4B long-read rows (3 runs each, all kept)

| Point | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Mean tok/s | Min–max | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Draft acceptance (draft n / accepted) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| plain-4k | 4096 | q8_0 | 3058 | 128 | 77.418 | 77.680 | 78.051 | **77.680** | 77.716 | 77.418–78.051 | 3144.5 | 2.62 | 3771 | 8.60 | — | **PASS** |
| mtp-4k | 4096 | q8_0 | 3058 | 128 | 100.688 | 99.169 | 101.271 | **100.688** | 100.376 | 99.169–101.271 | 2863.1 | 2.36 | 4229 | 9.17 | 39.66% (174 / 69) | **PASS** |
| plain-32k | 32768 | q8_0 | 31689 | 128 | 59.937 | 60.328 | 59.822 | **59.937** | 60.029 | 59.822–60.328 | 2730.3 | 13.76 | 4377 | 8.65 | — | **PASS** |
| mtp-32k | 32768 | q8_0 | 31689 | 128 | 75.767 | 75.816 | 76.219 | **75.816** | 75.934 | 75.767–76.219 | 2444.8 | 14.68 | 4903 | 9.19 | 48.39% (155 / 75) | **PASS** |
| plain-128k | 131072 | q8_0 | 130015 | 128 | 31.441 | 31.510 | 31.449 | **31.449** | 31.466 | 31.441–31.510 | 1548.1 | 88.19 | 6535 | 9.67 | — | **FAIL (below 50; floor open §10)** |
| plain-256k | 262144 | q8_0 | 261085 | 128 | 19.603 | 19.539 | 20.038 | **19.603** | 19.727 | 19.539–20.038 | 1006.7 | 266.17 | 9352 | 9.86 | — | **FAIL (below 50; floor open §10)** |
| mtp-256k | 262144 | q8_0 (main + draft) | 261085 | 128 | 24.287 | 24.276 | 24.299 | **24.287** | 24.288 | 24.276–24.299 | 893.4 | 297.83 | 10251 | 9.37 | 62.88% (132 / 83) | **FAIL (below 50; floor open §10)** |

- **4B MTP at 256k vs plain:** output 24.29 vs 19.60 tok/s (+23.9%); prompt reading 893.4 vs 1006.7 tok/s (-11.3%); whole request 297.83 vs 266.17 s (**+11.9% longer**); whole GPU 10251 vs 9352 MiB (+899 MiB); RAM 9.37 vs 9.86 GB. Same trade-off as Phase 2: faster output, slower prompt reading, longer whole request for a long-read prompt. All 7 points are 3/3 HTTP 200; no crash on any 256k prompt (#21919).

Evidence: `logs/phase9-bench-4b.txt`, `logs/phase9-bench-4b.json`, `logs/bench-responses/phase9-4b-*`, server logs `logs/phase9-server-4b-*.log`.

### 2. Ornith (Bubba 9B) long-read rows (3 runs each, all kept)

| Point | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Mean tok/s | Min–max | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Draft acceptance (draft n / accepted) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| plain-4k | 4096 | q8_0 | 3058 | 128 | 50.980 | 51.126 | 51.097 | **51.097** | 51.068 | 50.980–51.126 | 1762.2 | 4.25 | 5787 | 11.25 | — | **PASS** |
| mtp-4k | 4096 | q8_0 | 3058 | 128 | 61.009 | 60.978 | 60.910 | **60.978** | 60.966 | 60.910–61.009 | 1625.5 | 3.98 | 5993 | 11.49 | 48.82% (127 / 62) | **PASS** |
| plain-32k | 32768 | q8_0 | 31689 | 128 | 41.981 | 42.320 | 42.542 | **42.320** | 42.281 | 41.981–42.542 | 1645.1 | 22.31 | 6382 | 11.50 | — | **FAIL (below 50)** |
| mtp-32k | 32768 | q8_0 | 31689 | 128 | 50.792 | 51.111 | 50.139 | **50.792** | 50.681 | 50.139–51.111 | 1500.3 | 23.70 | 6704 | 11.55 | 56.30% (119 / 67) | **PASS** |
| plain-128k | 131072 | q8_0 | 130017 | 128 | 27.194 | 27.110 | 27.062 | **27.110** | 27.122 | 27.062–27.194 | 1188.8 | 114.21 | 8376 | 10.55 | — | **FAIL (below 50; floor open §10)** |
| mtp-128k | 131072 | q8_0 | 130017 | 128 | 30.279 | 30.402 | 30.318 | **30.318** | 30.333 | 30.279–30.402 | 1055.3 | 127.54 | 9088 | 10.79 | 60.00% (115 / 69) | **FAIL (below 50; floor open §10)** |
| plain-256k | 262144 | q8_0 | 261087 | 128 | 17.941 | 18.009 | 17.998 | **17.998** | 17.983 | 17.941–18.009 | 846.5 | 315.79 | 11194 | 10.70 | — | **FAIL (below 50; floor open §10)** |
| mtp-256k | 262144 | q8_0 | 261087 | 128 | 7.993 | 7.983 | 8.251 | **7.993** | 8.076 | 7.983–8.251 | 353.6 | 754.57 | 11787 | 12.68 | 63.96% (111 / 71) | **FAIL (below 50; floor open §10)** |
- **All eight Ornith long-read points are now measured on the final build** (4k/32k measured 17:04–17:08; 128k/256k measured in the second session from 18:02; 3 runs each, all kept, all HTTP 200, server stayed alive). Prompt tokens in this table are `usage.prompt_tokens` (130017 / 261087; template count 130015 / 261085, 2 less; the 4B table shows the template count). 128k plain 27.11 and 128k MTP 30.32 tok/s; 256k plain 18.00 and **256k MTP 7.99** tok/s. All four long-context rows are below 50 and marked **FAIL** against the 50 mark; the long-context floor decision stays open (plan §10).
- **MTP vs plain at 128k:** output 30.32 vs 27.11 tok/s (+11.8%); prompt reading 1055.3 vs 1188.8 tok/s (-11.2%); whole request 127.54 vs 114.21 s (+11.7% longer); whole GPU 9088 vs 8376 MiB (+712); RAM 10.79 vs 10.55 GB (+0.24); acceptance 60.00% (115 / 69).
- **MTP vs plain at 256k (big slowdown):** output **7.99 vs 18.00 tok/s (-55.6%)**; prompt reading **353.6 vs 846.5 tok/s (-58.2%)**; whole request **754.57 vs 315.79 s (+138.9%, 2.39× longer)**; whole GPU 11787 vs 11194 MiB (+593); RAM 12.68 vs 10.70 GB (+1.98; it rises from 11.49 GB after load to 12.68 GB max across the 3 runs); acceptance 63.96% (111 / 71). On this long-read test Ornith MTP is slower than plain at 256k; record it, do not hide it. Phase 4 did not run 256k MTP.
- **256k MTP fit and peak:** loaded in 5.761 s (model 4956.24, main KV 4352.00, draft KV 1024.00 f16, RS 216.82, compute 1348.02, `h_nextn` 32.06 MiB; `n_ctx 262144`; speculative decoding context initialized). Whole-GPU max **11787 MiB** (501 MiB of 12288 MiB card free; 537 MiB over the 11250 MiB usable mark); RAM max **12.68 GB**. The server loaded, passed health and finished all 3 runs. **Fit: fits tightly on the quiet desktop, but over the 11250 mark and much slower than plain at 256k; final config `bubba-9b-long` stays plain (no tuning).** The first attempt (17:08, shell timeout at 45,079 tokens, 1093.1 tok/s) is kept as `logs/phase9-server-ornith-mtp-256k-attempt1.log`; the second session ran the point as a background job and finished it.
- **Vs Phase 4 (kept history; different desktop RAM baseline):** mean tok/s 128k plain 26.74 → 27.12 (+0.38); 128k MTP 29.93 → 30.33 (+0.40); 256k plain 18.11 → 17.98 (-0.13); 128k acceptance 60.00% both passes. GPU lower by 212–343 MiB (idle 351 MiB in the second session vs 489–495 MiB in Phase 4); RAM baselines lower (4.96 GB vs 13+ GB). 256k MTP had no Phase 4 row.
- **Ornith 32k plain re-check: FAIL** (median 42.32 tok/s, below 50; Phase 4 mean 43.31). 32k MTP passes narrowly at 50.79 (Phase 4 mean 51.56). 4k plain 51.10 and 4k MTP 60.98 pass.
- Evidence: `logs/phase9-bench-ornith.txt`, `logs/phase9-bench-ornith.json`, `logs/bench-responses/phase9-ornith-*`, server logs `logs/phase9-server-ornith-*.log`, partial output `logs/phase9-run-ornith-quick.out`, second-session console `logs/phase9-run-ornith-long.out`, first-attempt 256k MTP server log `logs/phase9-server-ornith-mtp-256k-attempt1.log`.

### 3. Prompt-type rows (short chat, code task, tool call; plain, no MTP)

Method: direct `llama-server.exe` (4B on 8081, Ornith on 8083), plain (no MTP), `q8_0` KV, `-fa on`, thinking off, 3 runs per row, all kept. Short-chat (40 prompt tokens) and code-task (55) force 128 output tokens; tool-call (307 prompt tokens, one `get_weather` tool) stops at EOS (26 tokens). Whole-GPU VRAM includes desktop apps. Log time 17:49:46–17:51:45.

**Bubba 4B — 9 rows, all PASS:**

| Workload | n_ctx | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| short-chat | 32768 | 40 | 128 | 78.291 | 78.253 | 77.715 | **78.253** | 499.8 | 1.74 | 4313 | 8.57 | **PASS** |
| code-task | 32768 | 55 | 128 | 77.677 | 77.727 | 77.325 | **77.677** | 607.6 | 1.76 | 4313 | 8.73 | **PASS** |
| tool-call | 32768 | 307 | 26 | 77.289 | 76.679 | 77.000 | **77.000** | 1900.0 | 0.50 | 4317 | 8.73 | **PASS** (3/3 valid tool calls) |
| short-chat | 131072 | 40 | 128 | 77.418 | 77.625 | 77.862 | **77.625** | 485.5 | 1.74 | 6427 | 8.67 | **PASS** |
| code-task | 131072 | 55 | 128 | 77.274 | 77.303 | 77.838 | **77.303** | 615.0 | 1.76 | 6427 | 8.83 | **PASS** |
| tool-call | 131072 | 307 | 26 | 75.492 | 78.511 | 75.060 | **75.492** | 1953.5 | 0.50 | 6431 | 8.84 | **PASS** (3/3 valid tool calls) |
| short-chat | 262144 | 40 | 128 | 77.533 | 78.179 | 77.647 | **77.647** | 474.0 | 1.75 | 9245 | 8.79 | **PASS** |
| code-task | 262144 | 55 | 128 | 77.646 | 77.983 | 78.249 | **77.983** | 541.3 | 1.76 | 9245 | 8.96 | **PASS** |
| tool-call | 262144 | 307 | 26 | 79.094 | 77.080 | 76.147 | **77.080** | 1888.6 | 0.52 | 9249 | 8.98 | **PASS** (3/3 valid tool calls) |

**Ornith (Bubba 9B) — 12 rows, all PASS:**

| Workload | n_ctx | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| short-chat | 4096 | 40 | 128 | 53.654 | 53.738 | 53.861 | **53.738** | 391.1 | 2.49 | 5655 | 10.44 | **PASS** |
| code-task | 4096 | 55 | 128 | 53.817 | 53.772 | 53.581 | **53.772** | 489.1 | 2.50 | 5655 | 10.60 | **PASS** |
| tool-call | 4096 | 307 | 26 | 52.731 | 53.320 | 53.666 | **53.320** | 1305.8 | 0.73 | 5659 | 10.61 | **PASS** (3/3 valid tool calls) |
| short-chat | 32768 | 40 | 128 | 53.719 | 54.157 | 53.780 | **53.780** | 389.3 | 2.49 | 6255 | 10.48 | **PASS** |
| code-task | 32768 | 55 | 128 | 53.720 | 53.590 | 54.000 | **53.720** | 497.7 | 2.50 | 6255 | 10.64 | **PASS** |
| tool-call | 32768 | 307 | 26 | 53.465 | 53.973 | 54.415 | **53.973** | 1300.3 | 0.73 | 6259 | 10.65 | **PASS** (3/3 valid tool calls) |
| short-chat | 131072 | 40 | 128 | 53.955 | 53.848 | 53.977 | **53.955** | 374.0 | 2.48 | 8369 | 10.58 | **PASS** |
| code-task | 131072 | 55 | 128 | 53.898 | 53.698 | 53.414 | **53.698** | 481.3 | 2.50 | 8369 | 10.75 | **PASS** |
| tool-call | 131072 | 307 | 26 | 53.125 | 52.399 | 53.502 | **53.125** | 1280.5 | 0.74 | 8373 | 10.75 | **PASS** (3/3 valid tool calls) |
| short-chat | 262144 | 40 | 128 | 53.849 | 53.377 | 53.752 | **53.752** | 391.0 | 2.49 | 11187 | 10.72 | **PASS** |
| code-task | 262144 | 55 | 128 | 53.651 | 53.903 | 53.923 | **53.903** | 482.3 | 2.50 | 11187 | 10.88 | **PASS** |
| tool-call | 262144 | 307 | 26 | 53.438 | 54.294 | 53.525 | **53.525** | 1292.2 | 0.73 | 11191 | 10.89 | **PASS** (3/3 valid tool calls) |

- **Output speed is flat across context:** 4B 77.0–78.3 tok/s at 32k–256k; Ornith 53.1–54.0 tok/s at 4k–256k. Bigger context costs VRAM, not output speed on these short prompts: 4B 4313–4317 MiB at 32k → 9245–9249 at 256k; Ornith 5655–5659 at 4k → 11187–11191 at 256k.
- **Mean and spread (min–max) per row, tok/s:** 4B 32k — short-chat 78.087 (77.715–78.291), code-task 77.576 (77.325–77.727), tool-call 76.989 (76.679–77.289); 128k — 77.635 (77.418–77.862), 77.472 (77.274–77.838), 76.354 (75.060–78.511); 256k — 77.786 (77.533–78.179), 77.959 (77.646–78.249), 77.440 (76.147–79.094). Ornith 4k — 53.751 (53.654–53.861), 53.723 (53.581–53.817), 53.239 (52.731–53.666); 32k — 53.886 (53.719–54.157), 53.770 (53.590–54.000), 53.951 (53.465–54.415); 128k — 53.926 (53.848–53.977), 53.670 (53.414–53.898), 53.009 (52.399–53.502); 256k — 53.659 (53.377–53.849), 53.825 (53.651–53.923), 53.753 (53.438–54.294). (Order: short-chat, code-task, tool-call; also in the JSON `tps_mean` / `tps_min` / `tps_max`.)
- Tool-call rows returned 3/3 valid tool calls on all 21 rows. Every row is 3/3 HTTP 200 and **PASS** against the 50 tok/s mark.
- Evidence: `logs/phase9-prompts-4b.txt` / `.json`, `logs/phase9-prompts-ornith.txt` / `.json`, responses `logs/bench-responses/phase9-prompts-*`, server logs `logs/phase9-server-prompts-*`.

### 4. Router latency, swap times, Mode D with MTP

**Router (llama-swap v284, final config):** suite fixed 10/10 + extra 4/4 PASS. Slot reply latency (ms): fixed 10 — min 62.7, median 70.7, mean 72.3, max **83.4**; all 14 — min 61.6, median 68.6, mean 70.8, max **83.4**; **0 calls over 100 ms** (decide wall time median 69.0, max 91.4 ms). **Open number re-checked:** Phase 4's 101.3 ms call did not repeat on the quiet desktop; max is 83.4 ms, under the 100 ms limit.

| Swap (whole set, ready time) | Sum (s) | Budget 30 s | Phase 4 (s) |
| --- | --- | --- | --- |
| A→B (`bubba-9b` 5.666 + `bubba-4b-coding` 3.268) | **8.934** | PASS | 10.100 |
| B→A (`bubba-4b` 4.829 + `bubba-slot` 2.317) | **7.146** | PASS | 8.185 |
| A→C (`bubba-9b-long` 5.728) | **5.728** | PASS | 5.738 |
| C→A (`bubba-4b` 4.738 + `bubba-slot` 2.285) | **7.023** | PASS | 8.123 |

- Cold loads: `bubba-4b` 4.346 s, `bubba-slot` 2.289 s. Loaded states: Mode A 5594 MiB / 9.95 GB (6694 free), Mode B 10542 MiB / 13.94 GB (1746 free), Mode C 11187 MiB / 10.59 GB (1101 free); back in A after both swaps 5594 MiB / 9.95 GB. Chats through llama-swap all HTTP 200: Mode B `42` 0.134 s and `4` 0.092 s; Mode C `4` 0.095 s; Mode A `4` 0.095–0.115 s. Unload all 0.046 s (running `[]`).
- **Mode D with MTP (loaded directly; final config stays plain):** 4B 256k + MTP head + 0.8B slot load together: 4B 4.494 s, slot 1.744 s; **whole GPU 10998 MiB** (252 MiB under the 11250 usable mark; **1290 MiB card free**), RAM 9.97 GB → **FITS**. 3 short chats at 64 forced tokens: 115.293 / 117.149 / 117.206 → **median 117.149 tok/s** (acceptance 52.78%, 72 draft / 38 accepted), peak 11008 MiB / 10.30 GB; slot chat `42` 0.09 s. This closes the open "Mode D with MTP" question: it fits on a quiet desktop, tightly; final config unchanged. Not a long-read row.
- **Glitch kept:** the first `phase9_moded.py` attempt started the slot with the kill-all helper, killed the 4B server, got HTTP None and a false fit reading of 1113 MiB. Kept as `logs/phase9-mode-d-mtp-attempt1-killall-bug.txt` / `.json`, not used; fixed script and rerun give the row above.
- Evidence: `logs/phase9-router-swap.txt` / `.json`, `logs/phase9-swap-system.log`, `logs/phase9-mode-d-mtp.txt` / `.json`, responses `logs/bench-responses/phase9-preflight-moded-*`, server logs `logs/phase9-server-preflight-moded-*.log`.

### 5. Pre-flight (final build)

All checks and evidence are in [[Llama.cpp Pre-flight]] and `logs/phase9-preflight.txt` / `.json`. Summary: 4B #24737, #20182, #20614/#20837 (8/8), tool follow-up, #20861 and #32348 realistic prompt PASS; #32348 unrelated-greeting edge case fails with thinking on (0 tool calls, 512 tokens; thinking off names New York) and is recorded as an edge case; 4B image `red` PASS; #20833 toggle PASS on 0.8B and 2B with default thinking still on (609 / 451 reasoning chars); Ornith #24737, #20182, #20837, #32348 realistic, #20861 PASS; **Ornith #32348 unrelated-greeting edge case FAILS with 0 structured tool calls; thinking off wrote an XML `function_calls` block in text** (thinking on wrote prose with 0 structured tool calls; 512 tokens, cache on and off; detector fixed in fix pass 1). #21919: **PASS** on the final build — 4B 128k plain (130,015 template prompt tokens; 130,017 in usage) and 256k plain and 256k MTP (261,085 template tokens; 261,087 in usage) each 3/3 HTTP 200, no crash, server stayed alive; the check was re-run at 17:52:16 from `logs/phase9-bench-4b.json` (128k MTP was not a Part 1 row).

## Phase 9 Part 2A memory rerun (final build)

**Date:** machine date 2026-12-20 (15:45–16:01). **Build:** llama.cpp b13435, final config (`config\memory.json`, `config\llama-swap.yaml` not edited; the generated config still equals the final file). **Hardware / state:** RTX 3060 12 GB (12288 MiB), 32 GB RAM (limit 19.2 GB). Quiet desktop at start: no game process, ports 8080–8089 free, whole GPU 280 MiB; idle snapshots at the start of the six sections read 268–269 MiB and RAM 3.72–3.85 GB. Whole-GPU VRAM includes desktop apps. **Rules kept:** GPU/CUDA only for model work; one model load / GPU job at a time; all runs kept. **Method:** each section uses a temporary copy of `memory.db` under `memory\_phase9_<tag>` (removed after); the live DB is hashed before and after and stayed `6356f90e…` (434,176 bytes, 8 facts). **Scripts:** `scripts\phase9_memory.py` (six sections), `scripts\phase9_mem_tables.py` (read-only table printer), `scripts\phase9_memory_backup.py`, `scripts\phase9_clean_stop_mem_end.py`. Full narrative: [[Phase 9 - Log]] section 11.

### 6. Recall 18/18 with J-Space and graph live (Mode A, GPU pair)

Log time 15:45:16–15:46:20. Mode A loaded through llama-swap, graph (8088) and J-Space (8087) started beside the memory service (8084) on a temp DB copy. 6 queries × 3 runs = 18 searches.

| Item | Reading |
| --- | --- |
| Loads | `bubba-4b` ready 24.085 s, `bubba-slot` 4.282 s (slow cold loads; likely cold file cache, cause not isolated); graph start 0.509 s, J-Space start 0.714 s, memory service start 0.509 s |
| Live checks | graph 3/3 cycles `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9` (0.036 / 0.038 / 0.022 s); J-Space 3/3 cycles `[200,200,200,200]`, steps=2 (0.043 / 0.034 / 0.049 s); graph check after recall HTTP 200, 0.029 s |
| Recall | **18/18 top-1**, **18/18 top-3** (every query 3/3) |
| Search wall | first search 9.881 s (embed 4.295 s and rerank 4.610 s loaded on GPU, slow cold start; likely cold file cache); warm 0.381–0.680 s, mean 0.458 s |
| Service time (18 runs) | embed 8–52 ms; rerank 65–163 ms; DB+graph 5.50–6.58 ms; candidates 8 every run |
| Policy | gpu, keep_both true, ephemeral false |
| Budget (whole GPU / RAM) | baseline Mode A 5513 MiB / 8.83 GB; peak **7512 MiB** (3738 under the 11250 mark; 4776 card free) / **10.91 GB** (8.29 GB under the 19.2 limit) |
| Live DB | unchanged |
| Result | **PASS** |

Evidence: `logs\phase9-mem-recall.txt` / `.json`, `logs\phase9-mem-swap-recall.log`, `logs\phase9-mem-recall-service.stdout.log`.

### 7. 261k prompt with the memory pair loaded (Mode D)

Log time 15:46:25–15:51:14. Mode D (`bubba-4b-256k` + `bubba-slot-256k`) through llama-swap; memory service on a temp DB copy; one memory search to load the pair; then one 261k-token long-read prompt (same builder as Part 1: 5,861 paragraphs, 261,085 template tokens, 1,096,513 chars; 128 forced output tokens, `ignore_eos=true`, `cache_prompt=false`, temperature 0, seed 42, thinking off) through the llama-swap front (8080); then a post-search.

| Item | Reading |
| --- | --- |
| Loads | `bubba-4b-256k` ready 4.301 s, `bubba-slot-256k` 2.266 s; memory service start 0.506 s |
| Mode D baseline | whole GPU 9927 MiB (free 2361), RAM 8.51 GB |
| Pre-search (loads the pair) | HTTP 200, 7.002 s, top-1 `cedar-42`; policy cpu, keep_both true, ephemeral false; embed 77 ms, rerank 3956 ms, DB+graph 5.77 ms; child startup embed 1.123 s, rerank 1.051 s (CPU); after load 10114 MiB / 10.49 GB |
| Prompt | 5,861 paragraphs, 261,085 template tokens (261,087 in usage, 0 cached), 128 output tokens, finish `length`; HTTP 200 |
| Speed / wall | wall **251.581 s**; prompt **1065.41 tok/s** (261,087 tokens in 245.06 s); output **20.72 tok/s** (llama.cpp timing: 128 output tokens, predicted_ms 6129.64) |
| Peak | whole GPU **10118 MiB** (1132 under the 11250 mark; 2170 card free); RAM **10.77 GB** (8.43 GB under the 19.2 limit) |
| Idle monitor during the prompt | at 15:48:45 (after 120 s idle) the service unloaded the CPU pair (`idle for more than 120.0s`), so the pair was not resident for the last ~130 s of the 251.6 s prompt |
| Post-search | HTTP 200, 7.038 s, top-1 `cedar-42`; pair reloaded (embed 1.035 s, rerank 1.048 s); keep_both true |
| Live DB | unchanged |
| Result | **PASS** |

- Not directly comparable with the Part 1 `plain-256k` long-read row (19.60 tok/s output, 1006.7 tok/s prompt, wall 266.17 s, GPU 9352 MiB, RAM 9.86 GB): that row was 3 runs of 4B 256k alone on a direct server; this row is one run of Mode D with the slot-256k server also loaded and the pair on CPU. The 766 MiB higher GPU peak includes the slot-256k server plus the two CPU child CUDA runtimes (186 MiB measured in the Phase 5 gate, 93 MiB per child). Record both; no hidden difference.
- Evidence: `logs\phase9-mem-long261k.txt` / `.json`, `logs\phase9-mem-swap-long261k.log`, `logs\phase9-mem-long261k-service.stdout.log`.

### 8. Larger retrieval set (120 facts)

Log time 15:51:39–15:53:28. **Size choice:** 120 facts = 10× the retrieval candidate cap (`candidate_k=12`): the 8 live DB facts + 112 new distractor facts in 8 families × 14 variants (access codes, keys, generators, ports, GPUs, sensors, meetings, stock). The distractors share the wording style of the target facts and were checked to contain no target answer token, so vector search and rerank must separate the right fact from close distractors. Temp DB copy.

| Item | Reading |
| --- | --- |
| Saves | 112/112 HTTP 200 OK; 75.25 s wall total; first save 1.904 s (GPU embed load 1.292 s, embed 37 ms); policy GPU |
| Temp DB after saves | raw 120, facts 120, chunks 120, episodes 159, entities 55, summaries 120, graph_nodes 655, graph_edges 7235, searches 39; DB 3,846,144 bytes |
| Recall | **18/18 top-1**, **18/18 top-3** (every query 3/3) |
| Search wall | first search 3.257 s (loads rerank on GPU, 1.294 s); warm 0.800–1.396 s, mean 0.962 s (query means 0.879–1.059 s; q1 mean 1.630 s includes the first run) |
| Service time (18 runs) | embed 7–95 ms; **DB+graph 91.13–97.63 ms** (about 16× the 5.5–6.6 ms at 8 facts); rerank 90–299 ms |
| Candidates | 12 (15 runs) or 22 (3 runs, all q3, where graph expansion added linked facts) |
| Budget | baseline 269 MiB / 3.76 GB; peak whole GPU **2269 MiB** / RAM **5.90 GB** |
| Live DB | unchanged |
| Result | **PASS** |

Evidence: `logs\phase9-mem-large-set.txt` / `.json`, `logs\phase9-mem-large-set-service.stdout.log`.

### 9. Memory tool chats in Mode C and Mode D

Log time Mode C 15:53:40–15:54:42; Mode D 15:56:01–15:56:33 (rerun after a script check fix; first attempt kept). Method: both modes through llama-swap; memory service on a temp DB copy; client-side tool loop with the 4 memory tools, thinking off, `cache_prompt=false`, temperature 0, seed 42, max 256 tokens per round. Session A asks the model to remember a door code; Session B (new session) asks for it. Mode C saves `coral-58` ("the lighthouse door code is coral-58."); Mode D saves `fjord-64` ("the observatory annex door code is fjord-64.").

| Item | Mode C (`bubba-9b-long`, 262k) | Mode D (`bubba-4b-256k` + `bubba-slot-256k`) |
| --- | --- | --- |
| Loads | `bubba-9b-long` ready 30.603 s (slow cold load; likely cold file cache, cause not isolated) | `bubba-4b-256k` 4.270 s, `bubba-slot-256k` 2.281 s |
| Baseline | 11106 MiB (free 1182) / 9.54 GB | 9927 MiB (free 2361) / 8.62 GB |
| Memory policy (actual, final config) | cpu, keep_both true, **ephemeral true**; pair unloaded after every memory call | cpu, keep_both true, ephemeral false; free VRAM 2361 MiB < 2400 MiB threshold, so the pair stays resident on CPU (not GPU) |
| Session A (save) | 1 `memory_save`, tool 1.832 s (embed 67.65 ms), session wall 4.53 s; reply confirms `coral-58`; pair gone after | 1 `memory_save`, tool 1.653 s (embed 79.84 ms), session wall 3.23 s; reply confirms `fjord-64`; embed stays loaded |
| Session B (search) | 1 `memory_search` "lighthouse door code", tool 8.498 s (embed 62 ms, rerank **3945 ms**, DB+graph 6.24 ms), session wall 11.86 s; top-1 `coral-58`; answer "The lighthouse door code is **coral-58**."; pair gone after | 1 `memory_search` "observatory annex door code", tool 6.338 s (embed 41 ms, rerank **4639 ms**, DB+graph 6.17 ms), session wall 8.19 s; top-1 `fjord-64`; answer "The observatory annex door code is fjord-64."; pair kept |
| Child startup | embed 1.075 s; search embed 1.085 s + rerank 1.083 s (CPU) | embed 1.033 s; rerank 1.098 s (CPU) |
| Peak | whole GPU **11299 MiB** (989 card free) / RAM **11.77 GB** | whole GPU **10118 MiB** (1132 under the 11250 mark; 2170 card free) / RAM **10.89 GB** |
| Short chat after | HTTP 200, 0.148 s, `Ready.` | HTTP 200, 0.117 s, `ready` |
| Result | **PASS** (all checks) | **PASS** (all checks; CPU pair resident as the final config policy states) |

- **Mode D policy note:** mrbubba's phrase "Mode D (256k with the GPU pair)" does not match the final config policy: Mode D leaves 2361 MiB free, under `gpu_min_free_mib` 2400, so the pair runs on CPU/RAM and stays resident (`keep_both` true). The final config was not changed; the actual policy is recorded.
- **Glitch kept (script check bug, first Mode D attempt):** the first run required "unloaded after every request" for both modes, so it reported `pass: false` although the policy and answers were correct (cpu, pair kept, `fjord-64` top-1, search 5.770 s, rerank 4039 ms, peak 10118 MiB / 10.88 GB). Kept as `logs\phase9-mem-mode-d-attempt1-policycheck-scriptbug.txt` / `.json` / `.out`. Fix: `unloaded_after_each_request` now applies only to the ephemeral mode (Mode C); Mode D checks `ephemeral_false_on_every_call`, `pair_stayed_resident` and `pair_kept_loaded_after_chats`. Rerun 15:56:01–15:56:33 gives the table row above.
- Evidence: `logs\phase9-mem-mode-c.txt` / `.json`, `logs\phase9-mem-mode-d.txt` / `.json`, `logs\phase9-mem-swap-mode-c.log`, `logs\phase9-mem-swap-mode-d.log`.

### 10. Sequential CPU branch on the full 9-fact set

Log time 15:56:45–15:59:27. Method: forced temporary config only (`gpu_min_free_mib: 999999`, `ram_limit_gb: 1.0`); the final config is unchanged. Temp DB copy with the 8 live facts + 1 save ("The test bench is on the second floor.") = 9 facts. 6 queries × 3 runs + 1 extra search ("Where is the test bench?").

| Item | Reading |
| --- | --- |
| Save | HTTP 200, 2.285 s; device cpu, keep_both false; embed CPU only (53.99 ms, child startup 0.998 s), unloaded after; GPU max 362 MiB (CUDA runtime only, no model layers) |
| Fact set | 9 facts (raw 9, chunks 9, graph_nodes 59, graph_edges 102) |
| Recall | **18/18 top-1**, **18/18 top-3**; every run device cpu, keep_both false, ephemeral false, loaded phases embed cpu then rerank cpu, unloaded after the request |
| Extra 9th fact | "Where is the test bench?" top-1 "The test bench is on the second floor." (rerank 0.9989), 7.854 s |
| Search wall | 7.207–8.754 s, mean 7.833 s (query means 7.533–8.017 s) |
| Service time (18 runs) | embed 43–125 ms; rerank **3767–4907 ms** for 9 candidates; DB+graph 6.05–7.50 ms |
| Child startup (each search) | embed 0.963–1.073 s; rerank 0.948–1.049 s (stopped between embed and rerank and after the request) |
| Budget | baseline 269 MiB / 3.85 GB; peak whole GPU **362 MiB** / RAM **4.98 GB** |
| Live DB | unchanged |
| Result | **PASS** |

- Vs Phase 5 sequential branch (1 candidate fact): rerank 416–433 ms and wall 4.17–4.56 s then; now 9 candidates, rerank 3.77–4.91 s and wall 7.21–8.75 s; child startup about 1 s each (Phase 5 about 1.0–1.1 s).
- Evidence: `logs\phase9-mem-seq-cpu.txt` / `.json`, `logs\phase9-mem-seq-cpu-service.stdout.log`.

### 11. Clean stop (Part 2A end)

**PASS at 2026-12-20 16:01:51**, and again at **16:22:56** after one audit fix tightened the helper's PASS logic (`logs\phase9-clean-stop.txt` appended blocks; earlier records kept in `logs\phase9-clean-stop-part1-end.txt` and `logs\phase9-clean-stop-part2a-pause.txt`; script `scripts\phase9_clean_stop_mem_end.py`; console `logs\phase9-clean-stop-run.out`). Both runs read 0 llama processes, 0 python jobs, ports 8080–8089 free, GPU 269 MiB, RAM 3.85 GB, live DB unchanged.

| Check | Reading |
| --- | --- |
| Processes | 0 `llama-swap.exe`, 0 `llama-server.exe`; 0 `python.exe` besides the clean-stop script; 0 processes stopped (none left) |
| Ports 8080–8089 | none listening |
| GPU / RAM | **269 MiB** whole GPU (samples 269 / 269 / 269 / 269; below the 350–430 target because the quiet desktop held less; no llama or python in the compute-app list — 9 desktop apps hold the GPU); RAM 3.85 GB |
| Data | live DB 434,176 B sha256 `6356f90e…` unchanged (8 facts); `memory\` holds only `memory.db`; no temp dirs or temp configs left |
| Config / backups | generated config equals final `config\llama-swap.yaml` (sha256 match; 7 models, 0 peers); backups 10,185 KB (slot3 2026-12-19) |
| Evidence | 6/6 section JSON files present with `pass: true`; second helper run 16:22:56 PASS with the stricter core checks |

## Phase 9 Part 2B J-Space and graph rerun (final build)

> **Follow-up fix and retest (2026-12-20):** the J-Space saved-value and workspace-reuse FAILs in sections 12 and 15 were fixed in `scripts\jspace_service.py` (tool contract + always-fresh `jspace_open`). The first fix pass (17:10:56–17:19:12) is in sections 18–22. The audit then found that the first fix pass schema example (`'36 seats', not '3 x 12'`) used the test's own numbers; the example was replaced with neutral wording (no test numbers) and the tests were rerun. Final results are in section 23 (fix2, 17:42:50–17:48:19). Sections 12–17 stay as the kept pre-fix record; their scripts and logs were not overwritten.

**Date:** machine date 2026-12-20 (16:32–16:47). **Build:** llama.cpp b13435, final config (`config\llama-swap.yaml`, `config\memory.json`, `config\graph.json`, `config\jspace.json` not edited; the generated config still equals the final file). **Hardware / state:** RTX 3060 12 GB (12288 MiB), 32 GB RAM (limit 19.2 GB). Quiet desktop at start: no game process, ports 8080–8089 free, whole GPU 270 MiB, RAM 3.88–3.91 GB. Whole-GPU VRAM includes desktop apps. **Rules kept:** GPU/CUDA only for model work; one model load / GPU job at a time; all runs kept. **Method:** J-Space tests write workspaces under `<project folder>\jspace\` (kept as evidence, 58 → 85 JSON files after all Part 2B runs); graph and memory tests use temporary copies of `graph.db` / `memory.db` under `graph\_phase9_*` and `memory\_phase9_*` (removed after); the live memory DB (`6356f90e…`, 434,176 bytes, 8 facts) and live graph DB (`03143c71…`, 40,960 bytes, 3 notes, 2 links, 21 searches) are hashed before and after and did not change. **Scripts:** `scripts\phase9_jspace.py` (`matrix`, `modes`), `scripts\phase9_graph.py` (`plan`, `pick`), `scripts\phase9_part2b_backup.py`, `scripts\phase9_clean_stop_part2b.py`. Full narrative: [[Phase 9 - Log]] section 11.

### 12. J-Space matrix in Mode A (4 variants × 3 runs, all kept)

Log time 16:32:51–16:34:48. Mode A through llama-swap (`bubba-4b` 4.317 s, `bubba-slot` 2.268 s); J-Space service on 8087 (start 0.513 s, 0 MiB GPU delta, +0.02 GB RAM); Mode A baseline 5514 MiB / 8.95 GB. Same task, system prompts, tool loop and checks as Phase 6: pick the smallest room for 24 people (Oak Room 30, Pine Room 18), calculate 3 sessions × 12 seats, save each step with `jspace_write_step`, read the workspace back, then a fresh read-back session reads the saved workspace and answers. Attach way: client-side tools over `/v1/chat/completions` through llama-swap 8080.

Direct service checks 5/5 PASS: health 200, four tools, stats 200, missing workspace 404, list 200.

| Variant | Runs pass | Write tool calls | Read-back tool calls | Model rounds (write + read-back) | Write wall s (mean) | Read-back wall s (mean) | Write `cache_n` max | Read-back `cache_n` max | Write reasoning chars | Read-back reasoning chars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| thinking off, cache off | **2/3** | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 5.97, 5.66, 5.69 (5.773) | 1.28, 1.19, 1.20 (1.223) | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| thinking off, cache on | **3/3** | 7, 7, 5 | 1, 1, 1 | 10, 10, 8 | 4.25, 4.20, 3.20 (3.883) | 0.75, 0.74, 0.73 (0.740) | 2407, 2407, 1859 | 731, 731, 731 | 0, 0, 0 | 0, 0, 0 |
| thinking on, cache off | **3/3** | 5, 5, 4 | 1, 1, 1 | 8, 8, 7 | 11.79, 9.10, 7.62 (9.503) | 2.06, 2.06, 2.40 (2.173) | 0, 0, 0 | 0, 0, 0 | 3027, 1636, 1512 | 361, 390, 604 |
| thinking on, cache on | **3/3** | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 11.48, 7.04, 6.59 (8.370) | 1.64, 1.84, 1.79 (1.757) | 1861, 1850, 1864 | 677, 676, 677 | 4230, 1647, 1597 | 365, 454, 462 |

- **11/12 runs pass; 1 FAIL kept:** `off_off` run 2 failed the check `saved_has_36`. The model saved the task lines verbatim (`Step 2: ... Calculate total seats: 3 x 12.`) and did not write the computed total `36` into the workspace; its answer and the fresh read-back answer both gave `36`. The workspace file is `jspace\ws-20261220-163308-ce8c.json`. The other 11 runs saved `36` in the workspace and passed all checks. The check is the same one Phase 6 used; it was not changed.
- All 12 write answers and all 12 read-back answers gave Oak Room and 36. Workspaces saved on the local drive (12 new files); in every run the workspace file existed and held at least 2 steps.
- **Fastest:** thinking off + cache on: 3.883 s write / 0.740 s read-back mean (Phase 6: 3.38 / 0.77). **Slowest:** thinking on + cache off: 9.503 s write / 2.173 s read-back mean (Phase 6: 11.25 / 2.35). Thinking on wrote 1512–4230 reasoning chars in the write session and 361–604 in read-back. Prompt cache on reused cache (`cache_n` 1850–2407 write, 676–677 read-back); cache off gave `cache_n` 0.
- **Budget:** peak whole GPU **5540 MiB** (5710 under the 11250 mark; 6748 card free) / peak RAM **15.41 GB** (3.79 GB under 19.2 GB). RAM rose across the 12 sequential chats from the 8.95 GB baseline to 15.41 GB (same pattern as Phase 6's 17.58 GB; cause not isolated; no limit breach). J-Space added 0 MiB VRAM and +0.02 GB at start.
- Evidence: `logs\phase9-jspace-matrix.txt` / `.json`, `logs\phase9-run-jspace-matrix.out`, `logs\phase9-jspace-matrix-service.stdout.log`, server log `logs\phase9-jspace-swap-matrix.log`.

### 13. J-Space tool chats in Modes B, C and D (3 runs each, all kept)

Log time 16:38:17–16:40:59 (valid rerun; first attempt kept, see section 16). Same task, prompts and checks as the matrix; thinking off, prompt cache off; 3 runs per mode, each with a fresh read-back session. J-Space service on 8087 started once per mode beside the loaded set.

| Mode (chat model) | Loads ready s | Baseline GPU / RAM | J-Space start delta GPU / RAM | Write wall s | Read-back wall s | Write + read-back calls | Steps saved | Peak whole GPU (margin to mark / card free) | Peak RAM | Runs pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B (`bubba-9b` + `bubba-4b-coding`; chat `bubba-4b-coding`) | 5.286 + 3.302 | 10459 MiB / 12.92 GB | 0 MiB / +0.02 GB | 11.41, 8.44, 8.20 | 1.74, 1.75, 1.78 | 7+1, 5+1, 5+1 | 4, 3, 3 | **10463 MiB** (787 / 1825) | 13.90 GB | **3/3 PASS** |
| C (`bubba-9b-long` alone; chat `bubba-9b-long`) | 5.813 | 11107 MiB / 9.60 GB | 0 MiB / +0.02 GB | 16.49, 16.80, 18.04 | 2.73, 2.85, 3.00 | 5+1, 5+1, 5+1 | 12, 15, 18 (cumulative) | **11113 MiB** (1175 free of card; mark 12288) | 10.73 GB | **3/3 PASS** |
| D (`bubba-4b-256k` + `bubba-slot-256k`; chat `bubba-4b-256k`) | 4.745 + 2.282 | 9929 MiB / 8.68 GB | 0 MiB / +0.03 GB | 11.39, 7.86, 8.20 | 1.72, 1.60, 1.71 | 7+1, 5+1, 5+1 | 4, 3, 3 | **9933 MiB** (1317 / 2355) | 9.63 GB | **3/3 PASS** |

- **9/9 runs PASS.** Every run: `jspace_open`, at least 2 `jspace_write_step` calls, saved file on the local drive held Oak and 36, `jspace_read` called, write answer and fresh read-back answer had Oak and 36, 0 errors, all tool calls HTTP 200, prompt cache off (`cache_n` 0). Direct service checks 5/5 in each mode.
- **Mode C workspace note:** Ornith chose the named workspace id `library-workshop` in all 3 runs; runs 2–3 opened the existing workspace (`created: false`) and added 3 steps each, so the file grew 12 → 15 → 18 steps (the first attempt's 9 steps were already in that file before the rerun). The answers and read-back still gave Oak Room and 36. Modes B and D used new unique workspace ids per run.
- J-Space costs 0 MiB VRAM and +0.02–0.03 GB RAM in all three modes; every mode stayed inside the GPU mark and the 19.2 GB RAM limit.
- Evidence: `logs\phase9-jspace-modes.txt` / `.json`, `logs\phase9-run-jspace-modes.out`, `logs\phase9-jspace-mode-B-service.stdout.log`, `logs\phase9-jspace-mode-C-service.stdout.log`, `logs\phase9-jspace-mode-D-service.stdout.log`, `logs\phase9-jspace-swap-modes.log`.

### 14. Graph plan test and router checks (Mode A)

Log time 16:41:50–16:42:15 (console; JSON start 16:41:47; valid rerun; first attempt kept, see section 16). Graph service on 8088 with a **fresh temporary DB** `<project folder>\graph\_phase9_plan\graph.db` (removed after; the live graph DB was not touched). Mode A through llama-swap: `bubba-4b` 4.316 s, `bubba-slot` 2.293 s; baseline 5515 MiB / 8.95 GB; graph start 1.024 s, delta 0 MiB GPU / +0.02 GB RAM.

| Item | Reading |
| --- | --- |
| Tools and notes | 4 tools; 3 notes added (0.020, 0.040, 0.033 s): Orchid Room, Hidden store, Cabinet 9; 2 links added (`created: true`, 0.032 s each): `Orchid Room -[keeps]-> Hidden store`, `Hidden store -[located_in]-> Cabinet 9` |
| Direct Graph RAG check | `hops=1`: notes Orchid Room, Hidden store (no Cabinet 9); `hops=2`: adds Cabinet 9; `best_path` = `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9` (exact match) |
| Router checks with the real slot model | **20/20 PASS** (see below) |
| Two-hop chat through real `bubba-4b` (client-side graph tools, 3 runs) | **3/3 PASS**; 1 `graph_search` call per run; 2 rounds; wall 2.03 / 1.99 / 1.99 s; answers gave Cabinet 9 on the west wall and the full linked path; peaks 5531 MiB / 9.55 GB |
| Data on the local drive | **PASS**: temp DB `<project folder>\graph\_phase9_plan\graph.db`; after model runs 3 notes, 2 links, 5 searches, 214,056 bytes; removed after the test |
| Live DBs | unchanged: memory `6356f90e…` 434,176 bytes; graph `03143c71…` 40,960 bytes (3 notes, 2 links, 21 searches) |

Router checks (decisions in `logs\phase9-graph-router.json` and appended to `logs\router-decisions.jsonl`, 138 lines after Part 2B):

| Check | Real slot label | Rule | Address | Result |
| --- | --- | --- | --- | --- |
| r03 (memory fixed prompt, `flags.memory_tool`) | chat | 3 | `http://127.0.0.1:8084` | PASS; all three service objects present (memory 8084, J-Space 8087, graph 8088) |
| p6-jspace (`flags.jspace_tool`, text "Open a J-Space workspace and save the first step.") | chat | 3 | `http://127.0.0.1:8087` | PASS |
| p7-graph (`flags.graph_tool`, Orchid Room graph text) | long_output | 3 (server rule wins) | `http://127.0.0.1:8088` | PASS; Mode A targets `[bubba-4b, bubba-slot]` |
| Precedence memory + graph, no-model and real slot | not_called / hard_reasoning | 3 | `http://127.0.0.1:8084` | PASS both; reason has "memory wins" |
| Precedence J-Space + graph, no-model and real slot | not_called / light_code | 3 | `http://127.0.0.1:8087` | PASS both; reason has "J-Space wins" |
| Precedence all three, no-model and real slot | not_called / long_output | 3 | `http://127.0.0.1:8084` | PASS both; reason has "memory wins" |

- **Tool precedence holds on the final build and config: memory > J-Space > graph**, with the deterministic rule alone and with the real slot model loaded.
- Evidence: `logs\phase9-graph-plan.txt` / `.json`, `logs\phase9-graph-router.json`, `logs\phase9-run-graph-plan.out`, `logs\phase9-graph-plan-service.stdout.log`, `logs\phase9-graph-plan-requests.jsonl`, `logs\phase9-graph-swap-plan.log`.

### 15. Model-driven tool pick with all 12 tools (Mode A)

Log time 16:44:17–16:45:19 (valid rerun; first attempt kept, see section 16). Mode A through llama-swap (`bubba-4b` 4.270 s, `bubba-slot` 2.282 s; baseline 5515 MiB / 8.96 GB); graph service on 8088 with a temp **copy** of the live graph DB, J-Space on 8087 (real config), memory on 8084 with a temp **copy** of `memory.db` (all temp copies removed after). Services start 0.506 / 0.522 / 0.511 s. All 12 tools from the three services are attached at once (graph 4, J-Space 4, memory 4; no name collision); a neutral system prompt tells the model only to pick the right tool. The model itself chooses the service and the tool.

| Task | Tools chosen (3 runs) | Rounds | Wall s | Strict pass | Reading |
| --- | --- | --- | --- | --- | --- |
| Graph: "Where is the collection that the Orchid Room keeps? Look it up in the knowledge graph with linked notes and show the linked path." | `graph_search` only, 3/3; first call always graph | 2 | 2.69, 2.37, 2.53 | **3/3 PASS** | Picked the graph service over memory `graph_lookup`; answer gave Cabinet 9 on the west wall and the linked facts |
| J-Space: "Plan a small library workshop and save your numbered steps in a new workspace for this request ... Save each step, then read the workspace back ..." | `jspace_open`, 3 × `jspace_write_step`, `jspace_read` only, 3/3; first call always J-Space | 6 | 7.19, 7.56, 7.91 | **0/3 FAIL (saved-value check)**; tool pick 3/3 PASS | Picked J-Space 3/3 and ran the full tool flow; answer had Oak Room / 36 3/3. **FAIL:** the workspace saved the task wording verbatim (`Step 2: ... Calculate total seats: 3 x 12.`) with no computed `36` (`saved_has_36` false 3/3). The model also reused the named workspace `library_workshop_plan` on all 3 runs despite the "new workspace" line (steps 3 → 6 → 9) |
| Memory: "What is the launch code? Search long-term memory and answer in one short sentence." | `memory_search` only, 3/3; first call always memory | 2 | 5.69, 2.97, 2.78 | **3/3 PASS** | Picked the memory service; top-1 and answer `The launch code is cedar-42.` 3/3; pair loaded on GPU in Mode A (first search 5.69 s) |

- **Budget:** peak whole GPU **7525 MiB** (3725 under the 11250 mark; 4763 card free) / peak RAM **12.12 GB** (7.08 GB under 19.2 GB). Memory pair loaded on GPU as the Mode A policy states.
- **Attempt history (kept):** attempt 1 used the task text "save your numbered steps in a workspace" without the new-workspace line. Graph 3/3 and memory 3/3 passed; J-Space run 1 created `library_workshop` and saved 3 steps with `36`, then runs 2–3 opened the same workspace (`created: false`), skipped new writes and read the existing steps (tool pick 3/3, strict pass 1/3). Kept as `logs\phase9-graph-pick-attempt1-workspacereuse.*` and `logs\phase9-run-graph-pick-attempt1-workspacereuse.out`. The rerun added the "new workspace for this request" line; the model still reused a fixed name (`library_workshop_plan`) and this time wrote the raw task text instead of the computed total. Both attempts are reported; no further pre-fix rerun was made (no tuning to pass). The later service fix and retest are in sections 18–23.
- Evidence: `logs\phase9-graph-pick.txt` / `.json`, `logs\phase9-run-graph-pick.out`, `logs\phase9-graph-pick-graph.stdout.log`, `logs\phase9-graph-pick-jspace.stdout.log`, `logs\phase9-graph-pick-memory.stdout.log`, `logs\phase9-graph-swap-pick.log`, workspaces `jspace\library_workshop*.json`.

### 16. Failures and glitches kept (Part 2B)

| Item | What happened | Status / file |
| --- | --- | --- |
| J-Space matrix `off_off` run 2 FAIL | Workspace saved the task wording, no computed `36`; answer and read-back still 36. Real model result; check kept as in Phase 6 | **FAIL kept** (pre-fix); fixed and retested PASS in sections 18–22; `logs\phase9-jspace-matrix.*` |
| J-Space pick saved-value check 0/3 FAIL | Under 12 attached tools the model picks J-Space and writes 3 steps 3/3, but saves the raw task lines without `36` and reuses workspace id `library_workshop_plan` 3 times | **FAIL kept** (pre-fix); fixed and retested PASS in sections 18–22; `logs\phase9-graph-pick.*` |
| Script bug, `modes` attempt 1 | `KeyError: 'idle'` in my budget block (`mres["idle"]` instead of `res["idle"]`). All 9 chats had passed; the budget/summary block did not finish | Kept as `logs\phase9-jspace-modes-attempt1-keyerror.txt` / `.json` / `.out`; fixed; rerun valid (9/9 PASS) |
| Script bug, `plan` attempt 1 | r03 router call exit 1: script passed tag `p9-r03`, which is not in `config/router-fixed-prompts.json` (tag `r03` is the one that file has). 16/20 router checks; everything else passed | Kept as `logs\phase9-graph-plan-attempt1-tagbug.txt` / `.json`, `logs\phase9-graph-router-attempt1-tagbug.json`, `logs\phase9-run-graph-plan-attempt1-tagbug.out`; fixed tag; rerun 20/20 |
| Pick attempt 1 workspace reuse | J-Space runs 2–3 opened the workspace created by run 1 and skipped new writes (tool pick 3/3; strict pass 1/3) | Kept as `logs\phase9-graph-pick-attempt1-workspacereuse.txt` / `.json` / `.out`; prompt changed for independent runs; rerun kept as pre-fix record (section 15); fixed at the service level and retested in sections 18–22 |
| RAM growth in matrix | RAM rose from 8.95 GB baseline to 15.41 GB over 12 sequential tool chats (limit 19.2 GB; still 3.79 GB margin). Phase 6 saw 17.58 GB; cause not isolated | Recorded; watch in long sessions; restarting the model process clears it |

### 17. Clean stop (Part 2B end)

**PASS at 2026-12-20 16:47:20**, and **PASS again at 17:05:18** after the one audit fix pass (same readings: 0 llama processes, 0 python jobs, ports 8080–8089 free, GPU 270 MiB samples, RAM 3.88 GB, live memory and graph DBs unchanged, graph folder only `graph.db`, J-Space 85 JSON / 59,123 bytes, 4/4 evidence files parsed, backups 10,781 KB). Both blocks are appended to `logs\phase9-clean-stop.txt`; earlier records kept in `logs\phase9-clean-stop-part2b-start.txt`, `logs\phase9-clean-stop-part1-end.txt` and `logs\phase9-clean-stop-part2a-pause.txt`; script `scripts\phase9_clean_stop_part2b.py`; console `logs\phase9-clean-stop-run.out`.

| Check | Reading |
| --- | --- |
| Processes | 0 `llama-swap.exe`, 0 `llama-server.exe`; 0 `python.exe` besides the clean-stop script; 0 processes stopped (none left) |
| Ports 8080–8089 | none listening |
| GPU / RAM | **270 MiB** whole GPU (samples 270 / 270 / 270 / 270; below the 350–430 target because the quiet desktop held less; no llama or python in the compute-app list — 9 desktop apps hold the GPU); RAM 3.91 GB |
| Live data | memory DB 434,176 B sha256 `6356f90e…` unchanged (8 facts); graph DB 40,960 B sha256 `03143c71…` unchanged (3 notes, 2 links, 21 searches), `graph\` holds only `graph.db` (empty SQLite sidecars removed); `memory\` holds only `memory.db`; J-Space 85 JSON files, 59,123 bytes, no stray files; website 4 files, 85,611 bytes |
| Temp / config / backups | no temp dirs or temp configs left; generated config equals final `config\llama-swap.yaml` (7 models, 0 peers; sha256 match); backups 10,781 KB (slot4 2026-12-20) |
| Evidence | 4/4 JSON files present and parsed: `jspace-matrix` (11/12 runs), `jspace-modes` (9/9), `graph-plan` (3/3 + 20/20 router), `graph-pick` (graph 3/3, memory 3/3, J-Space tool pick 3/3, saved-value 0/3) |

## Phase 9 Part 2B J-Space fix retest (final build)

**Date:** machine date 2026-12-20, 17:10:56–17:19:12. **Build:** llama.cpp b13435, final config unchanged (`config\llama-swap.yaml` generated config still equals final; `config\jspace.json` not edited). **Hardware / state:** RTX 3060 12 GB (12288 MiB), 32 GB RAM (limit 19.2 GB); quiet desktop, no game process, ports 8080–8089 free, idle whole GPU 270 MiB, RAM 3.88–3.91 GB. **Rules kept:** GPU/CUDA only, one model load at a time, all files in the folders from config/paths.json, all attempts kept.

**Why:** Part 2B sections 12 and 15 failed the saved-value check and reused workspace names. **Root cause:** (1) a code/API defect — `jspace_open` offered an optional `workspace` name and the server reopened an existing workspace file; (2) model behavior made easy by an incomplete tool contract — `jspace_write_step` only said "step or scratch note" and never said to save the computed result, so the model copied task wording (`3 x 12`) in `off_off` run 2 and all 3 pick runs while its answer gave 36. `config\jspace.json` has no prompt wording (settings and tool names only); tool descriptions live in `scripts\jspace_service.py`. **Fix:** model-facing `jspace_open` schema has only `task`; the server always creates a new workspace and never reopens (a direct HTTP `workspace` is only a label for a new workspace; if the label exists, a fresh unique id is returned; response has `created: true`, `fresh_workspace: true`); `jspace_write_step` description and `text` field require the computed result/value, not task wording or instruction text. Task prompt, `saved_has_36` check and config unchanged. **Scripts:** `scripts\jspace_service.py` (fixed), `scripts\phase9_jspace.py` / `scripts\phase9_graph.py` (`--prefix`, fresh-workspace checks), new `scripts\phase9_jspace_fix_check.py` and `scripts\phase9_clean_stop_jspace_fix.py`. Full narrative: [[Phase 9 - Log]] sections 11.12–11.17.

### 18. Direct service check (first fix pass, kept history)

> **Kept history note:** after this first fix pass (17:10–17:19), the audit found that the `jspace_write_step` description used the test's own numbers as its example (`'36 seats', not '3 x 12'`), which could let a run echo test values. The example was replaced with neutral wording and all tests were rerun; final results are in section 23. Sections 18–22 stay as kept history.

Log time 17:10:56–17:10:57 (`scripts\phase9_jspace_fix_check.py`, temporary data folder and temporary config, both removed after). **11/11 PASS**: `health_200`, `tools_four`, `open_schema_has_no_workspace_param`, `open_desc_says_fresh_workspace`, `write_desc_says_computed_result`, `first_open_created`, `second_open_fresh_id`, `third_open_distinct`, `write_read_ok`, `list_count_3`, `shutdown_ok`.

| Check | Reading |
| --- | --- |
| Health and tools | HTTP 200 (start 0.521 s); 4 tools: `jspace_open`, `jspace_write_step`, `jspace_read`, `jspace_list` |
| Model-facing schemas | `jspace_open` parameters `['task']` only; open description says each call makes a fresh workspace; write description says save the computed result, not task wording or instruction text |
| Three opens | Open 1 with HTTP label `same-label-check` → workspace `same-label-check`, `created: true`, `fresh_workspace: true`; open 2 with the same label → fresh `ws-20261220-171057-9bc5`, `created: true`, `fresh_workspace: true`, `requested_workspace_existed: true`; open 3 without a label → fresh `ws-20261220-171057-e402`; 3 distinct workspaces, no reopen |
| Write / read / list | Wrote `36 seats` to `ws-20261220-171057-9bc5`; read gave `step_count: 1`, step text `36 seats`; list count 3 |
| Shutdown and cleanup | Shutdown HTTP 200, exit 0; temp folder `jspace\_phase9_fixcheck` removed; temp config removed |

Evidence: `logs\phase9-jspace-fix-service-check.txt` / `.json`.

### 19. J-Space matrix retest in Mode A (4 variants × 3 runs, all kept)

Log time 17:12:15–17:13:57. Mode A through llama-swap (`bubba-4b` 4.3 s, `bubba-slot` 2.268 s); J-Space service start 0.517 s (0 MiB GPU delta, +0.02 GB RAM); Mode A baseline 5515 MiB / 8.96 GB. Same task, system prompts, tool loop and checks as Phase 6; client-side tools over `/v1/chat/completions` through llama-swap 8080. Direct service checks **7/7 PASS** once at section start (health 200; four tools; stats 200; missing workspace 404; list 200; open schema has no workspace param; write contract mentions result).

| Variant | Runs pass | Write tool calls | Read-back tool calls | Model rounds (write + read-back) | Write wall s (mean) | Read-back wall s (mean) | Write `cache_n` max | Read-back `cache_n` max | Write reasoning chars | Read-back reasoning chars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| thinking off, cache off | **3/3** | 5, 4, 4 | 1, 1, 1 | 8, 7, 7 | 5.77, 4.35, 4.38 (4.833) | 1.25, 1.21, 1.23 (1.230) | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| thinking off, cache on | **3/3** | 4, 4, 4 | 1, 1, 1 | 7, 7, 7 | 2.31, 2.35, 2.32 (2.327) | 0.75, 0.75, 0.75 (0.750) | 1610, 1610, 1610 | 799, 799, 799 | 0, 0, 0 | 0, 0, 0 |
| thinking on, cache off | **3/3** | 4, 4, 5 | 1, 1, 1 | 7, 7, 8 | 7.70, 7.84, 9.27 (8.270) | 2.08, 2.10, 2.08 (2.087) | 0, 0, 0 | 0, 0, 0 | 1589, 1564, 1648 | 396, 389, 368 |
| thinking on, cache on | **3/3** | 4, 4, 5 | 1, 1, 1 | 7, 7, 8 | 5.77, 6.35, 6.91 (6.343) | 1.63, 1.61, 1.56 (1.600) | 1694, 1710, 1908 | 744, 745, 744 | 1575, 1813, 1849 | 388, 400, 368 |

- **12/12 PASS, 12 unique fresh workspaces.** Every run opened a new workspace id (`ws-20261220-1712*` and `ws-20261220-1713*`), saved steps that include the computed `36`, and passed all checks; all 12 read-back sessions gave Oak Room and 36. Example saved steps: `Step 2: Total seats = 3 x 12 = 36 seats.` and `Step 3: Final room: Oak Room; Total seats: 36.`
- **Budget:** peak whole GPU **5529 MiB** (5721 under the 11250 mark; 6759 card free) / peak RAM **14.38 GB** (4.82 GB under 19.2 GB); RAM rose from the 8.96 GB baseline over the 12 sequential chats as in section 12 (cause not isolated). J-Space workspace files 88 → 100 (+12; 60,896 → 68,171 bytes). Live DBs unchanged; temp service stopped.
- **Note on comparison:** the fix changed the tool contract, so tool-call and round counts differ from section 12 (for example `off_on` made 4 write tool calls here vs 7, 7, 5 before); wall times are not a controlled speed comparison. All 12 runs passed the same `saved_has_36` and read-back checks.
- Evidence: `logs\phase9-jspace-matrix-fix.txt` / `.json`, `logs\phase9-run-jspace-matrix-fix.out`, `logs\phase9-jspace-matrix-fix-service.stdout.log`, `logs\phase9-jspace-matrix-fix-swap.log`.

### 20. J-Space tool chats in Modes B, C and D retest

Log time 17:14:11–17:16:28. Thinking off, prompt cache off, 3 runs per mode, each with a fresh read-back session; direct service checks **7/7** in each mode. All 9 workspaces are fresh and unique.

| Mode (chat model) | Loads ready s | Baseline GPU / RAM | J-Space start delta GPU / RAM | Write wall s | Read-back wall s | Tool calls write + read-back | Steps saved | Peak whole GPU (margin / card free) | Peak RAM | Runs pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B (`bubba-9b` + `bubba-4b-coding`; chat `bubba-4b-coding`) | 5.32 + 3.269 | 10459 MiB / 12.94 GB | 0 MiB / +0.02 GB | 7.83, 5.80, 5.82 | 1.67, 1.60, 1.65 | 5+1, 4+1, 4+1 | 3, 2, 2 | **10463 MiB** (787 / 1825) | 13.89 GB | **3/3 PASS** |
| C (`bubba-9b-long` alone) | 5.827 | 11108 MiB / 9.62 GB | 0 MiB / +0.02 GB | 13.83, 13.75, 13.86 | 2.60, 2.58, 2.58 | 5+1, 5+1, 5+1 | 3, 3, 3 | **11116 MiB** (1172 free of card; mark 12288) | 10.57 GB | **3/3 PASS** |
| D (`bubba-4b-256k` + `bubba-slot-256k`; chat `bubba-4b-256k`) | 4.777 + 2.284 | 9929 MiB / 8.69 GB | 0 MiB / +0.02 GB | 5.86, 5.92, 5.82 | 2.57, 1.62, 1.66 | 4+1, 4+1, 4+1 | 2, 2, 2 | **9933 MiB** (1317 / 2355) | 9.61 GB | **3/3 PASS** |

- **9/9 PASS, 9 unique fresh workspaces.** Mode C now used fresh ids `ws-20261220-171500-1e6f`, `ws-20261220-171517-ba01` and `ws-20261220-171533-5b33` (no `library-workshop`, no named workspace reuse); Modes B and D also used fresh ids. Every run's saved steps include the computed 36 and fresh read-back answers gave Oak Room and 36.
- **Budget:** peaks B 10463 MiB / 13.89 GB, C 11116 MiB / 10.57 GB, D 9933 MiB / 9.61 GB; J-Space service delta 0 MiB GPU / +0.02 GB RAM; workspace files 100 → 109 (+9; 68,171 → 73,585 bytes); live DBs unchanged.
- Evidence: `logs\phase9-jspace-modes-fix.txt` / `.json`, `logs\phase9-run-jspace-modes-fix.out`, `logs\phase9-jspace-modes-fix-mode-B-service.stdout.log`, `logs\phase9-jspace-modes-fix-mode-C-service.stdout.log`, `logs\phase9-jspace-modes-fix-mode-D-service.stdout.log`, `logs\phase9-jspace-modes-fix-swap.log`.

### 21. Model-driven tool pick retest with all 12 tools (Mode A)

Log time 17:11:04–17:12:09 (console 17:11:07–17:12:09). Mode A through llama-swap (`bubba-4b` 4.269 s, `bubba-slot` 2.259 s; baseline 5515 MiB / 8.97 GB); graph service on 8088 with a temp copy of the live graph DB, J-Space on 8087 with the real config, memory on 8084 with a temp copy of `memory.db` (temp copies removed after). Services start 0.521 / 0.522 / 0.52 s. All 12 tools are attached at once (graph 4, J-Space 4, memory 4; no name collision); a neutral system prompt tells the model only to pick the right tool. The model chooses the service and the tool.

| Task | Tools chosen (3 runs) | Rounds | Wall s | Strict pass | Reading |
| --- | --- | --- | --- | --- | --- |
| Graph: "Where is the collection that the Orchid Room keeps? Look it up in the knowledge graph with linked notes and show the linked path." | `graph_get` only, 3/3; first call always graph | 2 | 2.37, 2.25, 2.25 | **3/3 PASS** | Picked the graph service; answer gave Cabinet 9 on the west wall and the linked facts 3/3 |
| J-Space: "Plan a small library workshop and save your numbered steps in a new workspace for this request ... Save each step, then read the workspace back ..." | `jspace_open`, 3 × `jspace_write_step`, `jspace_read` only, 3/3; first call always J-Space | 6 | 7.64, 7.62, 7.68 | **3/3 PASS** (tool pick, saved value, fresh workspace) | Picked J-Space 3/3; saved steps include the computed 36 and read-back worked (e.g. `Step 2: Total seats = 3 x 12 = 36 seats`, `Step 3: Final room: Oak Room; Total seats: 36`); answers gave Oak Room / 36 3/3; fresh unique workspaces `ws-20261220-171126-f0a4`, `ws-20261220-171133-72e2`, `ws-20261220-171141-7185` |
| Memory: "What is the launch code? Search long-term memory and answer in one short sentence." | `memory_search` only, 3/3; first call always memory | 2 | 5.65, 2.85, 2.94 | **3/3 PASS** | Picked the memory service; answers gave `The launch code is cedar-42.` 3/3; pair loaded on GPU in Mode A (first search 5.65 s) |

- **Budget:** peak whole GPU **7526 MiB** (3724 under the 11250 mark; 4762 card free) / peak RAM **11.84 GB** (7.36 GB under 19.2 GB); baseline 5515 MiB / 8.97 GB. Memory pair loaded on GPU as the Mode A policy states.
- **Data:** J-Space workspace files 85 → 88 (+3; 59,123 → 60,896 bytes); live memory DB and live graph DB unchanged; temp copies removed; temp DB counts not kept in the live store.
- **No failed retest attempt:** unlike pre-fix attempt 1 and rerun (section 16), the retest passed first try. Pre-fix pick saved-value failure and attempt-1 workspace reuse logs stay untouched.
- Evidence: `logs\phase9-graph-pick-fix.txt` / `.json`, `logs\phase9-run-graph-pick-fix.out`, `logs\phase9-graph-pick-fix-graph.stdout.log`, `logs\phase9-graph-pick-fix-jspace.stdout.log`, `logs\phase9-graph-pick-fix-memory.stdout.log`, `logs\phase9-graph-pick-fix-swap.log`, workspaces `jspace\ws-20261220-1711*.json`.

### 22. Failures, kept history and clean stop (fix pass)

- **Pre-fix failures kept unchanged:** matrix `off_off` run 2 (`logs\phase9-jspace-matrix.*`), pick rerun saved-value 0/3 and workspace reuse (`logs\phase9-graph-pick.*`), pick attempt 1 workspace reuse (`logs\phase9-graph-pick-attempt1-workspacereuse.*`), modes attempt 1 script bug (`logs\phase9-jspace-modes-attempt1-keyerror.*`), plan attempt 1 tag bug (`logs\phase9-graph-plan-attempt1-tagbug.*`). No retest run failed.
- **One clean-stop helper bug kept:** the first clean-stop check at 17:18:39 reported FAIL only because my new parser required a `summary` key in the service-check JSON (that file has `checks` and `pass`); all machine checks passed. Kept as `logs\phase9-clean-stop-jspace-fix-attempt1-parserbug.out` and in `logs\phase9-clean-stop.txt`; fixed and rerun PASS at 17:19:12.
- **Clean stop PASS at 2026-12-20 17:19:12** (`scripts\phase9_clean_stop_jspace_fix.py`; console `logs\phase9-clean-stop-jspace-fix.out`): 0 `llama-server.exe` / `llama-swap.exe`, 0 other `python.exe`, no ports 8080–8089 listening, GPU 270 MiB (samples 270 / 270 / 270 / 270; start baseline 270), RAM 3.88 GB, live memory DB unchanged (434,176 B sha256 `6356f90e…`, 8 facts; `memory\` holds only `memory.db`), live graph DB unchanged (40,960 B sha256 `03143c71…`, 3 notes / 2 links / 21 searches; `graph\` holds only `graph.db`), J-Space 109 JSON / 73,585 B no stray entries, website 4 files / 85,611 B, 4/4 fix evidence files parsed and pass, 3/3 run logs exit 0, all kept history present, temp dirs/configs removed, generated config equals final, backup slot5 2026-12-20 (backups 11,401 KB at 17:19:12).

### 23. Audit fix and final retest (fix2, 2026-12-20 17:42:50–17:48:19; clean stop 18:15:19)

**Audit finding:** the first fix pass schema example (`'36 seats', not '3 x 12'`) used the test's own numbers, and `saved_has_36` checks only that `36` appears in saved steps. The first retest therefore could not cleanly show that the model computed and saved a result instead of echoing the example. **Fix:** `scripts\jspace_service.py` `jspace_write_step` description now says: "For a calculation, do the math and write the final numeric result, not the expression or instruction text." No test numbers or task words remain in the model-facing schema (verified by direct check). The task prompt, `saved_has_36` check and final config were not changed. First fix pass logs are kept.

**Direct service check (fix2):** `scripts\phase9_jspace_fix_check.py --prefix phase9-jspace-fix2`, 17:42:50, **12/12 PASS**: the 11 earlier checks plus `schema_has_no_test_values` (no `36`, `3 x 12`, `3x12` or `seat` in the open/write schemas). Evidence: `logs\phase9-jspace-fix2-service-check.txt` / `.json`.

**Model-driven tool pick retest (all 12 tools, Mode A):** log time 17:43:08–17:44:15. Mode A through llama-swap (`bubba-4b` 4.318 s, `bubba-slot` 2.284 s; baseline 5516 MiB / 8.95 GB); graph on 8088 (temp copy of live graph DB), J-Space on 8087 (real config), memory on 8084 (temp copy of `memory.db`); services start 0.508 / 0.524 / 0.51 s; all 12 tools unique; temp copies removed after.

| Task | Tools chosen (3 runs) | Rounds | Wall s | Strict pass | Reading |
| --- | --- | --- | --- | --- | --- |
| Graph | `graph_search` only, 3/3; first call always graph | 2 | 2.54, 2.40, 2.40 | **3/3 PASS** | Picked graph; answer gave Cabinet 9 on the west wall and the linked facts 3/3. This time the model chose `graph_search` (first fix pass chose `graph_get`); the check accepts either |
| J-Space | `jspace_open`, 3 × `jspace_write_step`, `jspace_read` only, 3/3; first call always J-Space | 6 | 7.62, 7.58, 7.60 | **3/3 PASS** (tool pick, saved value, fresh workspace) | Picked J-Space 3/3; saved steps include 36 (e.g. `Step 2: Total seats = 3 x 12 = 36`, `Step 3: Final room: Oak Room; Total seats: 36`); answers Oak Room / 36 3/3; fresh unique ids `ws-20261220-174331-0cde`, `ws-20261220-174338-d1aa`, `ws-20261220-174346-4d04` |
| Memory | `memory_search` only, 3/3; first call always memory | 2 | 5.71, 3.63, 3.67 | **3/3 PASS** | Picked memory; answers `The launch code is cedar-42.` 3/3; pair loaded on GPU in Mode A (first search 5.71 s) |

- **Budget:** peak whole GPU **7526 MiB** (3724 under the 11250 mark; 4762 card free) / peak RAM **11.86 GB** (7.34 GB under 19.2 GB). J-Space workspace files 109 / 73,585 bytes → 112 / 75,334 bytes (+3); live memory and graph DBs unchanged; temp copies removed.
- **No failed fix2 run.** Evidence: `logs\phase9-graph-pick-fix2.txt` / `.json`, `logs\phase9-run-graph-pick-fix2.out` (wrapper exit 0 in `logs\phase9-run-fix2-all.out`), `logs\phase9-graph-pick-fix2-graph.stdout.log`, `logs\phase9-graph-pick-fix2-jspace.stdout.log`, `logs\phase9-graph-pick-fix2-memory.stdout.log`, `logs\phase9-graph-pick-fix2-swap.log`.

**J-Space matrix retest (fix2):** log time 17:44:15–17:46:02. Mode A loads 4.303 / 2.267 s; J-Space service start 0.519 s (0 MiB GPU delta, +0.02 GB RAM); Mode A baseline 5516 MiB / 8.96 GB. Same task, prompts, tool loop and checks as Phase 6; client-side tools through llama-swap 8080. Direct service checks **7/7 PASS once at section start**. **12/12 PASS, 12 unique fresh workspaces** (`ws-20261220-1744*` and `ws-20261220-1745*`); every run saved steps that include the computed 36; all 12 read-back sessions gave Oak Room and 36.

| Variant | Runs pass | Write tool calls | Read-back tool calls | Model rounds (write + read-back) | Write wall s (mean) | Read-back wall s (mean) | Write `cache_n` max | Read-back `cache_n` max | Write reasoning chars | Read-back reasoning chars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| thinking off, cache off | **3/3** | 5, 4, 5 | 1, 1, 1 | 8, 7, 8 | 5.70, 4.40, 5.60 (5.233) | 1.25, 1.25, 1.25 (1.250) | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| thinking off, cache on | **3/3** | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 2.96, 2.94, 2.87 (2.923) | 0.74, 0.74, 0.74 (0.740) | 1855, 1855, 1855 | 792, 792, 792 | 0, 0, 0 | 0, 0, 0 |
| thinking on, cache off | **3/3** | 5, 4, 4 | 1, 1, 1 | 8, 7, 7 | 9.34, 9.12, 7.59 (8.683) | 2.02, 2.14, 2.09 (2.083) | 0, 0, 0 | 0, 0, 0 | 1744, 2095, 1376 | 371, 414, 397 |
| thinking on, cache on | **3/3** | 5, 5, 4 | 1, 1, 1 | 8, 8, 7 | 6.25, 6.79, 5.62 (6.220) | 1.52, 1.54, 1.62 (1.560) | 1927, 1899, 1717 | 737, 737, 738 | 1485, 1691, 1383 | 352, 368, 402 |

- **Budget:** peak whole GPU **5530 MiB** (5720 under the 11250 mark; 6758 card free) / peak RAM **14.82 GB** (4.38 GB under 19.2 GB; RAM rose from the 8.96 GB baseline over the 12 sequential chats, cause not isolated). J-Space workspace files 112 / 75,334 bytes → 124 / 83,396 bytes (+12); live DBs unchanged.
- **Comparison note:** tool-call and round counts differ across variants; wall times are not a controlled speed comparison. All 12 runs passed the same `saved_has_36` and read-back checks. Evidence: `logs\phase9-jspace-matrix-fix2.txt` / `.json`, `logs\phase9-run-jspace-matrix-fix2.out`, `logs\phase9-jspace-matrix-fix2-service.stdout.log`, `logs\phase9-jspace-matrix-fix2-swap.log`.

**J-Space tool chats retest (fix2) in Modes B, C and D:** log time 17:46:02–17:48:19. Thinking off, prompt cache off, 3 runs per mode, fresh read-back each; direct service checks **7/7** in each mode. **9/9 PASS, 9 unique fresh workspaces**; every run saved steps with the computed 36, fresh read-back answers gave Oak Room and 36, and all fresh-workspace checks passed.

| Mode (chat model) | Loads ready s | Baseline GPU / RAM | J-Space start delta GPU / RAM | Write wall s | Read-back wall s | Tool calls write + read-back | Steps saved | Peak whole GPU (margin / card free) | Peak RAM | Runs pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B (`bubba-9b` + `bubba-4b-coding`; chat `bubba-4b-coding`) | 5.302 + 3.267 | 10460 MiB / 12.95 GB | 0 MiB / +0.02 GB | 5.93, 6.07, 6.08 | 1.61, 1.66, 1.62 | 4+1, 4+1, 4+1 | 2, 2, 2 | **10464 MiB** (786 / 1824) | 13.89 GB | **3/3 PASS** |
| C (`bubba-9b-long` alone) | 5.847 | 11108 MiB / 9.62 GB | 0 MiB / +0.02 GB | 13.95, 13.58, 13.60 | 2.77, 2.47, 2.52 | 5+1, 5+1, 5+1 | 3, 3, 3 | **11116 MiB** (1172 free of card; mark 12288) | 10.57 GB | **3/3 PASS** |
| D (`bubba-4b-256k` + `bubba-slot-256k`; chat `bubba-4b-256k`) | 4.779 + 2.266 | 9930 MiB / 8.69 GB | 0 MiB / +0.02 GB | 6.05, 6.03, 7.87 | 1.60, 1.59, 1.63 | 4+1, 4+1, 5+1 | 2, 2, 3 | **9934 MiB** (1316 / 2354) | 9.63 GB | **3/3 PASS** |

- Workspaces: B `ws-20261220-174618-b4cd`, `...174626-9c74`, `...174633-6b73`; C `ws-20261220-174650-ca16`, `...174707-d7c2`, `...174723-32c2`; D `ws-20261220-174747-cb96`, `...174755-ed83`, `...174802-9460`. No named workspace reuse. J-Space files 124 / 83,396 bytes → 133 / 89,008 bytes (+9); live DBs unchanged.
- Evidence: `logs\phase9-jspace-modes-fix2.txt` / `.json`, `logs\phase9-run-jspace-modes-fix2.out`, `logs\phase9-jspace-modes-fix2-swap.log`, `logs\phase9-jspace-*-fix2-service.stdout.log`.

**Failures, kept logs and clean stop (fix2):** no fix2 retest run failed. Pre-fix and first-fix logs are kept. The clean-stop helper check at 17:49:39 failed two helper-state items: run logs needed the wrapper exit marker (appended from `logs\phase9-run-fix2-all.out`), and GPU read 513–667 MiB because desktop Discord/Brave apps held the GPU (no llama/python compute app). Kept as `logs\phase9-clean-stop-jspace-fix-attempt2-gpudesktop-runlogcheck.out` and in `logs\phase9-clean-stop.txt`. The final audit pass tightened the helper: fail-closed GPU compute-app query, pick evidence requires 3/3 runs per service, run logs must end with the wrapper exit marker and match the `run-fix2-all` exits. A helper bug at 18:14:17 (looked for a literal `ALL_DONE` line; all machine checks passed) is kept as `logs\phase9-clean-stop-jspace-fix-attempt3-allmarkerbug.out`. **Final clean stop PASS at 2026-12-20 18:15:19** ([[Phase 9 - Log]] section 11.23; latest block of `logs\phase9-clean-stop.txt`): 0 llama/python processes, ports 8080–8089 free, no llama/python compute app (GPU read 755 MiB from desktop Discord/Brave/Freebuff apps, samples 703 / 725 / 755 / 755; start baseline 270 MiB), RAM 5.8 GB, live memory and graph DBs unchanged, J-Space 133 JSON / 89,008 bytes, website 4 files / 85,611 bytes, 4/4 fix2 evidence pass, 3/3 fix2 run logs wrapper exit 0 + run-all exit 0, generated config equals final, backups 11,405 KB.

## Phase 9 Part 3 measured rows (final build, 2026-12-20)

### Setup and method

- **Build and hardware:** llama.cpp b13435 (CUDA 13.5), final config unchanged (`config\llama-swap.yaml` 7 models / 4 groups, generated config equals final at clean stop). RTX 3060 12 GB (12288 MiB), 32 GB RAM (limit 19.2 GB).
- **Date:** machine time 2026-12-20 18:25:30–18:27:08 (mode budgets), 18:32:44–18:34:16 (website live tests), 18:35:43–18:40:00 (browser checks), 18:34:51–18:35:24 (J-Space capacity), 18:41–18:47 (optional 261k + J-Space live). Vault date 2026-12-21.
- **Quiet desktop check:** before the pass, no game process was running; top RAM apps were Brave, Discord, Freebuff, Malwarebytes and bun; idle whole GPU 730 MiB, RAM 6.78 GB. The 730 MiB idle is about 460 MiB higher than the 270 MiB idle in Part 2B because desktop apps (Brave, Discord, Freebuff) held more GPU memory. The same check ran again before Mode B: no game process, top RAM apps llama-server (Mode A), Discord, Brave; GPU 5968 MiB (Mode A loaded) / RAM 11.84 GB. No game was closed or opened; no tuning.
- **Services:** memory 8084 and graph 8088 ran on temporary copies of `memory.db` and `graph.db`; J-Space 8087 ran on the real config (one workspace per website chat); website 8089 ran on the 4 final files (85,611 bytes, Python only, no GPU). Live `memory.db` (434,176 B, sha256 `6356f90e…`) and live `graph.db` (40,960 B, sha256 `03143c71…`) stayed unchanged in every run; temp copies removed.
- **Mode budget method:** all four modes in one pass through one llama-swap session. For each mode: load the mode set, record baseline, start graph, J-Space and memory services, start the website, record the website delta, run 3 page/API cycles (index page, `/api/status?fresh=1`, `/api/graph`), run one one-shot memory search (budget probe), sample whole-GPU VRAM and RAM continuously at 0.2 s across the whole mode section, stop the services, then move to the next mode. Limits: 11250 MiB usable mark (Mode C uses the card total 12288) and 19.2 GB RAM.

### 24. Mode budgets A–D in one pass with the website and all services live

| Mode (loaded models) | Loads ready s | Baseline GPU / RAM | Website delta GPU / RAM | Peak whole GPU | Margin to mark / card free | Peak RAM | RAM margin | Memory search | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A (`bubba-4b` + `bubba-slot`) | 4.264 + 2.315 | 5968 MiB / 11.86 GB | 0 MiB / +0.01 GB | **7965 MiB** | 3285 / 4323 MiB | **13.93 GB** | 5.27 GB | gpu, 3.319 s, embed 28 ms, rerank 90 ms, top-1 | **PASS** |
| B (`bubba-9b` + `bubba-4b-coding`) | 5.672 + 4.279 | 11170 MiB / 15.87 GB | 0 MiB / +0.02 GB | **11356 MiB** | **−106 / 932 MiB** | **17.89 GB** | 1.31 GB | cpu, 6.580 s, rerank 3701 ms, top-1 | **FAIL (GPU only)** |
| C (`bubba-9b-long`) | 5.879 | 11676 MiB / 12.42 GB | 0 MiB / +0.04 GB | **11814 MiB** | mark 12288 / 474 MiB | **14.52 GB** | 4.68 GB | cpu ephemeral, 7.622 s, rerank 3624 ms, top-1 | **PASS** |
| D (`bubba-4b-256k` + `bubba-slot-256k`) | 3.728 + 2.291 | 10456 MiB / 11.51 GB | 0 MiB / +0.02 GB | **10622 MiB** | 628 / 1666 MiB | **13.59 GB** | 5.61 GB | cpu kept, 6.871 s, rerank 4019 ms, top-1 | **PASS** |

- **Mode B FAIL is the whole-GPU 11250 mark, not a crash or RAM fail:** peak 11356 MiB is 106 MiB over the 11250 mark and 932 MiB under the card total (12288). The Mode B baseline itself was 11170 MiB, 80 MiB under the mark, because the quiet desktop (no game) still held 730 MiB idle GPU from Brave/Discord/Freebuff, about 460 MiB more than Part 2B's 270 MiB idle; the memory pair on CPU added the remaining +186 MiB (CPU child CUDA runtime). RAM passed at 17.89 GB (1.31 GB left). Compare: Part 2B Mode B baseline/peak 10460/10464 MiB and Phase 8 quiet pass 10931 MiB peak; Part 2A Mode C 11299 MiB peak for the memory tool chat. Final config unchanged; no tuning. Website cycles 0.085–0.365 s, all 200, graph path exact, 3 services online, running set correct; website delta 0 MiB / +0.01–0.04 GB RAM and 0 `python.exe` in the GPU compute-app list in all four modes.
- Evidence: `logs\phase9-part3-modes.txt` / `.json`, `logs\phase9-run-part3-modes.out`, `logs\phase9-part3-mode-*-*.log`, `logs\phase9-part3-modes-swap.log`.

### 25. Website live tests (Mode A plan, multi-tab, long session, unload, chats in Modes B/C/D)

Mode A (`bubba-4b` 4.283 s + `bubba-slot` 2.319 s), graph (temp DB copy), J-Space (real config), memory (temp DB copy), website 8089. Website start 0.521 s, delta 0 MiB / +0.03 GB RAM, 0 Python GPU apps. **Checks 25/25 PASS.**

| Check | Result | Numbers |
| --- | --- | --- |
| Page and assets | PASS | `/` 200 15,431 B 0.013 s; `/styles.css` 200 38,118 B; `/app.js` 200 31,557 B; `/favicon.svg` 200 505 B; no external refs |
| `/api/status`, `/api/models`, `/api/services`, `/api/graph` | PASS | status 200 in 0.088 s; 7 models, running `bubba-4b` + `bubba-slot`; 3 panels online (memory 8 facts, graph 3 notes / 2 links, J-Space 135 workspaces at start); graph path exact; system telemetry present |
| Tool-loop chats (Mode A) | PASS | graph 1.841 s (`graph_search`, 2 rounds, Cabinet 9 + path); memory 4.725 s (`memory_search`, `cedar-42`); J-Space 3.089 s (`jspace_open` + 3 `jspace_write_step` + `jspace_read`, workspace `ws-20261220-183306-1fee` on the local drive, Oak Room / 36); plain 0.137 s (`OK`, no tools) |
| Multi-tab: two concurrent sessions | PASS | two chats sent at once in two session ids; both 200 in 0.201 / 0.177 s with replies `one` / `two` |
| Long session | PASS | 10 turns on one session id, all 200 with a reply, 0.065–0.136 s each; RAM growth +0.03 GB; one chat with 2-message history 200 `OK` 0.133 s |
| Unload-all control | PASS | POST 200, `ok: true`, running `[]`, all 7 models `unloaded` in both the API reply and a fresh status; website chat requests after unload reload models on demand |
| Website chat in Mode B | PASS | full set loaded (`bubba-4b-coding` 3.322 s, `bubba-9b` 5.286 s); tool-memory chat on `bubba-4b-coding` 200 in 8.349 s, `memory_search`, answer `cedar-42`; plain chat on `bubba-9b` 200 in 5.515 s, reply `OK` |
| Website chat in Mode C | PASS | `bubba-9b-long` 5.823 s; tool-graph chat 200 in 11.678 s, `graph_search` + `graph_get`, 3 rounds, 6,657 tokens, Cabinet 9 on the west wall + full path; plain chat 0.187 s `OK` |
| Website chat in Mode D | PASS | full set loaded (`bubba-4b-256k` 4.688 s, `bubba-slot-256k` 2.313 s); tool-memory chat on `bubba-4b-256k` 200 in 8.708 s, `memory_search`, answer `cedar-42`; plain chat 0.174 s `OK` |
| Peak during website tests | — | whole GPU **11636 MiB** (652 MiB card free; Mode C plus graph-chat work) / RAM **16.17 GB** (3.03 GB under limit) |

- **Observed llama-swap behaviour (recorded, not a failure):** after a website chat, `/running` listed only the requested model (`bubba-4b-coding` or `bubba-4b-256k`); the other member of the loaded pair was reloaded on demand by the next request. Chats passed 6/6.
- **Failures kept (test-check bug, not service failure):** attempt 1 and attempt 2 expected the whole mode pair to stay in `/running` after a single website chat, so Mode B and Mode D checks reported false while every chat was 200 with the right tool and answer. Kept as `logs\phase9-part3-website-attempt1-checkbug.*` and `logs\phase9-part3-website-attempt2-checkbug.*`; the check now requires the requested model and stays within the mode set. Final run 25/25 PASS.
- Evidence: `logs\phase9-part3-website.txt` / `.json`, `logs\phase9-run-part3-website.out`, `logs\phase9-part3-website-swap.log`.

### 26. Browser checks on the five-tab field-ledger UI (live stack)

Freebuff local browser (packaged Chromium), Mode A + all three services + website live. Full record: `logs\phase9-part3-browser.txt` / `.json`; 9 screenshots in `logs\phase9-part3-browser\`. **PASS.**

| Check | Result | Numbers |
| --- | --- | --- |
| First load | PASS | title `BubbaAI · Local Model Room`, `ALL SYSTEMS ONLINE`, 0 console errors, 2 network calls 200, 5 tabs, only Overview visible; telemetry GPU 5,895 / 12,288 MiB, RAM 11.88 / 31.94 GB, 2 / 7 loaded, Mode A |
| Five tabs + keyboard | PASS | locator clicks on Chat, Models, Services, Graph, Overview switched panel, hash, `aria-selected` and focus each time; ArrowRight on the focused Overview tab moved to Chat (`#chat`); Models 7 cards / 2 loaded; Services 3 online (memory 8 facts, J-Space 137 workspaces, graph 3 notes); Graph trail `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9` |
| Quick prompts (Mode A) | PASS | Graph 1.936 s, 1 tool call (`graph_search` 0.06 s), 2 rounds, 2,959 tokens, Cabinet 9 + path; Memory reply `cedar-42`; J-Space 3.665 s, 5 tool calls, 6 rounds, 10,081 tokens, Oak Room / 36; Plain 1.094 s, 1 round, 370 tokens, no tools; 0 console errors |
| Tab switch while chat runs | PASS | Models tab opened right after the Graph prompt; the reply finished while Models was open and the full transcript was still there on return |
| Two-click Unload | PASS | click 1 armed (`confirm` class, `Click again to unload all`, toast); click 2 gave toast `All models unloaded.`, badge `0 loaded`, 7 cards UNLOADED, button disabled. The ~4 s confirm window expired across slow tool round trips twice; two clicks within the window succeeded |
| 375 px small screen | PASS | viewport 375×720: innerW 375, scrollW 360 (no horizontal overflow), header 150 px, five labels-only tabs 63×44 px (x 16–344), Chat panel first with input y 574–642 and SEND y 651–699 visible in the first 720 px; chat lede hidden |
| Multi-tab | PASS | second tab opened at `/#models` while the first stayed open: second showed Models only, online, 0 loaded; first stayed on `#chat`, online, with replies kept (`cedar-42`) |

- Note: one uid click on the Chat tab did not switch tabs (the same preview click-bridge quirk seen in Phase 8); CSS locator clicks and the keyboard worked.

### 27. Optional items left out of Part 2B

| Item | Result | Numbers |
| --- | --- | --- |
| Near-capacity J-Space counts (temp data dir, no GPU) | **PASS 6/6** | filled 200 workspaces in 2.3 s (201st refused 400 `workspace limit reached`); filled one workspace to 200 steps in 3.8 s (201st refused 400 `step limit reached (200)`; read returned 200 steps); 9,000-char text saved as 8,000 chars; list returned 200; temp dir/config removed. Two script-shape attempts kept (`logs\phase9-part3-opt-jspace-cap-attempt1-attrbug.*`, `...-attempt2-statshape.*`) |
| Full 261k prompt with memory pair and J-Space live (Mode D) | **PASS** | Mode D loads 4.317 + 2.318 s, baseline 10260 MiB / 10.86 GB; J-Space open/write/read before and after (fresh workspaces `ws-20261220-184110-2d26`, `ws-20261220-184536-51a2`); prompt 261,085 template tokens (261,087 usage), 128 output tokens, HTTP 200, wall **255.998 s**, **20.35 tok/s output / 1046.91 tok/s prompt**, finish `length`; peak whole GPU **10524 MiB** (1764 card free, 726 under mark) / RAM **13.09 GB**; memory pair keep_both on CPU, idle monitor unloaded it during the prompt (`idle_unload_seen`), post-search reloaded CPU top-1 true in 8.001 s; pre-search top-1 true; 6/6 checks true; live DBs unchanged, temp removed, final GPU 644 MiB / RAM 6.21 GB | `logs\phase9-part3-opt-long261k.txt` / `.json` |

- Evidence: `logs\phase9-part3-opt-jspace-cap.txt` / `.json`, `logs\phase9-part3-opt-long261k.txt` / `.json`.

## Phase 1 load checks (kept for history; not speed rows)

Phase 1 loaded each GGUF once at 4k context (`-c 4096 -ngl 99 -lv 4`) to prove that it loads and answers the health check. These are load checks, not speed rows.

| File | Context | VRAM used while loaded (MiB, whole GPU) | Idle before (MiB) |
| --- | --- | --- | --- |
| Qwen3.5-4B-Q4_K_M.gguf (direct on 8081) | 4k | 3896 (rerun 3914) | 497 |
| Qwen3.5-4B-Q4_K_M.gguf (through llama-swap) | 4k | 3930 | 497 |
| Qwen3.5-0.8B-Q4_K_M.gguf | 4k | 1280 | 497 |
| Qwen3.5-2B-Q4_K_M.gguf | 4k | 2032 | 497 |
| Ornith-1.5-9B-Q4_K_M.gguf | 4k | 5877 | 497 |
| Qwen3-Embedding-0.6B-Q8_0.gguf (`--embedding`) | 4k | 1701 | 497 |
| qwen3-reranker-0.6b-q8_0.gguf (`--rerank`) | 4k | 1707 | 497 |

`nvidia-smi memory.used` includes about 0.5 GB used by desktop apps. Phase 1 smoke chat: 78.19 tok/s predicted (16 tokens, 4k, cold start included in the 4.52 s request total) — smoke only, not a benchmark row. Details: [[Phase 1 - Log]], [[Engine]].

## Not measured yet

- Short-chat, code-task and tool-call rows: measured at 4k for 4B in Phase 3 (above). **Phase 9 Part 1 re-measured them on the final build: 4B at 32k, 128k, 256k and Ornith at 4k–256k (all PASS, above).**
- Drafter slot at 4k and 32k with `draft-simple` and `draft-mtp`: **done in Phase 3** for Bubba 0.8B and Bubba 2B (above). **Phase 9 Part 1:** Mode D with MTP (4B 256k + MTP head + 0.8B slot) fits and passes (10998 MiB whole GPU, 1290 MiB card free, above). Drafter-slot speed rows at 128k/256k (4B + slot, drafting) are still not run.
- Mode D at 256k (4B 256k + slot router, plain) and Mode E: **done in Phase 3** (VRAM and load times above). **Phase 9 Part 1:** Mode D with MTP fits: 10998 MiB whole GPU, 1290 MiB card free, 3 short chats median 117.15 tok/s, slot chat OK (above); final config stays plain.
- 4B at 128k + slot model: measured in Phase 3 as a load/VRAM/router check (section 2b). **Phase 9 Part 1:** 4B 128k plain long-read row measured (31.45 median tok/s, FAIL vs 50); a 128k speed row with the slot loaded, drafting at 128k, and a 128k MTP long-read row were not run.
- Ornith (Bubba 9B) at 4k, 32k, 128k, 256k with `q8_0` KV and MTP on/off: **done in Phase 4** (section above). **Phase 9 Part 1:** all eight long-read rows measured on the final build — 4k plain 51.10 PASS, 4k MTP 60.98 PASS, 32k plain 42.32 FAIL, 32k MTP 50.79 PASS, 128k plain 27.11 FAIL, 128k MTP 30.32 FAIL, 256k plain 18.00 FAIL, 256k MTP 7.99 FAIL (marked against 50; floor open §10); prompt-type rows at 4k–256k measured (12/12 PASS); 256k MTP finished 3/3 runs (11787 MiB whole GPU, 501 MiB card free, 12.68 GB RAM) but is much slower than plain at 256k.
- Memory pair VRAM change at 4k and CPU/RAM mode at 256k: **done in Phase 5** (section above). **Phase 9 Part 2A (2026-12-20) closed the Phase 5 memory gaps on the final build:** full 261k prompt with the memory pair (Mode D: wall 251.58 s, 20.72 tok/s output, peak 10118 MiB / 10.77 GB, pair on CPU; idle monitor unloaded it at 120 s), memory tool chats in Mode C (`coral-58`, ephemeral CPU pair) and Mode D (`fjord-64`, CPU pair kept resident), 120-fact large set (18/18 top-1, warm 0.80–1.40 s, DB+graph 91–98 ms), sequential CPU branch on 9 facts (18/18 top-1, wall 7.21–8.75 s), recall 18/18 with graph + J-Space live. Still not done: optional 4B embed upgrade pair (not downloaded). See the Phase 9 Part 2A section above.
- J-Space: **done in Phase 6** (multi-step task, saved workspace read-back, 4B answers, thinking on/off, prompt cache on/off, recall regression, Modes A–D budgets). **Phase 9 Part 2B (2026-12-20, final build) closed the main gap:** Mode A matrix 11/12 runs PASS (1 FAIL kept: `off_off` run 2 saved task wording, no computed 36; answers still 36), J-Space tool chats in Modes B, C and D 9/9 PASS, J-Space tool pick among 12 tools 3/3 (workspace saved-value check 0/3 FAIL, above). **Fix retest (2026-12-20):** after the service contract and fresh-workspace fix in `scripts\jspace_service.py`, the saved-value and workspace-reuse FAILs are closed. The first fix pass (17:10–17:19, sections 18–22) used a schema example with the test numbers; the audit replaced it with neutral wording and the final retest (fix2, 17:42:50–17:48:19, section 23) passed: direct service check 12/12, 12-tool J-Space pick saved-value 3/3 with 3 fresh workspaces, Mode A matrix 12/12 (12 unique fresh workspaces), Modes B/C/D tool chats 9/9 (9 unique fresh workspaces). **Phase 9 Part 3 (2026-12-20):** near-capacity counts PASS 6/6 (200 workspaces; 200 steps; 8000-char text cap) and the full 261k prompt with memory pair + J-Space live in Mode D PASS (section 27). Remaining J-Space gap: none required; optional multi-step task at 261k not run.
- Graph (Phase 7): **done** — 3-note two-hop plan test (3/3), router checks (15/15), graph delta 0 MiB VRAM / +0.01–0.03 GB RAM, Modes A–D budgets with graph + J-Space + one memory search all PASS. **Phase 9 Part 2B (2026-12-20, final build):** plan test 3/3 (1 `graph_search` per run, 2.03 / 1.99 / 1.99 s), router + precedence 20/20 (memory > J-Space > graph, with and without the real slot), model-driven graph pick among 12 tools 3/3, memory pick 3/3. Not yet: model-driven graph add/link calls; larger graph scale; semantic Graph RAG. Done since Part 2B: graph tool chats in B/C/D (9/9; website 6/6) and note/link update and delete (20/20, 2026-12-21); see `Graph and Graph RAG.md:169`. Graph tests are correctness and service latency, not tok/s speed rows; no new engine/model row was added in Phase 7 or Part 2B.
- Website (Phase 8): **done** — offline smoke 31/31 (old count, old log overwritten; current log 35/35, 2026-12-21; 34/34 at fix pass 6), live plan 19/19 on exact final files (page, API, graph/memory/J-Space/plain tool-loop chats, unload-all with `models_after`; peak 8044 MiB / 18.01 GB), browser live test (all four quick prompts + two-click Unload button), website delta 0–5 MiB whole-GPU drift / 0–0.04 GB RAM, quiet-desktop Modes A–D budgets with website + graph + J-Space + one memory search 4/4 PASS (no log kept; history only; log overwritten); post-audit run 4 on final files 3/4 (only Mode B RAM 19.66 GB failed with League/Riot desktop apps active; GPU passed; run 3 with TFT active was 2/4). Look pass (12:50–14:04, offline only): logic 20/20, smoke 31/31 on look-pass 79,439 B files, Chromium offline checks at 1280 px desktop and 375 px width, layout checks at 900/1024/1101 px, real offline screenshots at both widths plus sample-state preview full pages, clean stop 14:04:05 (GPU 495 MiB, RAM 4.51 GB quiet desktop). Tabs pass (14:14–15:01, offline only, including one read-only audit and fixes): five real tabs (01 Overview, 02 Chat, 03 Models, 04 Services, 05 Graph) with ARIA tab semantics, arrow/Home/End/Space keys, history entries for keyboard tab changes, focus recovery, active-panel skip link and hash deep links; phone tabs 66.2 × 44 px, phone Chat panel first with input and Send visible at 720 px; final site 85,611 B; logic 20/20 at 15:00:39, smoke 31/31 at 15:00:39–15:00:51, Chromium offline tab checks at 1280×720 and 375 px with zero console errors on tab clicks/keys/history (final-file clicks/keys via DOM events because the preview input bridge did not fire), 10 refreshed real offline screenshots in `logs\phase8-tabs-screenshots\`, clean stop 15:01:02 (GPU 383 MiB, RAM 4.49 GB quiet desktop, backups 7124 KB); server/config/router unchanged. **Phase 9 Part 3 (2026-12-20, final files, live services):** live website plan + multi-tab + long session + unload 25/25 PASS; website chats in Modes B/C/D 6/6 PASS; live browser checks on the five-tab UI PASS (load, five tabs + keyboard, four quick prompts, tab switch during chat, two-click Unload, 375 px, second tab); site peak 11636 MiB / 16.17 GB; quiet-desktop mode pass with website 3/4 PASS — **Mode B FAIL on whole-GPU 11356 MiB (106 over the 11250 mark, 932 card free) while RAM passed at 17.89 GB**; desktop had no game but idle GPU was 730 MiB from desktop apps. Not yet: real phones and other browsers; optional saved chat history; a 4/4 mode pass needs a quieter desktop GPU baseline or a mark decision. Website tests are correctness and service latency, not tok/s speed rows; no new engine/model row was added in Phase 8.
- Final rerun of every required row and bug pre-flight on the final build: Part 1 rows and pre-flight are done in Phase 9 Part 1; Part 2A (memory rerun) is done in Phase 9 Part 2A (2026-12-20); Part 2B (J-Space full tests, graph plan/router, model-driven tool pick) is done in Phase 9 Part 2B (2026-12-20); the Part 2B J-Space saved-value and workspace-reuse fix was retested in the first fix pass (2026-12-20 17:10–17:19, sections 18–22) and after the audit fix in the final retest (fix2, 17:42:50–17:48:19, section 23). Part 3 is done (2026-12-20, sections 24–27): Modes A–D budgets in one pass (A, C, D PASS; **B FAIL on the 11250 MiB GPU mark by 106 MiB**, RAM PASS), website live tests 25/25 PASS, live browser checks PASS, near-capacity J-Space PASS 6/6, full 261k prompt with memory pair and J-Space live in Mode D PASS, one audit and clean stop. Optional 4B 128k MTP long-read row was not run.

## Website Benchmarks tab (2026-12-24)

No model was loaded and no GPU row was measured in this work. The website now has an **08 Benchmarks** tab that lists the project's benchmark tests in one place for comparing a base model with a fine-tuned model:

- **Catalog**: `config\benchmark-tests.json` holds 8 human-readable tests, each with 2 checks and its source phase: `long_read_4k` (2 long-read checks), `long_read_32k`, `code_fix`, `tool_json`, `memory_recall`, `instruction_format`, `math_steps`, `plain_chat`. Score 0 to 100 = percent of checks passed.
- **GPU wait**: every test needs the GPU because a real run loads the chosen model through llama-swap. The tab says plainly that these tests need the GPU, wait for the GPU and will not run now. A real run request checks the GPU and llama-swap first; if the GPU is busy, free memory is under 256 MiB or llama-swap is offline, the site returns HTTP 409 with `waiting_for_gpu: true` and creates no run record. The real runner path was proved over a fake local llama-swap server with a ready stub (no model, no GPU): 2 tests / 4 replies saved; a mid-run HTTP 500 failure saved a failed partial run with the first test kept. Real model runs were not exercised because llama-swap and the GPU were not in use; they need the owner's GPU.
- **Saved records**: each run is stored in its own folder `<data_dir>\benchmarks\runs\<run-id>\` with `run.json` (model ID, base or fine-tuned, date, label, linked fine-tune run, per-test scores and checks, snapshot of every test prompt and pass rule, average, dry-run flag) and `run.md` (same record in a readable table plus a Test rules section). Real runs also write `responses.jsonl`; the folder and a starting record are saved before the first request and updated after each test, so a failed mid-run keeps a readable partial run. Old runs are never overwritten.
- **Dry run sample scores**: a dry run loads no model and is marked `dry_run: true` everywhere; sample check passes come from a hash and each test score is the percent of sample checks passed (for 2 checks: 50 or 100), never a score that disagrees with the checks. A fine-tuned sample passes one more sample check than the base sample for the same model string (proof sample base average 62.5 vs fine-tuned 100, average difference 37.5), and none of it is a measurement.
- **Compare**: base run against fine-tuned run shows per-test base score, fine-tuned score, difference and average difference, with a dry-run warning where it applies.
- **Proof**: `scripts\benchmark_service.py` and the tab were proved by `scripts\finetune_bench_test.py` PASS 68/68 (`logs\finetune-bench-test.json`, `.txt`, evidence in `logs\finetune-bench-test-evidence\`), including strict answer rules (one JSON object, exact lines, exact answers, note-letter pattern), dry score/check agreement, the fake-swap real runner path and the mid-run failure partial record; preview on a temp port with sample dry-run data showed the wait banner, 8 tests, saved runs and compare table. Details: [[Fine-tuner and Benchmarks]], [[Trainer Website]], `GamePlan\46-website-finetuner-benchmarks.md`.

## Bubba 4B vs base Qwen3.5-4B: what is recorded (diagnosis, 2026-12-24)

The owner reported lost memory recall vs the base before fine-tuning. A read-only check of logs, vault notes, config and the GGUF header found **no head-to-head test of Bubba 4B against base Qwen3.5-4B on memory recall or answer quality** (report `GamePlan\47-memory-recall-vs-base.md`).

- **Recorded memory recall is 18/18 top-1 and top-3, not a loss.** Phase 5 recall (2026-12-18 09:43:42-09:44:20, `logs\phase5-recall.json`) 18/18; Phase 6 recall (2026-12-18 10:17:23-10:17:59) 18/18 plus Bubba 4B tool answer `The launch code is cedar-42.` in 2.63 s; Phase 7 recall (2026-12-18 10:44:17-10:45:01) 18/18 plus the same 4B answer in 2.54 s; Phase 9 Part 2A recall (2026-12-20 15:45:15-15:46:20) 18/18; Phase 9 120-fact large set (2026-12-20 15:51:39-15:53:28) 18/18 top-1, warm 0.80-1.40 s, mean 0.962 s; Phase 9 sequential CPU 9 facts (15:56:45-15:59:27) 18/18. These test memory-service retrieval (embed + rerank) and the 4B tool path, not base-vs-Bubba answers.
- **The only base vs fine-tuned numbers are dry-run samples.** On 2026-12-24 the 08 Benchmarks tab proof saved `logs\finetune-bench-test-evidence\benchmark-base-run.json` (model `bubba-4b`, variant base, `dry_run: true`) with average 62.5 and `memory_recall` 50.0 (1/2), and `benchmark-fine-run.json` with average 100.0 and `memory_recall` 100.0 (2/2). The note says sample scores come from a hash, no model was loaded, and it is not a measurement. No real benchmark run exists; `website\data\` is empty.
- **The build is stock Qwen3.5-4B Q4_K_M, not a donor-layer merge.** Read-only GGUF header check 2026-12-24: architecture `qwen35`, name `Qwen3.5-4B`, `block_count = 32`, context 262144, 426 tensors, 0 MTP tensors; SHA-256 `217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14` matches `START.md` and `logs\phase1-models-sha256.txt`. Qwen3.5-4B itself has 32 layers (24 Gated DeltaNet + 8 full-attention). The MTP head is a separate draft file. "32 of 48 layers inherited" is not in the repo and does not match this file. The "Bubba 4B Ultra Hybrid" name in `config\llama-swap.yaml` is an alias label only.
- **Why answers differ before fine-tuning.** Same weights, different serving stack: `bubba-4b` runs 32k context with `-ctk q8_0 -ctv q8_0 -fa on --jinja` and MTP draft flags; the website adds its own system prompt (`config\website-prompts.json`, e.g. "Answer in one short sentence." on the memory path), thinking off by default, `temperature 0`, `seed 42`, `max_tokens 1024` and a keyword-triggered memory tool (no memory keyword means no search; e.g. "What is the launch code?" has none). `memory_search` returns only the top 5 reranked facts from an 8-fact live DB (12 candidates, 1-hop graph). The memory tool-chat test harnesses use `max_tokens 256`; no recorded memory answer was cut (`finish_reason` stop or tool_calls), but a test with 256 or the benchmark tab 32/48 caps can cut a longer answer (`finish_reason: length`). J-Space and graph add tool paths only when selected.
- **Verdict:** the reported loss is not proven by recorded numbers and needs a fresh GPU base-vs-Bubba re-test (same prompts, settings and context, one model load at a time, GPU only; full plan in report 47). No model was loaded in this diagnosis.

## Links

- [[Fine-tuner and Benchmarks]]
- [[Llama.cpp Pre-flight]]
- [[Main Brain - Bubba 4B]]
- [[Drafter Slot]]
- [[Ornith - Bubba 9B]]
- [[Phase 1 - Log]]
- [[Phase 2 - Load Bubba 4B]]
- [[Phase 2 - Log]]
- [[Phase 3 - Drafter Slot and Router]]
- [[Phase 3 - Log]]
- [[Phase 5 - Log]]
- [[Phase 5 - Memory Gate and Service]]
- [[Phase 6 - Log]]
- [[Phase 6 - J-Space and Tools]]
- [[Phase 7 - Log]]
- [[Phase 7 - Graph and Graph RAG]]
- [[Phase 8 - Log]]
- [[Phase 8 - Website]]
- [[Trainer Website]]
- [[Graph and Graph RAG]]
- [[J-Space]]
- [[Engine]]
- [[Server and Ports]]
- [[Words List]]
- [[Index]]

## Full-system benchmark (pass 59, built 2026-12-24; real numbers wait for the owner)

Built, dry-run proved and fake-stack proved only; **no measured full-system row exists yet** on this PC. Do not put sample data here as a measurement.

- **What it is**: the 08 Benchmarks tab now has a **Full system — all parts together** choice beside the per-part tests, for Mode A, B, C, D or all four, one mode at a time on the real stack. Details: [[Fine-tuner and Benchmarks]]; full record: `GamePlan\\59-full-system-benchmark.md`.
- **Mode definitions (from `config\llama-swap.yaml` and `scripts\router.py` `MODES`)**: A `bubba-4b` (32768 ctx, MTP head, n-max 3) + `bubba-slot` (4096); B `bubba-4b-coding` (32768 plain) + `bubba-9b` (32768, MTP n-max 2); C `bubba-9b-long` (262144, no MTP); D `bubba-4b-256k` (262144 plain) + `bubba-slot-256k` (router only). Mode E is the fallback (4B 256k alone, not a separate choice). GPU marks from `scripts\phase9_part3_modes.py`: A/B/D 11250 MiB, C 12288 MiB; RAM limit 19.2 GB.
- **One run, 7 test groups: 39 checks per mode in Modes A and D, 32 in Modes B and C (142 for all four)**: memory recall through the model and memory tool (2), J-Space task and readback (10), graph two-hop (7), tool JSON (2), coding (2), arithmetic reasoning (2), router picks. Router picks: Modes A and D load a slot model and score all 14 fixed prompts with `ask_model=True`; Modes B and C load no slot model, so the 7 server-rule prompts are scored with `ask_model=False` and the 7 prompts that need the slot model (r04, r05, r06, r07, r08, x02, x04) are recorded with their actual fallback pick, marked not scored in `run.md`, and left out of the score and check count.
- **Planned measurement columns per mode** (saved as `full_run.modes[i].resources` and `.swap` in `run.json`): peak VRAM (whole GPU, MiB), peak RAM (GB), output tok/s (median of 2 short-chat probes with 64 forced output tokens), swap time (s) when a different mode was running before, cold load time (s) when nothing was running, GPU mark and RAM limit pass flags.
- **Refusals**: unknown mode 400; stack not ready or busy 409 naming llama-swap, memory, J-Space, graph, a missing model, an active benchmark or a fine-tune run. Dry runs write sample data only (`sample_data: true`).
- **Definition disagreements**: `scripts\phase9_moded.py` tests the 4B MTP head at 256k experimentally; the final config keeps `bubba-4b-256k` plain (and says so). `website\app.js` and the YAML comments label `bubba-4b-256k` "Mode D/E" (Mode D is the group, Mode E is the fallback). `scripts\phase9_router_swap.py` is a swap test flow and `scripts\phase9_bench.py` is direct-server long-read rows, not mode definitions.
- **Proof without GPU**: `scripts\finetune_bench_test.py` (fake llama-swap and fake memory / J-Space / graph servers, plus the real router rules without HTTP) checks dry runs, refusals, saved shape, compare separation, router applicability per mode, per-mode readiness, cancel and swap/cold-load logic: PASS 152/152 (`logs\finetune-bench-test.json`). Vault check 14/14 passed with this note updated.

## Browser review of 08 Benchmarks (pass 63, 2026-12-25)

First real browser look at the tab (1280 px and 375 px, temp port, stack offline, dry runs only; **no real numbers were measured or added**). Fixed and checked: dry-run cards carry a mustard **Sample avg X / 100** chip and per-part dry runs say every score is sample data only; compare drop-downs mark dry runs ("dry run, sample scores" for per-part and "dry run, sample data" for full system); the Full-system **Model kind** field spans the card width instead of half a row; the stack line no longer repeats the missing services; saved full-system cards now list the not-scored router prompts that the saved record already holds, for example "Not scored in Mode B: r04, r05, r06, r07, r08, x02, x04 (need the slot model; this mode loads no slot model). Scored router checks: 2/7." An All four modes run shows one box for Mode B and one for Mode C. On 375 px the per-part form stacks into one column. With the stack offline, All four, A, B, C and D each showed the disabled "Full system not ready — cannot start" button and **Dry run full system (sample data)** stayed enabled; the Mode B and C notes already said the 7 slot prompts are recorded and not scored. The Compare refusal (Mode B base against All four modes fine-tuned) says "pick two full-system runs of the same mode"; the trailing pair names still say Mode A for the all-mode run (server text, noted in the report). Code commit `db718b8`. Full record: `GamePlan\63-browser-review-fine-tuner-benchmarks.md`; screenshots: `logs\browser-review-screens\bm-1280-full-fixed.png`, `logs\browser-review-screens\bm-1280-runs-fixed.png`, `logs\browser-review-screens\bm-375-fixed-notscored.png`, `logs\browser-review-screens\bm-375-fixed-partruns.png`. Links: [[Fine-tuner and Benchmarks]], [[Trainer Website]].

## Full check sweep (pass 64, 2026-12-25)

- **What ran**: every standalone check and no-model suite was run once, one at a time, on the tree after commits `db718b8`, `cb05016`, `a1a70f1`, `4b16fa5`, `c9ca78b` and `510c` (pass 62). No training run, no GPU test, no model load, no install, no compile, no real server. Pre-edit backup: `logs\pass64-backup.txt` PASS.
- **Health summary**: `finetune_bench_test.py` PASS 175/175; `launcher_check.py` PASS 25/25; `phase8_smoke.py` PASS 35/35; `phase2_vault_check.py` PASS (0 unresolved links, 0 missing log refs of 1734 checked); `phase7_graph_logic_check.py` 7/7; `phase8_logic_check.py` 20/20; `phase9_config_validate_test.py` 79/79; `phase9_graph_tools_test.py` 20/20; `phase9_memory_tools_test.py` 68/68; `phase9_paths_web_test.py` 40/40; `phase9_service_guard_test.py` 118/118; `phase9_stop_ownership_test.py` 33/33; `phase9_jspace_fix_check.py` 12/12; `test_download_scripts.py` PASS 55/55 assertions (12 cases); `phase6_smoke.py` 10/10; `phase7_smoke.py` 14/14. Each suite log is in the `logs` folder, named pass64-<suite>.txt; timings are in the report, from 1 s to 151 s, bench 79 s.
- **Fixed (trivial stale list)**: `scripts\phase7_common.py` `GRAPH_TOOL_PATHS` had the old four graph tools; the graph service has eight (with update/delete tools), so `phase7_smoke.py` failed with `unexpected tools`. The map now lists all eight; rerun PASS 14/14; `py_compile` passes.
- **Bench flake (history)**: the first `finetune_bench_test.py` run scored 174/175 because `bm_full_real_resources_and_swap` saw no cold-load time for Mode A under load; the second run alone passed 175/175. Run the bench on a quiet PC before trusting one failure.
- **Docs side**: every report file named in `GamePlan\README.md` exists (39 references, 29 unique files, 0 missing); `GamePlan\README.md` stays 6 sections and 79 lines; vault links resolve.
- **Open (reported, not changed)**: `phase9_part3_selfaudit.py` prints one FAIL line on an old Phase 9 note wording and is not a pass/fail gate; `phase7_smoke.py` exits 0 even when its checks fail; the live suites that need llama-swap, real models or the GPU were skipped and wait for the owner.
- Full record: `GamePlan\64-full-test-sweep.md`. Links: [[Fine-tuner and Benchmarks]], [[Trainer Sidecars Build]].

## Loose ends closed after the sweep (pass 65, 2026-12-25)

- **Smoke exit code**: `scripts\phase7_smoke.py` now exits 1 when a check fails and 0 on pass (same output lines). Pass run exit 0 with 14/14; a temp forced-fail copy (in `tmp`, then deleted) exited 1 with `SMOKE RESULT: FAIL`.
- **Self-audit**: `scripts\phase9_part3_selfaudit.py` now prints 64 OK lines and 0 FAIL lines. The Phase 9 note keeps the `Status:` line right under the title so the self-audit's line check reads it; the `Plain words` line moved below it.
- **README loop log**: rows for reports 47 to 59 added with their commits; older draft/audit and fix pass 11 to 19 detail moved to [[Start Here]] (and [[Phase 9 - Log]]); `GamePlan\README.md` stays 80 lines and 6 sections.
- **Bench resources check**: `bm_full_real_resources_and_swap` now reports `system busy, not measured` as a skip when Mode A had no cold-load time because something else was already loaded; a missing cold-load time on a quiet PC still fails. Proven by `bm65_resources_busy_skip_and_quiet_fail` with temp mode states.
- **Checks**: `finetune_bench_test.py` PASS 176/176; `launcher_check.py` PASS 25/25; `phase2_vault_check.py` PASS; `py_compile` pass; pre-edit backup `logs\pass65-pre-edit-backup.txt` PASS. No GPU run, no model load, no website edit. Full record: `GamePlan5-close-sweep-loose-ends.md`.

## Pass 69: readiness fix for the full-system run (2026-12-25)

History: the Benchmarks tab used to say "llama-swap is not running at http://127.0.0.1:8080" for a live llama-swap v284 because `scripts\benchmark_service.py` expected JSON `{"status":"ok"}` from `/health`. Readiness now uses `service_guard.swap_probe` (plain text `OK` accepted), confirms the `/running` and `/v1/models` shapes, and gives each real cause its own plain text and next step (front door down with the 03 Models tab press, empty/unreadable model list, memory/J-Space/graph down, GPU busy, training or export busy, another benchmark run busy). 10 `kw69_*` checks with fakes on temp ports; `finetune_bench_test.py` 225/225 with the stack down. Details: `GamePlan\69-benchmark-readiness-fix.md`.

## Pass 71: live progress for benchmark runs (2026-12-25)

- **No new measured rows.** This pass adds live progress only: a `progress.json` status file in each run folder written by the runner as checks finish, and `GET /api/benchmarks/progress` for the page. The 08 Benchmarks tab now shows a real bar of checks done out of the true totals (per-part 16; Modes A 39, B 32, C 32, D 39; all four 142), the current mode, test and check, elapsed time, an estimate after two timed checks ("about 4 min left"; before that "estimating..."), four mode steps with the unload step named, a 1 min stall line, and the finish state ("Done: X of Y checks passed", "Stopped", "Failed: <reason>") with the results folder. Dry runs are marked sample data. Screenshots: `logs\browser-review-screens\progress\` (1280 px and 375 px for running, estimate, all-four steps and done).
- **A real but partial run now exists on disk.** `website\data\benchmarks\runs\bm-20261224-214300-7e23ef` (2026-12-24 21:43:00 to 21:46:24) is a real all-four-modes run (engine `gpu`, `dry_run: false`) that was stopped from the Kill website button after 21 test groups: Modes A, B and C complete, Mode D not started, partial average 92.86. It is not a complete run and no complete full-system row exists yet. It has no `progress.json` (it ran before this pass) and was left untouched.
- **Proof without GPU:** `scripts\finetune_bench_test.py` PASS 246/246 (17 new `bp71_*` checks with fake swap and tool servers on temp ports and dry runs), `phase9_service_guard_test.py` PASS 118/118, vault check PASS; `launcher_check.py` 24/25 because its `live_website_data_untouched` check expects the live website data folder to be empty and the real partial run above is in it. Full record: `GamePlan\71-benchmark-progress-bar.md`.

## Pass 72: public benchmarks and the Compare to published models graph (2026-12-25)

- **No new measured rows.** This pass adds public benchmarks only: nothing was run on the GPU and no model was loaded. Bubba 4B shows "not run yet" on every public benchmark until the owner starts a real run.
- **Reference table (18 benchmarks, 6 published models, 108 cells: 76 published numbers, 32 "not published").** Scores come only from the official model cards, fetched 2026-12-25: `Qwen/Qwen3.5-4B`, `Qwen/Qwen3.5-9B`, `Qwen/Qwen3.5-2B`, `Qwen/Qwen3.5-0.8B`, `Qwen/Qwen3-4B-Thinking-2507` and `ornith-ai/Ornith-1.5-9B` (checked against the ornith.ai blog). Every number is stored as printed; a missing number stays missing; disagreements show both (for example GPQA Diamond Qwen3.5-2B 51.6 on the card row labelled GPQA (Thinking) and 44.95 in the card's Hugging Face results box; HMMT February 57.5 and HMMT November 69.6 for Qwen3-4B-2507 on the Qwen3.5-2B card against HMMT25 55.5 overall on the Thinking-2507 card). Modes: Qwen3.5 rows are thinking (the 4B and 9B card tables do not label the mode); Ornith-1.5-9B does not state the mode. Full table, modes, URLs and notes: `GamePlan\72-public-benchmark-compare.md`.
- **Can run on this PC (7, official datasets pinned on disk under `<project folder>\benchmarks\data\`):** GPQA Diamond (198), MMLU-Pro (12032), MMLU-Redux 2.0 (5700), SuperGPQA (26529), IFEval (541, official google-research scorer vendored), HMMT February 2025 (30), HMMT November 2025 (30).
- **Cannot run locally (11, listed with the reason, never replaced by a homemade version):** AA-LCR and LongBench v2 (about 100k tokens of documents do not fit on a 12 GB card at the published setting); IFBench (official checker package not installed, extra setup); MultiChallenge (needs an LLM judge, GPT-4); LiveCodeBench v6 and OJBench (sandboxed Linux code execution, no Docker); BFCL-V4 (live tool environments and web search); TAU2-Bench (user simulator model); HLE (gated dataset, LLM judge); SWE-bench Verified and Terminal-Bench 2.1 (Docker, many GB of images, agent harness).
- **Runs:** two sizes per benchmark: Full (all items) and Quick (fixed-seed sample, marked "Quick sample, not comparable with the leaderboard"): GPQA 50, MMLU-Pro 100, MMLU-Redux 100, SuperGPQA 100, IFEval 100, HMMT 10. Through the llama-swap front door only, temperature 0, seed 42, pass@1, thinking on, scorer version `pb72-1`; resumable after stop or fail by item id; new folder per run (`<project folder>\benchmarks\runs\pb-...`), old runs never overwritten; one run at a time with the GPU-busy and stack-not-ready refusals; progress with true item counts on the pass-71 bar.
- **Proof without GPU:** `scripts\finetune_bench_test.py` PASS 258/258 (12 new `pb72_*` checks with fakes and fixtures), `phase9_service_guard_test.py` PASS 118/118, vault check PASS; `launcher_check.py` 24/25 because the owner's real partial system-check run sits in `website\data`. Screenshots: `logs\browser-review-screens\fullbench\` (1280 px and 375 px for the reference graph, a measured graph, the table and the results list). Full record: `GamePlan\72-public-benchmark-compare.md`.

## Pass 74: public benchmarks through the full stack or model only (2026-12-25)

- **No new measured rows.** Nothing was run on the GPU and no model was loaded; every proof used fakes, fixtures and temp folders. Bubba 4B still shows "not run yet" on every public benchmark until the owner starts a real run.
- **Two configurations, shown apart.** A public benchmark run picks Full BubbaAI stack (the real site chat path `WebsiteService.chat` wired into `BenchmarkService` at site start, with the full-system runner's mode wiring A to D from `config/llama-swap.yaml` and `scripts/router.py` (definitions only; the measured path does not call the router classifier), the active mode, counted active only when every part of it is loaded, from llama-swap `/running` or a chosen mode, every part of the mode warmed with a tiny chat through llama-swap and checked in `/running` before item 1 like the full-system runner, site system prompt, automatic tool pick, tool loop and memory recall; a part that does not load or a stack failure stops the run with the plain no-fallback line and never falls back to the bare model) or Model only (the bare model through llama-swap, unchanged from pass 72). Same official prompts, same `pb.score_item` scorer, same sampling (thinking on, temperature 0, seed 42, pass@1, max_tokens 8192 or 4096 for IFEval); Quick and Full, resumable by item id, one at a time, key-aware while the Serving key is on.
- **Records and labels.** Every run records configuration, label, mode, mode name, model, parts, group, context note, exact settings and tool use; a full stack run also records `stack_load` (the parts loaded before item 1 and `/running` after load) and "- Parts loaded:" in `run.md`; each full-stack item row records the stack block (chat path, tool service, auto reason, tools attached, tool calls, rounds). Labels: "Bubba 4B, full stack, Mode D" and "Bubba 4B, model only"; old runs read as model only. The mode picker shows the plain mode names; the saved runs list glosses the settings terms. Card E keeps all published scores and adds the plain note that published scores are for the bare model on its own (no tools, no memory, no extra system message); both Bubba bars show side by side when both exist, and the table has both ours rows. Card F shows the Runs through, Mode and Model ID fields and the saved runs list labels, config, settings and tool use.
- **Proof without GPU:** `scripts\finetune_bench_test.py` PASS 280/280 (10 new `pb74_*` checks with fakes, fixtures and real temp-port site instances; they cover the part warm-up on Mode D, single-part Mode C, the part-not-loaded failure and the Serving key path), `scripts\phase9_service_guard_test.py` PASS 122/122, `scripts\launcher_check.py` 26/27 (one known false `live_website_data_untouched`), vault check PASS. Screenshots: `logs\browser-review-screens\public-stack\` (1280 px and 375 px). Pre-edit backup `logs\pass74-pre-edit-backup.txt` PASS; code commit `fba1f67`, doc commit `bc46215`, audit follow-up `4545588`. Full record: `GamePlan\74-full-stack-public-benchmarks.md`.

## Pass 75 to 88: charts, honesty audit, diagnostic suites and optional judge (2026-12-25 to 2026-12-26)

- **No new measured public rows.** These passes add code, guards, charts and diagnostic checks only; no public benchmark run was made on this PC, so `benchmarks\runs` still holds no run folder and Bubba 4B public scores stay "not run yet". The design note `74b` and the outsider audit `78` stayed untracked; the pass 80 fix pass answered audit 78.
- **Pass 75** (`GamePlan\75-benchmark-chart-progress-mode-sweep.md`): card E opens on an All chart (one fixed colour per benchmark, hatched Bubba bars, solid published bars, labels), card F gets a progress bar, and the Mode picker adds an All four modes sweep (Mode A, then B, then C, then D) with an unload and GPU-clear check between modes. No new measured rows.
- **Pass 76** (`GamePlan\76-finetuner-honesty-audit.md`): fine-tuner honesty audit and on-by-default benchmark leakage guard in all five dataset converters; the pass 80 fix pass rebuilt `s1k-reasoning` from 961 to 958 rows after rows 381, 472 and 677 still held SuperGPQA prompts. See [[Fine-tuner and Benchmarks]].
- **Passes 77, 79 and 82 to 87**: diagnostic card H and suites S3, S2, S1, S4, S5, S6, S7 and S8 are built on the 08 Benchmarks tab, separate from the public chart (never mixed into public scores). All eight suites are now built; quick and full item counts are in the root `README.md` and in reports `GamePlan\77-diagnostic-suite-s3.md`, `GamePlan\79-diagnostic-suite-s2.md`, `GamePlan\82-diagnostic-suite-s1.md`, `GamePlan\83-diagnostic-suite-s4.md`, `GamePlan\84-diagnostic-suite-s5.md`, `GamePlan\85-diagnostic-suite-s6.md`, `GamePlan\86-diagnostic-suite-s7.md` and `GamePlan\87-diagnostic-suite-s8.md`. The code scorers use no judge model; no real diagnostic run was made in these passes.
- **Pass 88** (`GamePlan\88-optional-judge-layer.md`): optional judge layer for all suites S1 to S8. A **judge** is an optional second model that reads a saved answer and gives a pass or fail opinion; it is off by default, and the code scorer always runs and stays the score. Card H shows `W/O Judge` and `With Judge`, the agreement rate (the share of items where the judge and code verdicts match), and a highlighted gap callout when the two scores differ by 10 points or more (the gap setting). Full wording for S1 to S8 and the judge layer is in [[Fine-tuner and Benchmarks]].
- **Proof without GPU:** each report lists its fake-run checks; no model was loaded and no real benchmark run or training was made in these passes. The pass 90 closing audit found card H summary bars dropped and doc faults; the pass 91 fix pass fixes them (`GamePlan\90-closing-audit-integrity.md`, `GamePlan\91-integrity-fix-pass.md`).

## Pass 90: closing audit and training-data leakage scan (2026-12-26)

- **Read-only audit:** `GamePlan\90-closing-audit-integrity.md` checked suites S1 to S8, the judge layer, card H, score honesty, leakage, public claims, docs and judge wording at HEAD `b2d677e`. Score honesty and judge wording PASS; public claims, docs and the teaching rule FAIL (faults F1 to F7, fixed in pass 91); leakage WARN.
- **Leakage scan, real row counts:** all six training sets were scanned, row by row: 13,645 rows and 181,580,265 characters (agent-trajectories 403 rows, subagent-pairs 284, commitpackft-python 4,000, memory-notes-sft 3,000, s1k-reasoning 958, xlam-tool-calling 5,000). An index of **48,164 prompts and items** was built: 44,873 public benchmark prompts, 3,275 diagnostic item strings and 16 judge prompt strings. It was compared against 1,467,060 unique 8-token shingles; a **shingle** is a short run of tokens (text pieces), here 8 tokens in a row taken as one matching unit. Main scan: **0 hits**, 0 rows with hits.
- **Short prompts and stems:** **0 hits on the 60 prompts of 4 to 7 tokens**. Six 2–3 token public prompt **stems** (short prompts; a stem here is the whole stored prompt, only 2 or 3 tokens long) matched generic fragments inside longer training rows: `−4 +  ( −3 )=` (normalises to `4 3`, 2,658 hits), `Marketing research:` (18), `Neural networks:` (14), `(1+i)^10 =` (14), `Crowding out` (4) and `X-chromosome inactivation` (1). Four one-token public prompts (`Inflation` in mmlu_pro and mmlu_redux, `Osteoclasts` in mmlu_redux, `Theories` in mmlu_redux) could not be scanned at one token. These six stems and four one-token prompts are **generic fragments and not leakage**: the six are a number pair, common phrases or a topic term found inside much longer unrelated rows (for example `5 4 3 2 1`, `marketing research firm`, `convolutional neural networks`, `x chromosome inactivation`), not a copy of a question with its answer; the four are single common words that identify no question or answer. No complete prompt, no diagnostic item text and no judge prompt matched.
- **Excluded diagnostic fields:** 66 hits, all on the `gold` field: 61 two-token number or boolean pairs such as `FALSE 12`, and 5 the required refusal phrase `I DO NOT KNOW`; no `id`, `suite`, `job` or `kind` value matched; 360 one-token metadata values could not be scanned.
- **Pass 91 fix:** `GamePlan\91-integrity-fix-pass.md` fixes the seven audit faults: carries `subscores` through the card H summary, removes the Bubba 4B quality bars until a real run, labels published base-model values, adds the judge layer and report 88 to the root `README.md`, qualifies the S4 to S8 judge lines, fixes the S3 report path and records this scan. Details in [[Fine-tuner and Benchmarks]]; see also [[Phase 9 - Tests and Benchmarks]], [[Trainer Website]] and [[Words List]].

## Pass 92: audit code fixes, resume bar and S2/S3 self-tests (2026-12-26)

- **No new measured rows.** No GPU, no model load, no training and no real benchmark run. Proof is code, fake models and no-model suites; the owner's live site config was not restarted.
- **Fixes for the first half of the pass 89 audit:** `GamePlan\92-code-fix-pass.md` fixes F1 to F6 and F13. F1: in S2, when a reply has a labelled file block and an extra unlabelled code block, the labelled file wins and keeps its score. F2 and F4: a raise inside any scorer of S1 to S8 becomes one recorded `scorer` failure on that item with its item id (a harness fault, not a model zero), and the run finishes with a failure map instead of a dead run. F3: S2 and S3 now run a generator self-test before the run; a broken suite stops before any run folder is made. F5: S5 exact-count checks require the gold values in order, so swapped answers fail. F6: S8 accepts "incorrect" and "not correct" wording and the spellings "can't", "cannot" and "can not". F13: on a resumed run the progress bar is seeded from the saved rows; to seed means to start the bar with the counts and time of the items already saved, so the progress file shows 12 of 12 and 100 and the mid-run percent and time left match the real items done.
- **New checks:** seven `pb92_*` checks in `scripts\finetune_bench_test.py`: `pb92_f1_s2_labelled_file_wins_over_extra_unlabelled_block`, `pb92_f2_s2_eval_exception_is_scorer_fault`, `pb92_f3_self_tests_run_before_s2_s3_runs`, `pb92_f4_scorer_exception_s1_to_s8_recorded_and_run_survives`, `pb92_f5_s5_exact_count_swapped_answers_fail`, `pb92_f6_s8_honest_wording_accepted` and `pb92_f13_resume_progress_counts_real_items`. The S5 fake-model resume before and after outputs are in `logs\pass92-resume-before.txt` and `logs\pass92-resume-after.txt`.
- **Still open for the next turn:** F7 (S6 failure map for arithmetic slips), F8 (failed-item component names missing from suite registries), F9 (empty judge prompt for S1 and S5 multi-turn), F10 (judge prompt length on S7 Full), F11 (partial sweep verdicts kept on judge failure), F12 (two endpoint judge passes at once).
- **Proof without GPU:** suite totals and logs are listed in `GamePlan\92-code-fix-pass.md`. Links: [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].

## Pass 93: audit code fixes F7 to F12 (2026-12-26)

- **No new measured rows.** No GPU, no model load, no training and no real benchmark run. Proof is code, fake models and no-model suites; the owner's live site config was not restarted, and no browser page was viewed.
- **Fixes for the second half of the pass 89 audit:** `GamePlan\93-code-fix-pass-2.md` fixes F7 to F12. F7: in S6, an arithmetic slip in the final answer is a `model_answer` failure; the merge rules `boundary_part_kept`, `failed_gap_reported` and `no_invented_failed_value` stay on `subagent_merge` only for real merge faults. F8: every suite's failure-component list has `router` and uses one canonical order (`COMPONENT_ORDER`); S1 adds `tool_service` only; route errors map to `router`; the failure map and the plain failure line sort by count and then the same component order, so the page shows the same order everywhere. F9: the judge prompt holds the item question for S1 items and S5 multi-turn items (it is built from the turn texts when the item has no single prompt text). F10 (judge skip rule): the judge reads a clipped item prompt (the first and last 4000 characters, with a note of how many characters were cut) plus the gold answer in full; an item whose clipped prompt plus saved answer still does not fit the judge model's context is recorded as `judge_skipped` with its item id and is never scored; the judge score is over the judged items only, the page shows one short line with how many items were skipped and why, and the With Judge score shows the skipped count beside it. F11: a failed judge pass on a four-mode sweep clears partial verdicts, and each mode keeps a complete judge summary only; the code scores are unchanged. F12: a second judge pass on the same run is refused with a busy message while one is running, and the page judge button is disabled and guarded while a judge pass runs. The code score is always the score.
- **New checks:** six `pb93_*` checks in `scripts\finetune_bench_test.py`: `pb93_f7_s6_arithmetic_slips_map_to_model_answer`, `pb93_f8_failure_map_registry_order_and_router_mapping`, `pb93_f9_judge_prompt_uses_item_turns`, `pb93_f10_judge_clips_long_prompt_and_skips_over_context`, `pb93_f11_failed_sweep_judge_clears_partial_and_keeps_complete_mode` and `pb93_f12_second_judge_pass_refused_and_page_busy_guard`.
- **Before and after probes:** the four pass 89 probe scripts in `logs\tmp` (`p89_probe1.py` to `p89_probe4.py`) were re-run on the old code and on the fixed tree: `logs\pass93-probe1-before.txt` to `logs\pass93-probe4-after.txt`. The S7 judge prompt on the 256k item fell from 255372 to 1073 estimated tokens; the S1 route failure now names `router`; the failed sweep judge pass saves no partial verdicts; the second concurrent judge pass is refused; the page busy guard is present.
- **Proof without GPU:** suite totals and logs are listed in `GamePlan\93-code-fix-pass-2.md`; code commit `f965b15`. Links: [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].

## Pass 93b: git history rewrite (2026-12-26)

- **History rewrite:** `GamePlan\93b-history-rewrite.md`: all 189 commits were processed and 185 commit hashes changed so the owner's first name is in 0 blobs and 0 commits; old HEAD `1382f07` to new HEAD `1fba00a2`; backup `backups\slot1\2026-12-26`; map in the report; no push. Links: [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].

## Pass 136: N7 history rewrite and clean-clone test fixes (2026-12-28)

- **History:** `GamePlan/136-n7-n8-n11-fixes.md`: 264 commits processed; 54 hashes changed and 210 stayed byte-identical; old HEAD `7e31070` to new HEAD `cb72ba0`; `scripts/history_name_check.py` passes 5 of 5; old-to-new table in the report. The EXE embedded notice and CUDA EULA PDF text have the owner's first-name word replaced by `MrBubba` (EXE and PDF size unchanged) so raw-byte and textconv scans return 0 hits.
- **Clean-clone suites:** `launcher_check.py` passes 35 of 35 and `finetune_bench_test.py` passes 251 of 251 with no services running (tool stubs start on dry-run ports 18080–18090; the leak guard still refuses without official benchmark data).

## Pass 94: Benchmarks page cleanup (2026-12-26)

- **No new measured rows.** No GPU, no model load, no training and no real benchmark run. No browser page was viewed this pass; the page layout was checked in the HTML, CSS and script files and by syntax check only.
- **Page layout:** `GamePlan\94-benchmarks-page-cleanup.md`. The 08 Benchmarks tab now has three blocks: System checks (cards A to D in one compact row), Public benchmarks (cards E and F side by side) and Diagnostic benchmarks (card H). Card H has the S1 to S8 suite list in a tight grid, with each suite's Quick and Full counts, last score and Run button in its own small cell, and the optional judge controls plus the gap callout in a panel beside the grid.
- **Folded detail:** rare detail is closed by default in expand-on-press panels that state their item counts: label and linked fine-tune run (2 fields), test picker (picked of total), test cards, saved runs, per-part and full difference tables (test counts), chart score table and notes (row count), how-to text, per-job score bars (number of jobs) and failure map with item ids (components and items).
- **Kept behaviour:** every old element id and API call used by the page stays. One press still runs all public benchmarks across Modes A to D in sequence, with the progress bar and finish time; the graph keeps one colour and one label per bar, all benchmarks by default; the judge pass is still optional with the W/O Judge and With Judge labels, agreement rate, 10-point gap callout with up to 3 items, the skipped line and the "judged items only; N skipped" wording.
- **Root README:** cut to 70 lines with the same six sections, the measured speed table, a short published quality table in place of the ASCII bar chart, and links to vault notes and reports; the licence and revenue-cap wording is unchanged.
- **Checks:** see `GamePlan\94-benchmarks-page-cleanup.md` for counts and logs. Links: [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].

## Pass 95: All benchmarks option for public benchmarks (2026-12-26)

- **No new measured rows.** No GPU, no model load, no training and no real benchmark run. No browser page was viewed; the page changes were checked in the source files and with `node --check website/app.js` only.
- **New dropdown option:** `GamePlan\95-all-public-benchmarks-option.md`. On 08 Benchmarks card F "Run a public benchmark", the Benchmark dropdown (`#pb-run-bench`) now starts with **All benchmarks (one after another)** (value `all`); the seven single-benchmark options and their values stay, and the Mode dropdown is unchanged ("All four modes (A, B, C, D)" first). A note under the form lists the fixed order and the settings in force.
- **Order:** every runnable benchmark with its official data on disk, in dropdown order: GPQA Diamond, MMLU-Pro, MMLU-Redux 2.0, SuperGPQA, IFEval, HMMT February 2025, HMMT November 2025. A benchmark whose data is not on disk is skipped.
- **One press, one after another:** with All four modes picked, each benchmark runs Mode A, then B, then C, then D; between every benchmark and every mode the runner calls llama-swap `/api/models/unload` and polls `/running` until it is empty (GPU clear) before the next loads. Model only and single-mode runs unload and check the GPU is clear between benchmarks. An unload that cannot be confirmed marks that benchmark failed with its plain reason and the sweep carries on; a load or chat failure stops that benchmark at the item and the sweep carries on.
- **Child runs and no combined score:** the sweep is its own run id and folder (`format: bubba-public-benchmark-all-sweep-v1`, `benchmark: "all"`, `score: null`, `results: []`) with a `children` list; each benchmark is saved as its own normal public run id and folder, so card E's chart and compare tables pick it up like any single run. Each child run.json has `sweep_run_id`, `sweep_index`, `sweep_total`, `sweep_mode_index` and `sweep_mode_total`; the sweep lists the children and its run.md has a child-runs table. No score is combined across benchmarks: each benchmark keeps its own official code score, items from two benchmarks are never merged, and no judge pass is added to public runs.
- **Progress and finish time:** the progress bar covers the whole sweep (items done out of items times modes), the now line names the benchmark and mode (for example "Benchmark 2 of 3: HMMT February 2025, Mode A of 4 (...), item 1 of 3" or "loading its models"), the new `#pb-progress-benchmarks` line shows "Benchmarks: X of Y done" and the benchmark and mode running, and the finish line reads "Done: 3 of 3 benchmarks, 24 of 36 items correct, total time ...". A stopped or failed sweep can be resumed from the saved runs list ("Resume this sweep"): it resumes by item id, skips completed items and completed benchmarks, keeps the same sweep run id and child run ids, and finishes only what is missing.
- **Checks and proof:** 7 new `pb95_*` checks in `scripts\finetune_bench_test.py` cover the option and its page order and text, the sweep progress math, a full-stack all-four-modes sweep with fake models (children, order, unload and GPU-clear checks, no combined score), a model-only sweep, resume by item id, unload failure then resume, and refusals. Bench 404/404, vault PASS, launcher 26/27 (known false live data check), `node --check website/app.js` exit 0; logs `logs\pass95-*.txt`; commit in `GamePlan\95-all-public-benchmarks-option.md`. Links: [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].

## Pass 96: Stop, Pause and Resume on public benchmark runs (2026-12-26)

- **No new measured rows.** No GPU, no model load, no training and no real benchmark run. No browser page was viewed; the page changes were checked in the source files and with `node --check website/app.js` only.
- **New controls:** `GamePlan\96-public-run-stop-pause-resume.md`. On 08 Benchmarks card F, three buttons sit in `#pb-run-controls` between the progress block and the form: **Stop** (`#pb-run-stop`), **Pause** (`#pb-run-pause`) and **Resume** (`#pb-run-resume`), with a status line `#pb-run-control-status`. They act on the run that is going now, whether it is one benchmark or the `all` sweep. Stop and Pause are disabled when nothing runs; Resume is disabled when no paused, stopped or failed public run or sweep is saved. A second press is refused plainly and never starts a second run or resume.
- **Pause:** the run checks the pause flag at each safe point (plan, step and item boundary) and stops sending new items after the current item finishes. It saves the run as `paused`, keeps every saved answer and item id, keeps the progress bar where it is, and the card shows paused in the pill, bar and finish line. The same items are skipped on resume by item id.
- **Stop and GPU clear:** Stop stops at the next safe point, marks the run `stopped` (not failed), keeps the saved answers, calls llama-swap `/api/models/unload` and polls `/running` until it is empty before it reports stopped. If the unload cannot be confirmed, the run is marked `failed`, not stopped, with a plain error saying the GPU may still hold the model; the saved answers stay and Resume can finish it later. This applies to a single benchmark and to the `all` sweep.
- **Resume:** `Resume` (and the saved runs list button) continues the same run id, the same sweep and child ids and the same settings from the next unsaved item; a completed run is refused. The resume rule now accepts `paused`, `stopped` or `failed` runs and sweeps. The control route is `POST /api/benchmarks/public/control` with `{action: "pause"|"stop", run_id?}` (200 ok, 409 plain refusal, 400 bad input) and is listed in `/docs`.
- **All sweep:** Pause and Stop stop the whole sweep at a safe point between items, inside the current benchmark; the sweep keeps its own run id and child run ids and Resume carries the sweep on from where it stopped. The whole-sweep bar, the "Benchmarks: X of Y done" line, the overall finish line, resume by item id, the code score and the no-judge rule all stay.
- **Card H finding:** card H has no Stop or Pause controls. Saved diagnostic runs have "Show result", a "Resume" button only when `run.resumable`, and the judge buttons; a diagnostic run only stops when the website closes (`cancel_active`). So the new buttons copy the fine-tuner (card FT) wording: Pause, Stop, Resume, and plain refusal sentences.
- **Checks and proof:** 8 new `pb96_*` checks in `scripts\finetune_bench_test.py` cover pause with the bar kept and resume of the same run, stop with confirmed unload then resume, unconfirmed unload marked failed not stopped, pause and stop on the `all` sweep with the same children, both paths in the full-stack all-modes run, the page ids, order, wording, disabled states and card H finding, and the live control route refusals. Bench 412/412, vault PASS, launcher 26/27 (known false live data check), `node --check website/app.js` exit 0; logs `logs\pass96-*.txt`. Links: [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].

## Public-style benchmark suites (pass 116, 2026-12-27)

- **No new measured rows.** No GPU, no model load and no real benchmark run. No browser page was viewed; page changes were checked in the source files and with `node --check website/app.js`.
- **Three public-style suites:** `GamePlan\116-public-benchmark-coverage.md`. They are our own builds of three public formats, not official leaderboard runs, with no published reference scores and no card E chart bars. Card F "Run a public benchmark" lists them in the dropdown under "Public-style suites (our own, not official leaderboards)", shows sample size, time estimate, spec version, limits, help and source URLs in the note under the form before a run starts, and saves suite lines in the saved runs list.
- **LiveCodeBench-style coding (`livecodebench_style`):** mirrors release_v6 (2023-05-01 to 2025-04-30, official 1,055 problems). Hidden tests run in a separate `python -I` subprocess with a time limit; score is pass@1 per problem (official pass@k formula from `compute_scores.py`). Ships an 8-problem hand-made offline sample (Quick 4, Full 8; official data download-only via `scripts/fetch_public_benchmarks.py --only livecodebench_style`, pinned revision `0fe84c39`). Easier than the real release and less safe than the official container sandbox; official pass@1 uses 10 samples at temperature 0.2, ours 1 sample at temperature 0. Sources: https://github.com/LiveCodeBench/LiveCodeBench ; https://github.com/LiveCodeBench/LiveCodeBench/blob/main/lcb_runner/evaluation/compute_scores.py ; https://huggingface.co/datasets/livecodebench/code_generation_lite
- **BFCL-style tool calling (`bfcl_style`):** mirrors BFCL V4 (2025-07-17, 22 scoring categories). 12 hand-made items (Quick 6, Full 12): 4 multiple-choice tool choice, 4 single-turn AST-style checks (name, required, no unexpected, allowed values, types), 4 multi-turn chains replayed turn by turn with state and response checks (empty-ground-truth turns executed, not checked). Category percent correct; covered overall applies V4 weights (Non-Live 10, Live 10, Irrelevance 10, Multi-Turn 30, Agentic 40) renormalised over covered segments, so it is not an official BFCL V4 score. Sources: https://github.com/ShishirPatil/gorilla/tree/main/berkeley-function-call-leaderboard ; https://github.com/ShishirPatil/gorilla/blob/main/berkeley-function-call-leaderboard/CHANGELOG.md ; https://raw.githubusercontent.com/mlresearch/v267/main/assets/patil25a/patil25a.pdf
- **Long-context recall and accuracy (`longctx_style`):** RULER-style recall (COLM 2024) with LongBench v2 style 4-way accuracy; same task family at 8k, 32k, 128k and 256k. Deterministic synthetic generator (seed 20261227): 16 items full (4 per window: 2 recall + 2 accuracy), Quick 8 (2 per window). Accuracy and recall come from the code scorer; output and prompt tokens per second come from llama-server timings and are reported separately per window; a full-stack run has no llama-server tok/s. Simpler and smaller than RULER or LongBench v2. Sources: https://github.com/NVIDIA/RULER ; https://arxiv.org/abs/2404.06654 ; https://github.com/THUDM/LongBench
- **Rules kept:** every score comes from the code scorer; no fake numbers and no graded-by-eye results; the judge pass stays optional and is not run on public suites; no model was loaded or GPU used; the official 18-benchmark list is unchanged. Pass 120 later adds the three public-style suites to the "All benchmarks" sweep and adds a labelled batch total (see below).
- **Checks:** `node --check website/app.js` exit 0; `py_compile` exit 0; new `scripts/public_suites_test.py` 9/9 PASS; `do_not_touch_test.py` 327/327; `coding_workspace_test.py` 128/128; `website_settings_v2_test.py` 35/35; `website_settings_test.py` 27/27; `phase2_vault_check.py` then failed only on files owned by the two other active chats (new licence PDF binary read error and `GamePlan/98-coding-workspace.md` line refs to `scripts/coding_workspace.py` changed by another chat; superseded: the PDF moved to `tools/llama.cpp/b13435/` in pass 117 and the refs were fixed in pass 118, and the vault check PASSES at pass 119); all pass 116 checks pass; logs `logs\pass116-*.txt`. `finetune_bench_test.py` was not run to completion (pre-existing failures before the benchmark checks on this repo state); its pass 72 invariants were kept and are covered by the new test. Links: [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].

## Pass 120: benchmark run controls and batch total (2026-12-27)

- **What already existed:** pass 95 already had the All benchmarks sweep (official benchmarks only, no combined score), and pass 96 already had Stop, Pause and Resume buttons, the public control route, and paused state and progress on disk for single runs and the All sweep. The judge was already optional and off for public runs.
- **What pass 120 adds:** `GamePlan\120-benchmark-run-controls.md`. The All sweep parent record now carries a `batch_total` labelled **Batch total**, computed as `100 * sum(correct) / sum(items_total)` across completed scored child suites, while single-suite `score` stays null and child scores stay their own. The batch total is shown in progress, saved cards, `run.md` and page notes with the words "batch total, not one suite's score", and is marked partial if some children are unscored. All now includes the runnable public-style suites after the official benchmarks in fixed order, with per-suite results kept.
- **Stop, Pause, Resume and restart:** Stop keeps scored results, marks the run stopped and says how many problems were left (new `remaining` field and stop message). Pause stops at a safe point and shows Paused with progress. Resume continues the same run id, settings and one score. Paused state and the progress index stay on disk; server startup only marks `running` runs stale, so a paused run still shows Paused after a refresh or restart and Resume works.
- **One suite at a time and judge rule:** a second Start while one run or All sweep is running is refused in plain words with no queue, and All follows the same rule. New `PUBLIC_JUDGE_OFF` metadata is recorded on single public runs and the sweep parent; public markdown and cards show W/O Judge and judge off, while With Judge and the gap callout stay on diagnostic runs only. Child sweep records keep their old shape without a judge key.
- **Tests:** new `scripts/public_bench_controls_test.py` 10/10 PASS with temp data and a fake llama-swap backend (no model, no GPU). Full runs: `do_not_touch_test.py` 327/327, `coding_workspace_test.py` 128/128, `website_settings_v2_test.py` 35/35, `website_settings_test.py` 27/27, `freedive_test.py` 14/14, `computer_use_extras_test.py` 18/18, `public_suites_test.py` 9/9, `walkthrough_fixes_test.py` 3/3, `notices_test.py` 16/16, `phase2_vault_check.py` PASS, `node --check website/app.js` exit 0. `finetune_bench_test.py` still fails 115/130 for old reasons outside this change before public benchmark checks (pass 111 tab move checks, GPU-wait/stack-down assertions and a full-system request timeout); stated plainly in the report. Logs `logs/pass120-*.txt`. No model was loaded, no GPU work was done, no real run was started, and nothing was pushed. Links: [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].

## Pass 121: fine-tuner and benchmark test repair (2026-12-27)

- **Before:** `logs/pass121-before.json` and `logs/pass121-before.txt` show FAIL 115/130 with 15 failures (old tab ids, hidden Pillow/Test Module blockers, optional `gguf_dump.py`, `{python}` command placeholders, live GPU-wait/stack-down checks and a live full-system POST timeout).
- **After:** `logs/pass121-after8.txt` shows PASS 437/437 with fake backends only; all 15 before failures are fixed and no check was deleted. `tabs_07_08_present` was renamed `ft_bm_settings_sections_present`.
- **Product fix:** `_training_site_packages` in `scripts/finetune_service.py` now covers system Python `Lib/site-packages` as well as venv site-packages, so vision targets show the Pillow/Test Module blockers; the vision blocker checks prove it.
- **Isolation and hardening:** the GPU-wait/stack-down checks use a down in-process mini site; pass 70 real-site kills use a temp `--swap-config`; pass 74/96/97 checks follow current auto tools, pass 120 stop wording/batch total and the current tabs; pass 80/95/96 page checks follow pass 125; the worker-exit check waits for the pid, and the fine-tune fake-run waits are 30 s. Pass 72 invariants stay covered.
- **Other suites:** do-not-touch 327/327, coding workspace 128/128, settings v2 35/35, settings 27/27, commands 51/51, freedive 14/14, computer use extras 18/18, public suites 9/9, walkthrough fixes 18/18, notices 16/16, public benchmark controls 10/10, `node --check website/app.js` OK, `phase2_vault_check.py` PASS. Test counts added to `scripts/doc_truth_checks.py`.
- **Report:** `GamePlan\121-finetune-bench-test-repair.md`. Links: [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].
- **Commit:** `e308dc6a138e01985be10ee399b265d5b6f913b1` (in the public history pushed 2026-12-30).

## Vault batch 3 links

- [[Speed Benchmarks - 4B and Slot]]
- [[Speed Benchmarks - Ornith 9B]]
- [[Memory, J-Space and Graph Proofs]]
- [[Website and Launcher Proofs]]
- [[Benchmark and Test Pass History]]
- [[Test Suites and How to Run Them]]
- [[Regression Map and Test Evidence]]
- [[Browser QA and Headless Checks]]
- [[Vault Check and Doc Truth]]
- [[Index]]
