# Engine

Status: written in Phase 1 (2026-12-18); updated in Phase 2, Phase 3, Phase 4, Phase 5, Phase 6 and Phase 7 (2026-12-18); folder count re-measured 2026-12-29: `tools\llama.cpp\b13435\` holds 58 files, 846,131,318 bytes (the older row said 56 files, about 807 MB). See [[Serving Front Door and API Key]] and [[Context Limits and GGUF Scan]] for how the engine is driven today. History: 4B loaded and tested on CUDA, 4B loaded and tested on CUDA, 256k q8_0 load and MTP head load checked; Phase 3 ran `draft-simple` and `draft-mtp` on 4B and loaded the slot models through llama-swap; Phase 4 added the Ornith entries; Phase 5 loaded the two memory models (embed on 8085, rerank on 8086) on GPU and CPU through the same build; Phase 6 added no model loads: J-Space is a Python-only service with no llama.cpp child; Phase 7 added no model loads and no engine flags: the graph service is Python + SQLite only; Phase 8 added no model loads, weights or engine flags: the website is a Python standard-library HTTP service with no llama.cpp child. Engine installed and checked on this PC.
Part: Server and engine. Folder: `20 Server and engine\`.

An **engine** is the program that runs a model file on the GPU. In this build the engine is **llama.cpp**, and its server program is `llama-server.exe`. The engine is new (owner decision: [[Decision - New Build Only]]); the old archive is not used.

## What is installed

| Item | Value |
| --- | --- |
| Program | llama.cpp prebuilt Windows release, CUDA 13.5 build |
| Version | `llama-server --version` → `version: 1.2.0-dev (build 13435, commit 0c93da0d7)`, `built with Clang 22.1.8 for Windows x86_64` (exit code 0) |
| Release | GitHub release tag `b13435`, published 2026-12-17T19:03:14Z (nightly build, marked pre-release) |
| Folder | `<project folder>\tools\llama.cpp\b13435\` (58 files, 846,131,318 bytes; measured 2026-12-29; older note said 56 files, about 807 MB) |
| Main files | `llama-server.exe`, `llama-server-impl.dll`, `ggml-cuda.dll`, `ggml-base.dll`, `cudart64_13.dll`, `cublas64_13.dll`, `cublasLt64_13.dll`, plus the other llama.cpp tools |
| ZIPs (deleted after extract) | `llama-b13435-bin-win-cuda-13.5-x64.zip` (230,106,910 bytes, SHA-256 `87fbc108d57e6aad439463efa6d1753702eae45fecbca133616247e5b6737dde`); `cudart-llama-bin-win-cuda-13.5-x64.zip` (426,314,199 bytes, SHA-256 `c2bf4cc202bfbaaa7a0b75f5082457c3811326947bb216059b72839d844e9cba`) |
| GPU seen by the engine | `CUDA0: NVIDIA GeForce RTX 3060 (12287 MiB, 11250 MiB free)` from `llama-server.exe --list-devices` (exit code 0) |
| Build line in the log | `common_params_print_info: build 13435 (0c93da0d7) with Clang 22.1.8 for Windows x86_64` (only with `-lv 4`; see below) |

SHA-256 (a fingerprint of a file: if one byte changes, the fingerprint changes) values and download timings are in `<project folder>\logs\phase1-download.log` and `logs/phase1-sha256-actual.txt`.

**Why a prebuilt release, not a compile here:** the plan says "llama.cpp built or installed with CUDA". This PC has the CUDA 13.5 toolkit (`nvcc`) and Visual Studio Build Tools 18, but CMake is not on the PATH. The official llama.cpp release already ships a CUDA 13.5 Windows build, so it was installed on the local drive (no long compile).

## Start command (direct engine check)

```
<project folder>\tools\llama.cpp\b13435\llama-server.exe
  --host 127.0.0.1 --port 8081
  --model <project folder>\models\Qwen3.5-4B-Q4_K_M.gguf
  --alias bubba-4b --ctx-size 4096 --n-gpu-layers 99 -lv 4 --jinja
