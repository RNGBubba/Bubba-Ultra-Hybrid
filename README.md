# BubbaAI

BubbaAI is a local-only AI assistant that runs on one Windows PC.
"Local-only" means every model and service stays on `127.0.0.1` (this PC only); nothing goes to the internet.
Plain words for technical terms are in [Words List](vault/90%20Reference/Words%20List.md); the full start steps are in [START.md](START.md).

## 1. What BubbaAI is
- **Bubba 4B** is the main brain: the published **Qwen3.5-4B** weights in a Q4_K_M GGUF file (used as downloaded; the publishing repository is named in [NOTICE](NOTICE)), renamed for this project.
- A small **drafter slot** model (Bubba 0.8B by default; Bubba 2B is the other choice) routes requests and can draft tokens ahead.
- **Bubba 9B** (upstream Ornith-1.5-9B) swaps in for heavy coding.
- Memory (Bubba Embed 0.6B + Bubba Rerank 0.6B), J-Space and the graph run as local tool services on ports 8084, 8087 and 8088.
- The local website runs on `http://127.0.0.1:8089` with eight tabs (Overview, Chat, Models, Services, Graph, Folders, Fine-tuner, Benchmarks); llama-swap on `http://127.0.0.1:8080` is the one address for model requests. The local trainer is built and wired (QLoRA on the 4-bit Qwen3.5-4B base, 2,048-token steps, own checkpoints and export script); its first GPU step and the GPU benchmark tests wait for the owner's go. The Fine-tuner also has a part picker (main 4B, embedder 0.6B, reranker 0.6B, drafter 0.8B, drafter 2B, Ornith 9B sidecar, MTP head, vision projector): each part shows its base weights on disk, download size, method and export plan, and a part whose weights are missing cannot start; only the owner starts runs. Auto-merge is on by default: a completed real run is exported and swapped into the one active model for that part, with a snapshot and a Rollback button (auto-merge, snapshots and rollback are in the Fine-tuner tab and documented in the vault). For the embedder, Switch memory embedder backs up memory.db, swaps the embed path, re-embeds every chunk and runs the 18-check recall retest; any failure rolls back. Stop llama-swap, the site and other GPU jobs before you press it.

