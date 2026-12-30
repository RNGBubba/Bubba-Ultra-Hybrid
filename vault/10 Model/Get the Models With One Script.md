# Get the Models With One Script

Status: **done 2026-12-21** (download scripts pass; no model load, no GPU, no stack start). Part: Model. Folder: `10 Model\`.
Plain words for the terms here are in [[Words List]]. Related: [[Main Brain - Bubba 4B]], [[Drafter Slot]], [[Ornith - Bubba 9B]], [[Embedding and Reranker]], [[Phase 9 - Log]], [[Index]].

## Get the models with one script

The model files (`.gguf`) are too big for the repo, so two scripts fetch all 8 of them into one folder of your choice. They do the same thing and hold the same list:

- **Windows (from `cmd.exe`, no extra installs):** `download-bubba.cmd` [target folder]
- **Linux or macOS (`bash` + `curl`):** `bash download-bubba.sh` [target folder]

The default target folder is `models\` (Windows) or `models/` (Linux/macOS) next to the script. Give a folder as the first argument to use another place. Add `--dry-run` to check free disk space and existing files only: it uses no network and changes nothing; files still to fetch show `PENDING`.

### What it downloads and where from

All 8 files have a public home in the four Bubba Family repos on Hugging Face today (checked 2026-12-30 against each repository file list). No file needs a release asset; the 8 entries sit in one list in both scripts. Upstream GGUF sources are named in `MODEL-LICENCES.md`.

| File | Bytes | Source repository (Hugging Face) |
| --- | --- | --- |
| `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | `MrBubbaJ/Bubba-4B` |
| `mtp-Qwen3.5-4B-Q4_0.gguf` | 436,417,984 | `MrBubbaJ/Bubba-4B` |
| `Qwen3.5-0.8B-Q4_K_M.gguf` | 532,517,120 | `MrBubbaJ/Bubba-Drafters` |
| `Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 | `MrBubbaJ/Bubba-Drafters` |
| `Ornith-1.5-9B-Q4_K_M.gguf` | 5,780,090,816 | `MrBubbaJ/Bubba-9B` |
| `Qwen3-Embedding-0.6B-Q8_0.gguf` | 639,150,592 | `MrBubbaJ/Bubba-Memory` |
| `qwen3-reranker-0.6b-q8_0.gguf` | 639,153,184 | `MrBubbaJ/Bubba-Memory` |
| `mmproj-Qwen3.5-4B-Q8_0.gguf` | 366,894,560 | `MrBubbaJ/Bubba-4B` |

Total: 12,707,151,680 bytes. Sizes and SHA-256 values match `START.md` section 4, the files in `models\` on this PC (all 8 re-hashed on 2026-12-20/21), and the Hugging Face LFS entries.

Each URL is a Hugging Face resolve URL, for example `https://huggingface.co/MrBubbaJ/Bubba-4B/resolve/main/Qwen3.5-4B-Q4_K_M.gguf`. The exact URL for each of the 8 files is in the marked **FILE SOURCES** block at the top of both scripts. If the host changes, edit only that block (and the one list below it if a file name changes); the logic stays the same. One URL per file is needed because the 8 files live in 4 different Hugging Face repositories (the four Bubba Family repos), so a single base URL cannot cover them.

