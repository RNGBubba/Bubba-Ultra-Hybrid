# 16 - Swarm audit round 6, part C: Docs, vault, package and publishing

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Date: 2026-12-21. Read-only audit of the project folder. New files written: this file only. No commit, no push, no GPU work, no model load, no stack start, no port opened.

Git at start: branch `main`, HEAD `7574919` ("Apply post-audit fixes for fix pass 5", 2026-12-21 11:17:29), earlier commits `19dece1` and `ec72a66`, no remote, no upstream, nothing pushed. Untracked at start: `GamePlan/16-swarm-round6-a-code.md` (11:35, round-6 code audit, 26,965 B). While this audit ran, the tests audit wrote `GamePlan/16-swarm-round6-b-tests.md` (11:44, 27,803 B) and ran the vault check at 11:44:19. At the end: three round-6 reports are untracked (code, tests, this docs report); no tracked file changed.

Inputs: `GamePlan/README.md`, `01-gameplan.md`, `14-swarm-round5-c-docs.md`, `15-fix-pass5.md`, `13-fix-pass4-b-docs.md`, `16-swarm-round6-a-code.md`, `README.md`, `START.md`, `NOTICE`, `MODEL-LICENCES.md`, `LICENSE`, `LICENSES/README.md`, `LICENSES/models/README.md`, `LICENSES/NVIDIA-CUDA-EULA-NOTE.md`, `config/llama-swap.yaml`, `config/paths.json`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `scripts/start_bubba.py`, `scripts/stop_bubba.py`, `scripts/phase3_slot_config.py`, `scripts/phase2_vault_check.py`, `scripts/backup.py`, `website/index.html`, `website/app.js`, `GamePlan/00-END-GOAL.md`, the 42 vault notes (targeted reads of the long notes), current logs, and git state.

## Verdict

**NOT CLEAN: FAIL 2 / WARN 3 / NOTE 4 (new findings).**

- Carried round-5 docs items: FAIL 1, WARN 1, WARN 2 and NOTE 1 to NOTE 3 are CLOSED; WARN 3 is PARTLY (its missed lines are FAIL 1 and NOTE 1 here); NOTE 4 is PARTLY (the section 21 table in `Phase 9 - Log.md:1091-1099` has no later-rerun note); NOTE 5 is OPEN (left optional by fix pass 5).
- Carried earlier docs items: round-4 W6 is PARTLY; N4, N5, N6, N7 and N8 stay OPEN; round-4 code N10 (docs side) is PARTLY (NOTE 3 here).
- Real progress since round 5: every current test count now matches the logs on disk; the owner backup-rule wording and stale path wording are gone from public notes; the NVIDIA "redistributable" overclaim is gone and the line is corrected; `.gitignore` keeps `LICENSES/models/`; the two licence wording nits and the phase-helper drive letters are fixed; four historical sections now carry later-rerun notes.
- The two FAILs are stale status text in the vault (`Start Here.md:3`, `Phase 9 - Tests and Benchmarks.md:26`). The three WARNs are a stale "still open / not yet" graph list, the README install order (generator before model download), and the website size and "latest" numbers not updated after fix pass 5. No ownership, path or licence-overclaim failure was found.

## 1. Closure table

