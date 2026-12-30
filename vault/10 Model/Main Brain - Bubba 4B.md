# Main Brain - Bubba 4B

Status: **Phase 2, Phase 3 and Phase 4 tested** (2026-12-18). Real loads, chat, thinking, tool call, image, bug pre-flight and 4k–256k speed/VRAM rows are in this note and [[Benchmarks]]. Phase 3 added the drafter slot beside 4B, Mode A/D/E loads through llama-swap, draft rows at 4k/32k and the 4k short-chat/code-task/tool-call rows. **Phase 4** added Ornith entries and swapped sets beside 4B (Mode B: `bubba-4b-coding` plain 32k + `bubba-9b`; Mode C: `bubba-9b-long` at 262144 context). Later phases: memory (done Phase 5), J-Space (done Phase 6), graph (done Phase 7), website (done Phase 8; real 4B served the tool-loop chats in the live plan test — timings and checks are in [[Benchmarks]] and [[Phase 8 - Log]]), final reruns (Phase 9: Parts 1, 2A, 2B and 3 complete, 2026-12-20; results in the Phase 9 sections below and in [[Phase 9 - Log]]; Part 3 mode budgets: A PASS 7965 MiB / 13.93 GB, B FAIL on the 11250 MiB GPU mark 11356 MiB with RAM PASS 17.89 GB, C PASS 11814 MiB, D PASS 10622 MiB).
Part: Model. Folder: `10 Model\`.

Bubba 4B is the main brain: the model that answers most requests. Its upstream model is Qwen3.5-4B. It handles chat, planning, tool use, image input and reading up to 256k context (all the text a model can see at one time). Plain meanings of the words here are in [[Words List]].

- **Licence:** upstream Qwen3.5-4B is listed as Apache-2.0 on its model card (read 2026-12-17; https://huggingface.co/Qwen/Qwen3.5-4B); renamed to Bubba 4B, weights unchanged; the upstream licence text is not on disk, so it is not quoted here — see `MODEL-LICENCES.md` and `NOTICE` at the project root.

## Facts from the plan (draft 4) — estimates before Phase 2

- Memory use: 3.7 GB VRAM at 4k context (estimate). VRAM is memory on the graphics card (GPU).
- Long context: at 256k with `q8_0` KV cache it is 7.9 GB (estimate). `q8_0` is 8-bit storage for the cache, about half the size of normal fp16.
- Default loaded set (Mode A): Bubba 4B + the drafter slot = 5.1 GB (estimate). **Measured in Phase 3** (whole GPU, 32k context for 4B + 4k slot): 5199 MiB with Bubba 0.8B, 5919 MiB with Bubba 2B. With `draft-mtp` added: 5792 MiB (0.8B slot).
- At 256k the drafter slot is router only (Mode D) or off (Mode E). Measured in Phase 3: Mode E (4B 256k alone) 9368 MiB; Mode D 10131 MiB (0.8B slot) / 10851 MiB (2B slot, tight). The plan says the built-in MTP head is the draft option at 256k. Phase 2 found the chosen GGUF needs a separate official MTP head file (see below). Mode D is kept plain (no MTP).
- Source: `<project folder>\GamePlan\01-gameplan.md` §2–§4.

## What Phase 2 measured on this PC

### Files on the local drive

| File | Bytes | Size | Notes |
| --- | --- | --- | --- |
| `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | 3.03 GB | Main model, Q4_K_M, ggml-org repo, SHA-256 starts `217002fa8008`. The plan's 2.74 GB size estimate was not the ggml-org file size (noted in Phase 1). |
| `mmproj-Qwen3.5-4B-Q8_0.gguf` | 366,894,560 | 0.367 GB | Vision projector added in Phase 2 from the same official repo, SHA-256 `5a5ba634…`. Needed for the image question; Phase 1's 6 files did not include it. |
| `mtp-Qwen3.5-4B-Q4_0.gguf` | 436,417,984 | 0.436 GB | Separate MTP head added from the same official repo, SHA-256 `ed8be990…`, needed for the MTP test at 256k. |