```

- `--n-gpu-layers 99` puts the model layers on the GPU (CUDA).
- `-lv 4` raises the log detail (verbosity) so the log shows the build line and the CUDA device. At the default verbosity 3 this build prints only 8 lines and no build line.
- `--jinja` turns on the model's chat template (needed for tool calls).
- `--host 127.0.0.1` binds to this PC only.

## Engine check (Phase 1 test) — PASS

| Step | Command / request | Result |
| --- | --- | --- |
| Version | `llama-server.exe --version` | exit code 0; `version: 1.2.0-dev (build 13435, commit 0c93da0d7)`, Clang 22.1.8, Windows x86_64 (`logs/phase1-engine-version.txt`) |
| Devices | `llama-server.exe --list-devices` | exit code 0; `CUDA0: NVIDIA GeForce RTX 3060 (12287 MiB, 11250 MiB free)` (`logs/phase1-engine-devices.txt`) |
| Start and load (4B, 4k) | start command above on `127.0.0.1:8081` | log: `loading model '<project folder>/models/Qwen3.5-4B-Q4_K_M.gguf'` → `model loaded` → `listening on http://localhost:8081`; `netstat` shows `127.0.0.1:8081 LISTENING` (`logs/phase1-llama-server-4b.log`; fresh rerun with `-lv 4`: `logs/phase1-engine-check.txt`) |
| Health check | `GET http://127.0.0.1:8081/health` | HTTP 200, body `{"status":"ok"}`, about 1 s after start (`logs/phase1-engine-health.txt`, `logs/phase1-engine-check.txt`) |
| Model list | `GET http://127.0.0.1:8081/v1/models` | lists `bubba-4b`; meta: `n_ctx` 4096, `n_ctx_train` 262144, `n_params` 4,205,751,296, size 3,021,123,584, `ftype` "Q4_K - Medium" |
| VRAM while loaded | `nvidia-smi` | 3896 MiB used of 12288 MiB on the first run (idle before: 497 MiB); 3914 MiB on the rerun (`logs/phase1-engine-health.txt`, `logs/phase1-engine-check.txt`) |
| Clean stop | stopped the server process; waited 3 s | no `llama-server.exe` process; no listener on 8081; VRAM 514 MiB (idle baseline 497 MiB; desktop apps move it) (`logs/phase1-engine-check.txt`) |

Exit codes: `--version` → `exit_code=0`, `--list-devices` → `exit_code=0` (end of `logs/phase1-engine-version.txt` and `logs/phase1-engine-devices.txt`). The server process runs until it is stopped, so the start command has no natural exit code; the test stopped it and checked that process, port and VRAM were released.

Result: **PASS**. The engine runs with CUDA on the RTX 3060, loads the main model, answers the health check and gives the VRAM back when stopped.

## GGUF load checks (pre-flight #24737, Phase 1 part) — ALL PASS

One model at a time on CUDA, temporary check port 8085, `-c 4096 -ngl 99 -lv 4`. Each log shows `build 13435`, `CUDA0 … RTX 3060`, `loading model`, `model loaded`, `listening on http://localhost:8085`, and 0 error lines. Full output: `<project folder>\logs\phase1-load-checks.txt`; per-model logs: `logs/phase1-load-*.log` and `logs/phase1-llama-server-0.8b-lv4.log`.

| Model file | Extra flag | Health | Load log |
| --- | --- | --- | --- |
| `Qwen3.5-4B-Q4_K_M.gguf` (through llama-swap, 8081) | `--jinja` | 200 `{"status":"ok"}` | `logs/phase1-llama-swap.log` |
| `Qwen3.5-0.8B-Q4_K_M.gguf` | `--jinja` | 200 `{"status":"ok"}` | `logs/phase1-llama-server-0.8b-lv4.log` |
| `Qwen3.5-2B-Q4_K_M.gguf` | `--jinja` | 200 `{"status":"ok"}` | `logs/phase1-load-2b.log` |
| `Ornith-1.5-9B-Q4_K_M.gguf` | `--jinja` | 200 `{"status":"ok"}` | `logs/phase1-load-ornith.log` |
| `Qwen3-Embedding-0.6B-Q8_0.gguf` | `--embedding` | 200 `{"status":"ok"}` | `logs/phase1-load-embed.log` |
| `qwen3-reranker-0.6b-q8_0.gguf` | `--rerank` | 200 `{"status":"ok"}` | `logs/phase1-load-rerank.log` |

Each log has `build 13435`, `CUDA0 … RTX 3060`, `loading model`, `model loaded`, `listening on http://localhost:8085` and 0 lines matching error or failed. Two harmless messages appear: the security warning `no API key is set and CORS allows all origins` (all runs), and in the Ornith log `W model has unused tensor blk.32.<name>.weight … -- ignoring` (a block the load does not use; the load and health check passed).