| Item | Status | Evidence and what is left |
| --- | --- | --- |
| Round-5 FAIL 1: current test counts in public notes | **CLOSED** | `vault/Start Here.md:53-55`; `vault/Index.md:23,103,106`; `vault/30 Memory/Memory Overview.md:106` (63/63); `vault/50 Graph/Graph and Graph RAG.md:85` (79/79); `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:30-37,45-53,62,64,66`. Logs on disk (2026-12-21, starts 11:28:24 to 11:37:08): guard 39/39, graph 16/16, memory 63/63, config 79/79, paths web 40/40, stop ownership 25/25, logic 20/20, smoke 34/34, vault check 7/7. All counts match. |
| Round-5 WARN 1: owner backup-rule wording and stale path wording | **CLOSED** | No "400 GB" or "rotating" text in the vault (grep; only `scripts/backup.py:35,113` and dated audit and fix reports quote the cap). `Decision - Paths and Setup.md:9` gives root `"."` and the rebuild rule; `:33` says the owner's rule is in `private/machine-rules.md` and the script stops before its size limit; `Start Here.md:54` says backups follow `scripts/backup.py`; `Phase 9 - Log.md:805,1169,1214` say only that the size limit is enforced in `scripts/backup.py`; `vault/80 Work on the project/Logs/Vault Organization Log - 2026-12-18.md:37` no longer names the old archive or `BaseResearch/`. |
| Round-5 WARN 2: NVIDIA "redistributable" line | **CLOSED** | `vault/80 Work on the project/Logs/Phase 9 - Log.md:890` now says the EULA governs use and redistribution, that its terms were not verified line by line, and that the earlier "redistributable" wording was removed. `git grep -i redistributable` finds only dated audit and fix reports and that correction line. `NOTICE:40`, `LICENSES/README.md:31`, `LICENSES/NVIDIA-CUDA-EULA-NOTE.md:6`, `START.md:145` and `MODEL-LICENCES.md:50` make no "redistributable" claim. |
| Round-5 WARN 3: stale pass summaries and GamePlan row | **PARTLY** | Fixed at `Start Here.md:26,55`, `Index.md:23,103,106` (the old `Index.md:14` text is gone; that line is now the Phase 0 log link) and `GamePlan/README.md:21,70` (the row now names `13-fix-pass4-a-code-tests.md`; the loop-log row says fix passes 1 to 5). Missed `Start Here.md:3` ("fix passes 1, 2 and 3 done 2026-12-21"): new FAIL 1. `GamePlan/README.md:21` does not name the round-6 reports: new NOTE 1. |
| Round-5 NOTE 1: `.gitignore` `models/` also ignored `LICENSES/models/` | **CLOSED** | `.gitignore:4` is `/models/`. `git check-ignore -v --no-index LICENSES/models/README.md` prints nothing; `git check-ignore -v --no-index models/x.gguf` prints `.gitignore:4:/models/`. `LICENSES` has 12 tracked files, 7 of them under `models/`. |
| Round-5 NOTE 2: two licence wording nits | **CLOSED** | `NOTICE:10` says the repositories are named in the `GGUF download repo` column; `README.md:8` says "used as downloaded; the publishing repository is named in NOTICE". `README.md` stays at 70 lines with six sections (lines 7, 14, 20, 26, 31, 39). |
| Round-5 NOTE 3: old phase helper drive letters | **CLOSED** | `scripts/phase4_clean_stop.py:62-64` builds the drive list from `c.ROOT.anchor` and `c.MODELS.anchor`; no fixed drive-letter literal is left there. |
| Round-5 NOTE 4: historical tables point to logs whose counts changed | **PARTLY** (optional residue) | Notes added at `Phase 9 - Log.md:812,914,1202` and `Decision - Paths and Setup.md:83`; the Decision test rows give current counts first (for example `:30,47`: 63/63, with 52/52 at fix pass 2). **Residue:** the section 21 cleanup-pass table (`Phase 9 - Log.md:1091-1099`) has no later-rerun note; it lists memory 52/52, config 61/61, paths web 30/30 and stop ownership 16/16 against logs that now hold 63/63, 79/79, 40/40 and 25/25. Smallest fix: add after line 1099: "Logs later rerun by fix pass 4A and fix pass 5; current counts are in sections 23 and 24." |
| Round-5 NOTE 5: old `...` paths in older notes | **OPEN** (left optional) | Still in older notes (for example `Start Here.md:3`, `vault/00 Start here/Fresh Project - Stack.md:19,33`, `vault/20 Server and engine/Server and Ports.md:31-41`). Reader notes at `Start Here.md:7` and `Index.md:5` explain them. The fix pass 5 report says they were left optional. |
| Round-4 W6: test-PC numbers need a source and date | **PARTLY** | `START.md:9-12` and `vault/70 Tests and benchmarks/Benchmarks.md:19-23` date the Windows, Python, GPU, driver and RAM numbers. NVIDIA-SMI 621.40 and CUDA driver 13.5 come from `Phase 9 - Log.md` section 15 only, marked TODO (owner) for a raw `nvidia-smi` line at `START.md:11` and `Benchmarks.md:23`. |
| Round-4 N4: Words List measurement rows | **OPEN** (optional) | `vault/90 Reference/Terms/Words List.md:12-13` still holds the two Mode budget rows (Phase 7 and Phase 9 Part 3). |
| Round-4 N5: historical closure pointers | **OPEN** (optional) | No closure pointer added to `vault/80 Work on the project/Logs/Phase 1 - Log.md:76` (still says the GamePlan README says "Awaiting audit 4", while the README now says audit 4 CLEAN) or to the old needs lists. |
| Round-4 N6: 6-step fresh-start proof | **OPEN** | No fresh-start proof log exists in `logs/`; the F3 box is `[ ]` at `GamePlan/00-END-GOAL.md:127`. Not run in this audit (no GPU, no model load, no stack start). |
| Round-4 N7: upstream `llama-connect.exe` copyright string | **OPEN** (owner) | One tracked binary hit: `tools/llama.cpp/b13435/llama-connect.exe` (the upstream notice, another person's name that matches the owner's first name). 0 hits in tracked text files, vault notes, commit messages and git identities; the vault check reports 0 forbidden-name hits. The binary was not edited. |
| Round-4 N8: optional code notes | **OPEN** (optional, code) | `Stop-Bubba.cmd:10-12` still runs `pause` then `exit /b 0` (round-6 code audit NOTE N1, lines 90-95 of that report); `scripts/start_bubba.py:184,231` still open the launcher logs with mode `"w"` (round-4 docs N8 only). Not edited here. |
| Round-4 code N10: manual start command (docs side) | **PARTLY** | `vault/20 Server and engine/Server and Ports.md:41` still starts `llama-swap.exe` with absolute `...` paths and no stdout redirect. `START.md:106` and the generated config header (`config/llama-swap.yaml:23-24`) say to start through `Start-Bubba.cmd` and `start_bubba.py`, which redirect logs to `logs/bubba-llama-swap.stdout.log`. New NOTE 3. |

