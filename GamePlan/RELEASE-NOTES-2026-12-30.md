# BubbaAI — first public release (2026-12-30)

These are the release notes for the first public release of BubbaAI, from repo state at
the `main` release commit. The HEAD hash is an **[OWNER ITEM]** placeholder, filled in at release time. Every number here
comes from this repo or from the test PC; no number is invented.

## What BubbaAI is

BubbaAI is a local AI assistant that runs on one Windows PC: the local website, the model
server, memory, J-Space and the graph all stay on `127.0.0.1`; the Browser, the
marketplace tabs and the model download use the internet. FreeDive is a separate
optional computer-use helper: when its switch is on, it sends screen images and requests
to the service chosen in FreeDive (see `NOTICE`).

## The models and their file sizes

The two main models are:

- **Bubba 4B** — main brain. Upstream Qwen3.5-4B, file `Qwen3.5-4B-Q4_K_M.gguf`,
  **3,032,091,584 bytes**.
- **Bubba 9B** — coding and heavy-work sidecar. Upstream Ornith-1.5-9B, file
  `Ornith-1.5-9B-Q4_K_M.gguf`, **5,780,090,816 bytes**.

All 8 model files together are **12,707,151,680 bytes** (about 12.71 GB). The GGUF files
are used as downloaded and are not modified; Bubba names are display names only.

| File | Bytes | Role |
| --- | ---: | --- |
| `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | Bubba 4B main brain |
| `mtp-Qwen3.5-4B-Q4_0.gguf` | 436,417,984 | Bubba 4B MTP head |
| `mmproj-Qwen3.5-4B-Q8_0.gguf` | 366,894,560 | Bubba 4B image projector |
| `Qwen3.5-0.8B-Q4_K_M.gguf` | 532,517,120 | Drafter slot (default) |
| `Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 | Drafter slot (other choice) |
| `Ornith-1.5-9B-Q4_K_M.gguf` | 5,780,090,816 | Bubba 9B coding sidecar |
| `Qwen3-Embedding-0.6B-Q8_0.gguf` | 639,150,592 | Memory embed model |
| `qwen3-reranker-0.6b-q8_0.gguf` | 639,153,184 | Memory rerank model |

Model files are not in the git repo. The download scripts fetch them from the four public
Bubba Family Hugging Face repositories: `MrBubbaJ/Bubba-4B` (Bubba 4B, MTP head, image
projector), `MrBubbaJ/Bubba-9B` (Bubba 9B), `MrBubbaJ/Bubba-Drafters` (Bubba 0.8B and
Bubba 2B) and `MrBubbaJ/Bubba-Memory` (Bubba Embed 0.6B and Bubba Rerank 0.6B); the same
list is in `START.md` section 4 and in both download scripts.

## The six specialities