The whole-GPU VRAM numbers (`nvidia-smi memory.used`, which includes about 0.5 GB of desktop apps) are in [[Benchmarks]]; the memory breakdown lines from the 4B server log (`-lv 4`, `logs/phase1-llama-swap.log`) are: model buffer 2881.17 MiB, KV cache 128.00 MiB, recurrent-state (RS) buffer 201.00 MiB, compute buffer 73.10 MiB; predicted `self` 3288 MiB at 4k. For 0.8B: predicted `self` 670 MiB (497 model + 125 context + 48 compute).

## One smoke request through the server (not a benchmark)

Phase 1 also sent one small chat request through the llama-swap front (`127.0.0.1:8080`) to model `bubba-4b` (see [[Server and Ports]]): HTTP 200 in 4.52 s total (cold start included), `max_tokens` 16. The reply stopped at 16 tokens inside the thinking block (`finish_reason` "length"; `reasoning_content` starts "Thinking Process: 1. **Analyze the Request:** The user is"). `usage`: 17 prompt tokens, 16 completion tokens. `timings`: prompt 17 tokens at 260.9 tok/s; 16 predicted tokens at 78.19 tok/s (191.85 ms). `system_fingerprint`: `b13435-0c93da0d7`. Thinking mode is on by default; the thinking-mode checks belong to Phase 2.

## Phase 2 engine checks (2026-12-18)

Phase 2 ran the 4B directly on `127.0.0.1:8081` (no llama-swap in the request path) with build 13435 and `-lv 4`. Full results: [[Benchmarks]], [[Llama.cpp Pre-flight]], [[Phase 2 - Log]].

| Check | Flags | Result |
| --- | --- | --- |
| 4B 4k, functional chat | `-c 4096 -ngl 99 -lv 4 --jinja` (default fp16 KV) | loaded in 3.57 s to health; whole-GPU VRAM 3899 MiB (idle 500); server log `build 13435`, `CUDA0 … RTX 3060`, `model loaded`, `listening on http://localhost:8081`; chat/tool/prefill checks ran; 0 error lines (`logs/phase2-functional.txt`, `logs/phase2-server-functional-4k.log`). |
| 4B + projector, 4k image | `-c 4096 -ngl 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on --mmproj <project folder>\models\mmproj-Qwen3.5-4B-Q8_0.gguf` | loaded in 4.54 s to health; log `loaded multimodal model, '...mmproj-Qwen3.5-4B-Q8_0.gguf'`, `mtmd_context: CUDA0 compute buffer size = 223.30 MiB`; whole-GPU VRAM 4419 MiB after load, 4445 MiB after the image question; answer `red` (HTTP 200, 0.29 s) (`logs/phase2-resp-image-red-square.json`, `logs/phase2-server-image-4k.log`). |
| 4B 256k with q8_0 KV | `-c 262144 -ngl 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on` | loaded in 3.56 s to health; log `CUDA0 KV buffer size = 4352.00 MiB`, `CUDA0 compute buffer size = 1339.02 MiB`, `RS buffer size = 201.00 MiB`, `model buffer size = 2881.17 MiB`; whole-GPU VRAM 9392 MiB after load, 9388 MiB max during runs; 3 runs of a 261,087-token prompt all HTTP 200, no crash (`logs/phase2-server-bench-256k-plain.log`, `logs/phase2-benchmarks.txt`). |
| 4B 256k + MTP head | above plus `--spec-type draft-mtp --spec-draft-model <project folder>\models\mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0` | loaded in 4.54 s to health; log `loading draft model '...mtp-Qwen3.5-4B-Q4_0.gguf'`, `adding speculative implementation 'draft-mtp'`, draft model buffer 405.76 MiB, draft KV 544.00 MiB, `h_nextn buffer size = 20.04 MiB`; whole-GPU VRAM 10366 MiB after load, 10382 MiB max during runs; 3 runs HTTP 200 (`logs/phase2-server-bench-256k-mtp.log`). |

**MTP head finding:** the chosen main file `Qwen3.5-4B-Q4_K_M.gguf` has no MTP layer tensors (426 tensors, `block_count = 32`, no `blk.32.*` / `nextn.*`, no `nextn_predict_layers` key). The official ggml-org repo ships the head separately as `mtp-Qwen3.5-4B-Q4_0.gguf` (436,417,984 bytes, SHA-256 `ed8be990…`; 45 key-value pairs, 17 tensors, 15 with `blk.32.*`, `block_count = 33`, `nextn_predict_layers = 1`). llama.cpp b13435 loads it as the draft model for `--spec-type draft-mtp`. The plan wording "inside the main model, no extra model" does not match this GGUF packaging; see [[Benchmarks]] and [[Phase 2 - Load Bubba 4B]].