## 2. Findings

### FAIL 1 - `vault/Start Here.md:3` still gives the old pass list

- **Where:** `vault/Start Here.md:3`, in the status paragraph: "fix passes 1, 2 and 3 done 2026-12-21".
- **Contradicts:** the same note at `:26` ("fix passes 1, 2, 3A, 3B, 4A, 4B and 5 done 2026-12-21") and `:55` ("fix passes 1 to 5 done (2026-12-21)"); `vault/Index.md:23,103,106`; `GamePlan/README.md:70`; `vault/80 Work on the project/Logs/Phase 9 - Log.md:3`.
- **Why it matters:** the opening status line of the main vault note tells a reader that only three fix passes are done. Fix pass 5 said the pass lists were updated, and work item 4 asks for no pass list that misses 4A, 4B or 5. This line was missed.
- **Smallest real fix:** in `Start Here.md:3` replace "fix passes 1, 2 and 3 done 2026-12-21" with "fix passes 1, 2, 3A, 3B, 4A, 4B and 5 done 2026-12-21".

### FAIL 2 - Phase 9 Tests note still says "Part 3 remains"

- **Where:** `vault/80 Work on the project/Phases/Phase 9 - Tests and Benchmarks.md:26`, last sentence of the Part 1 results paragraph: "Part 3 remains (Modes A–D budgets on a quiet desktop, website live tests, audit, final doc pass)."
- **Contradicts:** `:11` ("Parts 1, 2A, 2B and 3 complete (2026-12-20)"), `:22` ("Part 3 (done 2026-12-20)"), `:39` ("Done in Part 3 (this list is kept as history)"), `Phase 9 - Log.md:3`, and `Phase 9 - Log.md` section 12 (Part 3 results).
- **Why it matters:** a public phase note says Part 3 still remains when it is complete and recorded. Work item 4 asks for no stale "Part 3 ..." line, and the earlier fix report said this check was clean.
- **Smallest real fix:** replace the sentence with "Part 3 is complete (2026-12-20): Modes A–D budgets, website live tests, audit and final doc pass; see section 12 of the Phase 9 log." (or delete it).

