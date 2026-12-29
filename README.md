# BubbaAI

BubbaAI is a local AI assistant that runs on one Windows PC. Every BubbaAI model and service stays on `127.0.0.1` (this PC only); nothing goes to the internet. Exception: the optional FreeDive computer-use helper. When its switch is on, it sends screen images and requests to the AI service chosen in FreeDive (see [NOTICE](NOTICE)).
Plain words for technical terms are in [Words List](vault/90%20Reference/Words%20List.md); the full start steps are in [START.md](START.md).

## 1. What BubbaAI is
- **Bubba 4B** is the main brain: the published **Qwen3.5-4B** weights in a Q4_K_M GGUF file (used as downloaded; the publishing repository is named in [NOTICE](NOTICE)), renamed for this project.
- A small **drafter slot** model (Bubba 0.8B by default; Bubba 2B is the other choice) routes requests and can draft tokens ahead. **Bubba 9B** (upstream Ornith-1.5-9B) swaps in for heavy coding.
- Memory (Bubba Embed 0.6B + Bubba Rerank 0.6B), J-Space and the graph run as local tool services on ports 8084, 8087 and 8088.
- The local website runs on `http://127.0.0.1:8089` with five top bar tabs (Chat, Coding, Models, Agents, Settings); Folders, Fine-tuner and Benchmarks live inside Settings. It has no login, and a LOCAL ONLY badge marks local use (FreeDive is the exception while its switch is on). Pass 139 keeps the 02 Coding composer to Mode, Model, Reasoning and Send with a closed More fold for the rest; pass 141 gives 01 Chat the same compact layout and makes the 04 Agents list editable (Add agent, Delete with one confirm, templates always available in the create screen). Settings > Usage shows total tokens per model with a delete button that removes only that model's records. llama-swap on `http://127.0.0.1:8080` is the one address for model requests. Pass 142f adds Edit and resend on your own messages (the old branch stays saved on disk) and Regenerate with version arrows on replies, kept across page refresh and stack restart. Pass 142g adds a message queue while a reply runs in Chat and Coding (numbered items, auto-send next, remove, survives refresh, Stop keeps the queue and errors pause it) and pinned folders in both history lists, saved on disk. Pass 142q moves the model search inside the model dropdown in Chat, Coding, Agents and Swap: typing filters as soon as the dropdown opens, arrow keys move the highlight, Enter picks, Escape closes, and clearing the text shows all models. Details: [Agent Hub](vault/60%20Website/Agent%20Hub.md), [Coding Workspace](vault/60%20Website/Coding%20Workspace.md), [Settings](vault/60%20Website/Settings.md).
- **Tool servers (MCP):** add a tool server in Settings > MCP and its tools become available in Chat and Coding; each tool call asks for your yes first unless you tick Auto-approve. Details: [MCP Tool Servers](vault/60%20Website/MCP%20Tool%20Servers.md).
- **Marketplaces (pass 138 part C):** Settings > MCP has a Marketplace tab that searches the Official MCP Registry (cached locally) plus the mcpHQ list marked as a second source; Get/Setup opens the server's own page and you finish the install there, and a This computer tab lists your own MCP servers plus private local entries that are never uploaded. Settings > Skills has a Marketplace tab with a curated offline list (licence, credit, author, needs), an Open a public skills directory button, and a confirm screen with SHA-256 before any plain-file save; saved skills live in a downloaded list and built-ins never change. Details: [MCP Tool Servers](vault/60%20Website/MCP%20Tool%20Servers.md), [Skills](vault/60%20Website/Skills.md). Pass 139b fixes the marketplace script error so the MCP Marketplace tab loads with a clean console. Pass 142r adds an Upload skill button beside the Current skills list (Markdown `.md` files only, checked before saving, own skills replaced only after a confirm ask) and a small trashcan on every skill box and every MCP server box that turns red on the first click and deletes only on a second click, after a backup; clicking elsewhere, Escape or moving to another box resets it with nothing deleted.
- **Browser:** a Browser button in Chat and Coding opens a side panel to read a page (fetch mode), or with an installed Chromium-based browser to click, type and take screenshots; click and type ask your yes first. Details: [Built-in Browser](vault/60%20Website/Built-in%20Browser.md).
- **Model sources and front-door swap (pass 131a, swap pass 138):** Add Model at the bottom of the Chat and Coding pickers adds a GGUF file or folder, a local server (LM Studio, Ollama, llama-server, vLLM) or a remote chat-completions compatible endpoint. The Swap button on each Models card (and the same map in Settings > Models) swaps any app model id for a local GGUF or an endpoint; the real llama-swap front door on `127.0.0.1:8080` then serves that model under the same id, with a generated gitignored runtime config, keys only in owner-only files and env vars, plain reload notices, and a plain tools notice when a model cannot call tools. Pass 139 shows the same context Scan and limit picker on each Models card and front-door row, and adds Add a model inside the Swap dialog and the Agents model pick. Pass 140 makes a swapped id follow the served model name (the slot name stays as an alias), folds serving advanced settings behind one saved closed fold, and lists set Bubba Modes as pointable ids `bubba-a` to `bubba-d`. Details: [Models and Endpoints](vault/60%20Website/Models%20and%20Endpoints.md).
- **Bubba Modes and Stop (pass 131b):** both pickers have a Mode row above Model (Auto plus A Quick, B Standard, C Deep, D Max) with rule-based choice sticky per chat and a D-C-B-A fallback line; every reply shows mode, model and reason; mid-reply model switch in Chat; Chat Stop button and Escape end the server-side turn. Pass 140 lists each set mode as a model id with its own model and context limit, editable from Settings > Modes, 03 Models, the serving section and both mode rows. Details: [Bubba Modes and Stop](vault/60%20Website/Bubba%20Modes%20and%20Stop.md).
- **Theme engine (pass 132a):** themes are typed data with schema 2, 80 style roles, six built-in themes stored as theme.json, owner-only atomic storage, zip and folder packs, contrast checks with plain words, a server-built hashed CSS file linked before paint on every page, and per-page overrides by page name. Pass 132b adds the Settings > Appearance editor built from that schema: Light/Dark switch, copy from other mode, contrast panel, undo/redo, per-role reset, WOFF2 font and image uploads, live preview with Save and Revert, per-page overrides, zip and folder pack import/export, and theme list controls. Details: [Themes](vault/60%20Website/Themes.md).
- **Computer Use and do-not-touch defaults:** the Computer Use panel has an Emergency stop button and a built-in do-not-touch list that refuses risky system actions before they reach the system. Your own entries in Settings only add protection; defaults cannot be disabled there or by the AI. Pass 139 makes Orchestrate work with FreeDive off (agents, files, code, commands) and shows on hover what FreeDive adds (screen, mouse, keyboard, apps); FreeDive still turns on only through its consent step, then stays on across restarts and crashes until you turn it off at its switch, with a small closable reminder above the chat. Details: [Do-Not-Touch List](vault/85%20Computer%20Use/Do-Not-Touch%20List.md) and [FreeDive Computer Use](vault/60%20Website/FreeDive%20Computer%20Use.md).
- Settings > Fine-tuner has a local trainer with checkpoints and export, a part picker for eight parts, auto-merge with Rollback, and an embedder switch. Only the owner starts runs. Details: [Fine-tuner and Benchmarks](vault/60%20Website/Fine-tuner%20and%20Benchmarks.md).