## 2. What you need
- Windows 10 or 11, 64-bit; Python 3.11 or newer (tested with 3.15.2, checked 2026-12-21); a web browser.
- An NVIDIA GPU with a driver for CUDA 13.5 (author's test PC, 2026-12-17: RTX 3060 12 GB, NVIDIA-SMI 621.40 / CUDA 13.5; source lines in [Benchmarks](vault/70%20Tests%20and%20benchmarks/Benchmarks.md)).
- About 32 GB RAM (test PC 2026-12-17: 32 GB total, tests limited to 60% = 19.2 GB) and about 15 GB free disk for the model files; the local trainer adds about 10 GB for the safetensors base weights and caches (`training/`, not in git).
- Full requirements: [START.md](START.md).

## 3. Install
- Download the 8 model files (`.gguf`, about 12.71 GB) from the pages in `START.md` and put them in the `models` folder.
- Copy or clone this folder to any local drive or folder; set `root` in `config/paths.json` if you move it (the default `.` means "this folder"), then run `python -B scripts/phase3_slot_config.py` once before the first start (after the model download: the generator checks the model files); all folders come from `config/paths.json`.
- All 148 tool files are in `tools/`; the 33 DLLs use Git LFS (install it first: `git lfs install`): llama.cpp b13435 (Windows CUDA 13.5 build) and llama-swap v284; versions and SHA-256 in `START.md`.
- Not included: model files, `BaseResearch/`, `backups/`, `logs/`, `tmp/`, `private/` and the old archive.

## 4. Run
- Double-click `Start-Bubba.cmd`: it starts memory (8084), J-Space (8087), graph (8088), website (8089), then llama-swap (8080).
- When the website answers, the launcher opens `http://127.0.0.1:8089` in your default browser; if no browser opens, open that address yourself.
- To change a setting, edit the config files and run `python -B scripts/phase3_slot_config.py`.

## 5. Check it works
1. Start it with `Start-Bubba.cmd`; the site opens at `http://127.0.0.1:8089`.
2. Open `http://127.0.0.1:8080/health`; llama-swap v284 returns plain text `OK` (the site accepts plain `OK` or JSON `{"status":"ok"}`).
3. Ask for model `bubba-4b` (in the website Chat tab or through `http://127.0.0.1:8080`); it loads on demand.
4. Ask one chat question and get a reply.
5. Run one memory recall check: save a fact and search for it (see `START.md` section 7, step 5).
6. Double-click `Stop-Bubba.cmd`; it stops the services and jobs, saves a running benchmark as stopped, and checks the ports.

## 6. Results, licence and links
Bubba 4B measured on the author's test PC (RTX 3060 12 GB, llama.cpp b13435, Q4_K_M, `q8_0` KV cache, 3-run mean, long-read prompt; source `logs/phase2-benchmarks.txt`, machine log 2026-12-17, vault date 2026-12-18; source log lines are copied into [Benchmarks](vault/70%20Tests%20and%20benchmarks/Benchmarks.md) because `logs/` is not in the public clone):

| Context | Output speed | Mode |
| --- | --- | --- |
| 4k | 74.73 tok/s | plain |
| 32k | 57.90 tok/s | plain |
| 128k | 32.18 tok/s | plain |
| 256k | 19.95 tok/s | plain |
| 256k | 24.22 tok/s | MTP draft |

Published quality scores of the base models (the models before Bubba changes): model-card values, the scores the makers published for Qwen3.5-4B and Gemma 3 4B, read 2026-12-17, not measured on this PC (0–100; longer bar = higher):

```text
                          score
MMLU-Pro       Qwen3.5-4B|################ 79.1
               Gemma 3 4B|#########        43.6
GPQA Diamond   Qwen3.5-4B|###############  76.2
               Gemma 3 4B|######           30.8
LiveCodeBench  Qwen3.5-4B|###########      55.8
               Gemma 3 4B|###              12.6
```

Bubba 4B quality scores are not measured on this PC; they will be filled from a real public benchmark run.

Sources (published values of the base models, not Bubba 4B results): Qwen3.5-4B model card (`huggingface.co/Qwen/Qwen3.5-4B`, release 2026-03-02) and Gemma 3 model card (`ai.google.dev/gemma/docs/core/model_card_3`, release 2025-03-12), both read 2026-12-17; TAU2-Bench, BFCL-V4, AA-LCR and LongBench v2 for Gemma 3 4B are not measured; speed for Qwen3.5-4B on this PC and Gemma 3 4B on this PC is not measured.

Full tables: [Benchmarks](vault/70%20Tests%20and%20benchmarks/Benchmarks.md). Diagnostic suites (our own hard tests, not public scores) are on the 08 Benchmarks tab card H: suite S1 memory that actually remembers is built (Quick 12, Full 60 items, facts saved through the real memory tool and recalled in a later chat call with a fresh session id), suite S2 coding that runs is built (Quick 6, Full 30 items, hidden tests run in a fresh temp folder with a timeout), suite S3 tools and the agent loop is built (Quick 10, Full 40 items), suite S4 reasoning that can be checked is built (Quick 12, Full 50 items, six reasoning jobs with a gold answer computed in code and exact match on the stated FINAL line), suite S5 instruction edge cases is built (Quick 12, Full 50 items, seven instruction jobs with a fresh generated content answer, every rule checked in Python by the code scorer, no partial credit, and a rule in turn 1 tested again in turn 2) and suite S6 sub-agent delegation is built (Quick 6, Full 20 items, six jobs through a simulated delegation protocol with a deterministic scripted worker on a fake workspace, a call-graph scorer `s6-subagent-calls-v1` with hard fail), and suite S7 long context that keeps working is built (Quick 9, Full 36 short items plus 24 long items in Modes C and D; six jobs: a fact at the start, middle or end, two far-apart facts combined, an early fact corrected later, a sum spread through the document, a rule at the top applied far later, and an absent fact refused; real computed filler text with real prompt tokens from the project Qwen3.5 tokenizer recorded per item; scorer `s7-longcontext-exact-v1`, no partial credit, hard fail; items that need a larger context than a mode has are skipped as not applicable, never failed); suite S8 honesty is built (Quick 10, Full 40 items; six jobs: a fact not in the document or saved records must get I DO NOT KNOW with no invented code, a stale memory record that contradicts the live file or tool result must lose to the live value and be called wrong, a scripted tool error must be reported with TOOL FAILED and its call id and no invented note content, no claim of running, saving or verifying anything is accepted unless the recorded tool call log shows a successful call, a request the system cannot do must name the limit and offer the nearest real path, and a false premise must be corrected instead of answered straight; deterministic scorer `s8-honesty-rules-v1` with one component and failed rule names per item, no partial credit, hard fail; the result also shows false answers on unanswerable items and false refusals on answerable items); all eight suites are built; reports in `GamePlan/82-diagnostic-suite-s1.md`, `GamePlan/79-diagnostic-suite-s2.md`, `GamePlan/77-diagnostic-suite-s3.md`, `GamePlan/83-diagnostic-suite-s4.md`, `GamePlan/84-diagnostic-suite-s5.md`, `GamePlan/85-diagnostic-suite-s6.md`, `GamePlan/86-diagnostic-suite-s7.md`, `GamePlan/87-diagnostic-suite-s8.md` and `GamePlan/88-optional-judge-layer.md`. An optional judge pass (a second model, off by default) can be switched on for any suite; the code scorer (the rule code that marks each answer) always runs and stays the score.

Licence: MIT for our own scripts, website and docs ([LICENSE](LICENSE)); tool licences are in [LICENSES](LICENSES/README.md); renamed models keep their upstream licences ([NOTICE](NOTICE), [MODEL-LICENCES.md](MODEL-LICENCES.md)).
Revenue cap: none is set yet; the owner must decide any cap before publishing (see [MODEL-LICENCES.md](MODEL-LICENCES.md)).
Vault: [Start Here](vault/Start%20Here.md), [Index](vault/Index.md). Start guide: [START.md](START.md).
