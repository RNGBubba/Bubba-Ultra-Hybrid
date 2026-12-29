# BubbaAI

BubbaAI is a free and open source local AI assistant that runs on one Windows PC.
Its own models and services stay on 127.0.0.1 (this PC only).
The optional FreeDive helper sends screen images and requests to the AI service chosen in FreeDive while its switch is on.
The Browser, the marketplace tabs and the model download use the internet.
Plain words for technical terms are in [Words List](vault/90%20Reference/Words%20List.md); full start steps are in [START.md](START.md).

## 1. What BubbaAI is
- **Bubba 4B** is the main brain: Qwen3.5-4B GGUF weights, used as downloaded ([NOTICE](NOTICE)).
- **Bubba 0.8B** (default) or **Bubba 2B** fills the drafter slot; **Bubba 9B** (Ornith-1.5-9B) handles heavy coding.
- Memory (Bubba Embed 0.6B and Bubba Rerank 0.6B), J-Space and the graph run as local services on 8084, 8087 and 8088.
- The local website runs on http://127.0.0.1:8089.
- The top bar has Home, 01 Chat, 02 Coding, 03 Models, 04 Agents, 05 Settings.
- Folders, Fine-tuner and Benchmarks live inside 05 Settings.
- The site has no login; the LOCAL ONLY* badge marks local use except FreeDive while it is on.
- 01 Chat and 02 Coding have a compact composer (Mode, Model, Reasoning, Send) with a More fold.
- 01 Chat adds edit and resend, reply versions, a message queue and model search inside the dropdown.
- 03 Models adds model sources, front-door Swap and context Scan; llama-swap serves models on http://127.0.0.1:8080 ([Models and Endpoints](vault/60%20Website/Models%20and%20Endpoints.md)).
- Bubba Modes A to D and Stop are in both pickers ([Bubba Modes and Stop](vault/60%20Website/Bubba%20Modes%20and%20Stop.md)).
- 04 Agents offers eight templates and lets you add or delete agents ([Agent Hub](vault/60%20Website/Agent%20Hub.md)).
- 05 Settings > MCP adds tool servers; each tool call asks first unless you tick Auto-approve ([MCP Tool Servers](vault/60%20Website/MCP%20Tool%20Servers.md)).
- 05 Settings > Skills has built-in packs, an Upload skill button and a Marketplace ([Skills](vault/60%20Website/Skills.md)).
- The Browser reads a page, or clicks and types with your yes in an installed Chromium-based browser ([Built-in Browser](vault/60%20Website/Built-in%20Browser.md)).
- FreeDive computer use is optional and off by default; the do-not-touch list and Emergency stop block risky actions ([Do-Not-Touch List](vault/85%20Computer%20Use/Do-Not-Touch%20List.md), [FreeDive Computer Use](vault/60%20Website/FreeDive%20Computer%20Use.md)).
- Themes and the Appearance editor change the site look ([Themes](vault/60%20Website/Themes.md)).
- The Fine-tuner has a local trainer with checkpoints, export and Rollback; only the owner starts runs ([Fine-tuner and Benchmarks](vault/60%20Website/Fine-tuner%20and%20Benchmarks.md)).

## 2. What you need
- Windows 10 or 11 (64-bit), Python 3.12 or newer, and a web browser.
- Windows 10 or 11 only. The `.sh` wrappers are for Git Bash on Windows and stop with a plain message on Linux and macOS.
- An NVIDIA GPU with a current driver for CUDA 13.5.
- About 32 GB RAM and about 15 GB free disk for the 8 model files.
- The local trainer needs extra base-weight downloads and disk (START.md section 7).
- The Python packages in requirements.txt are optional for the trainer and benchmarks ([Python Requirements](vault/00%20Start%20here/Python%20Requirements.md)).
- No internet connection is needed at run time for BubbaAI's own models and services.

## 3. Install
- Install Git LFS first with `git lfs install`, then clone the repo.
- A ZIP download gives small pointer files, not the real DLLs.
- `tools/` holds 2,307 tracked files, including llama.cpp b13435, llama-swap v284 (150 files) and the FreeDive runtime.
- The 54 DLLs use Git LFS; versions and hashes are in START.md section 3.
- First start: double-click `Start-BubbaAI.cmd`, or run `bash Start-BubbaAI.sh` from Git Bash on Windows.
- It asks where to keep models and data (default `model` beside the script) and checks the PC.
- It offers the optional Python packages and the download script for the 8 model files (about 12.71 GB).
- It asks about Fine-tuner folders and checks busy ports.
- It asks before writing configs, saves `config/setup.json` and starts.
- Later runs ask nothing; `--first-start` asks again and `--models-dir PATH` picks a folder.
- For any fresh copy, clone or moved folder, no file edit is needed; first start writes `config/paths.json` and creates the folders (the generator runs once before the first start).
- Not included: model files, official benchmark data, `training/` and local data folders (START.md section 2).
- The 6 sample files under `benchmarks/data/` ship for the Quick sample suites.

## 4. Run
- `Start-BubbaAI.cmd` (or `Start-Bubba.cmd`) starts memory (8084), J-Space (8087), graph (8088), website (8089), FreeDive (8090), then llama-swap (8080).
- When the website answers, the launcher opens http://127.0.0.1:8089; use `--no-browser` to skip it.
- Folders come from `config/paths.json`; the port map is in `scripts/service_guard.py` (START.md section 6).
- Change settings in 05 Settings with the typed controls; each save writes the config file the code reads.
- Double-click `Stop-Bubba.cmd` to stop everything and close the ports.

## 5. Check it works
1. Start with `Start-BubbaAI.cmd`; the site opens at http://127.0.0.1:8089.
2. Open http://127.0.0.1:8080/health; llama-swap returns `OK`.
3. In 01 Chat, choose model `bubba-4b`; it loads on demand.
4. Ask one question and check that a reply appears.
5. Save a fact and search for it (START.md section 7, step 5).
6. Double-click `Stop-Bubba.cmd`; it stops services and jobs and checks the ports.

## 6. Results, licence and links
- No completed public benchmark score for Bubba 4B exists yet; base-model card scores are the makers' values, not Bubba results.
- Speed numbers from one test PC and full tables are in [Benchmarks](vault/70%20Tests%20and%20benchmarks/Benchmarks.md). Test and browser checks also need Node.js 20 or newer on PATH (`node --check website/app.js`).
- 05 Settings > Benchmarks runs system checks, public benchmarks and diagnostic benchmarks; runs are saved on disk.
- Licence: our scripts, website and docs use the MIT License ([LICENSE](LICENSE)).
- Third-party notices are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md); tool licences are in [LICENSES/README.md](LICENSES/README.md).
- Renamed models keep their upstream licences (Apache-2.0 and MIT; [NOTICE](NOTICE), [MODEL-LICENCES.md](MODEL-LICENCES.md)).
- Plain words on licences are in [Licences in Plain Words](vault/90%20Reference/Licences%20in%20Plain%20Words.md).
- FreeDive is MIT; its licence text is [LICENSES/FreeDive-LICENSE.txt](LICENSES/FreeDive-LICENSE.txt).
- BubbaAI is free and open source software.
- Revenue cap: none is set yet; the owner must decide any cap before publishing ([MODEL-LICENCES.md](MODEL-LICENCES.md)).
- Vault: [Start Here](vault/Start%20Here.md), [Index](vault/Index.md). Start guide: [START.md](START.md).