## 2. What you need
- Windows 10 or 11, 64-bit; Python 3.12 or newer (tested with 3.15.2, checked 2026-12-21); a web browser. No internet connection is needed at run time for BubbaAI's own models and services; all of them stay on `127.0.0.1`.
- An NVIDIA GPU with a driver for CUDA 13.5 (author's test PC, 2026-12-17: RTX 3060 12 GB, NVIDIA-SMI 621.40 / CUDA 13.5; source lines in [Benchmarks](vault/70%20Tests%20and%20benchmarks/Benchmarks.md)).
- About 32 GB RAM (test PC 2026-12-17: 32 GB total, tests limited to 60% = 19.2 GB) and about 15 GB free disk for the model files; the local trainer adds about 10 GB for the safetensors base weights and caches (`training/`, not in git).
- Python packages for the optional trainer, export and public-benchmark tools are pinned in `requirements.txt` (see [Python Requirements](vault/00%20Start%20here/Python%20Requirements.md)); the small services use only the standard library.
- Full requirements: [START.md](START.md).

## 3. Install
- First start: double-click `Start-BubbaAI.cmd` (Windows) or run `bash Start-BubbaAI.sh` (Linux). It asks where to keep models and data (default `model` beside the script), checks the PC, asks whether to install the missing optional Python packages for the Fine-tuner and benchmarks now or later, offers to download the 8 model files (about 12.71 GB) with the download script, checks free space and busy ports, creates every folder inside your chosen folder, saves answers in `config/setup.json` and starts. Later runs ask nothing; `--first-start` asks again and `--models-dir PATH` picks a folder. Full steps: [START.md](START.md).
- For any fresh copy, clone or moved folder on any local drive or folder: first start asks where models and data go and runs the config generator itself; no file edit is needed. Only for a hand-made change, set `root` in `config/paths.json` if you move it (the default `.` means "this folder"), then run `python -B scripts/phase3_slot_config.py` once before the first start (after the model download: the generator checks the model files); all folders come from `config/paths.json`.
- `tools/` holds 2,307 tracked files: the llama.cpp b13435 (Windows CUDA 13.5 build) and llama-swap v284 programs (150 files) plus FreeDive's vendored runtime; the 54 DLLs use Git LFS (install it first: `git lfs install`); versions and SHA-256 in `START.md`.
- A GitHub-style ZIP download gives small LFS pointer files, not the real DLLs. Get the real files with `git clone` after `git lfs install` (or use the release archives in `START.md`).
- The 6 public-style sample and manifest files under `benchmarks/data/` ship, so the Quick sample suites work offline.
- FreeDive's own runtime is vendored in `tools/freedive/vendor/` (embeddable Python 3.12.10 plus 35 pinned wheel files; rebuild offline with `tools/freedive/vendor/install-offline.cmd`; licences in [NOTICE](NOTICE)).
- Not included: model files, official public benchmark data used by the Fine-tuner leak check (fetch it with `python -B scripts/fetch_public_benchmarks.py`), `BaseResearch/`, `backups/`, `logs/`, `tmp/`, `private/` and the old archive.

## 4. Run
- Double-click `Start-BubbaAI.cmd` (or `Start-Bubba.cmd`): it runs first-time setup when needed, then starts memory (8084), J-Space (8087), graph (8088), website (8089), FreeDive (8090), then llama-swap (8080).
- When the website answers, the launcher opens `http://127.0.0.1:8089` in your default browser; if no browser opens, open that address yourself.
- The launcher, website and services read their folders from `config/paths.json`; the port map is fixed in `scripts/service_guard.py` (see `START.md` section 6).
- To change a setting, open Settings and use the typed controls, help lines and Reset to default; every save writes the same config file the code reads. Agent roles, agent templates and themes live in the app and vault; add or delete agents on 04 Agents, and theme storage and packs follow the schema in [Themes](vault/60%20Website/Themes.md).

## 5. Check it works
1. Start it with `Start-BubbaAI.cmd`; the site opens at `http://127.0.0.1:8089`.
2. Open `http://127.0.0.1:8080/health`; llama-swap v284 returns plain text `OK` (the site accepts plain `OK` or JSON `{"status":"ok"}`).
3. Ask for model `bubba-4b` (in the website Chat tab or through `http://127.0.0.1:8080`); it loads on demand.
4. Ask one chat question and get a reply.
5. Run one memory recall check: save a fact and search for it (see `START.md` section 7, step 5).
6. Double-click `Stop-Bubba.cmd` on Windows, or run `bash Stop-Bubba.sh` on Linux; it stops the services and jobs, saves a running benchmark as stopped, and checks the ports.

## 6. Results, licence and links
Bubba 4B measured on the author's test PC (RTX 3060 12 GB, llama.cpp b13435, Q4_K_M, `q8_0` KV cache, 3-run mean, long-read prompt; source: the author's build log `logs/phase2-benchmarks.txt` (not shipped), machine log 2026-12-17, vault date 2026-12-18; source log lines are copied into [Benchmarks](vault/70%20Tests%20and%20benchmarks/Benchmarks.md) because `logs/` is not in the public clone):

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