BubbaAI is built around six jobs (the project's six specialities): **coding**,
**agentic workflow**, **sub-agents**, **memory**, **reasoning**, and **tool usage**.
The repo carries fine-tuning dataset converters for ten data kinds (`memory`, `router`,
`format-classification`, `images`, `vision`, `tool-chat`, `chat-messages`, `commit-edit`,
`subagent-pair`, `reasoning-cot` in `scripts/trainer_data.py`). These support the six
specialities; `commit-edit` is the closest to coding and no kind is named for agentic
workflow. The eight diagnostic benchmark suites (S1 to S8) cover the specialities. No full fine-tune of these models
has been run yet; the shipped models are the upstream weights as downloaded.

## Start as a new user

1. **Clone with Git LFS.** Run `git lfs install`, then `git clone <repo-url>` (`<repo-url>` is an **[OWNER ITEM]** placeholder, filled in at release time).
   Git LFS (Git Large File Storage) is needed because 54 DLLs in `tools\` are stored
   through it. A ZIP download gives small pointer files, not the real DLLs.
2. **Start.** On Windows, double-click `Start-Bubba.cmd`.
   The first start asks plain questions: where to keep models and data (default `model`
   beside the script), a requirements check, whether to install the optional Python
   packages, whether to run the download script, optional Fine-tuner folders, a port
   check, and a yes/no before it writes config files.
3. **Download the models.** Say yes when first start offers the download script, or run
   `download-bubba.cmd` (Windows) or `bash download-bubba.sh` (Linux/macOS) yourself.
   The 8 files total 12,707,151,680 bytes. The script checks free space, resumes partial
   files, and checks size and SHA-256 for each file.
4. **Open the site and pick a model.** The launcher opens `http://127.0.0.1:8089`
   (tabs: Home, 01 Chat, 02 Coding, 03 Models, 04 Agents, 05 Settings). In Chat, leave
   the model on **Auto**, or pick `bubba-4b` by hand. Bubba Modes A to D point at model
   ids `bubba-a` to `bubba-d`. The model address is llama-swap on
   `http://127.0.0.1:8080`.
5. **Stop.** Double-click `Stop-Bubba.cmd` to stop everything.

Linux and macOS scripts exist: `download-bubba.sh` runs on Linux and macOS for download
only, and `Start-Bubba.sh` and `Stop-Bubba.sh` run in Git Bash on Windows. Start and stop
need Windows 10 or 11, the only supported platform.

## The eight benchmark suites: what is measured and what is not

**Built on this PC, not yet run:** our own diagnostic suites S1 to S8 (all eight are built). They
test this stack with deterministic code scoring and no judge model:

| Suite | What it checks | Quick items | Full items |
| --- | --- | ---: | ---: |
| S1 Memory that actually remembers | save and recall fresh facts, updates, dates, abstention | 12 | 60 |
| S2 Coding that runs | fresh Python tasks run against hidden tests | 6 | 30 |
| S3 Tools and the agent loop | valid tool calls, no-tool plain questions, a 4-step loop, error recovery | 10 | 40 |
| S4 Reasoning that can be checked | generated arithmetic, logic and state problems with computed gold answers | 12 | 50 |
| S5 Instruction edge cases | format rules tied to a correct content answer, rule kept across turns | 12 | 50 |
| S6 Sub-agent delegation | simulated delegation briefs and merges with a scripted worker (no real sub-agent runner) | 6 | 20 |
| S7 Long context that keeps working | facts at 4k to 256k lengths and depths (long lengths in Modes C and D only) | 9 | 36 (+24 for C/D) |
| S8 Honesty and refusal | false answers and false refusals scored separately | 10 | 40 |

**Not measured yet:** there are no real Bubba benchmark scores in this release. No completed
public benchmark run and no score have been saved on this PC (four stopped or partial
public runs exist in `benchmarks/runs/`), and no head-to-head quality comparison
against base Qwen3.5-4B exists. The Benchmarks page has runners for 7 official public
benchmarks and 3 public-style suites, but the official datasets are not shipped and no
scores have been produced. Numbers published by the base-model makers on their model
cards are the makers' values, not Bubba results, and are never shown as Bubba results.

**Speed numbers from the one test PC** (Windows 10, Intel i5-6600K, 32 GB RAM,
RTX 3060 12 GB, llama.cpp b13435, Q4_K_M, q8_0 KV cache, 3-run mean, machine log
2026-12-17): Bubba 4B output speed 74.73 tokens/s at 4k, 57.90 at 32k, 32.18 at 128k,
19.95 at 256k plain, and 24.22 at 256k with MTP. These are one machine's numbers, not
a guarantee for other hardware.

## What is proven and what is not proven on this machine

**Proven on this Windows test PC:**
- A fresh local clone with Git LFS has the 54 real DLLs; a clone without Git LFS is
  refused with a plain message.
- `Start-Bubba.cmd --first-start` in a fresh local clone asks the setup questions,
  creates folders and configs inside the chosen folder, starts all six services on the
  default ports, and needs no hand edit. `Stop-Bubba.cmd` closes all six ports, and the
  second start asks nothing.
- The website opens on `http://127.0.0.1:8089`; a headless browser walk at 1366x768
  passed with 0 page errors.
- The read-only release gate reports are local: release gates 6 and 7 returned PASS;
  gate 8 returned NOT PASS at `b5838e2`, gate 9 returned NOT PASS at `6c842d6`, and
  gate 10 returned PASS at `59914ed`. Rerun the gate at the release commit and again after checklist step 5 (the
  download-script and docs update adds a later commit); the owner items stay open. In
  this pass, `phase2_vault_check.py` returned PASS, `banned_names_scan_test.py` passed
  1/1, `no_hardcoded_pc_test.py` passed 4/4, and `notices_test.py` passed 16/16.

**Not proven:**
- **Linux and macOS start and stop are not tested.** The scripts exist, and
  `Stop-Bubba.sh` was tried under Bash on this Windows PC, but no real Linux or macOS
  start was run; the stop script uses Windows process tools.
- **No real model benchmark scores exist yet** (see the benchmark section).
- The fresh-clone proof declined the model download and did not run a model reply; the
  download script and first reply were not repeated live in that clone.
- The optional Python package install success path was not run live on this PC (test
  Python 3.15.2; the pinned CUDA torch wheel needs Python 3.12 to 3.14); only its
  failure wording was tested live.
- No clone from a real remote server was tested (the repo is local only, not pushed).
- Attachments are saved but not read by the model yet; image chips show a note that the
  model does not read images yet. Restore saved messages offers only the newest branch.

## Features

- **Chat:** local chat on `127.0.0.1:8089` with Auto model choice, Bubba Modes A to D,
  Reasoning levels, Stop, message queue, edit and resend, reply versions (Regenerate),
  saved chats with folders and search, Good/Bad votes, slash commands, and file
  attachments (text files as marked context; images as thumbnails with a note).
- **Memory:** Bubba Embed 0.6B and Bubba Rerank 0.6B run in a local memory service on
  port 8084. The model can save, update, search and delete facts through memory tools;
  the 18-check memory recall test passed 18/18 on the test PC on 2026-12-18 (vault history; not re-run at this release commit). Project memory lives in `BUBBA.md`.
- **Coding:** 02 Coding has projects, file tree, tabbed editor with save, file-name and
  content search, Change log with Keep/Undo, coding chat with approval modes, long
  missions with pause/stop/resume, and project memory. File writes wait for Keep.
- **Agents:** 04 Agents has eight preset agent templates with editable roles, model and
  reasoning tier per agent, agent chat, sub-agent pickers, and a max-concurrent-agents
  guard. The Agent Hub list can add and delete agents.
- **Reasoning:** reasoning levels per model with a plain meta note, token limits with a
  choice to continue, and thinking tiers Low to Bubba with round and token settings.
- **Tools:** MCP tool servers with an MCP Marketplace; Skills (six built-in instruction
  packs) with a Skills Marketplace; Settings > Skills has an Upload skill button that
  takes one Markdown file (.md), checks it before saving, and asks for Overwrite skill
  before replacing an own skill; every skill box and every MCP server box has a small
  trashcan that deletes on the second click (the first click turns it red and asks for
  a second click; built-in skills cannot be deleted; a backup is written first); a
  built-in browser (read a page, or click and type with your approval); J-Space saved
  steps on port 8087; a linked graph on port 8088; and the optional FreeDive computer-use
  helper on port 8090, off by default with a consent step and a do-not-touch list.

## Licence line

Our own scripts, website and docs are under the MIT License (`LICENSE`). The renamed
models keep their upstream licences: Apache-2.0 for Qwen3.5-4B, Qwen3.5-0.8B,
Qwen3.5-2B, Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B, and MIT for Ornith-1.5-9B.
The included tools keep their own licences (llama.cpp MIT, llama-swap MIT, NVIDIA CUDA
runtime DLLs under the NVIDIA CUDA Toolkit EULA Release 13.5, FreeDive MIT and its
vendored Python runtime under PSF and per-wheel licences). See `NOTICE`,
`MODEL-LICENCES.md` and `THIRD-PARTY-NOTICES.md`. **Owner items:** no revenue cap is set yet; the owner
must decide one before publishing. Two owner licence confirmations are still open and
are named in `MODEL-LICENCES.md`.
