# Phase 2 - Log

Status: **done (2026-12-18 vault date)**. Machine clock read 2026-12-17 for all log times (Phase 2 ran 19:00–19:49, including a focused #32348 retest at 19:49). **Phase 9 final-build re-check (Part 1, 2026-12-19):** the 4B rows and pre-flight were measured again on the exact final build. Where numbers differ, the final-build numbers in [[Benchmarks]] (Phase 9 section) and [[Phase 9 - Log]] replace the Phase 2 numbers as the current record; the Phase 2 numbers below stay as the Phase 2 history.
Part: Work on the project. Folder: `80 Work on the project\Logs\`.
Phase page: [[Phase 2 - Load Bubba 4B]]. Rows: [[Benchmarks]]. Pre-flight: [[Llama.cpp Pre-flight]].

## What was done, in order

| When (machine clock) | Step | Result | Evidence |
| --- | --- | --- | --- |
| Start | Checked starting state | No llama process, GPU idle about 499 MiB. Read plan draft 4 Phase 2 / §7 / §8 / §9, end-goal, HARD rules and vault notes. | summary in this log; Phase 2 scripts |
| ~18:57–18:58 | Downloaded two official GGUF files needed by Phase 2 tests | `mmproj-Qwen3.5-4B-Q8_0.gguf` (366,894,560 bytes) and `mtp-Qwen3.5-4B-Q4_0.gguf` (436,417,984 bytes) saved on the local drive. SHA-256 matched the official Hugging Face LFS entries; recorded. Models now 8 files, 12.71 GB. | `logs/phase2-extra-models-sha256.txt`; `models/` listing in `logs/phase2-clean-stop.txt` |
| Before vault edits | Backup | Whole vault (27 files) and `backups/README.md` copied to `backups/slot2/2026-12-18/`. No restore needed. | `backups/slot2/2026-12-18/`; `backups/README.md` |
| 19:00:44–19:01:45 | Functional and bug pre-flight tests, direct `llama-server` on 127.0.0.1:8081 | 4k default fp16 KV: load 3.57 s, GPU 3899 MiB. Chat thinking on/off PASS (#20182). Tool matrix 8/8 valid (#20614, #20837 PASS). Tool follow-up PASS. Prefill thinking on/off PASS (#20861 not reproduced). `tool_choice=required`: thinking off PASS with cache reuse; thinking on first check gave 0 tool calls, 512 tokens, prose on an unrelated greeting (later retested with a realistic weather prompt: PASS; see the 19:49 row). Image with mmproj PASS (`red`); GPU 4419 MiB after load, 4445 MiB after question. Server stopped after tests. | `logs/phase2-functional.txt`, `logs/phase2-functional.json`, `logs/phase2-resp-*.json`, `logs/phase2-server-functional-4k.log`, `logs/phase2-server-image-4k.log` |
| 19:02:13–~19:03 | MTP smoke and tokenizer calibration at 4k | Main 4B + separate `mtp-*.gguf` head loaded with `draft-mtp`; load 4.58 s, GPU 4358 MiB. 20-token prompt, 64 output tokens: 97.34 tok/s, 33/90 draft tokens accepted, finish=length (answer cut at 64 tokens). `/tokenize` on a 5,568-char text returned 1233 tokens; calibration chat 1235 prompt tokens, 130.26 tok/s, 20/31 accepted. Smoke only, not a benchmark row. | `logs/phase2-mtp-smoke.txt`, `logs/phase2-server-mtp-smoke-4k.log` |
| 19:03:33–19:37:43 | Benchmarks at 4k, 32k, 128k, 256k plain and 256k MTP | Each point: fresh server, wait for health, 3 requests, stop. All runs HTTP 200, prompt tokens 3058 / 31689 / 130017 / 261087 / 261087; 128 output tokens each; cache_n=0 each run. All 18 responses and server logs kept. | `logs/phase2-benchmarks.txt`, `logs/phase2-benchmarks.json`, `logs/bench-responses/*.json`, `logs/phase2-server-bench-*.log` |
| 19:39:19 | Clean stop check | 0 llama processes, no listener on 8080–8085, GPU used 481 MiB, RAM used about 7.6 GB (OS idle). Project drive 261G used, 1.6T free. | `logs/phase2-clean-stop.txt` |
| 19:49:32–19:49:47 | Focused #32348 retest (after review), fresh 4B server at 4k default fp16 KV | Prompt "What is the weather in Paris right now? Use the get_weather tool." thinking off/on × cache on/off, 6 requests: all returned valid `get_weather({"city":"Paris"})` (`finish_reason=tool_calls`); cache-on r2 reused cache (`cache_n=289`). Load 3.56 s, GPU 3923 MiB after load, 523 MiB after stop, 0 llama processes. First check with unrelated greeting stays as an edge case. | `logs/phase2-retest-required.txt`, `logs/phase2-retest-required.json`, `logs/phase2-resp-reqcache2-*.json`, `logs/phase2-server-retest-required-4k.log` |

Order of benchmark points (from the raw log): 256k plain, 256k MTP, 128k plain, 32k plain, 4k plain. Each point started a fresh server (no warm model) and stopped it afterwards. Whole-GPU idle at start of each point was 481–499 MiB.

## Results

### Functional tests (4B Q4_K_M, 4k, CUDA, build 13435)

- **Server:** load to health 3.57 s, whole-GPU VRAM 3899 MiB (500 MiB before load), RAM used 10.96 GB. Log showed `build 13435 (0c93da0d7) with Clang 22.1.8`, `CUDA0: NVIDIA GeForce RTX 3060 (12287 MiB, 11250 MiB free)`, `offloaded 33/33 layers to GPU`, `model loaded`, `listening on http://localhost:8081`.
- **Chat thinking on:** HTTP 200, 2.49 s, finish=stop, reasoning 531 chars, content `42`, completion 192 tokens, 78.85 tok/s.
- **Chat thinking off:** HTTP 200, 0.11 s, finish=stop, reasoning 0 chars, content `42`, completion 3 tokens, 64.63 tok/s.
- **Thinking toggle (#20182):** PASS.
- **Tool call matrix (#20614, #20837):** thinking on/off × prompt cache on/off, 2 identical requests each. All 8 HTTP 200, `finish_reason=tool_calls`, one structured call `get_weather` with `{"city":"Paris"}`, no XML, no raw tool text. Cache-on second requests: thinking on `cache_n=306`; thinking off `cache_n=306` then 308 (log shows 306 and 308 on the two cache-on requests). Cache-off: `cache_n=0`.
- **Tool follow-up:** HTTP 200, content `The current weather in Paris is sunny with a temperature of 22°C.`
- **Prefill with thinking on (#20861):** HTTP 200, finish=stop, content `Answer: 8 planets in the Solar System: Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, Neptune.` Same with thinking off. Not reproduced.
- **`tool_choice=required` with cache reuse (#32348):**
  - First check, prompt `Hello, how are you?` (unrelated to the tool): thinking off PASS (cache-off r1 call, cache-on r1 call `cache_n=0`, cache-on r2 call `cache_n=280`, `finish_reason=tool_calls`, 97 completion tokens; cache-off control call). Thinking on: cache-on r1, cache-on r2 (`cache_n=280`) and cache-off control all `finish_reason=length`, 512 completion tokens, 0 tool calls, prose. Because cache-off also failed, this is not the cache-reuse bug; it is a weak-prompt edge case.
  - Focused retest, prompt `What is the weather in Paris right now? Use the get_weather tool.` (realistic tool request): all 6 requests PASS. Thinking off and thinking on, cache-on r1, cache-on r2 (`cache_n=289`) and cache-off control each returned `finish_reason=tool_calls` with `get_weather({"city":"Paris"})`. Thinking off: 26 completion tokens, 0.38–0.53 s. Thinking on: 183 reasoning chars, 70 completion tokens, 0.92–1.04 s. Server load 3.56 s, GPU 3923 MiB after load, 523 MiB after stop, 0 llama processes. Result: PASS on 4B with a normal tool prompt; keep the unrelated-greeting case as an edge case.
- **Image question:** server with `-c 4096 -ngl 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on --mmproj ...`; load to health 4.54 s; GPU 4419 MiB after load and 4445 MiB after the question; answer `red` (HTTP 200, 0.29 s, thinking off, finish=stop). The log shows `loaded multimodal model` and `mtmd_context: CUDA0 compute buffer size = 223.30 MiB`. PASS.

### Bug pre-flight (summary; full table in [[Llama.cpp Pre-flight]])

| Issue | Result |
| --- | --- |
| #20182 thinking toggle | PASS |
| #20614 tool call inside thinking / cache on | PASS |
| #20837 XML tool calls when thinking on | PASS (4B; 9B is Phase 4) |
| #20861 prefill incompatible with thinking | PASS (not reproduced) |
| #21919 long-prompt tokenizer stack overflow | PASS (261,087-token prompt at 256k, plain and MTP, 6 runs; 130,017 at 128k, 3 runs) |
| #24737 missing `blk.<N>.attn_norm.weight` on load | PASS for all 6 Phase 1 GGUFs and the 2 extra Phase 2 files; 4B loaded repeatedly with 0 error lines |
| #32348 `tool_choice=required` with cache reuse | PASS on realistic weather prompt retest, thinking off and on (cache reused, valid call each time). Edge case with unrelated greeting + thinking on: 0 tool calls, 512 tokens, prose (cache on and off; not the cache bug) |
| #20833 2B thought by default | Not run (Phase 3) |
| Ornith | Phase 1 load check only (Phase 4) |

### Benchmarks (3 runs each, all kept; table in [[Benchmarks]])

| Point | Runs (tok/s) | Mean | Prompt tok/s | Wall mean (s) | GPU max (MiB) | RAM max (GB) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4k plain | 73.96, 75.36, 74.86 | 74.73 | 2941.3 | 2.77 | 3830 | 11.14 | PASS (floor) |
| 32k plain | 57.72, 57.86, 58.11 | 57.90 | 2638.4 | 14.25 | 4448 | 11.18 | PASS (floor) |
| 128k plain | 32.21, 32.15, 32.18 | 32.18 | 1588.4 | 85.96 | 6560 | 11.30 | Below 50 (open §10) |
| 256k plain | 19.88, 19.98, 19.99 | 19.95 | 1029.8 | 260.22 | 9388 | 11.49 | Below 50 (open §10) |
| 256k MTP | 24.31, 24.13, 24.22 | 24.22 | 892.3 | 298.16 | 10382 | 12.07 | Below 50 (open §10) |

Plan §8 sets the 50 tok/s floor at 4k and 32k only: both pass. 128k and 256k are below 50; §10 keeps the long-context floor question open for mrbubba. These rows use the **long-read workload only** (synthetic reading document + question, 128 forced output tokens); plan §8's short-chat, code-task and tool-call speed rows are not measured yet.

- **MTP details:** each run had `draft_n=132`, `draft_n_accepted=83` (62.88%); output +21.4%, prompt speed -13.4%, wall time +14.6% (38 s longer), whole-GPU +994 MiB, RAM +0.58 GB vs plain.
- **256k plain VRAM:** server log buffers: model 2881.17 MiB, KV 4352.00 MiB, RS 201.00 MiB, compute 1339.02 MiB (sum 8773.19 MiB = 9.20 GB = 8.57 GiB). GPU after load 9392 MiB, max in runs 9388 MiB. Plan estimate 7.9 GB was about 1.3 GB low because compute buffer is larger; still fits 11.0 GB usable.
- **256k MTP VRAM:** adds draft model 405.76 MiB, draft KV 544.00 MiB, `h_nextn` 20.04 MiB; main RS rises from 201.00 to 222.09 MiB; compute buffer shared with parent (1339.02 MiB). GPU after load 10366 MiB, max in runs 10382 MiB; 1906 MiB of 12288 MiB free (includes desktop apps).
- **Server buffer sums (4k/32k/128k/256k plain):** 3225.25 / 3841.69 / 5955.19 / 8773.19 MiB (model always 2881.17; KV 68 / 544 / 2176 / 4352; RS 201; compute 75.08 / 215.52 / 697.02 / 1339.02).
- **Prompt validation:** each prompt was built to fit near the context limit and checked with `/tokenize` before the runs: 3058 / 31689 / 130017 / 261087 prompt tokens; 128 output tokens; `cache_prompt=false` kept `cache_n=0` so every run read the whole prompt.
- **No failures during benchmark runs:** all 18 HTTP requests returned 200 and finish=stop (128 tokens forced by `ignore_eos=true`). No server crash, no stack overflow.

## Failures, glitches and slowdowns

1. **Plan gap: vision projector missing.** The 6 Phase 1 files had no `mmproj`, so image input could not be tested without it. Downloaded official `mmproj-Qwen3.5-4B-Q8_0.gguf` (0.367 GB), SHA-256 verified. Extra whole-GPU VRAM at 4k with the projector: about 593–615 MiB (4419–4445 MiB vs 3830 MiB text benchmark with q8_0 KV; 3830 includes a slightly different idle baseline and different flags). Recorded, not a failure.
2. **Plan gap: MTP head is a separate file.** The chosen main 4B Q4_K_M GGUF has 0 MTP tensors (`block_count=32`, no `blk.32.*`). The official MTP head is `mtp-Qwen3.5-4B-Q4_0.gguf` (0.436 GB), with 15 MTP tensors (`blk.32.*`, `block_count=33`, `nextn_predict_layers=1`). Downloaded, SHA-256 verified. MTP only ran with the separate head as draft model. Plan wording "inside the main model" does not match this file.
3. **Check bug found and fixed in our own tool.** The first header check searched tensor names for the text `mtp` only and reported 0 for both files, because Qwen3.5 names these tensors `blk.32.*` / `nextn.*`. Fixed the check (`scripts/phase2_check_gguf.py`) to search `blk.32` and `nextn`; reran before writing notes. Result: main 0, separate head 15. No false claim was written to the vault.
4. **Pre-flight #32348: edge case, not a cache-reuse failure.** First check used an unrelated greeting (`Hello, how are you?`) with `tool_choice=required`; thinking on wrote prose and hit `max_tokens=512` with 0 tool calls on both cache-on and cache-off. A focused retest with a realistic weather prompt passed all 6 requests (thinking off and on, cache reused, valid `get_weather({"city":"Paris"})` call). Record the edge case; use a prompt that matches the tool.
5. **Speed is below 50 tok/s at 128k and 256k.** 128k 32.18 tok/s, 256k plain 19.95, 256k MTP 24.22; 4k 74.73 and 32k 57.90 pass the plan's 50 tok/s floor (floor is set at 4k–32k only, §8). The 200–300 tok/s 256k stretch target is far off. Plan §10 keeps the long-context floor decision open for mrbubba.
6. **MTP slowdown at 256k.** Output +21.4% faster, but prompt reading 13.4% slower and whole request 14.6% longer (298.16 s vs 260.22 s). MTP is not a win for total time at 256k with one long prompt + short output.
7. **VRAM estimate low at 256k.** 9388 MiB whole GPU vs ~7.9 GB plan estimate (+plus desktop); 10382 MiB with MTP head. Both fit, but 256k plain leaves 2900 MiB free and MTP leaves 1906 MiB free (including desktop apps). A slot model at 256k (Mode D) is therefore a tight fit to test in Phase 3.
8. **Benchmark workload narrower than plan §8.** Plan §8 names a fixed prompt set: short chat, code task, tool call and long read. Phase 2 benchmark rows use the long-read prompt only. Short-chat, code-task and tool-call speed rows are not measured yet; chat and tool calls had functional checks only.
9. **Not run in Phase 2 (planned later):** #20833 (2B slot model, Phase 3), Ornith checks (Phase 4), memory service checks (Phase 5), Mode D with the slot model (Phase 3), `draft-simple` benchmarks (Phase 3), final rerun (Phase 9).

## Corrections after review (same pass)

- Rechecked #32348 with a realistic weather prompt; moved the earlier failure to an edge case (`scripts/phase2_retest_required.py`, logs `logs/phase2-retest-required.*`).
- Corrected the 50 tok/s floor wording: plan §8 sets the floor at 4k–32k only; 128k/256k are below 50 with the decision open (§10).
- Marked Phase 2 benchmark rows as long-read workload only; short-chat, code-task and tool-call speed rows are not measured yet.
- Tightened `scripts/phase2_functional.py`: a cache-on tool-matrix pass now also requires cache reuse on the second request (existing logs already showed reuse).
- Updated the stale "Phase 2 is not started" line in [[Phase 0 - Log]] and fixed backup size wording in `backups/README.md` (disk usage about 371 KB; content about 198 KB).

## Rules check

- **Files stay in the project folders.** Downloads, scripts, logs, backups and model files are under the root from `config/paths.json`. The other drive was not used. The project drive ended with 261G used, 1.6T free.
- **Folders:** writes stayed inside the project folders from `config/paths.json`; the plan folder was read only, not edited. The old archive is not part of this build.
- **One model load at a time:** yes. Each test or benchmark point started one server, waited for health, ran its requests, stopped the server, checked 0 llama processes before the next.
- **No training, no invented numbers:** no training. Every number comes from the logs listed above. Untested items are marked untested.
- **Clean after #32348 retest:** server stopped; 0 llama processes; GPU used 523 MiB at 19:49:47 and 521 MiB at the 19:52:52 check (includes desktop apps; small drift is normal). Logs: `logs/phase2-retest-required.txt`; `logs/phase2-clean-stop-after-retest.txt`.
- **Vault date:** 2026-12-18. Machine clock shows 2026-12-17 19:00–19:49 for the log timestamps; both are written as seen.

## Next: what Phase 3 needs

See section 5 of [[Phase 2 - Load Bubba 4B]] for the full list. Short form: add `drafter.model` and the slot entry to `llama-swap.yaml` (port 8082); test 0.8B and 2B slot models with drafting off and `draft-simple`; test `draft-mtp` with the separate head file at 4k and 32k; test Mode D at 256k (watch VRAM: plain leaves 2900 MiB, MTP leaves 1906 MiB); run #20833 on 2B; measure cold load time from disk; measure Mode A/B/C/D VRAM and speeds and add rows to [[Benchmarks]]. Also decide the open §10 long-context floor question (all long points are below 50), add the missing short-chat, code-task and tool-call benchmark rows (or agree the long-read row is the main one), and correct the plan's 256k VRAM estimate and MTP-file wording in the next plan draft.

## Links

- [[Phase 2 - Load Bubba 4B]]
- [[Benchmarks]]
- [[Llama.cpp Pre-flight]]
- [[Main Brain - Bubba 4B]]
- [[Engine]]
- [[Server and Ports]]
- [[Phase 1 - Log]]
- [[Start Here]]
- [[Index]]
- [[Words List]]
