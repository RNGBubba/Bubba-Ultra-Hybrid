# 14 — Swarm audit round 5, part C: Docs, vault, package and publishing

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Date: 2026-12-21. Read-only audit. No GPU, no model load, no stack start, no model download. One file written (this file). Rule used: `VaultTeaching.md` (hard rule for every doc). Earlier docs audits: `12-swarm-round4-c-docs.md`; fix passes read first: `13-fix-pass4-b-docs.md` (commit `c3166f7`) and `13-fix-pass4-a-code-tests.md` (commit `e223734`). HEAD at audit start: `e223734`, clean `## main`.

Sources checked (all live checks 2026-12-21): root files (`README.md`, `START.md`, `LICENSE`, `NOTICE`, `MODEL-LICENCES.md`, `LICENSES\**`, `.gitignore`, `.gitattributes`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `download-bubba.cmd`, `download-bubba.sh`, `VaultTeaching.md`), `config/`, `scripts/` (paths, backup, start, stop, old clean-stop helper), `website/`, `tools/` counts, all 42 vault notes, `GamePlan/README.md` and `GamePlan/00-END-GOAL.md`, the current JSON/text logs in `logs/`, git state and history, and the upstream licence/metadata pages named in the tables below (HF raw LICENSE files, HF API model metadata, GitHub `ornith-ai/Ornith-1` LICENSE and README, GitHub `ggml-org/llama.cpp` tag b13435 LICENSE, Google Gemma 4 licence page).

## Verdict

**NOT CLEAN — FAIL 1, WARN 3, NOTE 5 (new findings).** Also still OPEN from round 4: W6 PARTLY, N4, N5, N6, N7, N8.

Real progress since round 4: all six shipped models now have a stored upstream licence text and copyright notice under `LICENSES/models/` (tracked in Git, `.gitattributes` `LICENSES/** -text`); every stored SHA-256 matches both the local `LICENSES/models/README.md` and the live source fetched on 2026-12-21; the Ornith HF card link is still 404 and the docs disclose that and cite the publisher's GitHub MIT text; `config/paths.json` is `root: "."`; `config/llama-swap.yaml` is relative and validates (`config is valid: 7 model(s), 0 peer(s)`, exit 0); `START.md` puts the one-time `python -B scripts/phase3_slot_config.py` step (line 96) before `## 6. First run` (line 106); the two stale "of 3" status lines are fixed; the README is 70 lines with six sections; the vault has 42 notes, only `Start Here.md` and `Index.md` at the root, 10 numbered folders, 0 broken WikiLinks, and all 41 other notes appear in `Index.md`; no remote is set and nothing was pushed; the owner's real first name has 0 hits in tracked text files, notes, commit messages and identities (one upstream binary string remains, N7).

Still blocking: the current-state test counts in several vault notes are stale after fix pass 4A raised them to memory 60/60, config 73/73, paths web 31/31, stop ownership 21/21.

## 1. Round-4 docs items: status with file and line