The tools (`tools\`) are already in the repo through Git LFS; these scripts download only the model files, not the tools.

### What it does, step by step

| Step | Plain meaning |
| --- | --- |
| 1. Pick target | First argument, or `models\` / `models/` next to the script. The folder is created if needed. A network UNC path is refused on Windows. |
| 2. Check free disk space | Before any download, the script counts the bytes still needed (a `.part` file counts only for its missing bytes) and prints free bytes and needed bytes. If free is too low, it stops with `ERROR: not enough free disk space ...` and exits 1. |
| 3. Skip a complete file | If `<name>` exists with the exact size and its SHA-256 matches, it shows `SKIPPED` and makes no request. |
| 4. Resume a partial file | A partial download sits in `<name>.part`. The script continues it with `curl -C -` (an HTTP Range request), so bytes already on disk are kept. If the `.part` is already complete, it is checked and moved into place. |
| 5. Verify after download | Size and SHA-256 are checked before the file is moved from `.part` to its final name. A bad `.part` is removed, so the next run starts clean; a wrong final file is removed and downloaded again. |
| 6. Final table | Prints one row per file: `FILE`, `STATUS` (`OK`, `FAILED`, `SKIPPED`), `BYTES`, then `Total bytes`, `Verified bytes (OK + SKIPPED)` and `RESULT: PASS` or `RESULT: FAIL`. Exit code is 0 only when no file failed. |

Windows uses the built-in `curl.exe` (Windows 10 version 1803 or later and Windows 11), `certutil` for SHA-256 and PowerShell for 64-bit byte arithmetic. Linux/macOS uses `curl` and `sha256sum` or `shasum`.

### How to check it worked

1. Run the script again (or with `--dry-run`). All 8 rows must show `SKIPPED`, `Total bytes: 12707151680` and `Verified bytes (OK + SKIPPED): 12707151680`, with `RESULT: PASS`.
2. On the first run, every row must show `OK` and `RESULT: PASS`.
3. To check a file by hand: `sha256sum <file>` on Linux/macOS, or `certutil -hashfile <file> SHA256` (or `Get-FileHash <file> -Algorithm SHA256` in PowerShell) on Windows. The value must equal the SHA-256 column in `START.md` section 4.

### Tests without the model network

Evidence: `logs/phase9-download-test.txt` (local HTTP server on `127.0.0.1` with Range support, plus real `--dry-run` on the `models` folder). Both scripts were tested with 2 small files; all assertions passed:

- space check too low: clear message, exit 1, 0 HTTP requests;
- full download: size and SHA-256 checked, 2 `OK`, exit 0;
- skip-if-complete: 2 `SKIPPED`, 0 HTTP requests, exit 0;
- resume: `.part` of 40,000 bytes continued with HTTP 206 `Range: bytes=40000-`, final hash OK, exit 0;
- SHA-256 mismatch and HTTP 404: `FAILED` row, bad file removed, exit 1;
- real scripts with `--dry-run` on `<project folder>\models`: all 8 `SKIPPED`, total 12,707,151,680 bytes, exit 0 (sh 51.6 s, cmd 57.5 s).

One real bug was caught and fixed by the test: in the Windows `.cmd`, `shift` in the argument parser cleared `%~dp0`, so `--dry-run` without a target folder put `models\` under the current folder. The script now saves `SCRIPT_DIR=%~dp0` at the top before parsing arguments.

### Alternatives not used

- **One Python downloader:** the project already has Python, but the owner asked for a `.cmd` that runs with no extra installs and a `.sh` with only bash and curl.
- **One base URL:** not possible while the files sit in 4 Hugging Face repositories; one URL per file in one marked block is simpler than a mapping table.
- **Downloading tools too:** not needed; tools travel in the repo through Git LFS.

## Links

- [[Main Brain - Bubba 4B]]
- [[Drafter Slot]]
- [[Ornith - Bubba 9B]]
- [[Embedding and Reranker]]
- [[Words List]]
- [[Phase 9 - Log]]
- [[Index]]

## Pass 133: the window stays open

When `download-bubba.cmd` is double-clicked from Explorer, it now pauses before it exits so `RESULT: PASS` or a `FAILED` line stays readable. A run from a terminal or another script does not pause. `download-bubba.sh` tells the user to run it from a terminal so the final table stays visible. A **Git LFS pointer** is a small text file that stands in for a real binary when Git LFS (Git Large File Storage) was not installed; the launcher now treats such a file as missing and says to run `git lfs install` and clone again or use the release archives. See [[Fresh Project - Stack]].


## Pass 142d: first start calls this script

The first start asks whether to download the model files and, on yes, calls `download-bubba.cmd` on Windows (or `download-bubba.sh` from Git Bash; download only, start and stop need Windows 10 or 11) with `<chosen>\models` as the target folder. The startup script holds no model URLs or file list; this script stays the one place that does. On no, it skips the download and prints the exact commands for later: `download-bubba.cmd "<chosen>\models"` and `bash download-bubba.sh "<chosen>/models"`. In pass 142v a spaced install path and a spaced target fold work: the call passes one quoted command line and returns the real download exit code. See [[Fresh Project - Stack]].

## Pass 142k: fresh clone proof (2026-12-29)

The model question now names the size (about 12.71 GB) beside the folder path. In a real fresh clone the answer no skipped the download without a model download, the site still started on all six ports, and the next start after the models arrive updates `config\llama-swap.yaml` without any hand edit (covered by the `first_start_test.py` unit check `pending_generator_updates_on_later_start`; not repeated live because no model was downloaded). Report: `GamePlan\142k-fresh-clone.md`.

## Pass 142p: release pack (2026-12-29)

The release pack is written from repo state at `main` HEAD `f37f0d9`: `GamePlan/RELEASE-NOTES-2026-12-30.md` (first public release notes), `GamePlan/HF-UPLOAD-2026-12-30.md` (every file for the Hugging Face model repo and project tree, with real byte sizes, licence per base model and shipped file, the two open owner confirmations from `MODEL-LICENCES.md`, and the exact `git lfs` and `huggingface-cli` commands), `GamePlan/HF-MODEL-CARD.md` (model card draft for the models repo), and `GamePlan/RELEASE-DAY-CHECKLIST.md` (two-minute owner order: backup, owner decisions, final gate, Hugging Face upload, download script and doc update, GitHub push, announcement post). The 8 model files stay 12,707,151,680 bytes; the tracked project tree is 2,903 files / 1,039,722,136 bytes; the stray 9th GGUF (`qwen2.5-0.5b-instruct-q4_k_m.gguf`, 491,400,032 bytes) must not be uploaded. No product code changed, no upload, no push, no model load and no GPU work. (Those numbers are history; pass 142s refreshes them below.)

## Pass 142s: release pack refresh (2026-12-29)

Pass 142s refreshes the release pack numbers from the real tracked tree at the release commit (numbers at pass 142s; pass 142u updates them below); the tracked tree is the list of files Git keeps in the project, measured with `git ls-files` plus each file's size on disk. The HEAD hash line is filled in at release time. At pass 142s the tracked project tree was 2,914 files / 1,039,965,932 bytes; the 8 model files stay 12,707,151,680 bytes, and the model card and licence set was 82,474 bytes plus the 5,471-byte model card. The stray 9th GGUF (`qwen2.5-0.5b-instruct-q4_k_m.gguf`, 491,400,032 bytes) stays local and is never in an upload list. The release notes now name the skill upload button and the two-click trashcan delete on skill boxes ([[Skills]]) and MCP tool server boxes ([[MCP Tool Servers]]). The checklist points at the real licence section of the root README (section 6). The old joined loop-log rows are split into one row per pass in `GamePlan/Loop-log-archive-1-96.md` while `GamePlan/README.md` stays 80 lines with six sections. A skill overwrite now needs the server-side confirm value `OVERWRITE`, not a plain true. See [[Start Here]], [[Main Brain - Bubba 4B]] and [[Index]]. No model load, no GPU work, no upload and no push.

## Pass 142u: docs rework and release-pack refresh (2026-12-29)

Pass 142u replaces root `README.md` with the 79-line, six-section draft and fixes the docs audit mismatches in `START.md`, `MODEL-LICENCES.md`, `LICENSES/` and the four release-pack files. The release pack now uses the installed `hf` CLI, marks every placeholder as an owner item, records gate 8 and gate 9 NOT PASS and gate 10 PASS at `59914ed`, adds `NOTICE` to checklist step 5, and gives the merged repo total without double-counting the 11 tracked model-card and licence files. At this pass the tracked project tree is 2,914 files / 1,039,964,572 bytes; the model repo (8 GGUF files plus the model card and licence files) is 12,707,240,064 bytes in 19 files; a single merged repo is 2,922 files / 13,747,116,252 bytes. The stray 9th GGUF (`qwen2.5-0.5b-instruct-q4_k_m.gguf`, 491,400,032 bytes) stays local and is never in an upload list. See [[Start Here]], [[Fine-tuner and Benchmarks]] and [[Licences in Plain Words]]. No model load, no GPU work, no upload and no push.

## Pass 142v leftovers: licence bundle with the models (2026-12-29)

Both download scripts now copy `NOTICE` and the `LICENSES\models\` files into the target folder after every file verifies and before `RESULT: PASS`. So a user who downloads the weights into a new folder also has the licence bundle beside them. `--dry-run` and failed runs copy nothing. If `NOTICE` or `LICENSES\models\` is missing beside the script, the script prints a `[note]` telling the user to copy them by hand. The temp-folder tests (local HTTP server, real `.sh` and `.cmd` runs) prove a successful run copies both, and a dry run or failed run leaves no licence files behind. Report: `GamePlan\142v-leftovers.md`.
