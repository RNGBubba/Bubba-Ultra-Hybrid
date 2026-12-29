# Open Decision - 32k MTP Trade-off and Plan Fixes

Status: **open for mrbubba** (raised in Phase 3, recorded in the vault in Phase 4, 2026-12-18; plan fixes extended in Phase 7 and Phase 8, 2026-12-18).
Part: Decisions. Folder: `80 Work on the project\Decisions\`.

This note keeps two things in one place: the drafting trade-off that needs mrbubba's choice, and the plan wording fixes found in Phase 3 and Phase 4 so the next plan draft can pick them up. Plain words are in [[Words List]].

## 1. Open decision: keep `draft-mtp` on Bubba 4B, or turn it off?

The final Phase 3 setting is `drafter.model = "bubba-0.8b"` and `drafting.mode = "draft-mtp"` in `<project folder>\config\drafter.json`. The MTP head is the separate official file `mtp-Qwen3.5-4B-Q4_0.gguf`, loaded as a draft model for Bubba 4B.

What Phase 3 measured on this PC (Bubba 4B Q4_K_M, `q8_0` KV, `-fa on`, long-read prompt near the context limit, 128 forced output tokens, 3 runs each, all kept; full rows in [[Benchmarks]]):

| Context | Drafting | Output tok/s (mean) | Prompt tok/s | Whole request wall (s) | Whole-GPU max (MiB) | Acceptance |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | off | 75.19 | 3013.8 | 2.73 | 3822 | — |
| 4k | draft-mtp | **96.03** (+27.7%) | 2723.1 (-9.7%) | **2.47** (-9.5%, shorter) | 4292 (+470) | 39.66% |
| 32k | off | 58.32 | 2651.3 | 14.18 | 4440 | — |
| 32k | draft-mtp | **73.18** (+25.5%) | 2374.0 (-10.5%) | 15.13 (**+6.7%, longer**) | 4966 (+526) | 48.39% |

The same pattern held with the 2B slot (the MTP head drafts, not the slot model): 4k +28.4% output and -9.9% wall; 32k +25.9% output and +6.9% wall.

**The trade-off in plain words:** `draft-mtp` makes Bubba 4B write output tokens about 25% faster at both contexts, and at 4k the whole request is about 9.5% shorter. But the MTP head makes prompt reading (prefill) about 10% slower. At 32k, on a long-read prompt (about 31.7k prompt tokens and only 128 output tokens), the slower prompt reading makes the whole request **6.7–6.9% longer** even though output tokens are 25.5–25.9% faster. A request at 32k that writes a long answer would gain more from the faster output; a request that reads a lot and writes little loses time.

**Options for mrbubba:**

1. **Keep `draft-mtp` on (current).** Output is faster at 4k and 32k, and whole requests are shorter at 4k. Cost: long-read requests at 32k take 6.7–6.9% longer and Mode A uses about 0.5 GB more VRAM. Rule 2 (long output at 4k–32k) is the intended gain; rule 1 (reading up to 32k) pays the prefill cost.
2. **Turn MTP off.** Edit `drafting.mode` to `"off"` in `<project folder>\config\drafter.json`, then run `python -B <project folder>\scripts\phase3_slot_config.py` (one edit, generator rewrites and validates `config\llama-swap.yaml`). The slot model stays as router only. 32k long-read requests get 6.7–6.9% shorter; output speed drops to 75.19 (4k) / 58.32 (32k).
3. **Split by request type (not built).** Keep MTP for long-output requests and a plain `bubba-4b` entry for long-read requests. This needs another 4B model ID and a router/rule change, so it is more work than options 1 or 2.

No choice has been made by mrbubba yet. The current config stays on option 1. (Ornith's own MTP setting was decided from measurements in Phase 4 — see section 3 item 7.)

## 2. Plan fixes found in Phase 3 (for the next plan draft)

1. **Separate MTP head file for Bubba 4B.** The chosen `Qwen3.5-4B-Q4_K_M.gguf` has no MTP layer tensors (`block_count = 32`). The official repo ships the MTP head as a separate file `mtp-Qwen3.5-4B-Q4_0.gguf` (436,417,984 bytes, 15 tensors, `block_count = 33`, `nextn_predict_layers = 1`). The plan wording "head inside the main model, no extra model" does not match the chosen file.
2. **Mode A context is 32k, not 4k.** Router rule 1 says Mode A covers reading up to 32k, so `bubba-4b` runs `--ctx-size 32768` (and `bubba-4b-coding` for Mode B too). Measured Mode A whole GPU: 5199 MiB (0.8B slot, plain), 5792 MiB (0.8B slot + MTP) in Phase 3, 5780 MiB in Phase 4.
3. **Two model IDs per shared-port model.** llama-swap lets a model ID belong to one group only. So the slot has two IDs on port 8082 (`bubba-slot` for Mode A, `bubba-slot-256k` for Mode D), the 4B has two (`bubba-4b`, `bubba-4b-256k`) plus `bubba-4b-coding` for Mode B on port 8081, and Ornith has two on port 8083 (`bubba-9b`, `bubba-9b-long`). All are generated from `config\drafter.json` and `config\ornith.json` by `scripts\phase3_slot_config.py`.
4. **Bubba 0.8B and 2B think by default on build 13435 when no flag is sent.** Issue #20833 reported this for the 2B in builds b8227–b8460 and was closed as not planned; the model card says 2B is non-thinking by default. Measured: 2B default gives 451 reasoning chars, 0.8B default 609; explicit `enable_thinking: false` gives the answer `42` in 3 tokens with 0 reasoning chars. Workaround in use: the router and every slot call send `enable_thinking: false`.
5. **`draft-simple` (slot model as drafter) is about half speed** (-46.9% to -53.7%) even though the tokenizer matched and drafts were accepted (35.6–46.3%). Not used.
6. **4B at 128k + slot estimate (10.9 GB) was high.** Measured with the direct server: 7316 MiB whole GPU with the 0.8B slot, 8038 MiB with the 2B slot.
7. **`drafting.mode` was added to `drafter.json`** (the plan named only `drafter.model`). It keeps drafting choice in the one config file; the generator reads it.

## 3. Plan fixes and facts found in Phase 4

1. **Ornith carries its MTP layer inside the main GGUF.** `Ornith-1.5-9B-Q4_K_M.gguf` has `block_count = 33`, `nextn_predict_layers = 1`, and 15 MTP tensors (`blk.32.*`). No extra draft file is needed: `--spec-type draft-mtp --spec-draft-n-max 2` makes llama.cpp create the draft context against the same model (`logs\phase4-smoke-ornith-mtp.log`). The loader prints 15 harmless "unused tensor blk.32.*" warnings when MTP is off.
2. **Mode B is configured at 32k context, not 4k.** The plan table names Mode B at 4k, but router rule 4 sends heavy coding up to 32k to Mode B. With 4k context an 8k-token coding request would not fit. Both Mode B entries (`bubba-4b-coding`, `bubba-9b`) use `--ctx-size 32768`; measured Mode B whole GPU 10371 MiB (1917 MiB free), RAM 16.42 GB — fits, tight.
3. **`bubba-4b-coding` is plain 4B** (no drafter slot, no MTP head) so the pair fits beside Ornith. The slot model is unloaded in Mode B as the plan says.
4. **Mode C is one entry at 262144 context with `q8_0` KV** (`bubba-9b-long`), so it serves 128k and 256k requests. Measured whole GPU 11339 MiB (949 MiB free), RAM 13.29 GB — tight; see [[Ornith - Bubba 9B]].
5. **Ornith speed at 32k is below the 50 tok/s floor without MTP** (measured in Phase 4; rows in [[Benchmarks]]). This is another input for the open 50 tok/s floor question in plan §10.
6. **Coding task budget:** `max_tokens` in llama.cpp counts reasoning tokens as well as the answer. Ornith's default thinking mode used 4096 and 8192 tokens of reasoning on the Phase 4 coding task before writing any code (`finish_reason = length`). Clients must give thinking requests a larger output budget (or set `enable_thinking: false`). See [[Phase 4 - Log]].
7. **Ornith MTP is set per entry.** `Ornith-1.5-9B-Q4_K_M.gguf` has its MTP layer inside the file (no extra draft file). Phase 4 set `bubba-9b` (Mode B, 32768) MTP **on** and `bubba-9b-long` (Mode C, 262144) MTP **off**. Why: at 32k Ornith plain is 43.31 tok/s (below the 50 floor) and with MTP 51.56 (PASS); at 4k MTP is +20.0% output with a 6.0% shorter wall. The MTP cost is slower prompt reading (-8.5% at 4k, -9.0% at 32k, -10.5% at 128k) and a longer wall on long-read prompts at 32k (+6.4%) and 128k (+10.8%). At 262144 the MTP draft KV buffer would be 1024 MiB (16 MiB per 4k of context: 16 / 128 / 512 MiB measured at 4k / 32k / 128k) plus 144 MiB model, 32 MiB `h_nextn` and 16 MiB RS; Mode C plain already uses 11339 MiB whole GPU of 12288 MiB, so MTP would not fit and 256k MTP was not run. mrbubba can change either entry in `config\ornith.json` and rerun the generator. **Phase 9 Part 1 update:** on a quiet desktop the Ornith 256k MTP server did load, reach health and start prefill (`logs/phase9-server-ornith-mtp-256k.log`); no full 3-run row or whole-GPU peak was finished yet, so `bubba-9b-long` stays MTP off until that row exists ([[Phase 9 - Log]]).

## 4. Plan fixes and facts found in Phase 6

1. **One shared "tool services" port (8084) no longer matches the build.** Memory owns 8084 with child `llama-server` processes on 8085 (embed) and 8086 (rerank). J-Space got **port 8087** in Phase 6 under the plan's "new ports 8087+" allowance. The next plan draft should list each tool service's port (or a tool router) instead of one port for all. **Port 8088 is free** for Phase 7 graph, or the graph can reuse the memory DB graph tables and `graph_lookup` on 8084. (Resolved in Phase 7 — see section 5 below.)
2. **J-Space needs no model weights.** Measured cost in Modes A–D: **0 MiB VRAM and +0.01–0.03 GB RAM**; service start about 0.52 s; a 4-request workspace cycle 0.047–0.071 s. The tight mode margins come from the memory pair: Mode B peak 10859 MiB / 17.61 GB (391 MiB under the 11250 mark, 1.59 GB RAM margin), Mode C peak 11510 MiB (778 MiB card free).
3. **For tool calls, thinking off plus prompt cache on is much faster.** In the Phase 6 matrix (Mode A, real 4B, client-side J-Space tools, 3 runs per variant): thinking off + cache on averaged 3.38 s write / 0.77 s read-back; thinking on + cache off averaged 11.25 s / 2.35 s (one 14.69 s write, 1600–4200 reasoning chars). Thinking on + cache on averaged 7.16 s / 1.82 s. Cache on reused about 1848–1870 tokens in write and 674–731 in read-back after round 1; cache off had `cache_n = 0` every round. Thinking off remains the clean default for tool calls.
4. **J-Space storage is plain JSON files on the local drive.** One file per workspace under `<project folder>\jspace\`, atomic temp-file + `os.replace` writes, no database dependency. The Phase 6 multi-step test passed 12/12 across thinking/cache variants; the workspace was saved, read back, and answered by the 4B in a fresh session. Memory recall with J-Space live stayed 18/18 top-1 and the live DB hash was unchanged.
5. **Watch host RAM over long sequential tool chats.** In the Phase 6 matrix, Mode A peak RAM climbed from 11.96 GB (first run) to 17.58 GB (12th run in the same model process), still under 19.2 GB by 1.62 GB; J-Space deltas were only 0.01–0.03 GB and RAM fell to 6.54 GB after unloading. The cause was not isolated. Restarting the model process clears it; Phase 9 should watch it.

## 5. Plan fixes and facts found in Phase 7

1. **Tool ports are separate:** memory 8084 (children 8085/8086), J-Space 8087, graph 8088. The plan's single "tool services" port no longer matches the build; the next draft should list each service's port (or a tool router). **Graph chose 8088 with its own SQLite store `<project folder>\graph\graph.db`** (not the memory DB graph tables) because memory's graph is its six-tier internal graph, not user-facing linked notes.
2. **Graph adds no model weights.** Measured in Modes A–D: **0 MiB VRAM and +0.01–0.03 GB RAM**. It does not use the memory pair. Service start 0.51–0.54 s; Graph RAG search 0.02–0.05 s warm (0.07–0.29 s first call).
3. **Tool names:** the graph service uses `graph_get`, not `graph_lookup`, to avoid a duplicate tool name with the memory service when both lists are attached. The endpoint alias `/graph/lookup` exists on 8088.
4. **Router precedence when several tool flags are set:** memory > J-Space > graph. Rule 3 with `flags.graph_tool` alone sends to 8088. Phase 7 router checks passed 15/15; the plan should state the precedence.
5. **The graph plan test needs a clear prompt for the leaf note fact.** Attempt 1 gave the linked path in 3/3 runs but omitted the final note's location ("west wall") in all 3, so 0/3 runs passed the answer check; with the prompt asking for each note's text on the best path, 3/3 passed. Keep that prompt requirement in the plan test.
6. **Tight mode margins with graph + J-Space live:** Mode B peak 10879 MiB / 17.68 GB (371 MiB under the 11250 mark, 1.52 GB RAM left); Mode C 11527 MiB (761 MiB card free, pair ephemeral); Mode A 7717 MiB / 13.68 GB; Mode D 10349 MiB / 13.42 GB (budget probe with one memory search each).
7. **Host RAM watch continues:** the Phase 7 recall script peak in Mode A was 15.10 GB (graph + J-Space + GPU memory pair + 4B memory tool), higher than the Phase 6 recall peak of 13.88 GB; cause not isolated; still under 19.2 GB.
8. **Phase 8 (Website) needs a port and status sources.** 8089 is free for a local `127.0.0.1` site; model status from llama-swap `/v1/models`, `/running`, `/health`; tool service status from 8084/8087/8088 `/health` and `/stats`; tool loop via client-side tools on 8080; files and data come from `config/paths.json`.

## 6. Plan fixes and facts found in Phase 8

1. **Website is a separate loopback service on port 8089.** The plan's Phase 8 line did not name a port or say how model state is shown. Phase 8 chose `127.0.0.1:8089`, `config\website.json`, `scripts\website_service.py` and static files under `<project folder>\website\`; Python standard library only, no model weights and no `llama-server` child. The generator validates `config\website.json` (loopback, port collisions 8080–8089, data paths inside the project folder, static files, loopback upstreams, chat models, precedence) and adds a website line to the `llama-swap.yaml` header (adds 0 models). No router change was needed because the site is a client, not a route target.
2. **Unload-all is llama-swap only.** The safe control `POST /api/models/unload` proxies llama-swap's unload-all (the 7 chat models). The memory service owns its embed/rerank children on 8085/8086; they unload through `/admin/unload` or memory shutdown. The plan did not ask for per-model load/swap controls, so none were added; llama-swap still loads models on demand when chat names an ID.
3. **llama-swap v284 reports running models as `loaded`, not `ready`.** `/api/models` keeps the raw value; the UI treats `loaded` and `ready` as ready. A first plan test failed only because it expected `ready`; fixed.
4. **Offline status needs parallel probes and short timeouts.** A closed loopback port on this PC waits out the timeout (~1 s) rather than refusing at once, so sequential health probes made `/api/status` take 4.307 s offline. Parallel swap/service/system probes with 0.8 s health timeouts (1.5 s others) and a 2 s cache brought it to **0.854–0.90 s offline, 0.076–0.156 s online** (0.085 s in the final plan test; 0.076 s at 12:21; 0.065 s in the 12:06 audit pass). A quick `GET :8080/health` precheck gives chat/unload a friendly 503 instead of a long timeout; input validation runs before that precheck so bad input still returns 400. Audit added strict Host parsing, same-site Origin and JSON Content-Type checks on POST, blocking of `data/` in the static server, and exact upstream/model checks in the generator.
5. **The website is Python-only: 0 MiB real VRAM and +0–0.04 GB RAM across runs.** Whole-GPU readings include desktop apps and drifted −45 to +81 MiB across quiet website starts (two early mode runs failed a too-strict GPU-delta check). No `python.exe` appeared in `nvidia-smi --query-compute-apps` in any mode. Quiet pass peaks: Mode B 10931 MiB / 18.08 GB (319 MiB under 11250, 1.12 GB RAM left); Mode C 11529 MiB (759 MiB card free); A 7739 MiB / 14.07 GB; D 10347 MiB / 13.85 GB (4/4 PASS, pre-audit; passing log overwritten). Post-audit run 3 on final files failed B (11947 MiB / 20.99 GB) and D (11528 MiB / 18.35 GB after +320 MiB drift) because a desktop game held about 3.5 GB RAM and 1.2 GB VRAM. Final run 4 on exact final files was 3/4 with League of Legends/Riot client and other desktop apps active: A/C/D PASS (8170 / 16.18 GB, 11810 / 16.97 GB, 10657 / 15.90 GB); B failed RAM only (peak 19.66 GB, baseline 18.63 GB; GPU passed at 11187 MiB); website delta +0.02–0.03 GB RAM and 0 Python GPU apps.
6. **A real browser check catches what syntax checks miss.** `node --check` passed `website/app.js`, but the first browser load failed with `ReferenceError: loadStatus is not defined` because the function was missing; the page stayed at "checking...". Added `loadStatus()`. Audit browser live test: zero console errors; all four quick prompts worked (Graph 9.055 s including model reload, Memory 6.159 s, J-Space 6.901 s with 5 calls and workspace `ws-20261218-121934-6613`, plain 1.604 s with a weak reply); two-click Unload worked and survived a forced status refresh; reload after the mode-label fix showed `Bubba 4B loaded (slot not loaded)`. Keep a browser smoke in Phase 9.
7. **Tool-loop chat timings in Mode A (real 4B, final run 12:35:49 on exact final files):** graph 2.049 s (1 `graph_search`), memory 7.276 s (1 `memory_search`; includes loading the GPU pair), J-Space 5.501 s (7 calls, 8 rounds, workspace `ws-20261218-123618-c491` saved on the local drive), plain 0.213 s. Loaded-desktop run at 12:21 (kept as `phase8-plan-run5.*`): 1.955 / 5.957 / 6.248 / 0.273 s. Earlier quiet passes: graph 1.712–1.912 s, memory 4.659–5.989 s, J-Space 4.436–4.459 s, plain 0.147–0.180 s. Auto keywords and precedence memory > J-Space > graph match the Phase 5–7 rules.
8. **Phase 9 (Tests and benchmarks) short list:** rerun all required benchmark rows and the llama.cpp bug pre-flight on the final build; rerun Phase 5–8 checks on the final config; rerun website modes on a quiet desktop so the final-files 4/4 check passes, add website chats in Modes B/C/D, multi-client/long-session checks; keep all runs including failed ones (copy a passing log before the next run overwrites it).

## 7. Phase 9 Part 1 final-build check (2026-12-19)

Final-build rows (llama.cpp build 13435, long-read prompt, 3 runs, all kept; full tables in [[Benchmarks]] and [[Phase 9 - Log]]):

- **4B 4k:** plain **77.68** tok/s, wall median 2.62 s, whole GPU 3771 MiB; MTP **100.69** tok/s (+29.6%), wall median 2.36 s (shorter), whole GPU 4229 MiB, acceptance 39.66%.
- **4B 32k:** plain **59.94** tok/s, wall median 13.76 s, whole GPU 4377 MiB; MTP **75.82** tok/s (+26.5%), wall median 14.68 s (**+6.7% longer**), whole GPU 4903 MiB, acceptance 48.39%.
- The Phase 3 pattern holds on the final build: MTP makes output faster at 4k and 32k, shortens the 4k whole request, and makes the 32k long-read whole request longer because prompt reading is slower. **The 32k MTP decision stays open for mrbubba; no config change was made.**
- **Ornith 32k plain re-check:** **42.32** tok/s median (FAIL against the 50 floor; Phase 4 mean was 43.31); 32k MTP **50.79** (PASS, narrowly). Ornith 256k MTP loaded and started prefill; full row left for the next message.
- **4B 128k / 256k:** 128k plain **31.45** (FAIL vs 50); 256k plain **19.60** (FAIL vs 50); 256k MTP **24.29** (+23.9% output) but prompt reading 893.4 vs 1006.7 tok/s (-11.3%) and whole request 297.83 vs 266.17 s (**+11.9% longer**); whole GPU 10251 vs 9352 MiB. The 50 tok/s floor for 128k/256k stays open (plan §10); rows below 50 are marked FAIL.
- **Mode D with MTP (loaded directly; final config stays plain):** fits — 4B 256k + MTP head + 0.8B slot = 10998 MiB whole GPU (1290 MiB card free, 252 MiB under the 11250 mark), RAM 9.97 GB; 3 short chats median 117.15 tok/s (acceptance 52.78%). It is tighter than plain Mode D (10131 / 10851 MiB in Phase 3); no config change.
- **Router (final config):** suite 10/10 + 4/4 PASS; slot reply max **83.4 ms** (0 calls over 100 ms), so the Phase 4 101.3 ms call did not repeat on the quiet desktop; swaps 8.934 / 7.146 / 5.728 / 7.023 s (all under 30 s).

## Links

- [[Drafter Slot]]
- [[Main Brain - Bubba 4B]]
- [[Ornith - Bubba 9B]]
- [[Benchmarks]]
- [[Phase 3 - Drafter Slot and Router]]
- [[Phase 4 - Ornith Swap]]
- [[Phase 4 - Log]]
- [[Phase 6 - Log]]
- [[Phase 7 - Log]]
- [[Phase 7 - Graph and Graph RAG]]
- [[Phase 8 - Log]]
- [[Phase 8 - Website]]
- [[Graph and Graph RAG]]
- [[Trainer Website]]
- [[J-Space]]
- [[Words List]]
- [[Index]]