| Item | Status | Evidence and what is left |
| --- | --- | --- |
| FAIL 1 Upstream licence texts and notices | **CLOSED** (owner TODOs remain; F2 unticked) | `LICENSES/models/` holds 6 texts + `README.md`, all tracked (`git ls-files LICENSES` = 12). Live check 2026-12-21: Qwen3.5-4B/0.8B/2B raw `LICENSE` HTTP 200, SHA-256 `bbedc3fd…`, matches disk; Qwen3-Embedding/Reranker own repos 404, base `Qwen/Qwen3-0.6B-Base` `LICENSE` HTTP 200, `832dd9e0…`, matches disk; Ornith HF `license_link` 404, GitHub `ornith-ai/Ornith-1` `LICENSE` HTTP 200, `ba0b4cc4…`, matches disk and contains `Copyright (c) 2026 deepreinforce.ai`; repo README says "Both generations are MIT licensed". `NOTICE:7-29`, `MODEL-LICENCES.md:5-37`, `LICENSES/README.md:16-33`, `START.md:146-147` updated. TODOs at `LICENSES/models/README.md:18,21`, `MODEL-LICENCES.md:34,36`, `LICENSES/README.md:32`; `GamePlan/00-END-GOAL.md:125` remains `[ ]`. |
| FAIL 2 Owner-machine rules in public notes | **PARTLY** | Most lines neutralised (`GamePlan/00-END-GOAL.md:71`, `Phase 0 - Log.md:9,17-18,35`, `Decision - New Build Only.md:13-16`, `Fresh Project - Stack.md:49`, `Phase 1 - Log.md:12`, `Phase 2 - Log.md:94`, `Phase 3 - Log.md:128`, `Phase 9 - Log.md:29`). But owner backup-rule wording is still in public notes: `Decision - Paths and Setup.md:21` "(cap 400 GB, using `scripts/backup.py`)", `:33` "Backup rule … five rotating slots … stops before the total passes 400 GB"; `Start Here.md:53` "backup main + five rotating slots + 400 GB stop"; `Phase 9 - Log.md:805` and `:1165`. Also `Vault Organization Log - 2026-12-18.md:37` still names `the old archive file` and `BaseResearch\`, and `Decision - Paths and Setup.md:9` says "the user's config/paths.json keeps his root on the project drive" (now stale: root is `"."`). See WARN 1. |
| FAIL 3 Fresh clone not runnable in order | **CLOSED** (on paper; N6 proof OPEN) | `config/paths.json:3` `"root": "."`; `scripts/bubba_paths.py:48-59` resolves a relative root against the install folder (`SCRIPT_DIR.parent`, line 13); `config/llama-swap.yaml` uses `tools/...` and `models/...` (lines 63-66 etc., relative); `llama-swap.exe -validate` exit 0 on 2026-12-21; `START.md:96-104` one-time rebuild before `## 6. First run` `:106`; `README.md:21` matches; Git LFS line `START.md:28` and `README.md:23`. Generator still writes absolute paths on rebuild, as `START.md:104` says. `GamePlan/00-END-GOAL.md:127` remains `[ ]`; no fresh-start proof log exists in `logs/`. |
| FAIL 4 Stale "Parts 1, 2A and 2B of 3" status | **CLOSED** | `vault/Start Here.md:3`: "Phase 9 (Tests and benchmarks): complete — Parts 1, 2A, 2B and 3 complete (2026-12-20)"; `vault/00 Start here/Fresh Project - Stack.md:4`: "Phase 9 is complete: Parts 1, 2A, 2B and 3 are complete (2026-12-20)". "of 3" remains only as marked history (`Phase 9 - Tests and Benchmarks.md:11`; `Phase 9 - Log.md:3`). |
| W1 Public docs cite excluded `logs\` files | **CLOSED** | `vault/70 Tests and benchmarks/Benchmarks.md:7-25` is the public source block (scoreboard values 74.729 / 57.898 / 32.18 / 19.951 / 24.219; test-PC GPU/RAM lines with sources and dates); `README.md:40` states `logs/` is not in the public clone and points to `Benchmarks`; `START.md:66-75` prints all 8 sizes and SHA-256 values. |
| W2 `START.md` wrong log for 8 files | **CLOSED** | `START.md:45` now says 6 files in `logs/phase1-models-sha256.txt` + 2 added in Phase 2 in `logs/phase2-extra-models-sha256.txt`, and notes `logs/phase1-models.txt` lists only the first 6; `:78` repeats the two hash sources. |
| W3 NVIDIA wording overclaims | **CLOSED** in the named files; new WARN 2 | `LICENSES/NVIDIA-CUDA-EULA-NOTE.md:5-6`, `NOTICE:40`, `LICENSES/README.md:31`, `START.md:145` now say the EULA governs use and redistribution and the terms were not verified line by line. `grep -i redistributable` is clean in those files. **But** `vault/80 Work on the project/Logs/Phase 9 - Log.md:888` still says the note "says plainly they are redistributable runtime files under the NVIDIA CUDA Toolkit EULA" — contradicts the corrected note. |
| W4 GGUF repos and "unmodified" caveat | **CLOSED** | GGUF download repos named in `NOTICE:16-21`, `MODEL-LICENCES.md:13-30`, `LICENSES/models/README.md:5-12`, and "quantized by the publisher, used as downloaded, not modified by us" in `NOTICE:9-10`, `MODEL-LICENCES.md:10-12`, `README.md:8`, `Benchmarks.md:39`. |
| W5 `Trainer Website.md` wrong script path and count | **CLOSED** | `vault/60 Website/Trainer Website.md:163` names `scripts\phase8_logic_check.py` PASS 20/20 (`logs\phase8-logic-check.json`) and `logs\phase8-smoke.json` PASS 34/34 (2026-12-21); lines 115 and 123 mark 31/31 as old; `Benchmarks.md:1043` marks old count; current log has 34 checks, pass true. |
| W6 Test-PC numbers lack source/date | **PARTLY** | Python 3.15.2 dated at `START.md:9`; GPU/RAM dated 2026-12-17 with log lines in `Benchmarks.md:19-22` and `START.md:11-12`; NVIDIA-SMI 621.40 / CUDA driver 13.5 still has no raw line in `logs/` and is marked TODO (owner) at `START.md:11` and `Benchmarks.md:23`. |
| W7 Git LFS prerequisite missing | **CLOSED** | `START.md:28` ("Git LFS first": `git lfs install` before cloning, pointer-file warning, release-archive fallback with size check) and `README.md:23`. |
| N1 README LFS wording | **CLOSED** | `README.md:23`: all 148 tool files are in `tools/`; the 33 DLLs use Git LFS; `START.md:39` keeps the split; `git lfs ls-files` = 33; tracked tools = 148. |
| N2 START Words List link, Git LFS glossary | **CLOSED** | `START.md:4` links `Words List`; `vault/90 Reference/Terms/Words List.md:45` has the Git LFS row. |
| N3 `GamePlan/README.md` round-4 rows | **PARTLY** | `GamePlan/README.md:21` covers `12-swarm-round4-*.md` and `13-fix-pass4-b-docs.md` but not `13-fix-pass4-a-code-tests.md`; the loop-log row `:70` still says "fix passes 1, 2 and 3 done". File is 70 lines. See WARN 3. |
| N4 Words List measured rows | **OPEN** (optional) | `vault/90 Reference/Terms/Words List.md:12-13` still holds the two measured Mode-budget rows. |
| N5 Historical closure pointers | **OPEN** (optional) | No closure lines added to old "What Phase 9 still needs" lists or `Phase 1 - Log.md:76` (fix pass 4B report says not done). |
| N6 6-step fresh-start proof | **OPEN** | No proof log in `logs/` (`ls logs | grep -i "fresh\|phase10"` = none); `GamePlan/00-END-GOAL.md:127` `[ ]`. Cannot run here (no GPU, no model load, no stack start). |
| N7 Upstream `llama-connect.exe` copyright string | **OPEN** (owner decision) | Only tracked hit for the owner's first name is inside `tools/llama.cpp/b13435/llama-connect.exe` (upstream third-party copyright, a different person), present at HEAD and in every commit that contains `tools/`. 0 hits in tracked text files, vault notes, commit messages and git identities. |
| N8 Optional code notes | **OPEN** (optional) | `Stop-Bubba.cmd:11-13` still runs the stop script, `pause`, `exit /b 0`; `scripts/start_bubba.py:184,231` still open `bubba-*.stdout.log` with mode `"w"` (line numbers shifted from round 4). |

## 2. Licence check table (fetched/checked 2026-12-21)

Every stored text is byte-identical to the live source fetched on 2026-12-21; disk SHA-256 was computed with `sha256sum` and compared with `LICENSES/models/README.md` (all six match) and with the live fetch (all six match).

| Model | Licence | Source URL checked (fetch 2026-12-21) | SHA-256 result | Verdict |
| --- | --- | --- | --- | --- |
| Bubba 4B — Qwen3.5-4B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-4B/raw/main/LICENSE (HTTP 200) | `bbedc3fda3305820b977265f01b8619d87570a6739de3a5582c3464840f1e57a` — matches disk and live; text ends `Copyright 2026 Alibaba Cloud` | **OK** upstream text; no paraphrase or wrong licence |
| Bubba 0.8B — Qwen3.5-0.8B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-0.8B/raw/main/LICENSE (HTTP 200) | `bbedc3fd…` — matches disk and live (byte-identical to 4B) | **OK** |
| Bubba 2B — Qwen3.5-2B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-2B/raw/main/LICENSE (HTTP 200) | `bbedc3fd…` — matches disk and live | **OK** |
| Bubba 9B — Ornith-1.5-9B | MIT | Card `license_link` https://huggingface.co/ornith-ai/Ornith-1.5-9B/blob/main/LICENSE returns HTTP 404 (confirmed); stored from https://raw.githubusercontent.com/ornith-ai/Ornith-1/main/LICENSE (HTTP 200) | `ba0b4cc44cd824e63b2aa20691ab8707ed7407a91b3772d8ed47896d8c4d9629` — matches disk and live; `Copyright (c) 2026 deepreinforce.ai`; GitHub repo README: "Both generations are MIT licensed" | **OK** with disclosed source substitution; owner TODO for upstream Qwen3.5 / Gemma 4 notices (HF card says Ornith-1.0 built on Qwen3.5 and Gemma 4; Gemma 4 card metadata `apache-2.0` and licence page text "Apache License Version 2.0 governing Gemma 4 models and software", checked 2026-12-21) |
| Bubba Embed 0.6B — Qwen3-Embedding-0.6B | Apache-2.0 | Card metadata `apache-2.0`, `base_model: Qwen/Qwen3-0.6B-Base`; own repo `.../raw/main/LICENSE` HTTP 404; stored from https://huggingface.co/Qwen/Qwen3-0.6B-Base/raw/main/LICENSE (HTTP 200) | `832dd9e00a68dd83b3c3fb9f5588dad7dcf337a0db50f7d9483f310cd292e92e` — matches disk and live; `Copyright 2024 Alibaba Cloud` | **OK** as base-model text; TODO (owner) at `LICENSES/models/README.md:18` to confirm separate attribution wording |
| Bubba Rerank 0.6B — Qwen3-Reranker-0.6B | Apache-2.0 | Same as Embed: own repo 404; base model `Qwen/Qwen3-0.6B-Base` `LICENSE` HTTP 200 | `832dd9e0…` — matches disk and live; `Copyright 2024 Alibaba Cloud` | **OK** as base-model text; same owner TODO |
| llama.cpp b13435 (tool) | MIT | https://raw.githubusercontent.com/ggml-org/llama.cpp/b13435/LICENSE (HTTP 200) | `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d`, 1078 bytes — matches disk and live; `Copyright (c) 2023-2026 The ggml authors` | **OK** |
| llama-swap v284 (tool) | MIT | Copied from `tools/llama-swap/v284/LICENSE.md` | `59dd69286f9e933cb08e043b903f41cec7e4e66c1a9e502d3c9f7c2481b46cd2`; `cmp` identical | **OK** |
| llama.cpp LLVM/OpenMP exception (tool) | Apache-2.0 with LLVM exception | Copied from `tools/llama.cpp/b13435/LICENSE-LLVM-OpenMP` | `fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4`; `cmp` identical | **OK** |
| NVIDIA CUDA runtime DLLs (tools) | NVIDIA CUDA Toolkit EULA (note only) | https://docs.nvidia.com/cuda/eula/index.html; `LICENSES/NVIDIA-CUDA-EULA-NOTE.md` (no licence text) | — | **OK as an honest note**; redistribution terms not read; owner decision needed |
| Gemma 3 4B (comparison only, not shipped) | Gemma Terms of Use | Card https://ai.google.dev/gemma/docs/core/model_card_3; HF metadata `license: gemma` (2026-12-21) | No text stored (not shipped) | **OK** (`MODEL-LICENCES.md` row says Gemma Terms of Use, not Apache 2.0) |

`NOTICE`, `MODEL-LICENCES.md`, `LICENSES/README.md` and `README.md` claims: copyright lines match the stored texts; GGUF download repos match the download scripts; "used as downloaded, not modified by us" is stated; revenue cap is honestly unset (`README.md:69`, `START.md:147`, `MODEL-LICENCES.md` "Revenue cap"). Two wording nits only (NOTE 2): `NOTICE:10` says the repos are "named in the last column" but the GGUF repo is the second-to-last column (`Source` is last); `README.md:8` says "the quantizer is named in NOTICE" while `NOTICE` names the publishing repositories, not a quantizer tool.

## 3. Public notes read as a stranger: owner rules, paths, status, numbers, links

- **Owner-rule residue (WARN 1):** five slots / 400 GB wording is still in public notes (`Decision - Paths and Setup.md:21,33`; `Start Here.md:53`; `Phase 9 - Log.md:805,1165`). It matches `scripts/backup.py:45-48` (`MAX_BYTES = 400 * 1024 ** 3`, `SLOT_NAMES = slot1..slot5`), so it describes the tool; but round 4 FAIL 2 asked to drop slot counts and the 400 GB rule from public notes, and `private/machine-rules.md` lists them as owner PC rules. `Vault Organization Log - 2026-12-18.md:37` still names `the old archive file` and `BaseResearch\`; `Decision - Paths and Setup.md:9` says the user's `config/paths.json` "keeps his root on the project drive" (now false: `root` is `"."`).
- **Absolute owner-folder paths:** none in `scripts/`, `config/`, `website/`, `README.md`, `START.md`, `NOTICE`, `MODEL-LICENCES.md`, `LICENSES/`, `GamePlan/README.md` or `GamePlan/00-END-GOAL.md` except `scripts/phase4_clean_stop.py:61` `for drv in (two fixed drive letters):` (old phase helper, not in the Start/Stop path; NOTE 3). Old vault notes still contain old owner-folder paths (e.g. `Start Here.md:3,41,55,57,58`, `Fresh Project - Stack.md:2,9,19,28,30,31,55`, `Memory Overview.md:16,18,101`, `Six Linked Tiers.md:3,45,62`, `Words List.md:5`); the reader note at `Start Here.md:7` and `Index.md:5` explains these are the author's install folder and to use `config\paths.json`. They do not break a clone.
- **Stale status:** Phase 9 status lines are fixed. Pass summaries are stale: `Start Here.md:26` says "fix passes 1, 2 and 3A done 2026-12-21"; `Index.md:14` says only fix passes 1 and 2; `Index.md:106` describes fix passes 1, 2, 3A, 3B and the package/LFS runs but not 4A/4B. (WARN 3.)
- **Numbers no current log supports (FAIL 1):** current logs (2026-12-20 23:41–23:42, vault date 2026-12-21) read: guard 39/39, graph 16/16, **memory 60/60**, **config 73/73**, **paths web 31/31**, **stop ownership 21/21**, logic 20/20, smoke 34/34, vault 7/7 (42 notes, 199 public files, 1,450 log refs, 0 unresolved links, 0 missing logs, 0 forbidden name hits, 0 drive-restriction hits). Docs still say:
  - `vault/Start Here.md:53`: "current 2026-12-21 counts: … memory 52/52, config 61/61, paths web 30/30, … stop ownership 16/16" — wrong.
  - `vault/Index.md:106`: "No-model logs (2026-12-21): … memory 52/52, config 61/61, paths 30/30, … stop ownership 16/16" — wrong.
  - `vault/30 Memory/Memory Overview.md:106`: "`logs\phase9-memory-tools-test.json`, PASS 52/52, 2026-12-21" — log has 60/60.
  - `vault/50 Graph/Graph and Graph RAG.md:85`: "`logs/phase9-config-validate-test.json` 61/61" — log has 73/73.
  - Historical sections quoting 52/61/30/16 (`Decision - Paths and Setup.md:30,47,86`; `Phase 9 - Log.md:780,797,809,812,1088-1092`) are dated history, but a reader who opens the cited log now sees 60/73/31/21 (NOTE 4).
- **WikiLinks:** 0 real broken links. The only unmatched targets are inline-code examples: `[[...]]` (`Phase 1 - Log.md:45`), `[[WikiLinks]]` (`Vault Rules - HARD.md:21,55`), `[[Note name]]` (`Vault Rules - HARD.md:41`, `Words List.md:119`).
- **Vault structure:** 42 notes; root has only `Start Here.md` and `Index.md`; folders `00 Start here` through `90 Reference`; all 41 other notes appear in `Index.md`.

## 4. README, vault, package and publishing checks

- **README:** 70 lines; six sections at `README.md:7,14,20,26,31,39`; one scoreboard table (`:42-48`), one chart (`:52-63`), licence and revenue cap at `:68-69`.
- **Package contents (tracked = 346 files):** 95 `scripts/`, 10 `config/` (`drafter.json`, `graph.json`, `jspace.json`, `llama-swap.yaml`, `memory.json`, `ornith.json`, `paths.json`, `router-fixed-prompts.json`, `website-prompts.json`, `website.json`), 4 `website/` files, 148 `tools/` files (33 DLLs through Git LFS), 42 vault notes, 12 `LICENSES/` files, 23 `GamePlan/` files, 10 root files (`LICENSE`, `MODEL-LICENCES.md`, `NOTICE`, `README.md`, `START.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `VaultTeaching.md`, `download-bubba.cmd`, `download-bubba.sh`), `.gitignore`, `.gitattributes`.
- **Models and download scripts:** `models/` holds the 8 `.gguf` files, total 12,707,151,680 bytes; both download scripts list the same 8 names, sizes and SHA-256 values as `START.md:66-75` (cmd lines 45-52, sh lines 44-51) and the same 6 HF repos; the Ornith and reranker HF repo trees show the exact names and sizes (`Ornith-1.5-9B-Q4_K_M.gguf` 5,780,090,816; `qwen3-reranker-0.6b-q8_0.gguf` 639,153,184), checked 2026-12-21. Model file SHA-256 values were not recomputed in this audit (sizes match; hashes are in the logs and scripts).
- **Runnable:** `Start-Bubba.cmd` `cd /d "%~dp0"`; `bubba_paths.py` resolves `"."` against the install folder; `llama-swap.yaml` validates; all runtime scripts/configs/website/tools are tracked; model files are downloaded by design.
- **Git/publishing:** `git remote -v` empty; `git config --get-regexp '^remote\.'` none; only branch `main`; status at audit start clean `## main`; `git log --all --format='%an <%ae> %cn <%ce>'` unique value `MrBubba <mrbubba@localhost>`; no commit message contains the owner's first name.
- **Owner's real first name:** 0 hits in tracked text files, vault notes, commit messages and identities. One tracked binary hit: `tools/llama.cpp/b13435/llama-connect.exe` (upstream third-party copyright string, a different person), present at HEAD and in every commit that contains `tools/`. N7 owner decision.

