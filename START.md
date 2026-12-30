# Start BubbaAI

This guide gives the plain steps to run BubbaAI on a Windows PC. BubbaAI's own models and services stay on this computer; the Browser, marketplace tabs and model download use the internet. All folders come from one file: `config/paths.json`.
Plain words for technical terms: [Words List](vault/90%20Reference/Words%20List.md).

## 1. Machine requirements

- **Windows:** Windows 10 or Windows 11, 64-bit. (Built and tested on the author's test PC: Windows 10 Home 64-bit, 2026-12-17; test-PC record in `vault/70 Tests and benchmarks/Benchmarks.md`.)
- **Python:** Python 3.12 or newer. Check with `python --version` in a terminal. On Windows, tick **Add python.exe to PATH** during install. (Tested with Python 3.15.2; checked live on 2026-12-21 with `python --version`.) No extra Python packages are needed to run the site; the small services use only the Python standard library. The local trainer, export scripts and public-benchmark tools use the pinned packages in `requirements.txt` (see [Python Requirements](vault/00%20Start%20here/Python%20Requirements.md) for the CUDA and CPU-only install ways).
- **GPU:** an NVIDIA GPU with enough VRAM and a CUDA-capable driver. (Author's test PC, 2026-12-17: RTX 3060 12 GB, 12288 MiB; source line in `vault/70 Tests and benchmarks/Benchmarks.md`.)
- **NVIDIA driver and CUDA:** a current NVIDIA driver with CUDA 13.5 support. (Test PC record, 2026-12-17: NVIDIA-SMI 621.40, CUDA driver version 13.5, recorded in `vault/80 Work on the project/Logs/Phase 9 - Log.md` section 15. The engine loads the CUDA 13 runtime DLLs `cublas64_13` and `cudart64_13`.)
- **RAM:** 32 GB. (Test PC, 2026-12-17: 32 GB total, `logs/phase2-benchmarks.txt` reads `total_gb: 31.94`; tests limited to 60% = 19.2 GB per `config/memory.json`.)
- **Free disk:** about 15 GB for the model files (8 files, about 12.71 GB total) plus space for the logs, data and backups.
- **Tools:** included in this project folder (`tools\`). The llama.cpp b13435 build is a Windows CUDA 13.5 build; see section 3.
- **A web browser** to open the site.

## 2. What is not included

- **Model files (`.gguf`):** not shipped. On first start the setup asks whether to download them with the script in section 4.
- **Tool programs:** included in this project folder: `llama-server.exe` and its DLLs (llama.cpp b13435, Windows CUDA 13.5 build) and `llama-swap.exe` (llama-swap v284). See section 3 and `LICENSES\`.
- **Folders left out of the public set:** `training/`, `data/`, `website/data/`, `memory/`, `jspace/`, `graph/`, `model/`, `temp/`, `python-packages/`, `benchmarks/vendor/`, `benchmarks/runs/`, `BaseResearch/`, `backups/`, `logs/`, `tmp/`, `private/`, `config/setup.json`, `config/serving-auth.json`, `config/llama-swap.runtime.yaml` and `.obsidian/` (all gitignored local folders or files).
- **Public-style benchmark samples:** the 6 sample and manifest files under `benchmarks/data/` (`livecodebench_style`, `bfcl_style`, `longctx_style`) ship, so the Quick sample suites work offline.
- **Official public benchmark data for the Fine-tuner leak check:** not shipped. Fetch it once into `benchmarks\data\` with the command under Settings > Fine-tuner in section 7; the 6 sample files are not enough for the leak check.
- **Old archive:** the old project archive is not part of this build and is not used.

## 3. Tool programs (included in this repo)

The tool programs are included in `tools\` in this project package. The llama.cpp build is the **Windows CUDA 13.5 x64** build. The version and release archive hash values here come from the author's build logs (not shipped: `logs/phase1-download.log` 2026-12-17, `logs/phase1-engine-version.txt` and `logs/phase1-llama-swap-version.txt`).

**Git LFS first:** the repo keeps the 54 DLLs in Git LFS (Git Large File Storage: a Git add-on that keeps big files outside the normal Git store): 33 under `tools\llama.cpp\b13435\` and 21 under `tools\freedive\vendor\`. A GitHub-style ZIP download gives small pointer files, not the real DLLs; get the real files with `git clone` after `git lfs install`. A clone without Git LFS gets pointer files instead of those DLLs. The 33 llama.cpp DLLs are required to start. The 21 FreeDive vendor DLLs are needed only while the optional FreeDive switch is on (off by default); get them with `git lfs pull`, and note there is no separate release archive for them. If you cannot use Git LFS, download the two llama.cpp release archives from the links below (and the llama-swap archive below) and check that `tools\llama.cpp\b13435\cublasLt64_13.dll` is 499,102,832 bytes.

- **llama.cpp b13435** (version 1.2.0-dev, commit 0c93da0d7, Clang 22.1.8, CUDA 13.5 build) — included at `tools\llama.cpp\b13435\` (58 files, 846,131,318 bytes):
  - Release page: https://github.com/ggml-org/llama.cpp/releases/tag/b13435
  - `llama-b13435-bin-win-cuda-13.5-x64.zip` — 230,106,910 bytes — SHA-256 `87fbc108d57e6aad439463efa6d1753702eae45fecbca133616247e5b6737dde`
  - `cudart-llama-bin-win-cuda-13.5-x64.zip` — 426,314,199 bytes — SHA-256 `c2bf4cc202bfbaaa7a0b75f5082457c3811326947bb216059b72839d844e9cba`
  - The two release archives were unpacked into that folder; `llama-server.exe`, the DLLs and `LICENSE-LLVM-OpenMP` are there. Pass 117 added `LICENSE` (MIT) and `NVIDIA-CUDA-13.5-EULA.pdf` in that folder.
- **llama-swap v284** (commit d243996, built 2026-12-17T06:14:48Z) — included at `tools\llama-swap\v284\` (92 files, 47,892,884 bytes):
  - Release page: https://github.com/mostlygeek/llama-swap/releases/tag/v284
  - `llama-swap_284_windows_amd64.zip` — 24,999,209 bytes — SHA-256 `8f9c9ce6a1890f8f9d5d60a313d7f97002a9fd17f2e63c998235dcc5ce2a5d4c`
  - The release archive was unpacked into that folder; `llama-swap.exe` and `LICENSE.md` are there.
- Licence texts: `LICENSES\README.md` lists every source. llama-swap v284 ships MIT (`LICENSES\llama-swap-v284-LICENSE.md`); llama.cpp b13435 is MIT (`LICENSES\llama.cpp-b13435-LICENSE`, fetched from the upstream repository at tag b13435; copy in `tools\llama.cpp\b13435\LICENSE`) and ships `LICENSE-LLVM-OpenMP` (`LICENSES\llama.cpp-b13435-LICENSE-LLVM-OpenMP`); the NVIDIA CUDA runtime DLLs stay in the build and the full NVIDIA CUDA Toolkit EULA, Release 13.5, is saved as `tools\llama.cpp\b13435\NVIDIA-CUDA-13.5-EULA.pdf`, with quoted terms in `LICENSES\NVIDIA-CUDA-EULA-NOTE.md`.
- Check a file in PowerShell: `Get-FileHash <file> -Algorithm SHA256` must equal the value above for a re-downloaded archive.
- Size and storage (2026-12-29): `tools\` holds 2,307 tracked files in all: the llama.cpp and llama-swap programs hold 150 files and 894,024,202 bytes, and FreeDive's vendored runtime makes up the rest. Two CUDA DLLs are over 100 MB: `cublasLt64_13.dll` (499,102,832 bytes) and `ggml-cuda.dll` (218,644,480 bytes). GitHub refuses files over 100 MB, so the tools travel in the repo through **Git LFS** (Git Large File Storage: a Git add-on that keeps big files outside the normal Git store). The rule in `.gitattributes` is `tools/**/*.dll filter=lfs diff=lfs merge=lfs -text` (54 DLLs); all 150 tool files are tracked in the repo (local commit, no remote; the `.git/lfs` store holds 846,826,200 bytes, about 847 MB).

## 4. Model files (download these)

The 8 files are about 12.71 GB together (12,707,151,680 bytes; `models` folder, 2026-12-17). Hashes come from the author's build logs (not shipped: `logs/phase1-models-sha256.txt` for 6 files and `logs/phase2-extra-models-sha256.txt` for 2 files added in Phase 2; `logs/phase1-models.txt` lists only the first 6). Put them in the `models` folder with these exact names:

### Get the models with one script

Use one script to download all 8 files into one folder of your choice:

- **Windows (from `cmd.exe`, no extra installs):** `download-bubba.cmd` (or `download-bubba.cmd D:\some\folder`)
- **Git Bash on Windows, or bash + curl on Linux/macOS (download only; start and stop need Windows 10 or 11):** `bash download-bubba.sh` (or `bash download-bubba.sh /some/folder`)

The first start asks whether to run this script for your chosen folder (section 6); the startup script calls it and never copies its URLs or file list. Run without a target folder, the script defaults to `models` next to the script; first start always passes your chosen `<data_root>\models` folder and prints the exact quoted command to use later. The script checks free disk space first, resumes a partial `<file>.part`, skips a file that is already complete and matches its SHA-256, checks size and SHA-256 after each download, prints a final table (`OK` / `FAILED` / `SKIPPED`) with the total bytes, and exits nonzero if any file failed. Add `--dry-run` to check free space and existing files without the network; files still to fetch show `PENDING`. On a successful non-dry run both scripts also copy `NOTICE` and `LICENSES\models\` into the target folder beside the model files, so the licence bundle travels with the weights; a `--dry-run` or a failed run copies nothing, and a missing bundle prints a `[note]`.

The 8 files all have a public home on Hugging Face (checked 2026-12-21); no file needs a release asset, and all 8 sit in one list at the top of both scripts:

- `ggml-org/Qwen3.5-4B-GGUF`: `Qwen3.5-4B-Q4_K_M.gguf`, `mtp-Qwen3.5-4B-Q4_0.gguf`, `mmproj-Qwen3.5-4B-Q8_0.gguf`
- `unsloth/Qwen3.5-0.8B-GGUF`: `Qwen3.5-0.8B-Q4_K_M.gguf`
- `unsloth/Qwen3.5-2B-GGUF`: `Qwen3.5-2B-Q4_K_M.gguf`
- `ornith-ai/Ornith-1.5-9B-GGUF`: `Ornith-1.5-9B-Q4_K_M.gguf`
- `Qwen/Qwen3-Embedding-0.6B-GGUF`: `Qwen3-Embedding-0.6B-Q8_0.gguf`
- `ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF`: `qwen3-reranker-0.6b-q8_0.gguf`

The exact URL for each file is in the marked `FILE SOURCES` block at the top of both scripts; edit only that block if the host moves. **Check it worked:** run the script again (or with `--dry-run`); all 8 rows must show `SKIPPED`, `Total bytes: 12707151680` and `RESULT: PASS`. On the first run every row must show `OK` and `RESULT: PASS`. The SHA-256 column in the table below is the same check the script uses.

| File | Bytes | SHA-256 | Role |
| --- | --- | --- | --- |
| `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | `217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14` | Main brain (Bubba 4B) |
| `mtp-Qwen3.5-4B-Q4_0.gguf` | 436,417,984 | `ed8be990c89a87df4bfa09201707802fb0a59308ce10cda664a820ee352e71df` | MTP head for Bubba 4B |
| `Qwen3.5-0.8B-Q4_K_M.gguf` | 532,517,120 | `bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517` | Drafter slot (default) |
| `Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 | `aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223` | Drafter slot (other choice) |
| `Ornith-1.5-9B-Q4_K_M.gguf` | 5,780,090,816 | `70c112196e0b7023803c9762752e46d29e612a92c83f995bc3ba1ceb07e8fab6` | Coding sidecar (Bubba 9B) |
| `Qwen3-Embedding-0.6B-Q8_0.gguf` | 639,150,592 | `06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439` | Memory embed model |
| `qwen3-reranker-0.6b-q8_0.gguf` | 639,153,184 | `22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48` | Memory rerank model |
| `mmproj-Qwen3.5-4B-Q8_0.gguf` | 366,894,560 | `5a5ba634d46f9888599963bfc52194eadf099e1efdbee46d71957d911cf62654` | Image projector for Bubba 4B |

Hashes come from the author's build logs (not shipped): `logs/phase1-models-sha256.txt` and `logs/phase2-extra-models-sha256.txt` (2026-12-17).

Download pages (match files by name, then check size and SHA-256):
- Qwen3.5-4B, its MTP head and its image projector: https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF
- Qwen3.5-0.8B: https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF
- Qwen3.5-2B: https://huggingface.co/unsloth/Qwen3.5-2B-GGUF
- Ornith-1.5-9B: https://huggingface.co/ornith-ai/Ornith-1.5-9B-GGUF
- Qwen3-Embedding-0.6B: https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF
- Qwen3-Reranker-0.6B: https://huggingface.co/ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF

The launcher tells you if a required file is missing.

## 5. Folders and the project root

**The root is the project folder that holds `scripts\` and `config\`.** If you move the whole project folder to another local drive or folder, set `root` in `config/paths.json` to that folder's path. The root must be the local folder that contains `scripts\bubba_paths.py` and `config\paths.json`, or the launcher cannot start. A network (UNC) path is refused. Every other key is a folder name (or a local full path) inside the root or inside the chosen `data_root` folder: `models`, `tools`, `data`, `memory`, `jspace`, `graph`, `logs`, `backups`, `vault`, `website`, `temp`.

You can edit `config/paths.json` by hand, or open the website after the first run and open **Settings > Folders**: type or browse a path, check that it exists and is writable, then save. The section never writes files while it checks, refuses a network (UNC) path, and does not create folders for you: a folder must already exist and sit inside the main folder or the chosen data folder.

### One-time step before the first run (now done by first start)

For any fresh copy, clone or moved folder, the first start asks for a folder and does this step itself: it writes `config/paths.json`, creates every folder inside your chosen folder, and runs the generator once the model files are there. No file edit is needed for a fresh clone. Only if you prefer to set the folder by hand, set `root` in `config/paths.json` to that folder (the default `.` means "this folder"), then run this once before the first `Start-Bubba.cmd`:

```
python -B scripts/phase3_slot_config.py
```

It writes `config/llama-swap.yaml` for your folder. The shipped `config/llama-swap.yaml` uses relative paths from the project root; this step sets them for your folder and is also needed after any other config change (section 8). It stops with `slot model file does not exist` until the model files read from the live configs are in place: the drafter slot model (default `Qwen3.5-0.8B-Q4_K_M.gguf`), the MTP head when `drafting.mode` is `draft-mtp` (`mtp-Qwen3.5-4B-Q4_0.gguf`), the Ornith model, and the memory embed and rerank models in `models\` (section 4). It does not check the main 4B file, the image projector or the unused 2B drafter.

## 6. First run

1. Double-click **`Start-BubbaAI.cmd`**. (`Start-Bubba.cmd` is kept as the same start. `Start-BubbaAI.sh` and `Start-Bubba.sh` are the same start from Git Bash on Windows; on Linux or macOS they exit with a plain Windows-only message. Windows 10 or 11 is the only supported platform.) The start script rejects an unknown flag (for example a misspelled `--no-brower`) before it writes any config or log file. Before setup its one-start lock file sits in the system temp folder; after setup it is `<chosen>\logs\bubba-start.lock`. On the first run with no setup file it asks in plain words:
   - **Folder:** where to keep models and data, default `model` beside the script. Enter takes the default; any local drive is allowed. Every BubbaAI folder (models, logs, data, memory, jspace, graph, backups, temp and the website data folders) is created inside it; the shipped `tools`, `website` and `vault` folders stay where they are. An existing `data_root` folder in `config/paths.json` is kept without asking; pass `--models-dir PATH` or `--first-start` to change it. If the chosen folder sits inside the project folder and is not ignored by `.gitignore`, first start prints a `[note]` warning with the folder name and the `.git/info/exclude` fix.
   - **Requirements:** checks Python 3.12+, curl, the bundled tools, an NVIDIA GPU and the Python packages in `requirements.txt`. These packages are optional: the chat and local services work without them. If automatic packages are missing (the pins support Python 3.12 to 3.14), it asks: install them now (`y`, into `<chosen>\python-packages`, then setup resumes by itself) or leave them for you to install later (`n`, with the plain pip command). When only manual items are missing (for example the NVIDIA GPU or a tool), it lists them under `Left for you to install` and asks no install question. The pinned CUDA torch wheel supports Python 3.12 to 3.14; on newer Python the automatic install is off, first start says so plainly before any pip run and continues, naming the pip command.
   - **Models:** shows free space at the chosen folder, then asks whether to run the download script (`download-bubba.cmd` on Windows, `download-bubba.sh` from bash) into `<chosen>\models`. Decline and it prints the exact quoted command and target for later: `download-bubba.cmd "<chosen>\models"` and `bash download-bubba.sh "<chosen>/models"`.
   - **Extra questions:** whether the Fine-tuner will be used (then the Hugging Face base folder and datasets folder, defaulted inside the chosen folder but you can pick any local folder; the chosen Hugging Face folder is written into `config/finetune.json` and every target's `base_hf` folder is created under it), and a check of the fixed port set. If a port is busy it names the port and `pid N`, or `another program`: close it and press Enter to retry, or type `q` to pause with answers saved and continue on the next start.
   - **Write configs:** shows the config files it will update (including `llama-swap.yaml`) and asks for your yes first. It keeps a copy of old configs in `<chosen>\backups\setup-config-<stamp>`, writes the answers, runs the model config generator when model files are present, saves `config/setup.json`, then starts.
   It reads `config/paths.json` and starts the services in this order:
   - memory on `127.0.0.1:8084`
   - J-Space on `127.0.0.1:8087`
   - graph on `127.0.0.1:8088`
   - website on `127.0.0.1:8089`
   - FreeDive on `127.0.0.1:8090` (the optional computer-use helper; its switch stays off until you turn it on)
   - llama-swap on `127.0.0.1:8080` (it loads a model only when a request asks for one)
   Later runs with `config/setup.json` done go straight to the start and ask nothing.
2. After the website answers, `Start-BubbaAI.cmd` opens **http://127.0.0.1:8089** in your default browser. If no browser opens, open that address yourself. To skip the browser, run `Start-BubbaAI.cmd --no-browser` or set `BUBBA_NO_BROWSER=1`.
3. To stop everything, double-click **`Stop-Bubba.cmd`**. (`Stop-Bubba.sh` is the same stop from Git Bash on Windows; on Linux or macOS it exits with a plain Windows-only message because the stop script uses Windows process tools.) It stops the services, stops a running fine-tune worker, saves a running benchmark run as stopped, and checks that the ports are closed. If a stop fails, `Stop-Bubba.cmd` prints `Stop FAILED. Read the messages above.` (the `.sh` prints the same line); the Explorer double-click window stays open so the line stays readable.

Each service writes its stdout log to the `logs` folder as `bubba-*.stdout.log`; the launcher's own output stays on the console.

## 7. Check it works

1. Start the stack with `Start-Bubba.cmd`; wait for `[ok]` for memory, J-Space, graph, website, FreeDive and llama-swap. The site opens at `http://127.0.0.1:8089`.
2. Open `http://127.0.0.1:8080/health` in a browser (or run `curl.exe http://127.0.0.1:8080/health`); llama-swap v284 returns plain text `OK` (the site accepts plain `OK` or JSON `{"status":"ok"}`).
3. Load Bubba 4B: open `http://127.0.0.1:8089`, go to the **Chat** tab and choose model `bubba-4b`. Auto is fine; leave it or pick bubba-4b by hand. (Or send a request with `"model": "bubba-4b"` to `http://127.0.0.1:8080/v1/chat/completions`.) llama-swap loads the model on demand; the first load takes a few seconds.
4. Ask one chat question (for example "Reply with OK.") and check that a reply appears.
5. Run one memory recall check: save a fact, then search for it.
   - `curl.exe -s http://127.0.0.1:8084/tools/memory_save -H "Content-Type: application/json" -d "{\"text\":\"The launch code is cedar-42.\",\"facts\":[\"The launch code is cedar-42.\"]}"`
   - `curl.exe -s http://127.0.0.1:8084/tools/memory_search -H "Content-Type: application/json" -d "{\"query\":\"launch code\",\"k\":1}"`
   - The search reply must contain `cedar-42`.
6. Double-click **`Stop-Bubba.cmd`** (`Stop-Bubba.sh` is the same for Git Bash on Windows; other systems exit with a plain message); it stops the saved service processes and running jobs and checks that ports 8080, 8081, 8082, 8083, 8084, 8085, 8086, 8087, 8088, 8089 and 8090 are closed.

### Try the Coding tab (02 Coding)

1. In the site, click **02 Coding**. Press **New project**, pick a parent folder and type a name (or press **Open folder** and pick an existing folder). The folder becomes a project and its file tree shows on the left; the first time, a short memory file `BUBBA.md` is added to the folder.
2. Click a file in the tree to open it in an editor tab. Edit it, then press **Save** (or Ctrl+S): the tab's unsaved dot disappears and the status bar shows the path, line and column, size and file type. Use **+ File**, **+ Folder**, the row buttons, F2 or Delete to add, rename or remove files. Folders marked **ignored** (node_modules, .git, __pycache__, .venv) are listed but not walked.
3. Press **Search** on the left strip: search file names, or switch to content search for text inside files. Press **Project memory** to edit `BUBBA.md`; **Save memory** writes the file and one memory row for `project:<project id>` (needs the memory service on 8084).
4. The top bar has **Home** plus five numbered tabs: **01 Chat**, **02 Coding**, **03 Models**, **04 Agents**, **05 Settings**. Overview stays the landing panel, and Folders, Fine-tuner and Benchmarks live inside Settings.

### What the site now has (passes 138 to 142r)

- **Chat and Coding:** both tabs have one compact composer row (Mode, Model, Reasoning, Send) and a closed **More** fold for the rest; Chat keeps its Stop button and the 02 Coding Change log keeps Keep/Undo; 142f adds edit and resend with reply versions in Chat, 142g adds a message queue in Chat and Coding and pinned folders, and 142q moves model search inside the model dropdown.
- **03 Models and serving:** the **Serving** box folds advanced settings behind one saved **Advanced serving settings** fold; each model card and front-door row has a context **Scan** and limit picker (per-model context limit); **Swap** swaps any app model id for a local GGUF or an endpoint, and a swapped id follows the served model name with the slot name as an alias.
- **Bubba Modes A to D as model ids:** each set mode is a pointable id `bubba-a` to `bubba-d` with its own model and context limit, edited from Settings > Modes, 03 Models, the serving section or the mode row.
- **04 Agents:** the list is editable: **Add agent** (the eight templates stay available in the create screen) and **Delete** with one confirm; saved chat files and the memory store stay.
- **Settings > MCP and Skills marketplaces:** the MCP Marketplace searches the Official MCP Registry and the mcpHQ list (Get/Setup opens the server page; nothing installs by itself) and the Skills Marketplace saves plain files only after a confirm screen with SHA-256; 142r adds an Upload skill button (Markdown files only) and a two-click trashcan on skill and MCP server boxes.

### Try Fine-tuner and Benchmarks inside Settings

Before the first Fine-tuner run, fetch the public benchmark data that the leak check uses:

```
python -B scripts/fetch_public_benchmarks.py --only gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt
```

This writes the files under `benchmarks\data\`. The Fine-tuner page says plainly that the leak-check data is not downloaded yet and shows this command until the data is on disk; the Start run error names the same command. Run it in a terminal, then press **Start run** again. With no `--only`, the script fetches all public benchmark data, including LiveCodeBench. The 6 public-style sample files are not enough for the leak check.

1. In the site, open **Settings > Fine-tuner**. Pick a base model (from the list or a local `.gguf` path; the dry run needs none of these), pick or paste a dataset, keep the engine on **Dry run** (the default; needs no model file, no base weights and no GPU), and press **Start run**. Watch progress; try **Pause**, **Resume** and **Stop**. The run and its checkpoints stay under `<chosen>\data\website\finetune\runs\` after first start (the shipped default is `website\data\finetune\runs\` before first start).
2. Open **Settings > Benchmarks**. Pick a model ID, mark the run base or fine-tuned, tick tests and press **Dry run** to see sample scores (marked as sample only, not measurements). A real run needs the GPU and llama-swap, waits for the GPU, and is refused with a plain message while waiting.
3. Double-click **`Stop-Bubba.cmd`** (`Stop-Bubba.sh` is the same for Git Bash on Windows; other systems exit with a plain message) when you are done. It stops a running fine-tune worker and saves a running benchmark run as stopped with its partial results. The local engine is offered only when the trainer command is set, the training Python exists and looks runnable, each of torch, transformers, peft and bitsandbytes has a non-empty package marker in its package folders, and at least one target base folder is present (the chosen target base is checked at Start run); otherwise the options list the blockers and Start run refuses with those words. A trainer command that cannot start now writes a `failed` progress record with the plain error text. The local trainer command is already set in `config\finetune.json`; real training is still blocked by the missing `training\` files (see below), while the dry run needs no model or GPU.

### Real training and export need `training/` (not in git)

The dry run needs no model and no GPU. Real training and export need files in `training\`, which is not shipped. The Fine-tuner page says `weights not downloaded yet` for each base until you get them (`folder missing` is only the internal status):

- **Base weights (safetensors):** the Fine-tuner page lists the base each part needs, its size and download URL. To download with the helper script, run `python -B scripts/fetch_trainer_bases.py --targets main_4b` (or `--targets main_4b embedder_06b reranker_06b drafter_08b drafter_2b sidecar_9b mtp_4b vision_4b` for all eight). It writes to `training\base\<name>\`, checks sizes and hashes, and keeps a log at `logs\trainer-bases-download.log`; `--check-only` verifies files already on disk without the network. This is a large download (the main 4B base is about 9.3 GB); nothing downloads by itself.
- **llama.cpp converters:** no script copies them. Copy `convert_hf_to_gguf.py`, `convert_lora_to_gguf.py` and the `conversion\` folder from the llama.cpp b13435 source (release page in section 3) into `training\llama.cpp\`. Export needs those files there.
- **Vision sample:** the 2-image sample under `training\data\vision-sample` is also not shipped; make your own folder with images and `captions.txt` (one line per image: file name, caption).
- **Node.js:** install Node.js 20 or newer and put `node` on PATH. The test suite uses it to check `website/app.js`.
- **Python packages:** install `requirements.txt` into Python 3.12 or newer (pins tested with Python 3.12; see [Python Requirements](vault/00%20Start%20here/Python%20Requirements.md)); set `trainingPython` in `config\finetune.json` if the trainer should use a different Python.

## 7b. Run a copy beside another stack (port base)

Set `BUBBA_PORT_BASE` before start and stop to move the whole fixed port set 8080 to 8090 by one offset (11 ports: llama-swap, 4B, slot, Ornith, memory, embed, rerank, J-Space, graph, website, FreeDive). For example, `set BUBBA_PORT_BASE=38080` on Windows moves llama-swap to 38080 and the website to 38089. Start, stop, first-start port checks and the Python services use that one map; a shifted runtime llama-swap config is written to the gitignored `config/llama-swap.portbase.yaml`. The value must be 1024 to 65525.

## 8. Change a setting and rebuild the llama-swap config

The llama-swap config is generated from the config files. After you edit `config/drafter.json`, `config/ornith.json`, `config/memory.json`, `config/jspace.json`, `config/graph.json`, `config/website.json` or `config/paths.json`, run:

```
python -B scripts/phase3_slot_config.py
```

The script checks hosts, ports and paths, writes a temp file, validates it with `llama-swap.exe -validate`, and only then replaces `config/llama-swap.yaml`. A bad config never lands on disk.

## 9. Licence and revenue cap

- Our own scripts, website and docs are under the MIT License (`LICENSE`).
- The tools included in `tools\` keep their own licences: llama-swap v284 MIT (`LICENSES\llama-swap-v284-LICENSE.md`); llama.cpp b13435 MIT (`LICENSES\llama.cpp-b13435-LICENSE`, fetched from the upstream repo at tag b13435; copy in `tools\llama.cpp\b13435\LICENSE`) and `LICENSE-LLVM-OpenMP` (`LICENSES\llama.cpp-b13435-LICENSE-LLVM-OpenMP`); the NVIDIA CUDA runtime DLLs stay in the build: NVIDIA CUDA Toolkit EULA, Release 13.5 (Nov 02, 2026), Attachment A allows them to be distributed with the app. Full EULA PDF and notice line: `tools\llama.cpp\b13435\NVIDIA-CUDA-13.5-EULA.pdf`, `LICENSES\NVIDIA-CUDA-EULA-NOTE.md`. See `LICENSES\README.md`.
- The renamed models keep their upstream licences (`NOTICE`, `MODEL-LICENCES.md`); the licence text and copyright notice for all six shipped models are stored under `LICENSES\models\`, with the GGUF download repo named beside each (`LICENSES\models\README.md`).
- Revenue cap: none is set yet; the owner must decide any cap before publishing (`MODEL-LICENCES.md`).