**Projector finding:** the Phase 1 6 files did not include an `mmproj`, so the image test needed the official `mmproj-Qwen3.5-4B-Q8_0.gguf` (366,894,560 bytes, SHA-256 `5a5ba634…`). Added to `<project folder>\models\` in Phase 2. Model folder is now 8 files, 12.71 GB (was 11.90 GB). Hashes: `logs/phase2-extra-models-sha256.txt`.

**Flags used for the 4k–256k rows:** `-ctk q8_0 -ctv q8_0 -fa on` with `--n-gpu-layers 99`; 3 runs per point, `cache_prompt=false`, `max_tokens=128`, `ignore_eos=true`, thinking off. Full details in [[Benchmarks]].

## Phase 3 engine checks (2026-12-18)

Phase 3 ran the 4B directly for the draft speed matrix (long-read prompt, 3 runs per point) and through llama-swap v284 for the Mode A/D tests. Build 13435, CUDA 13.5. Details: [[Drafter Slot]], [[Benchmarks]], [[Phase 3 - Log]].

| Check | Flags | Result |
| --- | --- | --- |
| `draft-simple` with 0.8B / 2B slot GGUF as draft model, 4k and 32k | 4B flags `-c 4096` / `-c 32768 -ngl 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on` plus `--spec-type draft-simple --spec-draft-model <slot GGUF> --spec-draft-n-max 3 --spec-draft-ngl 99 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0` | All 12 runs (2 drafters × 2 contexts × 3) HTTP 200. Logs: `loading draft model '<slot GGUF>'`, `adding speculative implementation 'draft-simple'`, `speculative decoding context initialized`; tokenizer of main and draft both BPE, `n_vocab = 248320`, `pre = qwen35`; `draft_n` > 0 and accepted > 0 in every run; 0 error lines. Draft buffers on CUDA0: 0.8B draft model 497.40 MiB, draft KV 25.50 MiB at 4k; 2B at 32k whole GPU 5944 MiB max. Speed about half of plain (rows in [[Benchmarks]]). Logs: `logs/phase3-server-bubba-0.8b-draft-simple-*.log`, `logs/phase3-server-bubba-2b-draft-simple-*.log`. |
| `draft-mtp` with the separate head, 4k and 32k | plus `--spec-type draft-mtp --spec-draft-model <project folder>\models\mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0` | All 12 runs HTTP 200; log `adding speculative implementation 'draft-mtp'`; `draft_n` 174 (4k) / 155 (32k), accepted 69 / 75; output +25.5–28.4% vs off; whole-GPU max 4292 MiB (4k) / 4966 MiB (32k). Logs: `logs/phase3-server-*-draft-mtp-*.log`. |
| Final generated config through llama-swap: `bubba-4b` (MTP flags) + `bubba-slot` (0.8B) | generated `config/llama-swap.yaml` | MTP flags in config: `--spec-type draft-mtp`, `--spec-draft-model ...mtp-Qwen3.5-4B-Q4_0.gguf`, `--spec-draft-n-max 3`, `--spec-draft-type-k q8_0`, `--spec-draft-type-v q8_0`. Cold 4B 5.263 s, slot 2.286 s; GPU 5792 MiB; chat 64 tokens 105.76 tok/s, `draft_n=79`, accepted 36. Logs: `logs/phase3-final-check.txt`, `logs/phase3-swap-final.log`. |
| Slot model default thinking (#20833) | slot server 4k, thinking flag on/off | On b13435 the explicit flag works (off: `42`, 3 tokens, 0 reasoning), but with no flag both 0.8B and 2B think (609 / 451 reasoning chars). The router always sends `enable_thinking: false`. See [[Llama.cpp Pre-flight]]. |
| 4B 128k + slot (plan §4.2 note, direct server) | 4B `--ctx-size 131072 -ngl 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on` on 8081; slot 4k on 8082 | 4B 128k load 3.516 s (0.8B run) / 3.47 s (2B run); slot 1.723 / 2.268 s; whole GPU 7316 / 8038 MiB; chat `4`; 0 error lines in `logs/phase3-server-128k-*.log`. |

**Draft flags in the generator:** `scripts/phase3_slot_config.py` adds draft flags to `bubba-4b` only (`drafting.mode`: `off` none, `draft-simple` slot GGUF as draft model, `draft-mtp` head file). The 256k entry `bubba-4b-256k` stays plain. Slot entries carry the flags from `drafter.json` (`--ctx-size 4096 --n-gpu-layers 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on`).

## Phase 5 engine checks (2026-12-18)

Phase 5 used the same build b13435 for the memory models as child `llama-server.exe` processes started by `scripts\memory_service.py` (not through llama-swap):

| Check | Flags | Result |
| --- | --- | --- |
| Embed (Bubba Embed 0.6B) on GPU and CPU, 4k | `--embedding --ctx-size 4096 -lv 4 -ctk q8_0 -ctv q8_0 -fa on` + `--n-gpu-layers 99` (GPU) or `--device none --n-gpu-layers 0` (CPU) | Loaded and served `/v1/embeddings` in all gate points (GPU 1.361 s alone, 1.411 s in the pair; CPU 1.051 s / 1.031 s); 1024-number vectors; gate logs `logs\phase5-server-pair-*.log`; service logs `logs\phase5-server-service-embed.log`. |
| Rerank (Bubba Rerank 0.6B) on GPU and CPU, 4k | `--rerank --ctx-size 4096 -lv 4 -ctk q8_0 -ctv q8_0 -fa on` + GPU/CPU flags above | Loaded and served `/v1/rerank` in all gate points (GPU 1.320 s alone, 1.389 s in the pair; CPU 1.055 s / 1.071 s); right document first in all 3 runs; gate logs `logs\phase5-server-pair-*.log`; service logs `logs\phase5-server-service-rerank.log`. |
| Memory service child start/stop (GPU and CPU) | service policy: GPU when free VRAM ≥ 2400 MiB and no tight mode; CPU otherwise | GPU pair beside Mode A 7690 MiB whole GPU; CPU pair beside Mode D 10337 MiB peak / RAM 13.32 GB in searches (13.40 GB after all); Mode C pair unloaded after each request. Details: [[Embedding and Reranker]], [[Phase 5 - Log]]. |

## Phase 6 engine checks (2026-12-18)

- **No engine change and no new model flags.** Phase 6 added J-Space (`scripts\jspace_service.py`), a Python standard-library HTTP service on `127.0.0.1:8087`. It starts **no `llama-server` child**, loads no GGUF and uses no GPU; its cost is 0 MiB VRAM and +0.01–0.03 GB RAM in Modes A–D.
- The same b13435 build served the Phase 6 Mode A multi-step matrix through llama-swap (`bubba-4b` 32k MTP + `bubba-slot` 0.8B): 12/12 runs passed with client-side J-Space tools (thinking off/on × prompt cache off/on, 3 runs each). Modes B, C and D loaded their existing entries for the budget checks; no new engine issue appeared.
- Details: [[Phase 6 - Log]], [[Phase 6 - J-Space and Tools]], [[J-Space]].

## Phase 7 engine checks (2026-12-18)

- **No engine change, no new model flags and no new weights.** Phase 7 added the graph service (`scripts\graph_service.py`), a Python standard-library HTTP service on `127.0.0.1:8088` with SQLite `<project folder>\graph\graph.db`. It starts **no `llama-server` child**, loads no GGUF and uses no GPU: measured 0 MiB VRAM and +0.01–0.03 GB RAM in Modes A–D.
- The same b13435 build served the Phase 7 two-hop plan test through llama-swap (`bubba-4b` 32k MTP + `bubba-slot` 0.8B): 3/3 runs passed (also 3/3 after the audit fix), 1 `graph_search` call each, wall 1.93–2.17 s. The recall regression with graph + J-Space live stayed 18/18 top-1. Modes A–D loaded their existing entries for the budget checks; no new engine issue appeared.
- Details: [[Phase 7 - Log]], [[Phase 7 - Graph and Graph RAG]], [[Graph and Graph RAG]].

## Phase 8 engine checks (2026-12-18)

- **No engine change, no new model flags and no new weights.** Phase 8 added the local website (`scripts\website_service.py` on `127.0.0.1:8089`, static files `<project folder>\website\`, settings `config\website.json`), a Python standard-library HTTP service. It starts **no `llama-server` child**, loads no GGUF and uses no GPU: measured +0.02–0.03 GB RAM and 0 MiB VRAM in Modes A–D, with no `python.exe` in the GPU compute-app list.
- The same b13435 build served the Phase 8 tool-loop chats through llama-swap (Mode A `bubba-4b` 32k MTP + `bubba-slot` 0.8B); the final chat timings and checks are in [[Benchmarks]] and [[Phase 8 - Log]]. The browser review also ran a Graph quick prompt. The website's 7-model state comes from llama-swap `/v1/models`, `/running`, `/health`.
- Modes A–D loaded their existing entries for the budget checks (peaks A 7739 MiB / 14.07 GB; B 10931 MiB / 18.08 GB; C 11529 MiB / 14.77 GB; D 10347 MiB / 13.85 GB); no new engine issue appeared.
- Details: [[Phase 8 - Log]], [[Phase 8 - Website]], [[Trainer Website]].

## What was not tested yet

- Chat, thinking on/off, tool call, image question, and most llama.cpp bug pre-flight items: **done in Phase 2** ([[Llama.cpp Pre-flight]]).
- 128k / 256k loads and speeds; MTP at 256k: **done in Phase 2** (using the separate official MTP head file for MTP).
- Drafter slot entry, `draft-simple` with 0.8B/2B, `draft-mtp` at 4k/32k, and Mode D at 256k with the slot model: **done in Phase 3** (Mode D plain). **Phase 9 Part 1 tested MTP + slot at 256k directly: fits tightly (10998 MiB whole GPU, 1290 MiB card free); final config stays plain.**
- Phase 9 Part 1 (2026-12-19) measured 4B 256k MTP, 4B 128k plain and all prompt-type rows at 32k–256k; 4B 128k MTP long-read row is still not run (optional). Ornith all 8 long-read rows measured. See [[Phase 9 - Log]] section 11.
- Ornith swap-in: **Phase 4**.
- Memory service with embeddings and reranking: **done in Phase 5** (pair gate GPU and CPU, service on 8084 with child servers 8085/8086, recall and tool paths; see [[Phase 5 - Log]]). Done in Phase 9 Part 2A (2026-12-20): full 261k-token prompt with the memory pair loaded PASS; 120-fact large-set retrieval 18/18 top-1; see [[Phase 9 - Log]] section 11.
- J-Space tool service on 8087: **done in Phase 6** (no engine child; Mode A matrix 12/12, recall regression, Modes A–D budgets; see [[Phase 6 - Log]]). Done in Phase 9 Part 2B and Part 3 (2026-12-20): model-driven J-Space chats in Modes B/C/D 9/9 PASS; full 261k prompt with J-Space live PASS 6/6; near-capacity workspace counts PASS 6/6; see [[Phase 9 - Log]] sections 11–12.
- Graph tool service on 8088: **done in Phase 7** (no engine child; 3-note two-hop plan test 3/3, recall regression 18/18 with graph + J-Space live, Modes A–D budgets; see [[Phase 7 - Log]]). Done in Phase 9 Part 2B and Part 3 (2026-12-20): graph tool chats in Modes B/C/D PASS (Part 2B 9/9; website Part 3 6/6); note update/delete tools tested 16/16. Still untested: model-driven graph add/link calls; larger graph scale; semantic Graph RAG.
- Website (Phase 8): **done** (no engine child; API/smoke/plan/modes/browser tested; see [[Phase 8 - Log]]). Done in Phase 9 Part 3 (2026-12-20): website chats in Modes B/C/D 6/6 PASS; live browser checks on the tabbed UI PASS (all four quick prompts, two-click Unload, second tab, 375×720); two concurrent sessions and a 10-turn session PASS. Still untested: real phones and other browsers.
- Final rerun of all numbers and pre-flight on the final build: **Phase 9 (Parts 1, 2A, 2B and 3 complete, 2026-12-20; Phase 9 complete)**; all four parts are done; results in [[Phase 9 - Log]] sections 11–12; rows in [[Benchmarks]] sections 24–27.

## Links

- [[Server and Ports]]
- [[Drafter Slot]]
- [[Phase 1 - Build and Server]]
- [[Phase 1 - Log]]
- [[Phase 3 - Drafter Slot and Router]]
- [[Phase 7 - Log]]
- [[Phase 7 - Graph and Graph RAG]]
- [[Phase 8 - Log]]
- [[Phase 8 - Website]]
- [[Trainer Website]]
- [[Graph and Graph RAG]]
- [[Phase 3 - Log]]
- [[Phase 5 - Log]]
- [[Phase 5 - Memory Gate and Service]]
- [[Phase 6 - Log]]
- [[Phase 6 - J-Space and Tools]]
- [[J-Space]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[Model Lineup and Front-Door IDs]]
- [[GGUF, KV Cache and Quantization]]
- [[Front Door, Runtime Config and Endpoint Bridge]]
- [[Index]]