## 5. New findings and exact fixes

### FAIL 1 — Current test counts in public vault notes contradict the current logs
- **Where:** `vault/Start Here.md:53` (calls 52/52, 61/61, 30/30, 16/16 "current 2026-12-21 counts"); `vault/Index.md:106` (52/52, 61/61, 30/30, 16/16); `vault/30 Memory/Memory Overview.md:106` (memory 52/52 against `logs\phase9-memory-tools-test.json`); `vault/50 Graph/Graph and Graph RAG.md:85` (config 61/61 against `logs/phase9-config-validate-test.json`).
- **Why it is wrong:** the current logs (`logs/phase9-memory-tools-test.json`, `logs/phase9-config-validate-test.json`, `logs/phase9-paths-web-test.json`, `logs/phase9-stop-ownership-test.json`, started 2026-12-20 23:41, vault date 2026-12-21) have 60, 73, 31 and 21 checks, all `pass: true`. The hard rule says when a document and a test disagree, the test wins.
- **Exact fix:** replace the four counts in `Start Here.md:53` and `Index.md:106` with guard 39/39, graph 16/16, memory 60/60, config 73/73, paths web 31/31, logic 20/20, smoke 34/34, stop ownership 21/21, vault 7/7, and point to `logs/phase9-*.json` + `Phase 9 - Log.md` section 23; change "current" on `Start Here.md:53` to "counts at fix pass 2" and add a new current line; change `Memory Overview.md:106` to "memory test 60/60 (log rerun at fix pass 4A; 52/52 at fix pass 1)"; change `Graph and Graph RAG.md:85` to "73/73 (fix pass 4A; 61/61 at fix pass 2)".