### WARN 1 - "Still open / Not yet" lists still name graph work that is done

- **Where:**
  - `vault/80 Work on the project/Phases/Phase 9 - Tests and Benchmarks.md:39`: "**Still open:** real phones/other browsers; optional graph extras: model-driven add/link calls, graph tool chats in B/C/D, larger scale, update/delete, semantic Graph RAG."
  - `vault/70 Tests and benchmarks/Benchmarks.md:1042` (under "Not measured yet"): "Not yet: model-driven graph add/link calls; graph tool chats in Modes B/C/D; larger graph scale; note update/delete; semantic Graph RAG."
- **Why it matters:** `vault/50 Graph/Graph and Graph RAG.md:169` records that graph tool chats in Modes B/C/D (Part 2B 9/9; website Part 3 6/6) and the note/link update and delete tools (16/16, 2026-12-21) are done. The two lists still show that finished work as open.
- **Smallest real fix:** (a) In `Phase 9 - Tests and Benchmarks.md:39`, remove "graph tool chats in B/C/D" and "update/delete" from "optional graph extras"; keep "real phones/other browsers" and the separate "Open decisions: long-context 50 tok/s floor and 4B MTP trade-off." (b) In `Benchmarks.md:1042`, change "Not yet: model-driven graph add/link calls; graph tool chats in Modes B/C/D; larger graph scale; note update/delete; semantic Graph RAG." to "Not yet: model-driven graph add/link calls; larger graph scale; semantic Graph RAG." and add "Done since Part 2B: graph tool chats in B/C/D (9/9; website 6/6) and note/link update and delete (16/16, 2026-12-21); see `Graph and Graph RAG.md:169`."

### WARN 2 - README install order runs the generator before the model download

- **Where:** `README.md:21` comes before `README.md:22`. Bullet 1 says copy or clone, set root in `config/paths.json`, and run `python -B scripts/phase3_slot_config.py` once before the first start. Bullet 2 says download the 8 model files into `models`.
- **Evidence:** `scripts/phase3_slot_config.py:128-130` exits with "slot model file does not exist" when the slot GGUF is missing; it also checks the MTP head (`:138-140`), the Ornith model (`:161-163`), the memory pair (`:217-219`) and the drafter slot config points at `models/Qwen3.5-0.8B-Q4_K_M.gguf` (`config/drafter.json:17`). A fresh clone has no model files (`git ls-files models` = 0). `START.md` has the right order: models in section 4 (`:43-88`), the one-time generator in section 5 (`:90-104`), first run in section 6 (`:106`).
- **Why it matters:** a stranger who follows README's Install bullets in order hits a generator error before the download step. `START.md` is correct, but README is the first page.
- **Smallest real fix:** swap `README.md:21` and `README.md:22` so the model download comes first, or add "after the model download" to bullet 21. Keep 70 lines and six sections.

### WARN 3 - Current website size, "latest" check numbers and hash list are stale after fix pass 5

- **Where (current claims that give 94,022 as the latest total):**
  - `vault/60 Website/Trainer Website.md:32`: "Total site files: 4 files, **94,022 bytes** after fix pass 1 (index 16,696 + CSS 40,164 + JS 36,657 + favicon 505 B)".
  - `vault/60 Website/Trainer Website.md:3`: "Latest offline checks on the exact final files: logic 20/20 at 15:00:39, smoke 31/31 at 15:00:39–15:00:51 ...".
  - `vault/60 Website/Trainer Website.md:14`: "Each tab has its own URL hash (`#overview` default, `#chat`, `#models`, `#services`, `#graph`)".
  - `vault/00 Start here/Fresh Project - Stack.md:19,33`: "(4 files, 94,022 bytes after fix pass 1, 2026-12-21; ...)" with no later total.
  - `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:52`: "six-tab site, 4 files / 94,022 bytes".
  - `vault/80 Work on the project/Phases/Phase 8 - Website.md:23`: the current log is described as "the 34/34 PASS run of 2026-12-21 on six tabs, 4 files / 94,022 bytes"; `:50`: "Offline smoke (current files, 2026-12-21; six-tab site) PASS 34/34, run 2026-12-20 21:40:11–21:40:31 ... 4 files / 94,022 bytes".
  - `vault/Index.md:102`: the Phase 8 row has the fix pass 1 record ("six tabs ... and 4 files / 94,022 bytes ...") and no later total.
