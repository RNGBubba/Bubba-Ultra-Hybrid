# 13 — Fix pass 4B: docs, vault and package (round 4 docs audit)

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Date: 2026-12-21. Author: fix pass 4B (docs chat). Source audit: `12-swarm-round4-c-docs.md` (FAIL 4, WARN 7, NOTE 8). Code and test inputs: `12-swarm-round4-a-code.md`, `12-swarm-round4-b-tests.md`.

Scope: docs, root files, `LICENSES/`, vault notes and two config files (`config/paths.json`, `config/llama-swap.yaml`) only. No GPU work, no model load, no stack start. `scripts/`, website and test files belong to the code chat and were not edited. Backup: `backups/slot3/2026-12-21-pass4b/` (24 files copied before edits; `scripts/backup.py` reported that the dated slot folder already exists; that manual slot copy has since been rotated away by later backup runs).

Git: one docs commit, author `MrBubba <mrbubba@localhost>`, no remote, nothing pushed. The commit hash is in the final chat message (a file cannot contain its own hash).

## 1. Round-4 docs items (FAIL 1–4, WARN W1–W7, NOTE N1–N8)

| Item | Status | Evidence and what is left |
| --- | --- | --- |
| FAIL 1 Upstream licence texts and notices | **CLOSED** (owner TODOs remain; END GOAL F2 stays unticked) | `LICENSES/models/` has the licence text and copyright notice for all six shipped models; `LICENSES/models/README.md:5-12` names the GGUF repo, source URL, fetch date 2026-12-21 and SHA-256 for each. Qwen3.5-4B/0.8B/2B Apache-2.0 text from each HF repo `LICENSE` (HTTP 200). Qwen3-Embedding-0.6B/Reranker-0.6B: own repos have no `LICENSE` (404); stored text is the base model `Qwen/Qwen3-0.6B-Base` Apache-2.0 `LICENSE` (HTTP 200), marked TODO (owner) at `LICENSES/models/README.md:18`. Ornith-1.5-9B: card link 404; real MIT text from `https://raw.githubusercontent.com/ornith-ai/Ornith-1/main/LICENSE` (fetched 2026-12-21, `Copyright (c) 2026 deepreinforce.ai`), upstream Qwen3.5/Gemma 4 notice TODO (owner) at `:21`. `NOTICE:7-29`, `MODEL-LICENCES.md:5-37`, `LICENSES/README.md:16-33` and `START.md:145-146` updated; `.gitattributes` adds `LICENSES/** -text` so the stored texts stay byte-exact and match the quoted SHA-256 values; Qwen3.5 + Gemma 4 Apache-2.0 section 4 duties listed (`NOTICE:25-29`, `MODEL-LICENCES.md:36`). Revenue cap paragraph unchanged (`MODEL-LICENCES.md:39-44`, `README.md:69`, `START.md:147`). F2 box at `GamePlan/00-END-GOAL.md:125` not ticked. |
| FAIL 2 Owner-machine rules in public notes | **CLOSED** | Neutralised: `Phase 0 - Log.md` (audit lines 9, 18, 26, 28, 34; now e.g. `:9`, `:26`, `:35`), `Decision - New Build Only.md:13` (now with `:16`), `Fresh Project - Stack.md:57` (with `:49`), `GamePlan/00-END-GOAL.md:71` and `:5`, `Phase 1 - Log.md:11,12`, `Phase 2 - Log.md:94`, `Phase 3 - Log.md:128`, `Phase 9 - Log.md:29`. Public text now says folders come from `config/paths.json` and may be on any local folder or drive; the owner's copy using the project drive is kept as dated history only. |
| FAIL 3 Fresh clone | **CLOSED** (on paper; 6-step run OPEN in N6) | `config/paths.json:3` `root` is `"."` (this folder). `config/llama-swap.yaml` uses relative `tools/...` and `models/...` paths with a header note; `tools/llama-swap/v284/llama-swap.exe -config config/llama-swap.yaml -validate` returned `config is valid: 7 model(s), 0 peer(s)`, exit 0. `START.md:98-104` puts the one-time `python -B scripts/phase3_slot_config.py` rebuild before `## 6. First run` (`:106`); `README.md:21` matches. `START.md:28` and `README.md:23` add `git lfs install`. Code note: the generator still writes absolute paths on rebuild; that works on the reader's own PC because it reads that PC's root. The actual 6-step proof was not run, so F3 (`00-END-GOAL.md:127`) stays unticked. |
| FAIL 4 Stale status | **CLOSED** | `vault/Start Here.md:3` and `vault/00 Start here/Fresh Project - Stack.md:4` now say Phase 9 complete: Parts 1, 2A, 2B and 3 complete (2026-12-20). The `Part 3 open/remains` and `of 3` greps over `vault/` are clean. |
| W1 Public docs cite excluded `logs\` files | **CLOSED** | `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:7-25` is a public source block with the scoreboard source lines, values, links and dates; `README.md:40` points to it and says `logs/` is not in the clone. `START.md:45,66-75` prints all 8 sizes and SHA-256 values so a reader can verify without the author's logs. Log names stay as history. |
| W2 `START.md:42` wrong log for 8 files | **CLOSED** | Now `START.md:45`: 6 files in `logs/phase1-models-sha256.txt` plus 2 added in Phase 2 in `logs/phase2-extra-models-sha256.txt`; notes `logs/phase1-models.txt` lists only the first 6. |
| W3 NVIDIA wording overclaims | **CLOSED** | Softened to "shipped inside the NVIDIA CUDA 13.5 runtime; the NVIDIA CUDA Toolkit EULA governs use and redistribution; redistribution terms were not copied, quoted or verified line by line" in `LICENSES/NVIDIA-CUDA-EULA-NOTE.md:5-6`, `NOTICE:40`, `LICENSES/README.md:31`, `START.md:145`. The bare "redistributable" assertion is gone. |
| W4 GGUF repos and "unmodified" caveat | **CLOSED** | GGUF download repo column and "quantized by the publisher, used as downloaded, not modified by us" wording in `NOTICE:7-23`, `MODEL-LICENCES.md:5-30`, `README.md:8`, `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:39`; all six repos named in `LICENSES/models/README.md:5-12`. |
| W5 `Trainer Website.md:163` wrong script path and count | **CLOSED** | `vault/60 Website/Trainer Website.md:163` now names `scripts\phase8_logic_check.py` PASS 20/20 (`logs/phase8-logic-check.json`) and `logs/phase8-smoke.json` PASS 34/34 (2026-12-21). Lines 115 and 123 mark 31/31 as the old overwritten count; `Benchmarks.md:1043` does the same. |
| W6 Test-PC numbers lack source/date | **PARTLY** | Python 3.15.2 checked 2026-12-21 (`START.md:9`); RTX 3060 12288 MiB and 32 GB RAM dated 2026-12-17 with log lines in `Benchmarks.md:19-22` and `START.md:11`; `README.md:16-17` links the Benchmarks note. NVIDIA-SMI 621.40 / CUDA driver 13.5 is a test-PC record in `Phase 9 - Log.md` section 15 only (no raw `nvidia-smi` line in `logs/`); marked TODO (owner) at `START.md:11` and `Benchmarks.md:23`. |
| W7 Git LFS prerequisite missing | **CLOSED** | `START.md:28` ("Git LFS first": install with `git lfs install` before cloning; a clone without it gets pointer files; release-archive fallback with size check) and `README.md:23` (`git lfs install`). |
| N1 README LFS wording | **CLOSED** | `README.md:23`: all 148 tool files are in `tools/`; the 33 DLLs use Git LFS. `START.md:39` keeps the accurate split. |
| N2 START Words List link, Git LFS glossary | **CLOSED** | `START.md:4` has the Words List link; `vault/90 Reference/Terms/Words List.md:45` adds the Git LFS row. README stays 70 lines, six sections. |
| N3 `GamePlan/README.md` round-4 rows | **CLOSED** | `GamePlan/README.md:18` covers `12-swarm-round4-*.md` and `13-fix-pass4-b-docs.md` (row re-pointed from line 21 after the fix pass 17 trim); the file was 70 lines then and is 72 after that trim. |
| N4 Words List measured rows | **OPEN** (optional) | `Words List.md:12-13` still holds the two measured budget rows; not moved to `Benchmarks.md`. |
| N5 Historical closure pointers | **OPEN** (optional) | No closure lines added to old "What Phase 9 still needs" lists or `Phase 1 - Log.md:76`. |
| N6 6-step fresh-start proof | **OPEN** | Not run: needs a clean clone with the 8 real model files and a stack start, which this pass forbids. No proof log exists; F3 stays unticked. The guide and config are fixed on paper (FAIL 3). |
| N7 Upstream `llama-connect.exe` copyright string | **OPEN** (owner decision) | Untouched; owner must decide whether the upstream notice is acceptable. |
| N8 Optional code notes | **OPEN** (optional, code chat) | `Stop-Bubba.cmd:11-13` still pauses and exits 0; `scripts/start_bubba.py:147,190` log mode unchanged. Both are code files owned by the other chat and were not edited here. |

## 2. Numbered work items from the fix-pass 4B brief

| Item | Status | Where |
| --- | --- | --- |
| 1 FAIL 1 licences | CLOSED (owner TODOs) | `LICENSES/models/`, `NOTICE`, `MODEL-LICENCES.md`, `LICENSES/README.md`, `LICENSES/NVIDIA-CUDA-EULA-NOTE.md` |
| 2 FAIL 2 owner rules | CLOSED | vault logs and notes listed in FAIL 2; `GamePlan/00-END-GOAL.md:5,71` |
| 3 FAIL 3 fresh clone | CLOSED on paper | `config/paths.json:3`, `config/llama-swap.yaml`, `START.md:28,98-106`, `README.md:21,23` |
| 4 FAIL 4 stale status | CLOSED | `vault/Start Here.md:3`, `Fresh Project - Stack.md:4` |
| 5 Wrong numbers and path | CLOSED | `Decision - Paths and Setup.md:53` (mutable totals moved to the JSON log); `Trainer Website.md:115,123,163`; `Benchmarks.md:1043`; stale 41 notes / 561 refs claim removed |
| 6 START fixes | CLOSED | `START.md:4` (Words List), `:9-13` (dated test-PC sources), `:28` (Git LFS), `:45` (8-file source) |
| 7 Words List Git LFS row | CLOSED | `vault/90 Reference/Terms/Words List.md:45` |
| 8 Benchmarks source block | CLOSED | `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:7-25` |
| 9 GamePlan README row | CLOSED | `GamePlan/README.md:18` (was 21 before the fix pass 17 trim); 70 lines then, 72 after trim |
| 10 Do not tick F2 or F3 | DONE | `GamePlan/00-END-GOAL.md:125` and `:127` remain `[ ]` |
| 11 `Stop-Bubba.cmd` optional tidy | OPEN (optional, code chat) | Not edited (code file); see section 3 |

## 3. Code-side notes (not edited here)

- `scripts/phase3_slot_config.py` still writes absolute paths; the committed `config/llama-swap.yaml` is relative, and a rebuild sets paths for the reader's own root. The code chat can decide whether the generator should emit relative paths.
- `Stop-Bubba.cmd:11-13` still ignores the stop script's exit code; `scripts/start_bubba.py:147,190` still opens logs with mode `"w"`. Both are optional and belong to the code chat.
- `.gitignore:4` (`models/`) also matches `LICENSES/models/`. The six licence texts and `README.md` were force-added to Git and are tracked, so a clone receives them. The code chat may change that rule to `/models/` so the root folder is the only match.
- During this pass the other chat changed `scripts/`, `website/` and `.gitignore` (`__pycache__/`, `*.pyc`) in the working tree; those changes were not staged or committed here.

## 4. Vault check and numbers

Command: `python -B scripts/phase2_vault_check.py` (after all edits). Result: **PASS 7/7**: 42 vault notes, 0 unresolved WikiLinks, 0 missing log refs, 0 forbidden personal name hits, 0 drive-restriction hits; log `logs/phase2-vault-check.json`. The updated checker also counts backslash log references (the round-4 audit quoted 572 forward-slash references); placeholder log names in vault notes were replaced with exact file names. Totals that change as files are added are not quoted here as current values: the pass-4B run saw 198 public files and 1,436 log refs; the same log was rewritten by fix pass 4A (199 public files, 1,450 log refs) and by fix pass 5, and every check passed each time.

## 5. Still needs the owner

- **Revenue cap:** unchanged and still unset; owner decides the amount and terms before publishing (`MODEL-LICENCES.md:39-44`, `README.md:69`).
- **Model licence TODOs:** confirm a separate copyright/attribution wording for Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B (`LICENSES/models/README.md:18`); confirm with the Ornith publisher which Qwen3.5 / Gemma 4 notices apply (`:21`).
- **NVIDIA CUDA EULA:** read the redistribution terms and decide whether the three CUDA DLLs keep shipping in the public package (`LICENSES/NVIDIA-CUDA-EULA-NOTE.md:5-6`).
- **Upstream binary string:** decide whether the upstream `llama-connect.exe` copyright notice is acceptable (N7); the binary was not edited.
- **Fresh-start proof:** run the 6 START.md steps on a clean clone with the 8 real model files, save the proof log, then tick F3 (`GamePlan/00-END-GOAL.md:127`). Confirm the licence TODOs before ticking F2 (`:125`).
- **Optional:** save a raw `nvidia-smi` driver line if a public raw log is wanted (`START.md:11`); approve the `Stop-Bubba.cmd` exit-code change and launcher log append mode; approve historical closure pointers; decide whether to move the two Words List measurement rows; confirm publish targets and handles.