Bubba 4B quality scores are not measured on this PC; they will be filled from a real public benchmark run. TAU2-Bench, BFCL-V4, AA-LCR and LongBench v2 for Gemma 3 4B are not measured; speed for Qwen3.5-4B on this PC and Gemma 3 4B on this PC is not measured.

Sources (published values of the base models, not Bubba 4B results): Qwen3.5-4B model card (`huggingface.co/Qwen/Qwen3.5-4B`, release 2026-03-02) and Gemma 3 model card (`ai.google.dev/gemma/docs/core/model_card_3`, release 2025-03-12), both read 2026-12-17.

Settings > Benchmarks runs system checks, public benchmarks and diagnostic benchmarks; every run is saved on disk and old runs are never overwritten. Full tables and notes: [Benchmarks](vault/70%20Tests%20and%20benchmarks/Benchmarks.md).

Licence: MIT for our own scripts, website and docs ([LICENSE](LICENSE)); third-party notices: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md), tool licences in [LICENSES](LICENSES/README.md); renamed models keep their upstream licences ([NOTICE](NOTICE), [MODEL-LICENCES.md](MODEL-LICENCES.md)). Plain words on what you may do, must keep and must not claim with the licences: [Licences in Plain Words](vault/90%20Reference/Licences%20in%20Plain%20Words.md).
FreeDive (optional computer-use helper, https://github.com/lucaslessapacheco/freedive): MIT Licence, Copyright (c) 2026 FreeDive contributors; portions from Freefall, Copyright (c) 2026 Freefall contributors; full text in [LICENSES/FreeDive-LICENSE.txt](LICENSES/FreeDive-LICENSE.txt) and [NOTICE](NOTICE). Revenue cap: none is set yet; the owner must decide any cap before publishing (see [MODEL-LICENCES.md](MODEL-LICENCES.md)).
Vault: [Start Here](vault/Start%20Here.md), [Index](vault/Index.md). Start guide: [START.md](START.md).