- **Dated pass-1 records to keep at 94,022:** `vault/60 Website/Trainer Website.md:161` ("Fix pass 1 (2026-12-21) ... Current site after this pass ... 4 files / **94,022 bytes**") and the "**Fix pass 1 (2026-12-21):**" part of `vault/Index.md:102`. They describe the pass-1 state and are correct as history.
- **Evidence:** the current website is 4 files / **94,830 bytes**: `website/index.html` 16,710 + `website/styles.css` 40,164 + `website/app.js` 37,451 + `website/favicon.svg` 505. The current `logs/phase8-smoke.json` (run 2026-12-21 11:29:04 to 11:29:24) lists the same four sizes and passes. The fix pass 5 backup line (`Phase 9 - Log.md:1214`) records 94,601 B before the fix pass 5 edits to `website/index.html` and `website/app.js`; the current size is 94,830 B. The current smoke log is 34/34, which `Trainer Website.md:115,123` already note. The site has six tabs: `website/index.html:36` has the Folders tab and `href="#folders"`, `website/app.js:34` has `TABS = ['overview', 'chat', 'models', 'services', 'graph', 'folders']`, and the shared tab-hash code handles `#folders`: `tabFromHash` at `website/app.js:141-144` (`TABS.includes(raw)`), `selectTab` at `:146-148`, and the `popstate` and `hashchange` listeners at `:238-240`.
- **Why it matters:** work item 3 asks every file size and tab number quoted in a note to match the real file or log. A reader sees 94,022 bytes as the total and a 31/31 "latest" run that is the tabs-pass history, and the hash list misses the sixth tab.
- **Smallest real fix:** add the current total (4 files / 94,830 bytes; index 16,710 + CSS 40,164 + JS 37,451 + favicon 505; source `logs/phase8-smoke.json`) to the current claims: `Trainer Website.md:32`, `Fresh Project - Stack.md:19,33` (append "94,830 after fix pass 5"), `Decision - Paths and Setup.md:52`, and `Phase 8 - Website.md:23,50` (also set the run time to 2026-12-21 11:29:04 to 11:29:24). Leave `Trainer Website.md:161` and the fix pass 1 part of `Index.md:102` at 94,022, and add a "Fix pass 5 (2026-12-21)" record with 94,830 in `Trainer Website.md` and in the Phase 8 row of `Index.md:102`. Change `Trainer Website.md:3` to "Tabs-pass offline checks (2026-12-18, history): ... smoke 31/31 ...; current log 34/34 (2026-12-21)". Add `#folders` to the hash list at `:14`.

### NOTE 1 - `GamePlan/README.md:21` row stops at round 5

- **Where:** `GamePlan/README.md:21`. The row names the round-4 and round-5 reports, the two fix pass 4 reports and `15-fix-pass5.md`. `GamePlan/16-swarm-round6-a-code.md`, `GamePlan/16-swarm-round6-b-tests.md` and this report exist on disk (all untracked) and are not named.
- **Why it matters:** work item 4 asks that the rows are current. Round 6 is still open (fix pass 6 is next), so this is a follow-up note, not a stale status line.
- **Smallest real fix:** in fix pass 6, add `16-swarm-round6-*.md` and a `16-fix-pass6.md` row (or a combined row) and keep the file at 70 lines.

### NOTE 2 - Memory Overview history parenthetical names fix pass 1 for 52/52

- **Where:** `vault/30 Memory/Memory Overview.md:106`: "PASS 63/63, 2026-12-21 (60/60 at fix pass 4A, 52/52 at fix pass 1)".
- **Evidence:** `Decision - Paths and Setup.md:47` says "63/63, 2026-12-21; 60/60 at fix pass 4A, 52/52 at fix pass 2". `Phase 9 - Log.md:814` (section 15, fix pass 2) records `phase9_memory_tools_test.py` PASS 52/52; the later doc-sync table at `:923` (section 19) lists memory tools 52/52, was 32. The current count 63/63 is right.
- **Why it matters:** two notes name different fix passes for the same count.
- **Smallest real fix:** change "52/52 at fix pass 1" to "52/52 at fix pass 2".