The main 4B Q4_K_M GGUF contains **no MTP layer tensors** (header check: 426 tensors, `block_count = 32`, 0 tensors named `blk.32.*` / `nextn.*`, no `nextn_predict_layers` key). The official repo ships the MTP head as the separate `mtp-*.gguf` file above (15 MTP tensors, `block_count = 33`, `nextn_predict_layers = 1`). llama.cpp b13435 loaded it as the draft model with `--spec-type draft-mtp --spec-draft-model ...`. This differs from the plan wording "head inside the main model, no extra model"; revise the plan in the next draft if one-file MTP is wanted (for example an MTP-enabled GGUF that contains the head).

### Load and VRAM (whole GPU, `nvidia-smi memory.used`, includes desktop apps at 481–500 MiB idle)

| State | KV type | Whole-GPU used | Notes |
| --- | --- | --- | --- |
| 4k, functional chat server | fp16 | 3899 MiB | Close to the 3.7 GB estimate; RAM used 10.96 GB. |
| 4k, benchmark | q8_0 | 3830 MiB max | Server buffers: model 2881.17 + KV 68.00 + RS 201.00 + compute 75.08 MiB. |
| 32k, benchmark | q8_0 | 4448 MiB max | Server buffers sum 3841.69 MiB. |
| 128k, benchmark | q8_0 | 6560 MiB max | Server buffers sum 5955.19 MiB. |
| 256k plain, benchmark | q8_0 | 9388 MiB max | Server buffers sum 8773.19 MiB = 9.20 GB (8.57 GiB), higher than the 7.9 GB plan estimate. Still fits 11.0 GB usable (11250 MiB free at idle). |
| 256k MTP, benchmark | q8_0 main + draft | 10382 MiB max | Fits 11.0 GB usable; leaves 1906 MiB of 12288 MiB free including desktop apps. About 974–994 MiB more than plain. |
| 4k with vision projector | q8_0 | 4419 MiB after load, 4445 MiB after image | About 593–615 MiB more than 4k text-only q8_0. The projector's compute buffer is 223.30 MiB plus its weights. |

