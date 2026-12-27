# BubbaAI

BubbaAI is a local AI assistant that runs on one Windows PC. Every BubbaAI model and service stays on `127.0.0.1` (this PC only); nothing goes to the internet.
Exception: the optional FreeDive computer-use helper. When its switch is on, it sends screen images and requests to the AI service chosen in FreeDive (see [NOTICE](NOTICE)).
Plain words for technical terms are in [Words List](vault/90%20Reference/Words%20List.md); the full start steps are in [START.md](START.md).

## 1. What BubbaAI is
- **Bubba 4B** is the main brain: the published **Qwen3.5-4B** weights in a Q4_K_M GGUF file (used as downloaded; the publishing repository is named in [NOTICE](NOTICE)), renamed for this project.
- A small **drafter slot** model (Bubba 0.8B by default; Bubba 2B is the other choice) routes requests and can draft tokens ahead. **Bubba 9B** (upstream Ornith-1.5-9B) swaps in for heavy coding.
- Memory (Bubba Embed 0.6B + Bubba Rerank 0.6B), J-Space and the graph run as local tool services on ports 8084, 8087 and 8088.
- The local website runs on `http://127.0.0.1:8089` with five top bar tabs (Chat, Coding, Models, Agents, Settings); Folders, Fine-tuner and Benchmarks live inside Settings as their own sections, and old links open those sections; llama-swap on `http://127.0.0.1:8080` is the one address for model requests. The **03 Coding** tab is a small workspace for one project folder: file tree, tabbed editor, file-name search, content search around a search term, and a short project memory in `BUBBA.md`; a coding chat on the right where the coding model can change project files through tools, with a Change log for Keep and Undo and a diff view (details: [Coding Workspace](vault/60%20Website/Coding%20Workspace.md)).
- The site has real tabs, one at a time on screen, with no login and no wall; a LOCAL ONLY badge marks local use (BubbaAI's own models and services; FreeDive is the exception while its switch is on).
- **Tool servers (MCP):** add a tool server in Settings > MCP and its tools become available in Chat and Coding; each tool call asks for your yes first unless you tick Auto-approve on that server. Details: [MCP Tool Servers](vault/60%20Website/MCP%20Tool%20Servers.md).
- **Browser:** in 02 Chat and 03 Coding a small Browser button beside the input opens a side panel with the current page picture, address, last action and a Stop button. The model can open and read a page with nothing installed (fetch mode); with an installed Chromium-based browser already on the PC it can also click, type, take a screenshot and go back. Click and type ask for your yes first. Details: [Built-in Browser](vault/60%20Website/Built-in%20Browser.md).
- **Computer Use and do-not-touch defaults:** the Computer Use button opens a panel with an Emergency stop button, read-only switch, current window name, action log with Save log, and a Carry on button when the step limit is reached. A built-in do-not-touch default list ships inside the app and is always on: system folders, block device, registry, service and power commands, hotkeys and protected windows are refused before anything reaches the system, with one refusal log row naming the rule and resolved path. The built-in list follows the operating system this app runs on: Windows, Linux or macOS. Your own entries in Settings only add protection; defaults cannot be disabled there or by the AI. Details: [Do-Not-Touch List](vault/85%20Computer%20Use/Do-Not-Touch%20List.md) and [FreeDive Computer Use](vault/60%20Website/FreeDive%20Computer%20Use.md).
- Settings > Fine-tuner has its own local trainer (QLoRA on the 4-bit Qwen3.5-4B base, 2,048-token steps, checkpoints and an export script), a part picker for all eight parts, auto-merge with snapshots and Rollback, and an embedder switch that re-embeds memory and runs the 18-check recall retest. Only the owner starts runs. Details: [Fine-tuner and Benchmarks](vault/60%20Website/Fine-tuner%20and%20Benchmarks.md).

## 2. What you need
- Windows 10 or 11, 64-bit; Python 3.11 or newer (tested with 3.15.2, checked 2026-12-21); a web browser.
- No internet connection is needed at run time for BubbaAI's own models and services; all of them stay on `127.0.0.1`.
- An NVIDIA GPU with a driver for CUDA 13.5 (author's test PC, 2026-12-17: RTX 3060 12 GB, NVIDIA-SMI 621.40 / CUDA 13.5; source lines in [Benchmarks](vault/70%20Tests%20and%20benchmarks/Benchmarks.md)).
- About 32 GB RAM (test PC 2026-12-17: 32 GB total, tests limited to 60% = 19.2 GB) and about 15 GB free disk for the model files; the local trainer adds about 10 GB for the safetensors base weights and caches (`training/`, not in git).
- Full requirements: [START.md](START.md).

## 3. Install
- Download the 8 model files (`.gguf`, about 12.71 GB) from the pages in `START.md` and put them in the `models` folder.
- Copy or clone this folder to any local drive or folder; set `root` in `config/paths.json` if you move it (the default `.` means "this folder"), then run `python -B scripts/phase3_slot_config.py` once before the first start (after the model download: the generator checks the model files); all folders come from `config/paths.json`.
- All 148 tool files are in `tools/`; the 33 DLLs use Git LFS (install it first: `git lfs install`): llama.cpp b13435 (Windows CUDA 13.5 build) and llama-swap v284; versions and SHA-256 in `START.md`.
- FreeDive's own runtime is vendored in `tools/freedive/vendor/`: embeddable Python 3.12.10 plus 35 pinned wheel files (145,628,874 bytes; rebuild offline with `install-offline.cmd`; licences in [NOTICE](NOTICE)).
- Not included: model files, `BaseResearch/`, `backups/`, `logs/`, `tmp/`, `private/` and the old archive.

## 4. Run
- Double-click `Start-Bubba.cmd`: it starts memory (8084), J-Space (8087), graph (8088), website (8089), then llama-swap (8080).
- When the website answers, the launcher opens `http://127.0.0.1:8089` in your default browser; if no browser opens, open that address yourself.
- The launcher, website and services read their folders and ports from `config/paths.json`.
- To change a setting, open Settings and use the typed controls, help lines and Reset to default; every save writes the same config file the code reads. Uploadable themes and agent roles live there too.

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

Published quality scores of the base models (the models before Bubba changes): model-card values, the scores the makers published for Qwen3.5-4B and Gemma 3 4B, read 2026-12-17, not measured on this PC (0–100):

| Benchmark | Qwen3.5-4B | Gemma 3 4B |
| --- | --- | --- |
| MMLU-Pro | 79.1 | 43.6 |
| GPQA Diamond | 76.2 | 30.8 |
| LiveCodeBench | 55.8 | 12.6 |

Bubba 4B quality scores are not measured on this PC; they will be filled from a real public benchmark run.

Sources (published values of the base models, not Bubba 4B results): Qwen3.5-4B model card (`huggingface.co/Qwen/Qwen3.5-4B`, release 2026-03-02) and Gemma 3 model card (`ai.google.dev/gemma/docs/core/model_card_3`, release 2025-03-12), both read 2026-12-17.
TAU2-Bench, BFCL-V4, AA-LCR and LongBench v2 for Gemma 3 4B are not measured; speed for Qwen3.5-4B on this PC and Gemma 3 4B on this PC is not measured.

Settings > Benchmarks has three compact blocks: System checks (cards A to D), Public benchmarks (cards E and F) and Diagnostic benchmarks (card H, suites S1 to S8 plus an optional judge pass). Every run is saved on disk and old runs are never overwritten. Full tables and notes: [Benchmarks](vault/70%20Tests%20and%20benchmarks/Benchmarks.md); reports: `GamePlan/82-diagnostic-suite-s1.md` to `GamePlan/88-optional-judge-layer.md` and `GamePlan/94-benchmarks-page-cleanup.md`.

Licence: MIT for our own scripts, website and docs ([LICENSE](LICENSE)); tool licences are in [LICENSES](LICENSES/README.md); renamed models keep their upstream licences ([NOTICE](NOTICE), [MODEL-LICENCES.md](MODEL-LICENCES.md)).
FreeDive (optional computer-use helper, https://github.com/lucaslessapacheco/freedive): MIT Licence, Copyright (c) 2026 FreeDive contributors; portions from Freefall, Copyright (c) 2026 Freefall contributors; full text in [LICENSES/FreeDive-LICENSE.txt](LICENSES/FreeDive-LICENSE.txt) and [NOTICE](NOTICE).
Revenue cap: none is set yet; the owner must decide any cap before publishing (see [MODEL-LICENCES.md](MODEL-LICENCES.md)).
Vault: [Start Here](vault/Start%20Here.md), [Index](vault/Index.md). Start guide: [START.md](START.md).