### NOTE 3 - Old manual start commands in `Server and Ports` (round-4 N10 PARTLY)

- **Where:** `vault/20 Server and engine/Server and Ports.md:41`: `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -listen 127.0.0.1:8080`. The J-Space, graph, website and generator commands below it (`:50,56,62,68`) also use absolute `...` paths.
- **Why it matters:** the commands fail on a copy in another folder and skip the launcher log redirect (`config/llama-swap.yaml:23-24`, `START.md:106,118`). The round-6 code audit marks N10 PARTLY because this line is still here. The reader note at `Start Here.md:7` explains old E: paths, and the Start/Stop path itself is clean, so this is a vault-note polish item.
- **Smallest real fix:** replace the start block with "Start the stack with `Start-Bubba.cmd` (see START.md); launcher logs go to `logs\bubba-*.stdout.log`", or mark the block as the Phase 1 author-machine history and point to START.md.

### NOTE 4 - README "see START.md step 5" is ambiguous

- **Where:** `README.md:36`: "(see `START.md` step 5)". The memory recall check is `START.md:120-130` (section 7 "Check it works", step 5 at line 126). `START.md:90` is section 5 "Folders and the project root".
- **Why it matters:** a reader can open section 5 and find no memory check.
- **Smallest real fix:** change it to "(see `START.md` section 7, step 5)".

## 3. Checks that passed

**Package a stranger gets**

- `README.md`: 70 lines, six sections at lines 7, 14, 20, 26, 31, 39, no deep detail. Order issue in WARN 2; wording note in NOTE 4.
- `START.md`: 147 lines, 9 sections. Fresh-clone order is correct: sections 2 and 3 (not-included list, tool programs), section 4 model files (lines 43-88), section 5 folders and the project root with the one-time generator (lines 90-104), section 6 first run (line 106), section 7 checks (line 120), section 8 settings rebuild (line 132), section 9 licence and revenue cap (line 142).
- Models: 8 GGUF files in `models/`, 12,707,151,680 bytes; `git ls-files models` = 0. `download-bubba.cmd` (399 lines) and `download-bubba.sh` (332 lines) each list the same 8 files with sizes that match the disk; `START.md:43-88` lists the same 8 files. SHA-256 values on disk were not recomputed in this audit; they are printed in `START.md` and both scripts.
- Licences: `LICENSES/` = 12 tracked files: `LICENSES/README.md`, `NVIDIA-CUDA-EULA-NOTE.md`, `llama-swap-v284-LICENSE.md`, `llama.cpp-b13435-LICENSE`, `llama.cpp-b13435-LICENSE-LLVM-OpenMP`, `models/README.md` and the six model texts. Root `LICENSE` is MIT for the project (Copyright 2026 MrBubba).
- Six model texts match `LICENSES/models/README.md`: Qwen3.5-4B, 0.8B and 2B (`bbedc3fd...`), Ornith-1.5-9B (`ba0b4cc4...`), Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B (`832dd9e0...`). Copyright lines match NOTICE: `Copyright 2026 Alibaba Cloud` (three Qwen3.5 texts), `Copyright (c) 2026 deepreinforce.ai` (Ornith), `Copyright 2024 Alibaba Cloud` (embed and rerank). Repos, URLs, fetch date 2026-12-21 and SHA-256 values are in `LICENSES/models/README.md`, `NOTICE` and `MODEL-LICENCES.md`.
- `NOTICE` and `MODEL-LICENCES.md`: no "redistributable" overclaim; EULA language is cautious and marks the open TODOs; the revenue-cap section says none is set (`MODEL-LICENCES.md:39-41`).
- Config and paths: `config/paths.json:3` root is `"."`; `config/llama-swap.yaml` uses relative `tools/...` and `models/...` paths; `llama-swap.exe -config config/llama-swap.yaml -validate` exits 0 with "config is valid: 7 model(s), 0 peer(s)". `git grep -E 'E:[\\/]Bubba'` over `config/`, `scripts/`, `website/`, `README.md`, `START.md`, `NOTICE`, `MODEL-LICENCES.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd` and the two download scripts returns 0 hits. `.gitignore:4` is `/models/`; `LICENSES/models/` is not ignored.