### WARN 1 — Owner backup-rule wording and stale owner path wording still in public notes (round-4 FAIL 2 residue)
- **Where:** `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:21` "(cap 400 GB, using `scripts/backup.py`)", `:33` "five rotating slots … stops before the total passes 400 GB", `:9` "the user's config/paths.json keeps his root on the project drive"; `vault/Start Here.md:53` "backup main + five rotating slots + 400 GB stop"; `vault/80 Work on the project/Logs/Phase 9 - Log.md:805` (backup rule), `:1165` "under the 400 GB limit"; `vault/80 Work on the project/Logs/Vault Organization Log - 2026-12-18.md:37` (`the old archive file`, `BaseResearch\`).
- **Why it is wrong:** round 4 FAIL 2 asked to drop slot counts and the 400 GB rule from public notes because they are owner PC rules in `private/machine-rules.md`; the fix report marked FAIL 2 CLOSED, but these lines remain. `backup.py:45-48` enforces the same constants, so the wording describes the tool, not a reader rule, but the owner-rule detail is still public. `Decision:9` is stale because `config/paths.json:3` is `"."`.
- **Exact fix:** in public notes keep only "backups follow `scripts/backup.py`" (or move the five-slot/400 GB wording to `private/machine-rules.md`); change `Decision:9` to "the generated `config/llama-swap.yaml` is rebuilt from `config/paths.json` for the current root"; in `Vault Organization Log:37` replace the old-archive/`BaseResearch` names with "files outside the vault were not changed".

### WARN 2 — Phase 9 Log still carries the unsupported "redistributable" NVIDIA claim
- **Where:** `vault/80 Work on the project/Logs/Phase 9 - Log.md:888`: "`LICENSES\NVIDIA-CUDA-EULA-NOTE.md` says plainly they are redistributable runtime files under the NVIDIA CUDA Toolkit EULA".
- **Why it is wrong:** the corrected note (`LICENSES/NVIDIA-CUDA-EULA-NOTE.md:5-6`) says the NVIDIA CUDA Toolkit EULA governs use and redistribution and its terms "were not copied, quoted or verified line by line"; the log line asserts a redistribution right the note no longer supports.
- **Exact fix:** reword the line to match the note, or append "(fix pass 4B corrected the note: redistribution terms were not verified line by line)"; keep the history.

### WARN 3 — Stale current-state pass summaries and missing `GamePlan` row for fix pass 4A
- **Where:** `vault/Start Here.md:26` ("fix passes 1, 2 and 3A done 2026-12-21"), `vault/Index.md:14` (only fix passes 1 and 2), `vault/Index.md:106` (fix passes 1, 2, 3A, 3B listed, no 4A/4B), `GamePlan/README.md:21` (covers `12-swarm-round4-*` and `13-fix-pass4-b-docs.md`, not `13-fix-pass4-a-code-tests.md`), `GamePlan/README.md:70` ("fix passes 1, 2 and 3 done").
- **Why it is wrong:** the Phase 9 Log has sections 22 (4B) and 23 (4A); the current status text omits them and the file table omits one report file. Round-4 N3 was marked CLOSED with only the 4B report named.
- **Exact fix:** update the pass list in `Start Here.md:26`, `Index.md:14`, `Index.md:106` to "fix passes 1, 2, 3A, 3B, 4B and 4A (2026-12-21)" and mention licence texts + round-5 counts; extend `GamePlan/README.md:21` to cover `13-fix-pass4-a-code-tests.md` (and `14-swarm-round5-c-docs.md` in the next pass) and change `:70` to "fix passes 1–4 done"; keep the file at 70 lines.

### NOTE 1 — `.gitignore:4` (`models/`) also ignores `LICENSES/models/`
- **Where:** `.gitignore:4`; `git check-ignore -v --no-index LICENSES/models/README.md` returns `.gitignore:4:models/`.
- **Why it matters:** the 7 files are already force-added and tracked, so a clone receives them, but any new licence file added under `LICENSES/models/` will be silently ignored. Fix pass 4B's own report flagged this.
- **Exact fix:** change `models/` to `/models/` in `.gitignore`, then confirm `git check-ignore -v --no-index LICENSES/models/README.md` prints nothing and `LICENSES/models/Qwen3.5-4B-Q4_K_M.gguf` (if ever present) is still ignored.

### NOTE 2 — Two licence wording nits
- **Where:** `NOTICE:10` says the GGUF repositories are "named in the last column"; the table column is `GGUF download repo` (second-to-last; `Source` is last, `NOTICE:15-21`). `README.md:8` says "the quantizer is named in NOTICE", but `NOTICE:10` names the publishing repositories, not a quantizer tool.
- **Exact fix:** `NOTICE:10` → "named in the `GGUF download repo` column"; `README.md:8` → "used as downloaded; the publishing repository is named in NOTICE" (keep README at 70 lines).

### NOTE 3 — Old phase helper hard-codes two drive letters
- **Where:** `scripts/phase4_clean_stop.py:61` `for drv in (two fixed drive letters):`.
- **Why it matters:** owner drive letters remain in a tracked script; the helper is not in the Start/Stop path, so it does not break a clone, but it is owner-machine wording in public code (round-4 code N18 left open).
- **Exact fix:** derive the drives from `config/paths.json`/`os.listdrives()` or drop the drive listing; keep behaviour on Windows.

### NOTE 4 — Historical tables point to logs whose counts changed
- **Where:** `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:30,47,86` and `vault/80 Work on the project/Logs/Phase 9 - Log.md:780,797,809,812,1088-1092` quote 52/52, 61/61, 30/30, 16/16 as the result of earlier passes, with the same log paths that now hold 60/73/31/21. The headings date them (Pass 2, Pass 3A, "section 19"), so this is history, not a current claim.
- **Exact fix:** optional: add "(logs later rerun by fix pass 4A: 60/60, 73/73, 31/31, 21/21)" once in each historical section, or point to `Phase 9 - Log.md` section 23.

### NOTE 5 — Old `...` paths remain in older vault notes
- **Where:** e.g. `vault/Start Here.md:3,41,55,57,58`, `vault/00 Start here/Fresh Project - Stack.md:2,9,19,28,30,31,55`, `vault/30 Memory/Memory Overview.md:16,18,101`, `vault/30 Memory/Six Linked Tiers.md:3,45,62`, `vault/90 Reference/Terms/Words List.md:5`.
- **Why it matters:** a stranger sees the author's drive letter; the reader notes at `Start Here.md:7` and `Index.md:5` explain it, and no config or script uses it for the run path, so it does not break a clone.
- **Exact fix:** optional: in the most-read notes (Start Here, Fresh Project - Stack, Memory Overview, Words List) add `(author's folder)` or replace with `config\paths.json` folder names; keep history in the logs.

## 6. Owner decisions still needed (plain words)

1. **Revenue cap:** none is set. Decide the amount and exact terms before publishing (`MODEL-LICENCES.md` "Revenue cap", `README.md:69`, `START.md:147`).
2. **Embedding/reranker licence wording:** confirm with Qwen whether a separate copyright or attribution wording applies to Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B; today the stored text is the base model `Qwen/Qwen3-0.6B-Base` Apache-2.0 text (`LICENSES/models/README.md:18`, `MODEL-LICENCES.md:34`).
3. **Ornith upstream notices:** confirm with the Ornith publisher which Qwen3.5 / Gemma 4 notices, if any, apply to Ornith-1.5-9B (`LICENSES/models/README.md:21`, `MODEL-LICENCES.md:36`).
4. **NVIDIA CUDA DLLs:** read the NVIDIA CUDA Toolkit EULA redistribution terms and decide whether the three DLLs stay in the public package (`LICENSES/NVIDIA-CUDA-EULA-NOTE.md:5-6`, `START.md:145`).
5. **Upstream binary string:** decide whether the upstream `llama-connect.exe` copyright string (another person's name; matches the owner's first name) is acceptable under the literal public-name rule; do not strip the third-party notice (`N7`).
6. **Fresh-start proof:** run the 6 `START.md` steps on a clean clone with the 8 real model files, save a proof log, then tick END GOAL F3; confirm the licence TODOs before ticking F2 (`GamePlan/00-END-GOAL.md:125,127`).
7. **Optional:** save one raw `nvidia-smi` driver line if a public raw log is wanted (`START.md:11`, `Benchmarks.md:23`); approve `Stop-Bubba.cmd` exit-code change and launcher log append mode; approve moving the two Words List measurement rows; approve old closure pointers; approve changing `.gitignore` `models/` to `/models/`; confirm publish targets and handles (nothing is pushed; no remote is set).

## 7. What could not be checked

- The real 6-step fresh start (GPU, model load, stack start) — forbidden by this audit's rules; no fresh-start proof log exists and END GOAL F3 stays unticked.
- Model file SHA-256 values on disk were not recomputed (only sizes were checked: 8 files, 12,707,151,680 bytes); the hashes are printed in `START.md:66-75` and in both download scripts. No model was downloaded.
- Fresh clone on another PC/drive, or a clone without Git LFS — reasoned from `config/paths.json`, `scripts/bubba_paths.py`, `config/llama-swap.yaml` and `llama-swap.exe -validate` (exit 0); no clone was made (write limit: work stayed inside the project folder).
- NVIDIA CUDA Toolkit EULA redistribution terms were not read; the note itself says so.
- The Ornith publisher's view on Qwen3.5 / Gemma 4 notices cannot be checked from here (no message sent).
- Raw `nvidia-smi` output for NVIDIA-SMI 621.40 / CUDA 13.5 is not in `logs/`; only the dated record in `Phase 9 - Log.md` section 15 exists.
- Nothing on `C:` or `F:` was read or touched, per the hard rules.

---

**Verdict: NOT CLEAN — FAIL 1, WARN 3, NOTE 5 (new findings); round-4 items still OPEN: W6 PARTLY, N4, N5, N6, N7, N8.**
**File written: `GamePlan\14-swarm-round5-c-docs.md`.**

## Top five for the next fix pass

1. Fix the stale current test counts (FAIL 1): `Start Here.md:53`, `Index.md:106`, `Memory Overview.md:106`, `Graph and Graph RAG.md:85` → memory 60/60, config 73/73, paths web 31/31, stop ownership 21/21, guard 39/39, graph 16/16, logic 20/20, smoke 34/34, vault 7/7; keep old counts only as labelled history.
2. Remove the owner-rule residue from public notes (`Decision - Paths and Setup.md:9,21,33`, `Start Here.md:53`, `Phase 9 - Log.md:805,1165`, `Vault Organization Log:37`) or state only "backups follow `scripts/backup.py`"; keep owner rules in `private/machine-rules.md`.
3. Fix the stale licence/log wording: `Phase 9 - Log.md:888` NVIDIA "redistributable" sentence → match the corrected note; `NOTICE:10` "last column" → `GGUF download repo` column; `README.md:8` "quantizer" wording.
4. Update status tables: `Start Here.md:26`, `Index.md:14,106` pass lists → include 3B, 4B, 4A; `GamePlan/README.md:21` add `13-fix-pass4-a-code-tests.md` and `:70` → fix passes 1–4 (stay ≤70 lines); change `.gitignore` `models/` to `/models/`.
5. Close publishing blockers with the owner: revenue cap, embedding/reranker attribution TODO, Ornith Qwen3.5/Gemma 4 notices TODO, NVIDIA EULA reading, upstream `llama-connect.exe` string decision, and the real 6-step fresh-start proof before ticking F2/F3.
