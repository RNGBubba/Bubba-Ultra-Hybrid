---
aliases:
  - phase-2-load
  - phase-2
---

# Phase 2 - Load Bubba 4B

Status: **done (2026-12-18)**. Machine log times 2026-12-17 19:00–19:49 (includes the focused #32348 retest). Next: Phase 3, drafter slot and router; see [[Drafter Slot]]. **Phase 9 final-build re-check (Part 1, 2026-12-19):** the Phase 2 rows and pre-flight were measured again on the exact final build. Where numbers differ, the final-build numbers in [[Benchmarks]] (Phase 9 section) and [[Phase 9 - Log]] replace the Phase 2 numbers as the current record; the Phase 2 numbers below stay as the Phase 2 history.
Part: Work on the project. Folder: `80 Work on the project\Phases\`.
Full record: [[Phase 2 - Log]]. Rows: [[Benchmarks]]. Bug checks: [[Llama.cpp Pre-flight]].

## 1. What this phase does (plain words)

Phase 1 installed the engine and proved that each model file loads. Phase 2 is the first real test of Bubba 4B, the main brain. In plain words: load it on the graphics card (GPU) with CUDA, use it like a normal assistant, and measure how fast and how large it is as the input grows from a few pages to a full 256k-token book.

A **token** is a small piece of text (about 3–4 characters in English). **Context** is how many tokens the model can see at once. **tok/s** is output tokens per second. **KV cache** is the model's working memory for the tokens it has read; here it is stored in `q8_0` (8-bit) form, which is half the size of normal 16-bit fp16. [[Words List]] explains every term.

## 2. What the plan asked for, and the result

| # | Plan requirement (Phase 2) | Done? | Result and evidence |
| --- | --- | --- | --- |
| 1 | Load Bubba 4B on CUDA | Yes | Loaded with llama.cpp build b13435 (`0c93da0d7`), RTX 3060, all 33 layers on GPU. 4k load-to-health 3.57 s; 256k load-to-health 3.56 s. Logs: `logs/phase2-functional.txt`, `logs/phase2-server-bench-256k-plain.log`. |
| 2 | Chat with thinking on and off | Yes | Thinking on: 531 chars of reasoning, answer `42`, 192 completion tokens, 2.49 s, 78.85 tok/s. Thinking off: no reasoning, answer `42`, 3 tokens, 0.11 s. Toggle works (#20182 PASS). |
| 3 | One tool call with thinking on/off and prompt cache on/off | Yes | 8 requests (2 identical each, 4 combinations): all returned a valid `get_weather({"city":"Paris"})` tool call, no XML, no raw tool text. Cache-on second requests reused cache (306–308 tokens). Follow-up turn answered "The current weather in Paris is sunny with a temperature of 22°C." (#20614, #20837 PASS). |
| 4 | One image question | Yes | Generated a white image with a red square; answer `red` (HTTP 200, 0.29 s, thinking off). Needed the vision projector `mmproj-Qwen3.5-4B-Q8_0.gguf`, downloaded for this test. |
| 5 | Run the llama.cpp bug pre-flight table | Yes | Every Phase 2 item run. PASS: #20182, #20614, #20837, #20861 (not reproduced), #21919, #24737. #32348: PASS on retest with a realistic weather prompt (thinking off and on, cache reused, valid tool call); edge case: unrelated greeting + `tool_choice=required` + thinking on wrote prose and hit 512 tokens (cache on and off, not a cache bug). Not yet run: #20833 (2B, Phase 3), Ornith (Phase 4). Full table: [[Llama.cpp Pre-flight]]. |
| 6 | Load 256k with q8_0 KV, check VRAM | Yes | 256k loaded. Server buffers 8773.19 MiB = 9.20 GB (8.57 GiB); whole GPU used 9392 MiB at load, 9388 MiB max in runs. Plan estimate was 7.9 GB, so about 1.3 GB higher; still fits 11.0 GB usable. |
| 7 | Long-prompt tokenizer crash #21919 check | Yes | 256k first: 261,087-token prompt, 3 plain + 3 MTP runs, all HTTP 200, no crash. Then 128k: 130,017-token prompt, 3 runs, all HTTP 200. PASS. |
| 8 | Measure tok/s and VRAM at 4k, 32k, 128k, 256k; 3 runs each; all kept | Yes | 4k 74.73; 32k 57.90; 128k 32.18; 256k plain 19.95 tok/s (means). VRAM max 3830 / 4448 / 6560 / 9388 MiB whole GPU. All 15 run responses plus 3 MTP responses kept in `logs/bench-responses/`. **Workload limit:** rows use the long-read prompt only, not plan §8's full four-prompt set (short chat, code task, tool call, long read); those three were not timed in Phase 2 (Phase 3 added them at 4k only; 32k–256k still missing). Full table and method: [[Benchmarks]]. |
| 9 | Test MTP at 256k if the plan asks | Yes | Plan asks. Used the separate official head `mtp-Qwen3.5-4B-Q4_0.gguf` with `--spec-type draft-mtp`. 3 runs: 24.31, 24.13, 24.22 tok/s (mean 24.22), acceptance 62.9% (83/132) each run. Whole-GPU VRAM max 10382 MiB. Fits 11.0 GB usable; leaves 1906 MiB of 12288 MiB free. |
| 10 | Compare each point with the 50 tok/s floor | Yes | Plan §8 sets the 50 tok/s floor at 4k and 32k only: both PASS (4k 74.73, 32k 57.90, long-read workload). All long-context points are below 50: 128k 32.18, 256k plain 19.95, 256k MTP 24.22; plan §10 leaves the long-context floor decision open. 200–300 tok/s stretch at 256k not met. |
| 11 | Write first benchmark rows and pre-flight table in the vault | Yes | [[Benchmarks]] has the rows and method; [[Llama.cpp Pre-flight]] has the table. The plan's `GamePlan/benchmarks.md` was not edited (plan folder is read-only); rows live in the vault note as the owner rule says. |
| 12 | Clean up: unload, no llama process left | Yes | At 2026-12-17 19:39:19: 0 `llama-server` processes, 0 listeners on 8080–8085, GPU used 481 MiB (idle; desktop apps included). Log: `logs/phase2-clean-stop.txt`. |

## 3. Numbers at a glance

All rows: 4B Q4_K_M, q8_0 KV, `-fa on`, CUDA, 3 runs mean, whole GPU includes desktop apps. Workload: long-read prompt only. Full detail in [[Benchmarks]]. The 50 tok/s floor applies at 4k–32k (plan §8); 128k and 256k are below 50 and the long-context decision is open (§10).

| Context | Mode | Output tok/s (mean) | Prompt tok/s | Whole request (s) | GPU max (MiB) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | plain | 74.73 | 2941.3 | 2.77 | 3830 | PASS (floor) |
| 32k | plain | 57.90 | 2638.4 | 14.25 | 4448 | PASS (floor) |
| 128k | plain | 32.18 | 1588.4 | 85.96 | 6560 | Below 50 (open §10) |
| 256k | plain | 19.95 | 1029.8 | 260.22 | 9388 | Below 50 (open §10) |
| 256k | MTP | 24.22 | 892.3 | 298.16 | 10382 | Below 50 (open §10) |

MTP raised output speed by 21.4% but slowed prompt reading by 13.4% and made the whole request 14.6% longer. For one long prompt plus 128 output tokens, MTP did not save time at 256k.

## 4. What went differently from the plan

- **Two extra model files were needed.** (1) The 6 Phase 1 GGUFs had no vision projector, so the image test needed `mmproj-Qwen3.5-4B-Q8_0.gguf` (0.367 GB). (2) The chosen main 4B Q4_K_M GGUF has no MTP layer tensors, so MTP needed the separate official head `mtp-Qwen3.5-4B-Q4_0.gguf` (0.436 GB). Both came from the official ggml-org Qwen3.5-4B repo and their SHA-256 values match the Hugging Face LFS entries (`logs/phase2-extra-models-sha256.txt`). Model folder is now 8 files, 12.71 GB.
- **256k VRAM was higher than the estimate.** The plan estimate was 7.9 GB. Measured server buffers at 256k are 8773.19 MiB (9.20 GB), and whole-GPU `nvidia-smi` reads 9388 MiB. The server compute buffer alone is 1339.02 MiB at 256k, not the ~0.8 GB total overhead assumed in the estimate. It still fits 11.0 GB usable VRAM, but headroom is small.
- **Benchmark workload is only the long-read type.** Plan §8 names a fixed prompt set (short chat, code task, tool call, long read). Phase 2 measured the long-read type at all four contexts. Chat and tool calls were tested for correctness, not timed as rows. The 4k/32k floor PASS holds for the long-read workload; the other three prompt types are still untested as rows.
- **Speed is below 50 tok/s at 128k and 256k.** Plan §8 sets the 50 tok/s floor at 4k and 32k (both pass) and keeps the long-context floor question open (§10). Measured: 128k 32.18, 256k plain 19.95, 256k MTP 24.22. mrbubba needs to decide whether 50 tok/s is hard at long context or soft there; do not treat these as plan-defined floor FAILs before that decision.
- **MTP fits at 256k but has a prefill/wall-time cost.** 10382 MiB whole GPU, +994 MiB over plain. Output is faster, prefill is slower, whole request takes 38 s longer. Also the MTP head is a separate file, not "inside the main model".
- **Pre-flight edge case, not a cache bug:** #32348 retest with a realistic weather prompt PASSES on 4B with thinking off and on (cache reused, valid tool call). Edge case: `tool_choice=required` with an unrelated greeting and thinking on writes prose and hits `max_tokens=512` with 0 calls (both cache on and off); use a prompt that matches the tool.
- **Phase 2 did not edit the llama-swap config.** Tests started `llama-server.exe` directly on `127.0.0.1:8081`; one model at a time. `config/llama-swap.yaml` is still the Phase 1 draft. llama-swap integration and the slot model belong to Phase 3.

## 5. What Phase 3 needs from here

1. **Slot model and config.** Add `drafter.model` and generate the drafter slot entry in `config/llama-swap.yaml` (port 8082). Test both Bubba 0.8B and Bubba 2B in the slot with drafting off and with `draft-simple`.
2. **MTP in the slot tests.** The MTP smoke at 4k passed (97.34 tok/s on 64 tokens, 33/90 draft accepted; not a benchmark row). At 4k and 32k, compare plain, `draft-simple` with the slot model, and `draft-mtp` with the separate head file (`mtp-Qwen3.5-4B-Q4_0.gguf`, `--spec-draft-type-k q8_0 --spec-draft-type-v q8_0`, `--spec-draft-n-max 3` worked).
3. **Mode D at 256k (router only).** Plain 256k uses 9388 MiB whole GPU, leaving 2900 MiB free on the card. The plan's 1.4 GB estimate for the slot may fit but is tight. MTP at 256k already uses 10382 MiB, leaving 1906 MiB free, so MTP + slot at 256k is a tight risk; measure it, do not assume it fits.
4. **Pre-flight #20833 on the 2B slot model** (thinking toggle). #32348 on Ornith is Phase 4; final rerun Phase 9.
5. **Cold load time from disk** through llama-swap (start to first health check) for each mode; Phase 3.
6. **Plan corrections for the next draft:** measured 256k VRAM (9.20 GB server buffers, 9388 MiB whole GPU plain, 10382 MiB MTP), separate MTP head file, 12.71 GB models (8 files), and measured speeds below 50 at 128k/256k (long-context floor decision open, §10). These are suggestions for the owner; the plan file was not edited.
7. **Benchmark prompt set.** Plan §8 asks for short chat, code task, tool call and long read. Phase 2 rows cover long read only. Add the other three prompt types in Phase 3 or Phase 9, or agree with mrbubba that the long-read row is the main one.

## Links

- [[Phase 2 - Log]]
- [[Benchmarks]]
- [[Llama.cpp Pre-flight]]
- [[Main Brain - Bubba 4B]]
- [[Engine]]
- [[Server and Ports]]
- [[Drafter Slot]]
- [[Phase 1 - Build and Server]]
- [[Phase 1 - Log]]
- [[Words List]]
- [[Index]]