**Vault**

- 42 notes, 1,258,545 bytes; only `Start Here.md` and `Index.md` at the root; 10 numbered folders (00 to 90) plus `.obsidian`; 0 orphan notes; all 40 other notes are in `Index.md`.
- Vault check: I ran `python -B scripts/phase2_vault_check.py` at 11:36:58 (before this report and before the tests report): PASS 7/7, 42 notes, 204 public files scanned, 1,466 log refs, 0 unresolved WikiLinks, 0 missing log files, 0 forbidden-name hits, 0 drive-rule hits, drift floors 20/50/1. The tests audit ran it at 11:44:19 (205 public files, after its report): PASS 7/7. Rerun after this report: PASS 7/7, 206 public files scanned, same zero hit counts (log: `logs/phase2-vault-check.json`). The check rewrites that log on each run; it is gitignored and is the only file written outside this report.
- Ports: `vault/20 Server and engine/Server and Ports.md:24-35` lists 8080 to 8089; the same ten ports are in `scripts/service_guard.py:31-41` (llama_swap 8080, model_4b 8081, slot 8082, ornith 8083, memory 8084, memory_embed 8085, memory_rerank 8086, jspace 8087, graph 8088, website 8089).
- Current counts in the notes match the logs, with the exceptions in FAIL 1, FAIL 2, WARN 1, NOTE 2 and the round-5 NOTE 4 residue (section 21 table): guard 39/39, graph 16/16, memory 63/63, config 79/79, paths web 40/40, stop ownership 25/25, logic 20/20, smoke 34/34, vault check 7/7. Live DB files: `memory/memory.db` sha256 `6356f90ec758...`, 434,176 B; `graph/graph.db` sha256 `03143c7154ba...`, 40,960 B; no `-wal` or `-shm` sidecar. No listener on 8080-8089 or 18080-18089 and no Python or llama process was listed at the check. Python 3.15.2.
- Sections and records: `Phase 9 - Log.md` has a fix pass 5 section (section 24 starts at line 1208; the later-rerun note at line 1202 ends section 23); `GamePlan/README.md` row 21 stops at round 5 (NOTE 1); no old pass list missing 4A/4B/5 except `Start Here.md:3` (FAIL 1); the "Part 3 remains" line is FAIL 2.

**Identity and git**

- Tracked files: 350 (95 scripts, 10 config, 4 website, 148 tools, 42 vault, 12 LICENSES, 27 GamePlan, 12 root files). Round-5/6 docs do not quote a different current total; historical totals in older notes are dated.
- Tools: 148 files / 893,794,053 B (llama.cpp 56 files / 845,901,421 B; llama-swap 92 files / 47,892,632 B). `git lfs ls-files` = 33 DLL pointers, which matches the docs.
- All commits use author and committer `MrBubba <mrbubba@localhost>`; no remote, no upstream, nothing pushed.
- 0 forbidden-name hits in tracked text files, vault notes, commit messages and identities. 1 tracked binary hit: `tools/llama.cpp/b13435/llama-connect.exe` (upstream notice; see the N7 row above and owner decision 5). The vault check confirms 0 hits.

Not checked in this report: GPU and live-stack behaviour, real browser rendering, model SHA-256 on disk, and a fresh clone on another folder or drive; these are in section 5.

## 4. Owner decisions still open

