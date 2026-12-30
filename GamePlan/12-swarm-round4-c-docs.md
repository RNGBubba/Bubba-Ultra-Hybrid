# 12 — Swarm audit round 4, part C of 3: Docs, vault, package and publishing

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Date: 2026-12-21. Read-only audit. No GPU, no model load, no stack start or stop, no speed test; one file written (this file).
Rule used: `VaultTeaching.md` (hard rule for every doc). Earlier audits: `09-swarm-audit-c-docs.md` (round 1), `10-swarm-round2-c-docs.md` (round 2), `11-swarm-round3-c-docs.md` (round 3). The parallel round 4 files `12-swarm-round4-a-code.md` and `12-swarm-round4-b-tests.md` appeared in `git status` during this audit; they were not read or edited.
Sources checked: root files (`README.md`, `START.md`, `LICENSE`, `NOTICE`, `MODEL-LICENCES.md`, `LICENSES\`, `.gitignore`, `.gitattributes`, `download-bubba.cmd`, `download-bubba.sh`), `config/paths.json`, `config/llama-swap.yaml`, `scripts/` (startup, stop, paths, services, generator), `models\`, `tools\`, `website\`, all 42 `vault\**\*.md` notes, all `GamePlan\*.md` docs, the public Hugging Face model cards and licence links (live checks 2026-12-21), the current JSON logs in `logs\`, and git state. Package test: fresh local clone at `C:\Users\<user>\AppData\Local\Temp\bubba-r4-clone` (HEAD `45f5489`), full Git LFS fetch (33 DLLs), both download scripts run with `--dry-run` in the clone; no model file downloaded.

## Verdict

NOT CLEAN. **FAIL 4, WARN 7, NOTE 8.**

Real progress since round 3: the root `README.md` exists at 70 lines with six sections, one scoreboard and one sourced comparison chart; `LICENSE`, `NOTICE`, `MODEL-LICENCES.md` and `LICENSES\` exist; `START.md` has the 6-step check, the not-included list, tool links/hashes, 8 model hashes and the download-script section; all 148 tool files are in the rebuilt repo (33 DLLs through Git LFS, 792 MB LFS store); `.gitignore:6` is `/logs/` so the vault Logs are tracked; history has only `MrBubba <mrbubba@localhost>`; both download scripts pass `--dry-run` in a fresh clone; and the vault's 42 notes have 0 broken WikiLinks, 0 orphans and only `Start Here.md` and `Index.md` at the root.

Still blocking publishing: (1) no upstream model licence text or copyright notice is stored for any of the six shipped models, and the Ornith card's licence link is 404; (2) owner-machine rules are still written in public vault notes and `GamePlan\00-END-GOAL.md`; (3) a fresh clone keeps the author's `the project root` root and generated absolute paths, and `START.md` tells a reader to start at section 6 before the rebuild command in section 8; (4) two status lines still say "Parts 1, 2A and 2B of 3 complete" for a finished Phase 9.

| Severity | Count |
| --- | --- |
| FAIL | 4 |
| WARN | 7 |
| NOTE | 8 |

## 1. Claims since round 3: checked against files, logs and git

| Claim | Result |
| --- | --- |
| Root `README.md` 70 lines, six sections, scoreboard and one chart | **TRUE** for structure: 70 lines (`wc -l` 2026-12-21); sections at `:7`, `:14`, `:20`, `:26`, `:31`, `:39`; one table at `:42-48`; one chart at `:52-63`; licence `:68`; revenue cap `:69`. Scoreboard numbers match `logs/phase2-benchmarks.txt` (74.729, 57.898, 32.18, 19.951, 24.219; machine log 2026-12-17, vault date 2026-12-18). Caveats: source log is excluded from the clone (W1); some tested-PC numbers have no log/date (W6). |
| `LICENSE` (MIT, MrBubba), `NOTICE`, `MODEL-LICENCES.md`, `LICENSES\` with llama.cpp MIT, LLVM/OpenMP exception, llama-swap MIT and NVIDIA CUDA EULA note | **PARTLY**: all files exist and the project `LICENSE:1-21` and two tool licences are real texts (hash checks below). Model licence texts/copyright notices are missing for all six models (`MODEL-LICENCES.md:24-30`); Ornith's card licence link is 404; the NVIDIA note overclaims (W3). See FAIL 1. |
| `START.md` rewritten: not-included list, 6-step check, tool links and hashes, 8 model hashes, "get the models with one script" | **TRUE** for presence: not included `:16-21`; tool links/hashes `:27-37`; 8-file table/hashes `:64-75`; download script `:44-62`; 6-step check `:107-117`. Cavats: wrong source log at `:42` (W2); excluded logs cited (W1); root/rebuild order gap (FAIL 3); Git LFS prerequisite not stated (W7). |
| Tools travel in git through Git LFS (`tools/**/*.dll`, 148 files, 893,794,053 bytes, LFS store 792 MB, 33 DLLs, 333 tracked files) | **TRUE with wording caveat**: `git ls-files` = 333; `git ls-files 'tools/**'` = 148; `git lfs ls-files` = 33; `.gitattributes:1` = `tools/**/*.dll filter=lfs diff=lfs merge=lfs -text`; tool bytes 845,901,421 + 47,892,632 = 893,794,053; local `.git/lfs` 792 MB; normal Git holds the other 115 tool files. README `:23` says "tracked through Git LFS" without that split (N1). |
| `.gitignore` has `/logs/`, repo rebuilt, local author `MrBubba <mrbubba@localhost>`, nothing pushed | **TRUE**: `.gitignore:6` is `/logs/`; HEAD `45f5489`; 333 tracked files; 42 vault `.md` tracked; `git remote -v` empty; `git log --all --format='%an <%ae> %cn <%ce>'` unique output is `MrBubba <mrbubba@localhost>`; `git status --short --branch` clean at audit start (two parallel round-4 audit files appeared untracked during the audit). |
| New `download-bubba.cmd`, `download-bubba.sh`, vault note `10 Model\Get the Models With One Script.md` | **TRUE**: both scripts exist in root and in the fresh clone; `--dry-run` passes in the clone for both (8 PENDING, total 12,707,151,680, `RESULT: PASS`, exit 0; 2026-12-21); `logs/phase9-download-test.txt` records the real-folder dry-run PASS; all 8 Hugging Face URLs returned HTTP 200 on 2026-12-21; script/START/`models\` 8-file list matches exactly. One source citation error in `START.md:42` (W2). |
| Ten stale "Part 3 open" lines fixed | **PARTLY**: the named notes (`Index.md:23`, `Drafter Slot.md`, `Engine.md`, `Server and Ports.md`, `Memory Overview.md`, `J-Space.md`, `Graph and Graph RAG.md`, `Fresh Project - Stack.md:23`) and `Benchmarks.md:3` are fixed; **two lines remain stale**: `vault/Start Here.md:3` and `vault/00 Start here/Fresh Project - Stack.md:4` still say "Parts 1, 2A and 2B of 3 complete". See FAIL 4. |
| `GamePlan\README.md` rewritten | **TRUE**: 70 lines; loop state `:7-8`; file table `:13-22` now covers `06-audit-2.md`, `07-audit-3.md`, `08-audit-4.md` and groups `09/10/11` swarm audits at `:21`. New gap: no row for the three `12-swarm-round4-*.md` audit files (N3); file is at the 70-line limit. |
| `00-END-GOAL.md` neutralised | **PARTLY**: `GamePlan/README.md:41,58` and `00-END-GOAL.md:118-119` (E6/E7) now use `config/paths.json`; `00-END-GOAL.md:71` (B2) still says "The workspace is saved on E:."; old owner rules remain in vault notes (FAIL 2). |
| `Benchmarks.md` has a like-sized comparison table | **TRUE**: `vault/70 Tests and benchmarks/Benchmarks.md:18-36`; Qwen3.5-4B card numbers 79.1 / 76.2 / 55.8 / 79.9 / 50.3 / 57.0 / 50.0 confirmed on the card README and Gemma 3 4B 43.6 / 30.8 / 12.6 found on the Gemma 3 card page (live check 2026-12-21); unmeasured cells say "not measured"; source dates 2026-12-17 and retrieved 2026-12-17. |

## 2. Round 1, 2 and 3 docs items: status with exact files and lines

### Round 3 items (19)

| Item | Status | Evidence and what is left |
| --- | --- | --- |
| R3 F1 Root README missing | **CLOSED** | `README.md:1-70` (70 lines, six sections, scoreboard `:42-48`, chart `:52-63`, licence/cap `:68-69`). New issues: FAIL 3, W1, W6, N1, N2. |
| R3 F2 Licence papers | **PARTLY** | `LICENSE:1-21`, `NOTICE:1-33`, `MODEL-LICENCES.md:1-43`, `LICENSES/README.md:1-16`; model texts missing for all 6 (`MODEL-LICENCES.md:24-30`); `START.md:133` says only the base file is missing. See FAIL 1, W3, W4. |
| R3 F3 Stale Part 3 lines / Benchmarks header | **PARTLY** | `Benchmarks.md:3` now says Parts 1, 2A, 2B and 3 complete and names five Phase 9 sections; `Index.md:23` and the other 7 notes fixed; still `vault/Start Here.md:3` and `vault/00 Start here/Fresh Project - Stack.md:4`. See FAIL 4. |
| R3 F4 `GamePlan/README.md` stale | **CLOSED** | `GamePlan/README.md:7-8` current loop state; `:18-22` missing audit rows added; 70 lines. Round-4 rows missing (N3). |
| R3 F5 Old git repo / `.gitignore` bug | **CLOSED** | HEAD `45f5489`, 333 tracked, 42 vault notes tracked, `.gitignore:6` `/logs/`, no remote, author only MrBubba. |
| R3 F6 START 6-step check, not-included list, hash files | **CLOSED** | `START.md:16-21` (not included), `:64-75` (8 files + SHA-256), `:107-117` (6 steps), `:38` (tools via LFS). New issues W1, W2, W7. |
| R3 F7 Owner rules in `GamePlan` files | **PARTLY** | `GamePlan/README.md:41,58` and `00-END-GOAL.md:118-119` neutral; `00-END-GOAL.md:71` still E:; public vault rules remain (FAIL 2). |
| R3 F8 Website current-state facts | **CLOSED** | `Trainer Website.md:161` six tabs, 4 files, 94,022 bytes; measured 2026-12-21: 16,696 + 40,164 + 36,657 + 505 = 94,022. New wrong log line `Trainer Website.md:163` (W5). |
| R3 W1 Five notes no `[[Words List]]` | **CLOSED** | All 5 now link: `Decision - New Build Only.md:3`, `Phase 0 - Log.md:3`, `Phase 3 - Log.md:3`, `Phase 4 - Log.md:3`, `Phase 9 - Tests and Benchmarks.md:9`; only `Vault Rules - HARD.md` (own table) and `Words List.md` itself lack the link (42 notes checked). |
| R3 W2 `Start Here.md:30` omits tests folder | **CLOSED** | `vault/Start Here.md:32-33` now goes to `70 Tests and benchmarks\`. |
| R3 W3 "Awaiting audit 4" lines | **CLOSED** | `Index.md:5`, `Start Here.md:60`, `Fresh Project - Stack.md:4` updated; one historical mention left at `Phase 1 - Log.md:76` (N5). |
| R3 W4 `the project root` path reader note | **CLOSED** | `vault/Start Here.md:7` reader note. |
| R3 N1 Vault clean | **CLOSED** | 42 notes; 0 unresolved WikiLinks; 0 orphans; all 42 in `Index.md`; `logs/phase2-vault-check.json` (2026-12-20 22:52:53) pass 7/7. |
| R3 N2 `Stop-Bubba.cmd` exit code | **OPEN (optional)** | `Stop-Bubba.cmd:11-13` still pauses and exits 0; see N8. |
| R3 N3 Launcher logs overwrite | **OPEN (optional)** | `scripts/start_bubba.py:147,190` still open with `"w"`; see N8. |
| R3 N4 Words List repository row / measurement rows | **PARTLY** | `Words List.md:88` now covers Hugging Face and GitHub; measured rows remain at `:12-13` (N4). |
| R3 N5 Index tree / Trainer heading | **CLOSED** | `Index.md:59,106` include `Decision - Paths and Setup`; `Trainer Website.md:153` heading is now "Phase 9 Part 3 results and what is still open". |
| R3 N6 Historical "still needs" lists closure pointer | **OPEN (optional)** | No closure line found in the Phase 6/7/8 logs or Phase 5/6/7 notes (e.g. `Phase 8 - Log.md:147,182,200`); see N5. |
| R3 N7 Vault checker git-ignore limit | **CLOSED** | Limit stated at `Decision - Paths and Setup.md:128` and `Phase 9 - Log.md:839`; `scripts/phase2_vault_check.py` still checks disk only. |

### Round 2 items (21)

| Item | Status | Evidence and what is left |
| --- | --- | --- |
| R2 F1 Root README missing | **CLOSED** | `README.md:1-70` (70 lines, six sections). |
| R2 F2 START missing requirements / install details | **CLOSED** | `START.md:5-21` requirements and not-included; `:42-75` 8 files, hashes, download script; `:107-117` 6-step check; `README.md:14-37`. New issues W1, W2, W7, FAIL 3. |
| R2 F3 "root may be on any drive" contradiction | **CLOSED** | `START.md:89` says root is the folder holding `scripts\` and `config\`; `:91` Folders-tab rules; matches `scripts/bubba_paths.py` save checks. New fresh-clone order gap in FAIL 3. |
| R2 F4 Stale Part 3 status (12 places) | **PARTLY** | `Benchmarks.md:3` fixed; 2 lines remain: `Start Here.md:3`, `Fresh Project - Stack.md:4` (FAIL 4). |
| R2 F5 LICENSE/NOTICE/model licence/changes/revenue cap | **PARTLY** | Files and revenue-cap sentence exist (`README.md:68-69`, `START.md:131-134`, `MODEL-LICENCES.md:32-37`); model texts + notices missing (`MODEL-LICENCES.md:24-30`) (FAIL 1). |
| R2 F6 `GamePlan\README.md` loop state | **CLOSED** | `GamePlan/README.md:7-8` current; `:22` benchmarks row; 70 lines. |
| R2 F7 Old git repo / no `.gitignore` | **CLOSED** | New repo at `45f5489`; `.gitignore:1-22` tracked; `/logs/` at `:6`; 333 tracked; no remote. |
| R2 F8 Personal name, drive rule, checker scope | **PARTLY** | Name hits 0 in text/git (one upstream binary string, N7); `logs/phase2-vault-check.json` (22:52:53): 195 files scanned, `forbidden_name_hit_count` 0, `c_ban_hit_count` 0; but owner-machine rules remain in public notes (FAIL 2). |
| R2 W1 Model list 6 bullets, not 8 files | **CLOSED** | `START.md:64-75` 8 rows; `models\` 8 files, 12,707,151,680 bytes; scripts list and hashes match. |
| R2 W2 `[[Words List]]` links | **CLOSED** | Five notes fixed (`:3` / `:9`); only `Vault Rules - HARD.md` and `Words List.md` lack it. |
| R2 W3 Stop-Bubba wording in Decision note | **CLOSED** | `Decision - Paths and Setup.md:31` describes the recorded-PID stop path; matches `START.md:117` and `scripts/stop_bubba.py`. |
| R2 W4 `Start Here` omits tests folder | **CLOSED** | `Start Here.md:32-33`. |
| R2 W5 `Vault Rules - HARD.md` private rules | **CLOSED** | `Vault Rules - HARD.md:44-47` neutral project rules only; other notes still carry owner rules (FAIL 2). |
| R2 W6 `GamePlan\README.md` file table | **CLOSED** | `GamePlan/README.md:18-21` covers 06, 07, 08 and groups 09/10/11; round-4 files missing (N3). |
| R2 W7 START Folders-tab save rules | **CLOSED** | `START.md:91` (checks with no write, refuses UNC, creates no folder, folder must exist inside root); matches `scripts/bubba_paths.py`. |
| R2 N1 Vault structure/links clean | **CLOSED** | 42 notes; root only `Start Here.md` and `Index.md`; 0 unresolved links; 0 orphans; `Index.md` lists all. |
| R2 N2 Paths, ports, names, numbers match | **CLOSED** | Current logs (2026-12-20 22:36–22:52): guard 39/39, graph 16/16, memory 52/52, config 61/61, paths web 30/30, stop ownership 16/16, logic 20/20, smoke 34/34, vault 7/7, all `pass: true`; `Start Here.md:52-53` lists them. |
| R2 N3 `config/website.json` comment | **CLOSED** | `config/website.json:2` says install root in `config/paths.json`. |
| R2 N4 Vault checker scope | **CLOSED** | `Decision - Paths and Setup.md:27` and `logs/phase2-vault-check.json` details: skips `private/`, `BaseResearch/`, backups, logs, tmp, models, tools, runtime data; scans 195 public files. |
| R2 N5 `Stop-Bubba.cmd` hides failure | **OPEN (optional)** | `Stop-Bubba.cmd:11-13`; see N8. |
| R2 N6 Launcher logs overwrite | **OPEN (optional)** | `scripts/start_bubba.py:147,190`; see N8. |

### Round 1 items (18)

| Item | Status | Evidence and what is left |
| --- | --- | --- |
| R1 F1 Root README missing | **CLOSED** | `README.md:1-70`. |
| R1 F2 Install/requirements note | **CLOSED** | `START.md:5-21,42-75,107-117`; `README.md:14-37`. |
| R1 F3 Licence/NOTICE/changes/revenue cap | **PARTLY** | `LICENSE` MIT; `NOTICE:9-11,15-20` changes + model table; `MODEL-LICENCES.md:13-30`; revenue-cap sentence `README.md:69`; but no model licence texts/notices (FAIL 1). |
| R1 F4 Stale Part 3 lines + Benchmarks header | **PARTLY** | `Benchmarks.md:3` fixed; two lines remain (`Start Here.md:3`, `Fresh Project - Stack.md:4`) (FAIL 4). |
| R1 F5 `GamePlan\README.md` loop state | **CLOSED** | `GamePlan/README.md:7-8,18-22`; 70 lines. |
| R1 F6 Old git repo / no `.gitignore` | **CLOSED** | HEAD `45f5489`; `.gitignore:1-22` tracked; 333 tracked; no remote. |
| R1 W1 Personal name in publishable files | **CLOSED** | 0 hits in tracked text files and git identity; `phase2-vault-check` name hits 0; only upstream binary string (N7). |
| R1 W2 Internal rules/paths in public vault | **PARTLY** | `Vault Rules - HARD.md:44-47` neutral; `Start Here.md:7` reader note; owner rules remain in public notes (FAIL 2). |
| R1 W3 `GamePlan\README.md` file table | **CLOSED** | `GamePlan/README.md:18-21` covers 06–11; R4 files missing (N3). |
| R1 W4 Fresh-reader "not included" list | **CLOSED** | `START.md:16-21`; `README.md:24`; `START.md:44-62` download script; 8 hashes `:64-75`. |
| R1 W5 Six vault notes no glossary link | **CLOSED** | 42 notes checked; only `Vault Rules - HARD.md` (own table) and `Words List.md` self lack the link. |
| R1 W6 Start Here omits tests folder | **CLOSED** | `Start Here.md:32-33`. |
| R1 N1 WikiLinks/orphans clean | **CLOSED** | 42 notes; 0 real broken links (code examples excluded); 0 orphans; `phase2-vault-check.json` unresolved 0. |
| R1 N2 Index missing notes / folder rule | **CLOSED** | All 42 notes found in `Index.md`; root only `Start Here.md` and `Index.md`. |
| R1 N3 Mode E consistent with plan | **CLOSED** | Mode E appears in `Benchmarks.md:169,1018`; no contradiction found. |
| R1 N4 Words List measurement entries | **OPEN (optional)** | `Words List.md:12-13` still holds measured budgets (N4). |
| R1 N5 Repository (repo) definition | **CLOSED** | `Words List.md:88` now covers Hugging Face and GitHub code/model repos. |
| R1 N6 `[[benchmarks]]` row points to vault note | **CLOSED** | `GamePlan/README.md:22` says rows are in the vault note `Benchmarks.md` through Phase 9. |

## 3. FAIL items

### F1. Upstream model licence texts and copyright notices are missing for all six shipped models; Ornith's card licence link is 404 (R1/R2/R3 licence item PARTLY CLOSED)
- **Where:** `MODEL-LICENCES.md:22-30` says "No" for every model; `MODEL-LICENCES.md:15-18` says "No changes were made to the weights..."; `NOTICE:13-22` lists cards and licence labels but no copyright notices, then says full texts are not stored; `LICENSES/README.md:14-16` names only NVIDIA as missing; `START.md:133` says only "the base model's licence file is not on disk"; `GamePlan/00-END-GOAL.md:125-126` F2 requires the original notice, licence text and changes statement for each renamed model.
- **What is honest already:** the base model's missing licence file is stated plainly and not guessed (`MODEL-LICENCES.md:5-11`: models folder has only 8 `.gguf` files, no LICENSE/NOTICE/card). The table says "text not on disk" for all six. That part is correct.
- **Why it matters:** Apache-2.0 requires the licence text and retained notices; MIT requires the copyright notice; END GOAL F2 is not met. A published package without these texts is a licence-compliance risk.
- **Live check (2026-12-21):** Qwen3.5-4B, Qwen3.5-0.8B and Qwen3.5-2B cards are `apache-2.0`; their `/blob/main/LICENSE` links return HTTP 200 and the Qwen3.5-4B text starts "Apache License, Version 2.0". Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B (and their GGUF repos) show `apache-2.0` on the card, but `/blob/main/LICENSE` returns 404 on both base model repos. Ornith-1.5-9B's card says `license: mit` with `license_link: https://huggingface.co/ornith-ai/Ornith-1.5-9B/blob/main/LICENSE`; that link returns **404**, so even the copyright notice is unavailable at the cited link. The Ornith card says it is built on Qwen3.5 and Gemma 4; the BaseResearch report notes the upstream obligations beyond MIT were not verified; the public docs list only MIT.
- **Fix:** add a licence text + copyright/notice for each shipped model under `LICENSES/models/` (or in `MODEL-LICENCES.md`), fetch the Qwen3.5 Apache-2.0 text from the verified 200 link, add Apache-2.0 text + attribution for the Qwen embedding/reranker models, obtain Ornith's real MIT text/copyright from the publisher (the card link is broken) and verify its upstream Qwen/Gemma obligations; update `NOTICE`, `MODEL-LICENCES.md` (disk columns and counts), `LICENSES/README.md` and `START.md:133`; do not publish until the owner confirms. The base model file can be fetched from the verified link but must still be stored in the repo.

### F2. Owner-machine rules still appear in public vault notes and `GamePlan\00-END-GOAL.md` (R1 W2, R3 F7, R2 F8 PARTLY CLOSED)
- **Where (public files):**
  - `GamePlan/00-END-GOAL.md:71` (B2): "The workspace is saved on E:."
  - `vault/80 Work on the project/Logs/Phase 0 - Log.md:9` (drive rule line), `:18` (old archive untouched list: not extracted/copied/listed/read/hashed), `:26` (backup rule: one main backup, 5 rotating slots, under 400 GB), `:28` and `:34` (do not touch `BaseResearch\` / `GamePlan\`).
  - `vault/80 Work on the project/Decisions/Decision - New Build Only.md:13` (old archive untouched list).
  - `vault/00 Start here/Fresh Project - Stack.md:57` (old archive packed rule).
  - Same owner-rule wording repeats in `Phase 1 - Log.md:12,63`, `Phase 2 - Log.md:94`, `Phase 3 - Log.md:128` and `Phase 9 - Log.md:29` (old archive not read/listed/copied/extracted; `BaseResearch` / `GamePlan` not edited).
- **Why it matters:** the hard rule is that the owner's machine rules live only in `private/machine-rules.md`; the public build may use any folder on any drive. `GamePlan/README.md:41,58`, `Vault Rules - HARD.md:44-47` and `Start Here.md:7` are neutral now, but a public reader still finds owner-PC drive/archive/baseline instructions in the vault and END GOAL. `phase2_vault_check` reports 0 drive-ban hits because its pattern does not catch these restatements.
- **Fix:** neutralize each line while keeping dated history: use "folders come from `config/paths.json`", "the old archive is not part of this build", and drop slot counts/400 GB/never-touch-folder instructions (they are already in `private/machine-rules.md`). Keep `Decision - New Build Only` as the neutral "new build only" decision; redact the rule list from `Phase 0 - Log` and the later logs. Change `00-END-GOAL.md:71` to "The workspace is saved in the J-Space folder from `config/paths.json`." Do not add private folder names or owner name to any public file.

### F3. A fresh clone is not runnable by following `START.md` in order: root is `the project root`, `config/llama-swap.yaml` holds absolute `...` paths, and the rebuild command is only in section 8 after "First run"
- **Where:** `README.md:21` says "Copy or clone this folder to any local drive; all folders come from `config/paths.json`." `START.md:89` says set `root` if the folder is moved; `START.md:93-103` ("First run") says double-click `Start-Bubba.cmd` and never mentions rebuilding the generated config; `START.md:119-127` (section 8) says after editing `config/paths.json` run `python -B scripts/phase3_slot_config.py`. `config/paths.json:3` has `"root": "the project root"`; `config/llama-swap.yaml:63,66,76` hard-code `tools/...` and `models/...`. `scripts/start_bubba.py:24,28` reads `ROOT` and `config/llama-swap.yaml`; `:227` only prints "Run: python -B scripts/phase3_slot_config.py" when the config is missing — the launcher does not regenerate it.
- **Observed in the fresh clone (2026-12-21):** `python -B scripts/bubba_paths.py root` in the clone printed `the project root`; the clone's `config/llama-swap.yaml` is the committed file with `the project root` paths. On this PC the clone would read the author's `the project root` paths; on a stranger's PC without `the project root` it fails, and if the reader edits only `config/paths.json` per section 5 and then jumps to section 6, the old `llama-swap.yaml` still points at `the project root`. Also `START.md:3` says "All folders come from one file: `config/paths.json`", which is only true after regeneration.
- **Why it matters:** this is the package's main wrong instruction for a stranger. It also leaves the shipped config tied to the author's drive, contrary to the neutral-build rule.
- **Fix:** add one explicit step in `START.md` section 5 or at the top of section 6: "If this is a fresh clone or you changed `root`, run `python -B scripts/phase3_slot_config.py` once before the first `Start-Bubba.cmd`." Change `README.md:21` to say the folder may be anywhere, but `config/paths.json` `root` must be set to that folder and the config rebuilt once before the first start. Optionally show the fresh-clone sequence in `START.md` §6: set root → rebuild config → Start. Make sure `scripts/start_bubba.py:227` message and the Folders tab note agree (after saving a new root, rebuild the config).

### F4. Two stale "Parts 1, 2A and 2B of 3 complete" status lines remain for the finished Phase 9 (R1 F4 / R2 F4 / R3 F3 PARTLY CLOSED)
- **Where:** `vault/Start Here.md:3` contains "**Phase 9 (Tests and benchmarks): Parts 1, 2A and 2B of 3 complete, 2026-12-20**", then later on the same line records "Part 3 complete (2026-12-20)" and "Phase 9 complete". `vault/00 Start here/Fresh Project - Stack.md:4` contains "**Phase 9 Parts 1, 2A and 2B of 3 are complete (2026-12-20...**", then later in the same line says "Part 3 complete, 2026-12-20; Phase 9 complete".
- **Contradicted by:** `vault/80 Work on the project/Logs/Phase 9 - Log.md:3` ("Parts 1, 2A, 2B and 3 complete (2026-12-20); Phase 9 is complete"), `Phase 9 - Tests and Benchmarks.md:11`, `Start Here.md:26`, `Index.md:23`, and `Benchmarks.md:3` (five Phase 9 sections including Part 3 at `:930`). All other named stale lines from round 3 are fixed; the "Part 3 open" / "Part 3 remains" grep is clean outside these two "of 3" phrases.
- **Why it matters:** `VaultTeaching.md` requires no contradictory current state; the bold status is the first thing a reader sees and says the phase is only partly done.
- **Fix:** in both lines change the bold status to "Phase 9 complete: Parts 1, 2A, 2B and 3 complete (2026-12-20)" and keep the detailed history after it. Re-run the vault grep for "of 3" and "Part 3 open/remains".

## 4. WARN items

### W1. Public docs cite `logs\...` files that are excluded from the public clone
- **Where:** `README.md:40` cites `logs/phase2-benchmarks.txt`; `START.md:25` cites `logs/phase1-download.log`, `logs/phase1-engine-version.txt`, `logs/phase1-llama-swap-version.txt`; `START.md:42` cites `logs/phase1-models.txt`; `START.md:75` cites `logs/phase1-models-sha256.txt`, `logs/phase2-extra-models-sha256.txt`. The fresh clone has no `logs/` folder (verified: absent; README `:24` and START `:20` say logs are not included).
- **Why it matters:** the hard rule says every number needs its log, source and date; a stranger cannot open any cited log. Dates exist in README `:40` / `START.md:42,75`, but the source is private to the author's PC.
- **Fix:** put the needed benchmark rows/source extracts and the 8-hash source in the public vault (e.g. `Benchmarks.md` already holds the rows; add a short "source log lines" note or point to the vault note and its date), or copy the relevant logs into a public evidence note. Keep the log names as history but add a public, openable source.

### W2. `START.md:42` cites the wrong log for the 8-file total
- **Where:** `START.md:42`: "The 8 files are about 12.71 GB together (12,707,151,680 bytes; `logs/phase1-models.txt` and the `models` folder, 2026-12-17)." `logs/phase1-models.txt` lists **6 files** totalling 11,903,839,136 bytes (11.90 GB); the two extras (`mmproj-Qwen3.5-4B-Q8_0.gguf` 366,894,560 + `mtp-Qwen3.5-4B-Q4_0.gguf` 436,417,984) were downloaded in Phase 2 (see `Phase 2 - Log.md:12`). Their SHA-256 logs are `logs/phase1-models-sha256.txt` (6 lines) and `logs/phase2-extra-models-sha256.txt` (2 lines), already cited at `START.md:75`.
- **Why it matters:** source citation mismatch; the total is correct but the named log cannot support 8 files. `START.md:42` also misses the "two extra models added in Phase 2" history.
- **Fix:** replace the citation with "`models` folder, `logs/phase1-models-sha256.txt` and `logs/phase2-extra-models-sha256.txt` (2026-12-17)" and note the two extra files were added in Phase 2.

### W3. NVIDIA CUDA note and `NOTICE` overclaim redistribution rights
- **Where:** `LICENSES/NVIDIA-CUDA-EULA-NOTE.md:5-6` says the three DLLs "are redistributable runtime files from the NVIDIA CUDA Toolkit ... governed by the NVIDIA CUDA Toolkit End User License Agreement (EULA), including its redistribution terms"; `NOTICE:33` repeats "they are redistributable runtime files under the NVIDIA CUDA Toolkit EULA"; `LICENSES/README.md:16` repeats it. Line 7 of the note says the EULA text is not copied, and `Phase 9 - Log.md:907` itself says "The NVIDIA CUDA EULA redistribution terms were not read line by line here; read them before publishing." The EULA link returned HTTP 200 on 2026-12-21, but the terms were not read in this audit.
- **Why it matters:** asserting "redistributable" without quoting or reading the grant is an unsupported legal claim in a licence note meant to be honest.
- **Fix:** soften to "shipped inside the NVIDIA CUDA 13.5 runtime used by this llama.cpp build; the NVIDIA CUDA Toolkit EULA governs use and redistribution; read its redistribution terms before publishing." Remove the bare "redistributable" assertion from `NOTICE:33` and `LICENSES/README.md:16`; state clearly that the terms were not copied or verified line by line.

### W4. `NOTICE` / README / MODEL-LICENCES do not name the GGUF download repos and call quantized files "unmodified" without the quantizer caveat
- **Where:** `README.md:8` says "the unmodified Qwen3.5-4B weights (Q4_K_M GGUF)"; `NOTICE:9-11` says GGUF files are "run unmodified" and "No changes were made to the weights, architecture, tokenizer or any GGUF file"; `MODEL-LICENCES.md:15-18` repeats it. The shipped files come from six download repositories (`START.md:78-83`; script URLs match): `ggml-org/Qwen3.5-4B-GGUF`, `unsloth/Qwen3.5-0.8B-GGUF`, `unsloth/Qwen3.5-2B-GGUF`, `ornith-ai/Ornith-1.5-9B-GGUF`, `Qwen/Qwen3-Embedding-0.6B-GGUF`, `ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF`. `NOTICE:13-20` lists upstream model families/cards but not these GGUF publishers; the Q4_K_M/Q8_0 files are quantized conversions made by those publishers, not the BF16 upstream weights.
- **Why it matters:** a reader can think the project itself quantized or modified the weights, and the redistribution source for each GGUF is not recorded in the notice. The licence statement should be precise: the project uses the published GGUF files as downloaded and did not edit them, and it should say who made the quantized files.
- **Fix:** in `NOTICE`/`MODEL-LICENCES.md`, add a column or lines for the GGUF repo and state "these are quantized files published by [repo]; we did not modify them; upstream licences apply"; change `README.md:8` to "Qwen3.5-4B weights in the published Q4_K_M GGUF file (as downloaded)" or similar.

### W5. `Trainer Website.md` fix-pass line points to a nonexistent log path and a stale count
- **Where:** `vault/60 Website/Trainer Website.md:163` says "Existing checks still pass: `logs\phase8_logic_check.py` 20/20, `logs\phase8-smoke.json` 33/33." There is no `logs\phase8_logic_check.py`; the script is `scripts/phase8_logic_check.py` (`scripts/phase8_logic_check.py` exists; see `Phase 8 - Website.md:37`). `logs/phase8-logic-check.json` has 20 checks and pass true (started 2026-12-20 22:37:08). `logs/phase8-smoke.json` currently has **34** checks and pass true (same start time); `logs/phase9-...` and `Phase 9 - Log.md:928` record that the current smoke log is 34, not 33.
- **Why it matters:** the hard rule says when a document and a test disagree, the document must change; this line names a nonexistent path and contradicts the current smoke log. (The audit's vault checker did not catch it because it checks log references, not `.py` files under `logs\`.)
- **Fix:** change to "`scripts/phase8_logic_check.py` PASS 20/20 (`logs/phase8-logic-check.json`), `logs/phase8-smoke.json` PASS 33/33 at fix pass 1; current log 34/34 (2026-12-21)" or simply cite the current 20/20 and 34/34.

### W6. Test-PC numbers in README/START have no log output, source and date
- **Where:** `README.md:15-17`: "tested with 3.15.2", "RTX 3060 12 GB", "32 GB RAM and about 15 GB free disk"; `START.md:8-12`: "Tested here with Python 3.15.2", "Tested here on an RTX 3060 12 GB", "NVIDIA-SMI 621.40, CUDA driver version 13.5", "32 GB, tests limited to 19.2 GB = 60%". No `logs/` file contains `621.40` or driver 13.5 (grep); Python 3.15.2 was confirmed live (`python --version` on 2026-12-21), but the driver output, RAM, and date of the "tested here" claims are not recorded in a log. `Phase 9 - Log.md` sections 16–20 also mention 621.40 without a raw log line.
- **Why it matters:** every number needs its log, source and date; these are hardware facts about the author's PC and should be labelled and dated, not stated as general requirements.
- **Fix:** add "(test PC record <date>; see `logs/phase1-engine-check-server.log` / `logs/phase9-...`)" or store one short `logs/phase1-machine.txt` (with Python/NVIDIA-SMI/RAM/disk output) and cite it; or reword "Tested on the author's PC (2026-12-17): ..." with the source. Do not claim a test without a log.

### W7. `START.md`/`README.md` do not tell a stranger to install Git LFS before cloning
- **Where:** `README.md:23` says tools are "tracked through Git LFS"; `START.md:38` explains Git LFS and the `.gitattributes` rule (`tools/**/*.dll`, 33 DLLs), but nowhere says "install Git LFS (`git lfs install`) before cloning" or that a plain clone without Git LFS leaves pointer files for those 33 DLLs. The `.gitattributes:1` rule is in the repo. The fresh clone here worked because Git LFS 3.8.0 is already installed on this PC and the clone fetched all 33 DLLs (792 MB).
- **Why it matters:** a stranger without Git LFS clones the package, gets small pointer files instead of the large CUDA DLLs, and `Start-Bubba.cmd` fails. Release links and hashes are in `START.md:28-35`, so there is a fallback, but the reader is not told.
- **Fix:** add one line in `START.md` §3 (and/or README install step): "Install Git LFS first (`git lfs install`), or download the two release archives from the links above; check that `tools\llama.cpp\b13435\cublasLt64_13.dll` is 499,102,832 bytes." State that a clone without Git LFS gives pointer files.

## 5. NOTE items

### N1. README "tools tracked through Git LFS" wording is imprecise; `START.md` is accurate
- **Where:** `README.md:23`: "Tools are included in `tools/` and tracked through Git LFS..." Only 33 DLLs are LFS objects (`git lfs ls-files` = 33; `.gitattributes:1` = `tools/**/*.dll`); all 148 tool files are tracked in Git, and the other 115 are normal Git objects. `START.md:38` states this correctly.
- **Fix:** say "all 148 tool files are tracked in the repo; the 33 DLLs use Git LFS." Keep `START.md:38` as is.

### N2. Doc style: `START.md` has no `[[Words List]]` link; `Git LFS` is not in the glossary, and README uses technical terms
- **Where:** `START.md` has no `Words List` mention (grep); `README.md:5` links `Words List`, which covers GGUF (4 matches), Q4_K_M (1), q8_0 (4), KV cache (2), MTP (5), SHA-256 (3), tok/s (2), llama-swap (8), J-Space (10), but **LFS = 0 matches**, while `README.md:23` uses "Git LFS" without a definition (`START.md:38` defines it inline). `README.md:8,40,48` uses GGUF/Q4_K_M/q8_0/MTP without inline plain words, relying on the glossary link at `:5`.
- **Fix:** add a "Git LFS" row to `Words List.md` (or a short parenthetical in README), add "Plain words: [[Words List]]" near the top of `START.md`, and confirm the hard style rule is met by either inline definitions or the glossary link. Keep README at 70 lines.

### N3. `GamePlan\README.md` file table has no row for the three round-4 audit files
- **Where:** `GamePlan/README.md:21` groups `09-swarm-audit-*.md`, `10-swarm-round2-*.md`, `11-swarm-round3-*.md`; the folder now has `12-swarm-round4-a-code.md`, `12-swarm-round4-b-tests.md` and this `12-swarm-round4-c-docs.md`. The README is already at the 70-line limit (`wc -l` 70), so any added row needs a trim elsewhere.
- **Fix:** extend the wildcard row(s) to cover `12-swarm-round4-*.md` (and update the loop state to round 4 in the next pass), staying within 50–70 lines. This is the only missing file-table item; every audit file 06–11 is now listed or covered by a wildcard.

### N4. Words List still holds measured benchmark rows (round 1 N4 / round 3 N4 open, optional)
- **Where:** `Words List.md:12-13` rows "Mode budget with add-ons (Phase 7)" and "(Phase 9 Part 3)" contain measured MiB/GB numbers and a FAIL note; the glossary is meant for word meanings.
- **Fix:** optional: move those measurements to `Benchmarks.md` with a pointer from the glossary; keep `Words List.md:88` repository row (now fixed).

### N5. Historical/optional closure pointers
- **Where:** `vault/80 Work on the project/Logs/Phase 1 - Log.md:76` says `GamePlan/README.md` "still says ... 'Awaiting audit 4'" (dated history, now false; current README is updated at `GamePlan/README.md:7-8`); historical "What Phase 9 still needs" lists remain in Phase 5/6/7 phase notes and Phase 6/7/8 logs (round 3 listed e.g. `Phase 8 - Log.md:147,182,200`) with no "closed in Phase 9" pointer.
- **Fix:** optional: add a one-line "Closed in Phase 9 (see [[Phase 9 - Log]]); kept as history" at those lists and a dated closure line at `Phase 1 - Log.md:76`.

### N6. The 6-step fresh-start proof has not been run or recorded; END GOAL F3 is still unticked
- **Where:** `GamePlan/00-END-GOAL.md:127-128` F3 requires all 6 steps and "a fresh-start test log with all 6 steps and the reader's notes"; the box is `[ ]`. No fresh-start proof log exists in `logs/` (the download dry-run test `logs/phase9-download-test.txt` is not a stack start). This audit cannot run it: audit rules forbid model load, GPU and stack start, and the fresh clone has no model files.
- **What is verified in the guide:** step order and ports (`START.md:109-117`) match `scripts/start_bubba.py` (memory 8084 → J-Space 8087 → graph 8088 → website 8089 → llama-swap 8080); `/health` returns `{"status":"ok"}` per `service_guard.py` and `logs/phase1-engine-health.txt`; the step-5 memory save/search body matches `scripts/memory_service.py`; Stop checks ports 8080/8084/8087/8088/8089. Still, the end-to-end proof must be run on a clean folder with models after the FAIL 3 fix.
- **Fix (owner/next pass):** run the 6 steps on a clean clone with the 8 models, save the transcript as `logs/phase10-fresh-start.txt` (or a public vault proof note), and tick F3 only then.

### N7. One embedded third-party copyright string matches the owner's first name; it is not the owner
- **Where:** `git grep -a` finds only one tracked-file hit for the owner's first name (the string in `private/machine-rules.md`, not repeated here): inside the binary `tools/llama.cpp/b13435/llama-connect.exe` as an upstream third-party copyright notice ("Copyright (c) 2016 ... Creekmore" — a different person). Text files: 0 hits; git author/committer identity: only `MrBubba <mrbubba@localhost>`; `logs/phase2-vault-check.json` (22:52:53): `forbidden_name_hit_count` 0 (it scans text files, not binaries).
- **Why it is a NOTE, not a FAIL:** this is not the owner's identity and stripping a third-party copyright notice from a shipped binary would itself be wrong. Only the owner can decide whether the literal string rule concerns this upstream notice.
- **Fix:** none unless the owner decides otherwise; record the decision. Do not edit the upstream binary.

### N8. Optional code notes from rounds 2/3 still open
- **Where:** `Stop-Bubba.cmd:11-13` runs `python -B scripts\stop_bubba.py`, then `pause`, then `exit /b 0`, ignoring the stop script's error code (round 3 N2). `scripts/start_bubba.py:147,190` open `logs\bubba-*.stdout.log` with mode `"w"`, so a second start overwrites the first log (round 3 N3). `START.md:105` names the pattern correctly.
- **Fix:** optional: save the exit code, `pause`, `exit /b %code%` in `Stop-Bubba.cmd`; use `"a"` or dated names in `start_bubba.py` and state it in `START.md:105`. No docs blocker.

## 6. Licence set check (texts, hashes, completeness, honesty)

| Part | What is on disk | Check result (2026-12-21) |
| --- | --- | --- |
| Our own files | `LICENSE:1-21` MIT, "Copyright (c) 2026 MrBubba" | Real MIT text; matches README `:68`; no owner real name. |
| llama-swap v284 | `LICENSES/llama-swap-v284-LICENSE.md`; tool folder `tools/llama-swap/v284/LICENSE.md` | Copied; SHA-256 `59dd69286f9e933cb08e043b903f41cec7e4e66c1a9e502d3c9f7c2481b46cd2` matches the copy; MIT text, Copyright (c) 2024 Benson Wong; `NOTICE:31` names it. |
| llama.cpp b13435 | `LICENSES/llama.cpp-b13435-LICENSE`; `LICENSES/llama.cpp-b13435-LICENSE-LLVM-OpenMP` | Fetched upstream LICENSE SHA-256 `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d` (1078 bytes) matches the live upstream file at tag b13435; LLVM/OpenMP copy SHA-256 `fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4` matches the shipped `tools\llama.cpp\b13435\LICENSE-LLVM-OpenMP`; upstream release archive sizes/hashes in `START.md:29-30` match `logs/phase1-download.log` (archives themselves were not re-downloaded). |
| NVIDIA CUDA DLLs | `cublas64_13.dll`, `cublasLt64_13.dll`, `cudart64_13.dll` in `tools\llama.cpp\b13435\`; `LICENSES/NVIDIA-CUDA-EULA-NOTE.md` (note only) | No licence text ships; `NOTICE:33` and the note name the DLLs and give the EULA link (HTTP 200). Overclaim "redistributable" (W3); EULA terms not read here, as the note itself says. |
| Qwen3.5-4B / 0.8B / 2B | No licence text on disk (`MODEL-LICENCES.md:24-26` "No") | Cards `apache-2.0` (HF API 2026-12-21); `/blob/main/LICENSE` HTTP 200 for all three (Apache-2.0 text confirmed on 4B); texts/notices not stored (FAIL 1). |
| Qwen3-Embedding-0.6B / Qwen3-Reranker-0.6B | No licence text on disk (`MODEL-LICENCES.md:28-29` "No") | Cards `apache-2.0`; `/blob/main/LICENSE` HTTP 404; the Apache-2.0 text and copyright/attribution still must be added (FAIL 1). |
| Ornith-1.5-9B | No licence text on disk (`MODEL-LICENCES.md:27` "No") | Card says `license: mit`, `license_link` `.../Ornith-1.5-9B/blob/main/LICENSE` returns HTTP **404**; no MIT text/copyright available at the cited link; card states derivation from Qwen3.5 and Gemma 4, upstream obligations not verified (FAIL 1). |
| Comparison model (not shipped) | Gemma 3 4B, Gemma Terms of Use | Card numbers and terms link verified for the comparison table (`Benchmarks.md:24-30`); not shipped, so no licence text needed in the package. |
| `NOTICE` coverage | `NOTICE:15-20,30-33` | Names Qwen3.5 base/slot models, Ornith, Qwen embedding, Qwen reranker, llama.cpp, llama-swap, and the three NVIDIA DLLs; changes statement `:9-11`; no model copyright notices; GGUF download repos not named (W4). |
| Base-model licence missing stated? | `MODEL-LICENCES.md:5-11`; `START.md:133` | Yes for the base model; however `START.md:133` implies only the base model is missing, while all six texts are missing (FAIL 1). |
| Revenue cap | `README.md:69`; `MODEL-LICENCES.md:32-37`; `START.md:134` | Says none is set and the owner must decide before publishing; honest. No amount or terms invented. |

## 7. Package check: fresh clone and `START.md` read-only walkthrough

**Clone result (2026-12-21):** `git clone` of `the project root` to `C:\Users\<user>\AppData\Local\Temp\bubba-r4-clone` at HEAD `45f5489` succeeded; `.gitattributes:1` and Git LFS fetched all 33 DLLs (792 MB); the clone has 148 tool files (845,901,421 + 47,892,632 = 893,794,053 bytes), 333 tracked files, 42 vault notes, both download scripts, and all root documents. No model file was downloaded; no stack was started.

**What a fresh clone contains vs what is missing:**

- **Included and verified:** 148 tool files (incl. the two >100 MB DLLs: `cublasLt64_13.dll` 499,102,832 bytes and `ggml-cuda.dll` 218,644,480 bytes; `cublas64_13.dll` 55,212,656 and `cudart64_13.dll` 551,024 do not exceed 100 MB), `LICENSES\`, website 4 files (94,022 bytes), scripts, configs, docs, all 42 vault notes, download scripts. `START.md:38`'s "two CUDA DLLs over 100 MB" is correct.
- **Missing by design and stated:** model files (8 `.gguf`, 12,707,151,680 bytes), `BaseResearch/`, `backups/`, `logs/`, `tmp/`, `private/`, old archive (`README.md:24`, `START.md:18-21`).
- **Missing but created or supplied:** `models/` is created by the download script (the dry-run created it in the clone); `logs/` is created by `scripts/start_bubba.py:26`; `memory/`, `jspace/`, `graph/`, `data/`, `website/data/` are created by the services (`memory_service.py:265-266`, `jspace_service.py:157`, `graph_service.py:289,292`, `website_service.py:272`); `config` history folders are created by `scripts/phase3_slot_config.py:598`. None of these need to ship.
- **Missing and blocking:** upstream model licence texts and notices (FAIL 1); the clone root does not point to itself and the generated config is not rebuilt by the launcher (FAIL 3); a PC without Git LFS gets pointer files for the 33 DLLs unless the reader installs Git LFS or uses the release links (W7). No missing runtime file was found.

**Download scripts (file list exact match):**

- `START.md:64-75` table = `download-bubba.sh` file list = `download-bubba.cmd` file list = the 8 files in `models\`: 3,032,091,584; 436,417,984; 532,517,120; 1,280,835,840; 5,780,090,816; 639,150,592; 639,153,184; 366,894,560 bytes; total **12,707,151,680** (matches `logs/phase1-models-sha256.txt` 6 lines + `logs/phase2-extra-models-sha256.txt` 2 lines and the models folder).
- URL repositories in both scripts match `START.md:78-83`; all 8 Hugging Face file URLs returned HTTP 200 on 2026-12-21 (HEAD checks).
- `bash download-bubba.sh --dry-run` in the clone: exit 0, 8 PENDING, total 12,707,151,680; full-path `download-bubba.cmd --dry-run` in the clone: exit 0, 8 PENDING, total 12,707,151,680, `RESULT: PASS`. (Earlier command attempts failed only because this Git Bash shell's `cmd.exe` did not resolve a bare script name from the current directory; the full-path dry-run passed and no file was downloaded. `logs/phase9-download-test.txt` records the real-folder test: both real dry-runs PASS, no server requests.)
- **Source error:** `START.md:42` names `logs/phase1-models.txt`, which lists 6 files, not 8 (W2). The hash sources at `:75` are correct.

**Step-by-step against `START.md` reading only:**

1. **§1 requirements (`:5-14`):** Python 3.11+ and Windows requirements are complete; Python 3.15.2 present. GPU/driver/RAM/disk values cannot be checked from a stranger PC and lack a dated source log (W6). No download link for Python or the NVIDIA driver is given; familiar to most readers but the guide is for a zero-knowledge reader (optional addition).
2. **§2 not included (`:16-21`):** correct and complete.
3. **§3 tools (`:23-38`):** clone includes all tools here because Git LFS is installed; `START.md` does not say to install Git LFS (W7). Tool versions and archive hashes match `logs/phase1-download.log`; licence files verified above. The "two CUDA DLLs over 100 MB" claim is correct.
4. **§4 models (`:40-85`):** both download scripts work in dry-run and have the exact 8-file list; `logs/` hash sources are not in the clone (W1), but START itself prints all 8 SHA-256 values at `:66-73`, so the reader can verify without logs. Real 12.7 GB download was not run here (not allowed/too large); the real-folder test log is PASS.
5. **§5 root (`:87-91`):** correct explanation of root; **but** a reader who edits `config/paths.json` here and then goes to §6 will not have rebuilt `config/llama-swap.yaml`; the regenerate command appears only at §8 `:119-127` (FAIL 3).
6. **§6 first run (`:93-105`):** cannot be done in the clone as-is on another PC without the FAIL 3 fix; on this PC the clone would read `the project root` paths (observed `bubba_paths.py root` → `the project root`). No models are in the clone; the download step must come first. Service order matches code.
7. **§7 check it works (`:107-117`):** not executed (no models, no stack start allowed). Text matches code/logs (ports, `/health` `{"status":"ok"}`, memory save/search schema, Stop port list 8080/8084/8087/8088/8089). Fresh-start proof not recorded (N6).
8. **§8 change a setting (`:119-127`):** generator command correct and uses `llama-swap.exe -validate` before replacing (`:127`); needs to be moved earlier for first-run root changes.
9. **§9 licence/revenue cap (`:129-134`):** sentence present; says only the base licence file is missing whereas all six upstream texts are missing (FAIL 1, W3, W4).

**Verdict for the package:** tools and scripts clone correctly; the download scripts are exact; the package is not yet stranger-ready because of FAIL 1, FAIL 3 and W7, plus the source gaps W1/W2/W6.

## 8. Vault check

- **Counts (independent check, 2026-12-21):** 42 notes; 0 unresolved WikiLinks after ignoring inline-code examples; 0 orphans; all 42 notes present in `Index.md`; root of `vault\` has only `Start Here.md` and `Index.md`; all other notes are in numbered folders `00`–`90`; 40 notes are in subfolders (plus the 2 root notes). Matches `logs/phase2-vault-check.json` (started 2026-12-20 22:52:53): pass true 7/7, `vault_notes: 42`, `unresolved_wikilinks: []`, `log_refs_checked: 572`, `missing_logs: []`, `public_files_scanned: 195`, `forbidden_name_hit_count: 0`, `c_ban_hit_count: 0`.
- **Timestamp note:** the vault-check JSON was rewritten several times during this audit by parallel runs (files were added by the parallel code/tests audits); values above are from the 22:52:53 run. The check scans 195 public files and skips `private/`, `BaseResearch/`, backups, logs, tmp, models, tools, runtime data.
- **Words List links:** 40 of 42 notes link `[[Words List]]`; the two exceptions are `Words List.md` itself and `Vault Rules - HARD.md` (which carries its own plain-words table). This closes round 2/3 W1/W2.
- **Benchmark and phase claims:** spot-checked against logs:
  - Scoreboard: `logs/phase2-benchmarks.txt` 3-run means 74.729 / 57.898 / 32.18 / 19.951 / 24.219 tok/s → `README.md:44-48` 74.73 / 57.90 / 32.18 / 19.95 / 24.22, source/date at `README.md:40`.
  - Phase 4 Ornith rows 51.438 / 43.312 / 26.737 / 18.105 (plain 4k/32k/128k/256k) and 61.729 / 51.558 / 29.932 (MTP 4k/32k/128k) match `logs/phase4-ornith-bench.txt` and `Start Here.md`/`Benchmarks.md`; 256k MTP not run.
  - Phase 6 matrix summary: variants 4, runs 12, passes 12, all_pass true (`logs/phase6-matrix.json`); Phase 8 plan checks 19/19 pass true (`logs/phase8-plan.json`); Phase 9 memory-long 261k summary pass true, `prompt_tokens_usage 261087`, wall 251.581 s, tok/s 20.719, budget peak_gpu 10118 MiB / ram 10.77 GB (`logs/phase9-mem-long261k.json`); J-Space matrix 11/12 then fix2 12/12 (`phase9-jspace-matrix*.json`); Part 3 website 25/25 pass true (`phase9-part3-website.json`); Part 3 modes summary all_pass false (Mode B peak 11356 MiB vs 11250 mark; 106 over; A/C/D pass) as recorded in `Benchmarks.md`/Start Here; memory recall 18/18 top-1 (`phase9-mem-recall.json` summary).
  - Comparison table `Benchmarks.md:18-36` matches README chart `:52-63`; Qwen/Gemma card numbers rechecked live 2026-12-21; unmeasured rows say "not measured".
  - Not all Phase 1–9 rows were recomputed individually in this pass; the headline rows and every count cited in the round-3/4 check tables were matched to logs, and the rest are dated rows in `Benchmarks.md` with sources.
- **Known doc/log mismatch:** `Trainer Website.md:163` wrong script path and 33/33 count (W5). `Benchmarks.md:3` header now correct (Phase 9 complete; five sections; Part 3 at `:930`). `Start Here.md:3` and `Fresh Project - Stack.md:4` remain stale (FAIL 4).

## 9. Git history and identity check

- `git log --all --format='%an <%ae> %cn <%ce>' | sort -u` → only `MrBubba <mrbubba@localhost>` (HEAD `45f5489`, 2026-12-20, "Record the code fix pass commit in the Phase 9 log").
- `git remote -v` → empty (nothing pushed); `git status --short --branch` at audit start → clean `## main`; during audit two parallel round-4 audit files appeared untracked; this audit adds only `GamePlan/12-swarm-round4-c-docs.md` (third untracked file).
- Tracked files: 333 total; 148 in `tools\`; 33 LFS DLLs; 42 vault `.md` files (40 in subfolders + `Start Here.md` + `Index.md`); `.gitignore` and `.gitattributes` tracked; `.gitignore:6` `/logs/`; `vault/80 Work on the project/Logs/` notes are not ignored.
- Owner's real first name: 0 hits in git identities, commit messages, and tracked text files (the check string is in `private/machine-rules.md`, not repeated). One binary hit in `tools/llama.cpp/b13435/llama-connect.exe` is an upstream third-party copyright notice (different person; N7); the owner must decide whether that literal string is acceptable.
- No old archive files or remote URLs are tracked; `.gitignore:19` `*.rar`, `:2` `private/`, `:3` `BaseResearch/`.

## 10. Next docs pass: numbered jobs, file by file

1. **`LICENSES/` + `NOTICE` + `MODEL-LICENCES.md` + `LICENSES/README.md`:** add the six upstream licence texts and copyright/notice lines (Qwen3.5 Apache-2.0 from the verified 200 link; embedding/reranker Apache-2.0 + attribution; Ornith MIT text/copyright from publisher because the card link is 404, and verify its Qwen/Gemma obligations); name the six GGUF download repos and state "used as downloaded, quantized by their publishers, not modified by us"; soften the NVIDIA "redistributable" claim in the note, `NOTICE:33` and `LICENSES/README.md:16`; update disk columns/counts.
2. **`README.md`:** fix line 21 to require setting root + rebuilding config once before first start; line 23 LFS wording (33 DLLs, all 148 tracked) and Git LFS prerequisite; line 8 quantized-GGUF wording; keep at 70 lines (trim if needed); add public source reference for the scoreboard if logs stay excluded.
3. **`START.md`:** move/add the root → `python -B scripts/phase3_slot_config.py` → Start step before §6; add Git LFS install/fallback line in §3; fix `:42` source (8 files = phase1 + phase2-extra); point benchmark/hash sources to public vault evidence or copy needed logs; add `[[Words List]]` link; cite source/date for 621.40/CUDA 13.5/32 GB test-PC numbers.
4. **`vault/Start Here.md`:** fix line 3 bold status to "Phase 9 complete: Parts 1, 2A, 2B and 3 complete (2026-12-20)"; keep reader note `:7`; optionally cite public data-source note.
5. **`vault/00 Start here/Fresh Project - Stack.md`:** fix line 4 bold status (same); neutralise line 57 old-archive rule; keep line 23 (already correct).
6. **`vault/60 Website/Trainer Website.md`:** fix line 163 to `scripts/phase8_logic_check.py` and say 33/33 was fix pass 1, current log 34/34 (2026-12-21).
7. **`GamePlan/00-END-GOAL.md`:** change line 71 B2 to the `config/paths.json` J-Space folder; consider neutralising line 5 `VaultTeaching.md`; tick F2/F3 only after licence texts and a real 6-step proof exist.
8. **Private-rule cleanup in the vault:** neutralise `Decision - New Build Only.md:13`, `Logs/Phase 0 - Log.md:9,18,26,28,34`, `Fresh Project - Stack.md:57`, plus repeated lines in `Logs/Phase 1 - Log.md:12,63`, `Logs/Phase 2 - Log.md:94`, `Logs/Phase 3 - Log.md:128`, `Logs/Phase 9 - Log.md:29`; keep neutral history and keep the rules in `private/machine-rules.md` only.
9. **`vault/90 Reference/Terms/Words List.md`:** add Git LFS row; optional move Mode budget measurement rows `:12-13` to `Benchmarks.md`; add source terminology for the quantized GGUF files if useful.
10. **`vault/70 Tests and benchmarks/Benchmarks.md`:** add/keep a public source block for README scoreboard numbers (so a clone does not need `logs/`); add test-PC record source/date for hardware claims if the owner wants them public; keep comparison table and unmeasured labels.
11. **`GamePlan/README.md`:** extend the swarm-audit table row to include `12-swarm-round4-*.md` (a-code, b-tests, c-docs) and update loop state for the next pass; trim elsewhere to stay ≤70 lines (currently 70).
12. **Historical/optional tidy:** add closure pointers for historical "What Phase 9 still needs" lists and `Phase 1 - Log.md:76`; optional code notes `Stop-Bubba.cmd:11-13` exit code and `scripts/start_bubba.py:147,190` log append mode (document if changed); record the fix pass in `Phase 9 - Log.md` (new dated section), rerun `python -B scripts/phase2_vault_check.py`, re-check WikiLinks/orphans and all counts.
13. **Fresh-start proof:** after the root/generator fix and licence cleanup, run the 6 `START.md` steps on a clean clone with the 8 real model files, save the proof log (e.g. `logs/phase10-fresh-start.txt` or public vault note), then tick END GOAL F3.

## 11. What only the owner can decide

- **Revenue cap:** amount and exact terms (none exists today; `README.md:69`, `MODEL-LICENCES.md:32-37`).
- **Model licence compliance:** approve and supply/authorize the upstream licence texts and copyright notices, especially the Ornith MIT text whose card licence link is 404 and its Qwen3.5/Gemma 4 upstream obligations; confirm the Qwen embedding/reranker attribution wording; decide whether to publish model texts under `LICENSES/models/` or inline in `MODEL-LICENCES.md`.
- **NVIDIA CUDA DLLs:** confirm the redistribution wording against the EULA and decide whether to keep the three DLLs in the public package or make readers download the CUDA runtime themselves.
- **Third-party binary string:** decide whether the upstream copyright notice in `llama-connect.exe` (contains the owner's first name as another person's name) is acceptable under the literal public-file rule; do not strip it.
- **Publish targets/handles:** confirm the GitHub/Hugging Face destinations and whether the rebuilt history is published as-is; nothing is pushed today.
- **Fresh-start proof:** run the 6-step check on a clean PC/folder with models and approve the proof note before F3 is ticked.
- **Optional items:** approve the `Stop-Bubba.cmd` exit-code change, launcher log append mode, historical closure pointers, and whether to move the two Words List measurement rows to `Benchmarks.md`.

---

**Counts: FAIL 4, WARN 7, NOTE 8.**
**File written: `GamePlan\12-swarm-round4-c-docs.md`.**