Why 256k VRAM was higher than the estimate: the server compute buffer at 256k is 1339.02 MiB (the plan's estimate assumed about 0.8 GB total runtime overhead), and the q8_0 KV buffer is 4352.00 MiB (4.25 GiB). The sum is 8773 MiB (9.20 GB), plus desktop apps gives 9388 MiB whole GPU. The plan's 7.9 GB estimate was low by about 1.3 GB, but it still fits the card.

### Speed (3 runs each, all kept; full table and method in [[Benchmarks]])

**Workload limit:** these rows use one workload type only: a long-read prompt near the context limit plus 128 forced output tokens. Plan §8 names four prompt types (short chat, code task, tool call, long read); Phase 2 timed only long read; **Phase 3 added short-chat, code-task and tool-call rows at 4k** (see Phase 3 additions below); 32k–256k for those three types are not benchmarked yet.

| Context | Mode | Mean output tok/s | Min–max | Prompt tok/s | Whole request wall (s) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- |
| 4k (4096) | plain, q8_0 | 74.73 | 73.96–75.36 | 2941.3 | 2.77 | **PASS** (floor) |
| 32k (32768) | plain, q8_0 | 57.90 | 57.72–58.11 | 2638.4 | 14.25 | **PASS** (floor) |
| 128k (131072) | plain, q8_0 | 32.18 | 32.15–32.21 | 1588.4 | 85.96 | **Below 50** (floor not set at 128k; open §10) |
| 256k (262144) | plain, q8_0 | 19.95 | 19.88–19.99 | 1029.8 | 260.22 | **Below 50** (floor not set at 256k; open §10) |
| 256k (262144) | MTP, q8_0 | 24.22 | 24.13–24.31 | 892.3 | 298.16 | **Below 50** (floor not set at 256k; open §10) |

MTP at 256k raised output speed by +21.4% (acceptance 62.9%, 83 of 132 draft tokens accepted each run) but slowed prompt reading by -13.4% and made the whole request 14.6% longer. It did not save total time for one long prompt plus 128 output tokens. Plan §8 sets the 50 tok/s floor at 4k and 32k only; 4B passes both. All long-context points are below 50 (128k 32.18, 256k plain 19.95, 256k MTP 24.22). The long-context floor decision stays open (§10).

### Functional tests and pre-flight (details and logs in [[Llama.cpp Pre-flight]])

- **Chat with thinking on:** HTTP 200, `reasoning_content` 531 chars, answer `42`, 192 completion tokens, 2.49 s; predicted 78.85 tok/s (functional check, not a benchmark row).
- **Chat with thinking off** (`chat_template_kwargs.enable_thinking=false`): HTTP 200, no reasoning content, answer `42`, 3 completion tokens, 0.11 s. Toggle works (#20182 PASS).
- **Tool calls:** thinking on/off × prompt cache on/off, 2 requests each: all 8 returned a valid `get_weather({"city":"Paris"})` tool call, no XML in text, cache reused on cache-on second requests (#20614 PASS, #20837 PASS). A tool follow-up turn with result `{"temp_c":22,"condition":"sunny"}` got the answer "The current weather in Paris is sunny with a temperature of 22°C."
- **Image question:** with the Q8_0 projector loaded, a generated white image with a red square was answered `red` (HTTP 200, 0.29 s, thinking off). PASS.
- **Prefill with thinking on (#20861):** HTTP 200, no 400 error; answered the planets question. PASS (not reproduced).
- **`tool_choice=required` with cache reuse (#32348):** PASS on a realistic weather prompt with thinking off and on (6/6 requests returned `get_weather({"city":"Paris"})`; cache-on second request reused cache, `cache_n=289`). Edge case: an unrelated greeting ("Hello, how are you?") with `tool_choice=required` and thinking on wrote prose and hit 512 output tokens with 0 tool calls (cache on and off, so not the cache bug). Use a prompt that matches the declared tool.

### Long prompt (#21919)

- 256k first: 261,087-token prompt passed 3 plain runs and 3 MTP runs (HTTP 200, no crash; server stayed alive).
- Then 128k: 130,017-token prompt passed 3 runs (HTTP 200).
- Build b13435 includes the #21919 fix (PR #22110, released b9148). PASS.

## Phase 3 additions (drafter slot beside Bubba 4B)

Phase 3 added the slot beside 4B and tested drafting on 4B. Details: [[Drafter Slot]]; rows: [[Benchmarks]]; log: [[Phase 3 - Log]].

| Through llama-swap (plain 4B unless noted) | Bubba 0.8B slot | Bubba 2B slot |
| --- | --- | --- |
| Mode A loaded (4B 32k + slot 4k) whole GPU | 5199 MiB (7089 free); RAM 12.12 GB | 5919 MiB (6369 free); RAM 12.78 GB |
| Mode E (4B 256k alone) | 9368 MiB (2920 free) | 9368 MiB |
| Mode D loaded (4B 256k + slot router) | 10131 MiB (2157 free); RAM 12.34 GB | 10851 MiB (1437 free); RAM 12.98 GB (tight) |
| Cold load 4B (32k) / slot / 4B-256k / slot-256k | 4.293 / 2.259 / 4.276 / 2.287 s | 4.32 / 2.272 / 4.295 / 2.338 s |
| Swap back Mode D → Mode A (4B, then slot) | 4.741 s + 2.288 s | 4.726 s + 2.306 s |
| Final config with MTP + 0.8B slot (Mode A) | 5792 MiB; cold 4B 5.263 s + slot 2.286 s; 64-token chat 105.76 tok/s (`draft_n=79`, accepted 36) | — |

**Drafting on 4B (direct server, long-read prompt, 3 runs each, all kept):**

| Context | Mode | 0.8B slot tok/s (vs off) | 2B slot tok/s (vs off) | Wall s 0.8B / 2B | GPU max MiB 0.8B / 2B | Acceptance |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | off | 75.19 | 75.09 | 2.73 / 2.73 | 3822 / 3822 | — |
| 4k | draft-simple | 39.96 (-46.9%) | 36.59 (-51.3%) | 4.49 / 4.97 | 4436 / 5152 | 43.31% / 46.34% |
| 4k | draft-mtp | 96.03 (+27.7%) | 96.45 (+28.4%) | 2.47 / 2.46 | 4292 / 4292 | 39.66% / 39.66% |
| 32k | off | 58.32 | 58.36 | 14.18 / 14.18 | 4440 / 4440 | — |
| 32k | draft-simple | 28.71 (-50.8%) | 27.03 (-53.7%) | 20.01 / 22.03 | 5228 / 5944 | 35.61% / 37.98% |
| 32k | draft-mtp | 73.18 (+25.5%) | 73.50 (+25.9%) | 15.13 / 15.16 | 4966 / 4966 | 48.39% / 48.39% |

- `draft-mtp` (separate MTP head) is the drafting winner: +25.5–28.4% output tok/s. Whole request is 9.5–9.9% shorter at 4k, but 6.7–6.9% longer at 32k long-read because prompt reading is 10.5–10.6% slower. MTP numbers are the same for both slot models because the head drafts, not the slot.
- `draft-simple` (slot model as drafter) is about half speed and is not used. Tokenizer matched in the logs: main and draft both BPE, `n_vocab` 248320, `pre qwen35`; draft loaded and tokens accepted > 0. One small difference: `padding_token_id` 248044 (4B) vs 248055 (0.8B/2B), did not stop speculation.
- **Extra 4k prompt-type rows (4B, 3 runs each, long-read method):** short chat 78.83 tok/s (prompt 477.0 tok/s, wall 1.72 s, GPU 4028 MiB, RAM 11.15 GB); code task 78.30 (prompt 590.6, wall 1.74 s, GPU 3892, RAM 11.16); tool call 79.88 (prompt 1843.1, wall 0.51 s, GPU 3895, RAM 11.07; 26 output tokens, `finish_reason=tool_calls`, 3/3 valid). All pass the 50 tok/s floor at 4k.
- One tool-call try failed: `ignore_eos=true` with a tool grammar gives HTTP 400 `EOG tokens cannot be banned when a grammar is set`; the row allows EOS and was rerun. Failed attempts kept in `logs/phase3-extra-bench-failures.txt`.
- **128k + slot (plan §4.2 note, direct server, added after audit):** 4B at 128k plain + slot at 4k: whole GPU 7316 MiB with 0.8B slot (RAM 12.00 GB), 8038 MiB with 2B slot (RAM 12.71 GB); chat `4`; router classify worked. Both fit under 11250 MiB; the 10.9 GB estimate was high. Not through llama-swap; no speed row.

## Phase 4 additions (Ornith swap beside 4B)

Phase 4 added Bubba 9B (Ornith) entries and swapped sets. Details: [[Ornith - Bubba 9B]], [[Phase 4 - Ornith Swap]], [[Phase 4 - Log]]; rows: [[Benchmarks]].

| Through llama-swap (Phase 4 system test; initial config with Ornith MTP off) | Whole GPU | RAM |
| --- | --- | --- |
| Mode A loaded (`bubba-4b` 32k with MTP + `bubba-slot` 0.8B 4k) | 5780 MiB (6508 free) | 12.66 GB |
| Mode B loaded (`bubba-4b-coding` plain 32k + `bubba-9b` Ornith 32k) | 10371 MiB (1917 free) | 16.42 GB |
| Mode C loaded (`bubba-9b-long` Ornith 262144 ctx, q8_0 KV) | 11339 MiB (949 free) | 13.29 GB |
| Cold load `bubba-4b` / `bubba-slot` / `bubba-9b` / `bubba-4b-coding` / `bubba-9b-long` | 5.293 / 2.317 / 5.794 / 4.306 / 5.738 s | — |
| Swaps: A→B 10.100 s; B→A 8.185 s; A→C 5.738 s; C→A 8.123 s | all under the 30 s budget | — |

- Mode B uses a separate plain 4B ID (`bubba-4b-coding`, 32k, no drafter, no MTP head) so the 4B fits beside Ornith. Mode C is one Ornith ID at 262144 context with `q8_0` KV, so it covers 128k and 256k.
- Router reach: a heavy coding prompt (r07) routed to Mode B (`bubba-4b-coding` + `bubba-9b`, `available: true`); the request sent to `bubba-9b` swapped Mode A out and Ornith answered. A normal prompt (r01) routed to Mode A and the request stayed on `bubba-4b` with no Ornith process loaded. Router suite 10/10 fixed + 4/4 extra PASS.
- **Final config check** (`logs\phase4-final-check.txt` / `.json`): `bubba-9b` MTP on, `bubba-9b-long` MTP off; config valid (7 models). Mode A 5810 MiB whole GPU, RAM 13.51 GB; swap A→B: `bubba-9b` 5.721 s (chat 7 × 6 → 42, `draft_n=2`, accepted 2), `bubba-4b-coding` 4.307 s → **Mode B 10733 MiB (1555 MiB free), RAM 17.60 GB**; swap back B→A: 5.865 + 2.317 s → 5789 MiB; unload 0.052 s; clean stop (0 processes, GPU 544 MiB).
- **Open decision for mrbubba:** keep `draft-mtp` on or set `drafting.mode = "off"` (32k long-read whole request is 6.7–6.9% longer with MTP while output is 25.5–25.9% faster). See [[Open Decision - 32k MTP Trade-off and Plan Fixes]].

## Phase 9 final-build re-check (Part 1, 2026-12-19)

Final-build rows (llama.cpp build 13435, final config unchanged, long-read prompt, 3 runs each, all kept; full method and evidence in [[Benchmarks]] and [[Phase 9 - Log]]). **Numbers are medians** (the Phase 2 table above used the 3-run mean).

| Context | Mode | Median tok/s | Runs (tok/s) | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4k | plain | **77.68** | 77.418 / 77.680 / 78.051 | 3144.5 | 2.62 | 3771 | 8.60 | **PASS** |
| 4k | MTP | **100.69** | 100.688 / 99.169 / 101.271 | 2863.1 | 2.36 | 4229 | 9.17 | **PASS** |
| 32k | plain | **59.94** | 59.937 / 60.328 / 59.822 | 2730.3 | 13.76 | 4377 | 8.65 | **PASS** |
| 32k | MTP | **75.82** | 75.767 / 75.816 / 76.219 | 2444.8 | 14.68 | 4903 | 9.19 | **PASS** |
| 128k | plain | **31.45** | 31.441 / 31.510 / 31.449 | 1548.1 | 88.19 | 6535 | 9.67 | **FAIL (below 50; floor open §10)** |
| 256k | plain | **19.60** | 19.603 / 19.539 / 20.038 | 1006.7 | 266.17 | 9352 | 9.86 | **FAIL (below 50; floor open §10)** |
| 256k | MTP | **24.29** | 24.287 / 24.276 / 24.299 | 893.4 | 297.83 | 10251 | 9.37 | **FAIL (below 50; floor open §10)** |

- The 4k/32k rows were measured 2026-12-18 15:19–15:21 on a quiet GPU (idle 409–422 MiB); the 128k row was measured 2026-12-19. RAM readings are lower than Phase 2 (8.6–9.7 GB vs 11+ GB) because fewer desktop apps were open; model buffers are the same.
- **MTP at 4k/32k:** output is faster (+29.6% at 4k, +26.5% at 32k) but prompt reading is slower and the 32k whole request is 0.92 s longer (14.68 vs 13.76 s). The 32k MTP trade-off decision stays open; no config change was made.
- **Floor:** 4k and 32k pass plain and MTP. 128k is below 50 (FAIL against the 50 mark; the long-context floor question in plan §10 stays open).
- **Pre-flight on the final build (2026-12-19):** 4B #24737, #20182, #20614/#20837 (8/8), tool follow-up, #20861, #32348 realistic prompt and the image question (`red`) PASS; the #32348 unrelated-greeting edge case still fails with thinking on (0 tool calls, 512 tokens; thinking off calls the tool with city New York). See [[Llama.cpp Pre-flight]].
- **Prompt-type rows (final build):** 4B short-chat, code-task and tool-call at 32k, 128k and 256k: 9/9 PASS, medians 77.0–78.3 tok/s, 3/3 valid tool calls; whole GPU 4313–4317 MiB at 32k → 9245–9249 MiB at 256k; RAM 8.57–8.98 GB. Output speed is flat across context.
- **Mode D with MTP (final build, loaded directly):** 4B 256k + MTP head + 0.8B slot fits: whole GPU **10998 MiB** (252 MiB under the 11250 mark, 1290 MiB card free), RAM 9.97 GB; 3 short chats at 64 tokens median **117.15 tok/s** (acceptance 52.78%), slot chat OK. Final config unchanged (Mode D stays plain). Details: [[Benchmarks]], [[Phase 9 - Log]].
- **Part 3 mode budgets with website + graph + J-Space + memory live (2026-12-20, one pass, no game running, idle GPU 730 MiB from desktop apps):** Mode A PASS 7965 MiB / 13.93 GB (loads 4.264 + 2.315 s, memory search GPU 3.319 s); Mode B **FAIL on the 11250 MiB whole-GPU mark** 11356 MiB (106 over; 932 MiB card free; RAM 17.89 GB PASS) — baseline 11170 MiB because desktop apps held 730 MiB idle GPU, pair CPU child +186 MiB; Mode C PASS 11814 MiB (474 card free) / 14.52 GB; Mode D PASS 10622 MiB / 13.59 GB (loads 3.728 + 2.291 s). Website delta 0 MiB / +0.01–0.04 GB RAM, 0 Python GPU apps, cycles 0.07–0.365 s, memory top-1 all. Website chats in Modes B/D on `bubba-4b-coding` / `bubba-4b-256k` passed (memory 8.349 / 8.708 s). Details: [[Benchmarks]] section 24, [[Phase 9 - Log]] section 12.

## Still open for Bubba 4B

- Short-chat, code-task and tool-call rows: 4k in Phase 3; **re-measured in Phase 9 Part 1 at 32k, 128k and 256k (all PASS)**. Still not run: 4B 128k MTP long-read row, drafter-slot speed rows at 128k/256k, and Mode D with MTP at a busy desktop.
- Mode D plain was measured in Phase 3 (10131 / 10851 MiB). **Phase 9 Part 1 tested Mode D with MTP: fits (10998 MiB whole GPU, 1290 MiB card free) and 3 short chats PASS; final config stays plain.**
- Drafter rows at 128k/256k were not run. Phase 9 Part 1 final-build long-read rows: 128k plain 31.45 (FAIL vs 50), 256k plain 19.60, 256k MTP 24.29 (wall +11.9% vs plain); the 50 floor for 128k/256k stays open (plan §10).
- Phase 4 done (2026-12-18): Ornith entries and Mode B/C swaps; see [[Phase 4 - Ornith Swap]].
- Final rerun of all rows and pre-flight: **Phase 9 complete (Parts 1, 2A, 2B and 3, 2026-12-20)**; see [[Phase 9 - Log]] sections 11 and 12 and [[Benchmarks]] sections 24–27.
- Plan wording fixes from Phase 3 and Phase 4 are collected in [[Open Decision - 32k MTP Trade-off and Plan Fixes]] (separate MTP head file for 4B, Mode A 32k context, two IDs per shared-port model, 2B/0.8B default thinking, Mode B at 32k, Ornith in-file MTP layer).

## Base model and fine-tuning status (2026-12-24)

- The file is stock Qwen3.5-4B Q4_K_M (32 layers, Qwen3.5 hybrid attention), not a donor-layer merge; no fine-tuning has been done. The "Bubba 4B Ultra Hybrid" name in `config\llama-swap.yaml` is an alias label.
- No head-to-head test of Bubba 4B vs base Qwen3.5-4B on memory recall or answer quality is recorded. Recorded memory tests pass (18/18 top-1 on 6 facts and on the 120-fact set; correct 4B tool answer `cedar-42`). The Benchmarks tab base/fine-tuned compare is dry-run sample data only. Differences before fine-tuning come from the serving setup (system prompt, thinking off, temperature 0 / seed 42, q8_0 KV, MTP on `bubba-4b`, memory tool path). See [[Benchmarks]] and `GamePlan\47-memory-recall-vs-base.md`.

## Related notes

- [[Fresh Project - Stack]]
- [[Drafter Slot]]
- [[Ornith - Bubba 9B]]
- [[Benchmarks]]
- [[Llama.cpp Pre-flight]]
- [[Engine]]
- [[Phase 2 - Load Bubba 4B]]
- [[Phase 2 - Log]]
- [[Phase 3 - Drafter Slot and Router]]
- [[Phase 3 - Log]]
- [[Phase 4 - Ornith Swap]]
- [[Phase 4 - Log]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Words List]]
- [[Model Lineup and Front-Door IDs]]
- [[Modes and Context Budgets]]
- [[GGUF, KV Cache and Quantization]]
- [[Index]]