| # | Decision | State and evidence | Blocks publishing? |
| --- | --- | --- | --- |
| 1 | Revenue cap | None set. `MODEL-LICENCES.md:39-41`, `README.md:69` and `START.md:147` say the owner must set a cap (or say none) before publishing. | **Yes**, as the project's own gate before publishing. Does not block local use. |
| 2 | Embedding and reranker attribution wording | The two repos have no LICENSE file (HTTP 404, 2026-12-21); cards say apache-2.0 with base model `Qwen/Qwen3-0.6B-Base`. Qwen3.5 Apache texts are stored. TODO (owner): confirm with Qwen whether a separate copyright or attribution wording applies (`LICENSES/models/README.md:18`, `MODEL-LICENCES.md:34,49`, `LICENSES/README.md:32`). | **Yes**. These two models are re-shipped, so confirm before release. |
| 3 | Ornith Qwen3.5 / Gemma 4 notices | The Ornith card says it was developed on top of Qwen3.5 and Gemma 4. Qwen3.5 licence text is stored; Gemma 4 is Apache-2.0 and is not shipped directly, so its text is not stored. TODO (owner): confirm with the Ornith publisher which notices apply (`LICENSES/models/README.md:21`, `MODEL-LICENCES.md:36,49`, `NOTICE:29`). | **Yes**. Confirm before publishing. |
| 4 | NVIDIA CUDA EULA terms | Three CUDA DLLs ship in `tools/llama.cpp/b13435/`; the EULA governs use and redistribution; its terms were not read line by line (`LICENSES/NVIDIA-CUDA-EULA-NOTE.md:5-6`, `LICENSES/README.md:31`, `MODEL-LICENCES.md:50`). | **Yes**. Read the EULA and decide whether the DLLs stay before a public release. |
| 5 | Upstream `llama-connect.exe` copyright string | One tracked binary hit (`tools/llama.cpp/b13435/llama-connect.exe`); the upstream notice names another person whose name matches the owner's first name. 0 hits in text, notes, commits and identities. | **No** for the local package. **Yes** for a public release under the literal name rule unless the owner accepts the third-party notice or decides how the rule applies. Do not strip the notice. |
| 6 | Publish targets and handles | None chosen, no remote, nothing pushed. | **Yes** for publishing (no destination). No for local work. |
| 7 | Fresh-start proof for END GOAL F3 and licence sign-off F2 | `GamePlan/00-END-GOAL.md:125` F2 `[ ]` and `:127` F3 `[ ]`. F2 needs decisions 2, 3 and 4; F3 needs the real 6-step run on a clean copy (no proof log exists). | **Yes** for signing off the build as finished and publishing; F2 papers and F3 run are release evidence. |

Do not block publishing: the raw `nvidia-smi` line (W6), `Stop-Bubba.cmd` exit code (round-4 docs N8 and round-6 code NOTE N1), launcher log mode `"w"` (round-4 docs N8 only), the section 21 later-rerun note (round-5 NOTE 4 residue), Words List rows (N4), old closure pointers (N5), old E: paths in historical notes (round-5 NOTE 5) and the old manual start block in `Server and Ports` (N10 and NOTE 3 here).

## 5. What is still only checkable with the live stack or a browser

1. **Real 6-step fresh start** on a clean copy with the 8 real GGUF files and Git LFS pulled: `Start-Bubba.cmd`, health, load Bubba 4B, chat, memory recall check, `Stop-Bubba.cmd`. This is the END GOAL F3 proof; no proof log exists yet.
2. **Real stack start and stop**: `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `scripts/start_bubba.py`, `scripts/stop_bubba.py`, memory child start and stop on 8085/8086, real llama-swap unload and chat confirmation, real embed and rerank tool calls, memory edit and delete with the real embed model. Existing checks stub the model calls, use temp DB copies or run the offline stack.
3. **GPU work**: real model loads, Modes A-D budgets on a quiet desktop, VRAM and RAM margins, idle unload, speed rows including the 50 tok/s floor and the MTP trade-off.
4. **A real browser view**: the rendered six-tab site (including 06 Folders), the new unload label and confirmation flow, live chat, and phone width. Scripted checks exist in the logs; this audit opened no browser and made no visual check.
5. **Real Hugging Face download** with both download scripts (the download harness used a local HTTP server and `--dry-run` only) and model SHA-256 on disk (sizes match; hashes were not recomputed here).
6. **A copy in another folder or drive, and a clone without Git LFS**: paths are relative and `llama-swap -validate` passes, but a moved copy was not run here.

---

Files written by this audit: `GamePlan/16-swarm-round6-c-docs.md` (this report) and the vault-check log `logs/phase2-vault-check.json` (rewritten by the required vault check; gitignored). No commit, no push. No other project file changed, and no past report was edited.
