# 18 - Swarm audit round 7, part C: Docs, vault, package and publishing

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Date: 2026-12-21. Read-only audit of `the project root`. New files written: this file only, plus the vault-check log `logs/phase2-vault-check.json` (rewritten by the required vault check; gitignored). No commit, no push, no GPU work, no model load, no stack start, no port opened.

Audited: fix pass 6 (`GamePlan/17-fix-pass6.md`), which answered `GamePlan/16-swarm-round6-c-docs.md` (round 6 docs: 2 FAIL / 3 WARN / 4 NOTE). Git at start: branch `main`, HEAD `a1068a4b2606782258066ca63d1ce3749891c778` ("Record the fix pass 6 commit hash in the report and Phase 9 log"), pass commit `18479bacc7d3c463c5b616c12ba67992b6344436`, earlier `75749196e4f75d509764c0d3d3c5715f460a601f`; author and committer `MrBubba <mrbubba@localhost>`; no remote, nothing pushed; tree clean. No partial `18-swarm-round7-c-docs.md` existed at start.

## Verdict

**CLEAN: FAIL 0 / WARN 4 / NOTE 3 (new findings, all in vault text or the fix pass 6 report).**

- Every round-6 docs item is fixed or partly fixed: D-FAIL-1, D-FAIL-2, D-WARN-1, D-WARN-2, D-NOTE-1 to D-NOTE-4 and T-WARN-1 to T-WARN-3 are CLOSED; D-WARN-3 and D-NOTE-5 are PARTLY (the residue is WARN 3 and WARN 2 here).
- No new FAIL. The four WARNs are stale fix-pass-6 state in two vault notes (`Decision - Paths and Setup.md`, `Phase 9 - Log.md`) and two leftover old website-size lines (`Trainer Website.md:22-24`, `Phase 8 - Website.md:49`). They do not misstate a test result, a licence, a path rule or a current count in the main status lines.
- The three NOTEs are in the fix pass 6 report (two wrong line refs, one stale vault-byte snapshot) and `GamePlan/README.md` (no round-7 row yet).
- Publishing blockers are unchanged: all seven owner or proof items are still open (section 3).

## 1. Closure table (round-6 docs items)

| Item | Status | Evidence and what is left |
| --- | --- | --- |
| D-FAIL-1: `Start Here.md:3` old pass list | **CLOSED** | `vault/Start Here.md:3` now says "fix passes 1, 2, 3A, 3B, 4A, 4B, 5 and 6 done 2026-12-21"; `:26` lists passes 1, 2, 3A, 3B, 4A, 4B, 5 and 6; `:49` has the Fix pass 6 bullet with counts guard 43/43, graph 20/20, memory 68/68, config 79/79, paths web 40/40, stop ownership 26/26, logic 20/20, smoke 34/34, vault check 7/7; `:56` says "fix passes 1 to 6 done (2026-12-21)". |
| D-FAIL-2: "Part 3 remains" in Phase 9 Tests note | **CLOSED** | `vault/80 Work on the project/Phases/Phase 9 - Tests and Benchmarks.md:22` says "**Part 3 (done 2026-12-20):**" and `:39` says "Done in Part 3 (this list is kept as history)". The fix report cites `:26` for both the old and the new text; the sentence is at `:22` (NOTE 1). |
| D-WARN-1: stale "still open / not yet" graph lists | **CLOSED** | `Phase 9 - Tests and Benchmarks.md:39` now lists only model-driven add/link calls, larger scale and semantic Graph RAG, and adds "Done since this note: graph tool chats in B/C/D (9/9; website 6/6) and note/link update and delete (20/20 with the fix pass 6 type checks, 2026-12-21)". `vault/70 Tests and benchmarks/Benchmarks.md:1042` matches. |
| D-WARN-2: README install order vs `START.md` | **CLOSED** | `README.md:21` is the model download bullet; `:22` is copy/clone + `config/paths.json` + generator "after the model download: the generator checks the model files". `README.md` is 70 lines, six `##` sections (lines 7, 14, 20, 26, 31, 39). `START.md` (147 lines) has models in section 4, generator in section 5, first run in section 6 (`START.md` section 7 at `:120`, step 5 at `:126`). README does not contradict `START.md`. |
| D-WARN-3: website size 94,830, smoke 34/34, `#folders` hash | **PARTLY** | Current claims are correct: `Trainer Website.md:3` labels 31/31 as dated history and gives current 34/34; `:14` has the six hashes including `#folders`; `:32` and `:167` give 94,830 (index 16,710 + CSS 40,164 + JS 37,451 + favicon 505); `Fresh Project - Stack.md:19,33`; `Decision - Paths and Setup.md:52`; `Phase 8 - Website.md:23,50`; `Index.md:102`; `logs/phase8-smoke.json` is PASS 34/34. Left over: WARN 3 here (`Trainer Website.md:22-24` and `Phase 8 - Website.md:49`). |
| D-NOTE-1: `GamePlan/README.md:21` row | **CLOSED** | `GamePlan/README.md:21` names `16-swarm-round6-*.md` and `17-fix-pass6.md`; `:70` says "fix passes 1 to 6 done"; 70 lines. Round 7 is the new NOTE 3. |
| D-NOTE-2: 52/52 fix-pass-2 line | **CLOSED** | `vault/30 Memory/Memory Overview.md:106` now says memory 68/68 (63/63 at fix pass 5, 60/60 at fix pass 4A, 52/52 at fix pass 2) and guard 43/43 (39/39 at fix pass 5); records the fix pass 6 update caps. `Phase 9 - Log.md:814,923` place 52/52 at fix pass 2. |
| D-NOTE-3: launcher start/stop block in `Server and Ports.md` | **CLOSED** | `vault/20 Server and engine/Server and Ports.md:39` says start with `Start-Bubba.cmd`, launcher log under `logs\`, `START.md` section 6; `:41` says stop with `Stop-Bubba.cmd`, recorded PIDs, "the script exits 1 if a stack port is still open" (`scripts/stop_bubba.py:369-371` returns 1 on open stack ports); `:43` marks the per-service commands as original Phase notes. No invented log file name. |
| D-NOTE-4: README "step 5" | **CLOSED** | `README.md:36`: "(see `START.md` section 7, step 5)"; `START.md:120` is section 7 and `:126` is step 5. |
| D-NOTE-5: section 21 later-rerun note | **PARTLY** | `Phase 9 - Log.md:1101` after the section 21 table, `:1203` (section 23) and `:1245` (section 24) point to section 25. The report cites `:1202` for the section 23 note; the note is at `:1203` (NOTE 1). Left over: WARN 2 here (`Log.md:3,812,914`). |
| T-WARN-1: stop-ownership fixed temp folder | **CLOSED** | `Decision - Paths and Setup.md:50` and `Phase 9 - Log.md:128` section 25 record per-process temp folders, test ports and log writes for all suites and the stop-ownership suite; log `logs/phase9-stop-ownership-test.json` PASS 26/26 (was 25/25). |
| T-WARN-2: 5,923 to 5,911 bytes | **CLOSED** | `Decision - Paths and Setup.md:37,108` and `Phase 9 - Log.md:780,808,945` say 5,911; `config/llama-swap.yaml` is 5,911 bytes on disk. The only 5,923 lines left are change descriptions in `17-fix-pass6.md:29`, `Log.md` section 25 and the round-6 report. |
| T-WARN-3: C1, C4, C5 wording | **CLOSED** | `Benchmarks.md:1043` says "no log kept; history only; log overwritten" (C1); `:298` names `logs\phase4-coding-task-cap4096.json`, which exists; `:316` names 1521 `gpu_after_load`, 1582 `loaded_gpu`, 626 `gpu_before`, `logs\phase5-pair-bench.json` point `alone_gpu_rerank` (C4, C5). |

## 2. Findings

### WARN 1 - `Decision - Paths and Setup` heading, status and history stop at fix pass 5, but its test rows cite fix pass 6

- **Where:** `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:1` title "Paths and Setup (Fix Passes 1 to 5)"; `:3` "done 2026-12-21 (fix passes 1 to 5 ...)" and "Current counts are in [[Phase 9 - Log]] section 24"; `:25` "current counts in [[Phase 9 - Log]] section 24"; `:128` heading "Fix passes 4A, 4B and 5" and `:130` history ends at round 5.
- **Contradicts:** the same note's test table rows `:45-50` give fix pass 6 counts and pull requests: guard 43/43 (`:45`), graph 20/20 "4 checks added in fix pass 6" (`:46`), memory 68/68 "the same caps on `memory_update` (fix pass 6)" (`:47`), stop ownership 26/26 "adds the `phase8_clean_stop` read-only check" (`:50`), and `:66` cites "26/26 after fix pass 6". `Phase 9 - Log.md` section 25 starts at `:1248` and is the current-count section.
- **Why it matters:** the title and status line of the main setup decision note tell a reader the note covers passes 1 to 5 and that current counts are in section 24 (fix pass 5), while the table in the same note quotes fix pass 6 changes. Work item 2 asks for no statement that contradicts the log or another note.
- **Smallest real fix:** change `:1` to "Paths and Setup (Fix Passes 1 to 6)"; in `:3` change "fix passes 1 to 5" to "fix passes 1 to 6" and "section 24" to "section 25"; in `:25` change "section 24" to "section 25"; in `:128` add "and 6" to the heading or add a short "Fix pass 6 (2026-12-21)" sentence at `:130` after the round-5 sentence pointing to section 25 and `GamePlan\17-fix-pass6.md`.

### WARN 2 - `Phase 9 - Log.md` lines 3, 812 and 914 still point to sections 23 and 24 for current counts

- **Where:** `vault/80 Work on the project/Logs/Phase 9 - Log.md:3` status "fix passes 1 to 6 done (2026-12-21; ... current counts in sections 23 and 24)"; `:812` "Note (fix pass 5): ... current counts are in sections 23 and 24."; `:914` "Note (fix pass 5): ... current counts are in sections 23 and 24."
- **Contradicts:** the same section notes at `:1101`, `:1203` and `:1245`, which were updated to "current counts are in section 25 (fix pass 5 counts are in section 24)". Section 25 (fix pass 6, `:1248`) is now the current-count section.
- **Why it matters:** the status line of the Phase 9 log sends a reader to section 24 (fix pass 5 counts 39/16/63/79/40/25) instead of section 25 (43/20/68/79/40/26). It is the same drift the fix pass repaired on the other three lines.
- **Smallest real fix:** change "sections 23 and 24" to "sections 23 to 25" (or "section 25; fix pass 5 counts in section 24") at `:3`, `:812` and `:914`.

### WARN 3 - Old five-tab text in two vault notes after the six-tab and 94,830-byte sync

- **Where:**
  - `vault/60 Website/Trainer Website.md:22`: the `website\index.html` row says "16,696 bytes after fix pass 1, 2026-12-21" and then describes the file as having "five `<a role="tab" ...>` items: 01 Overview ... 05 Graph", "five `<section role="tabpanel" ...>` panels with ids `overview`, `chat`, `models`, `services`, `graph`; four inactive panels start `hidden`" and "54 unique IDs".
  - `vault/60 Website/Trainer Website.md:23`: the `styles.css` row says "five 66.2 × 44 px tabs in 343 px".
  - `vault/60 Website/Trainer Website.md:24`: the `app.js` row gives "36,657 bytes after fix pass 1" with no current size in that row.
  - `vault/80 Work on the project/Phases/Phase 8 - Website.md:49`: the history row says "the current `logs\phase8-smoke.txt` / `.json` holds the **34/34 PASS** run of 2026-12-21 on six tabs (4 files / 94,022 B)".
- **Evidence:** current `website/index.html` is 16,710 bytes with 6 `role="tab"` items, 6 `role="tabpanel"` panels, `#folders` present and 60 unique `id` attributes; `website/app.js` is 37,451 bytes; site total 94,830 bytes (index 16,710 + CSS 40,164 + JS 37,451 + favicon 505; `logs/phase8-smoke.json` PASS 34/34 matches). The numbers in `:22` and `:24` are the real fix pass 1 sizes, but the fix pass 1 `index.html` (`backups/slot3/2026-12-21/website/index.html`, 16,696 B) already had 6 tabs, 6 panels and `#folders`, and `Trainer Website.md:161` itself records "six tabs ... 94,022 bytes" after fix pass 1. So "five tabs" never describes the 16,696-byte file. `:49` gives 94,022 B as the size of the current 34/34 log, while `:50` of the same note and `Trainer Website.md:32,167` correctly give 94,830.
- **Why it matters:** a reader sees two sizes for the same 2026-12-21 34/34 run (94,022 in `Phase 8 - Website.md:49`, 94,830 in `:50`) and a tab count (five) that does not match the six tabs of the real file and of the rest of the note. Work items 2 and 3.
- **Smallest real fix:** in `Trainer Website.md:22` change "five `<a role=tab>` items ... 01 Overview ... 05 Graph" to "six ... 01 Overview ... 06 Folders", "five `<section role=tabpanel>` panels" to "six ... ids `overview`, `chat`, `models`, `services`, `graph`, `folders`", "four inactive panels" to "five inactive panels", "54 unique IDs" to "60 unique IDs", and mark the row as the fix-pass-1 size with the current size 16,710 at `:32`; in `:23` change "five 66.2 × 44 px tabs" to "six tabs ... in 343 px" or drop that phrase; in `:24` add the current size 37,451 next to `:32`; in `Phase 8 - Website.md:49` change "94,022 B" to "94,830 B" (or drop the byte claim from the history row, since `:50` holds the current figure).

### NOTE 1 - `17-fix-pass6.md` cites three wrong line numbers

- **Where:** `GamePlan/17-fix-pass6.md:37` (D-FAIL-2) cites `Phase 9 - Tests and Benchmarks.md:26` for the old "Part 3 remains" text and for the new text; the sentence is at `:22` (`:39` is correct for the "Done in Part 3" list). `:44` (D-NOTE-5) cites `Phase 9 - Log.md:1101,1202,1245`; the section 23 note is at `:1203` (`:1101` and `:1245` are correct).
- **Why it matters:** a reader following the report's "Where" column lands one line off. The report is a dated record, so this is a note for the next pass, not a vault error.
- **Smallest real fix:** in fix pass 7, record the corrected lines in the new report and the log (do not rewrite the past report's meaning; if the file is edited, change only those two refs to `:22` and `:1203`).

### NOTE 2 - `17-fix-pass6.md` final vault-byte figure is a snapshot, not the live log value

- **Where:** `GamePlan/17-fix-pass6.md` final paragraph: "42 vault notes (1,267,706 bytes); 207 public files scanned; 1,485 log refs checked". The vault check on disk at this audit reports `vault notes: 42 bytes: 1268014`, 207 public files, 1,485 log refs. The record commit `a1068a4` changed the log after that check and the fix pass 6 self-audit fix changed notes; vault bytes are mutable.
- **Why it matters:** vault notes point to `logs/phase2-vault-check.json` for mutable totals; the report quotes a byte figure that is no longer current. It is not a test result and was true when written.
- **Smallest real fix:** in fix pass 7, point to `logs/phase2-vault-check.json` for the mutable byte figure (or drop it) and keep only the stable `RESULT: PASS`, 7/7 and the zero hit counts.

### NOTE 3 - `GamePlan/README.md:21` row does not name round 7 yet

- **Where:** `GamePlan/README.md:21` names rounds through `16-swarm-round6-*.md` and `17-fix-pass6.md`; `18-swarm-round7-c-docs.md` does not exist to it yet. Same lifecycle gap as round 6 NOTE 1.
- **Why it matters:** the row lists all audit reports; round 7 is now open (the fix pass 7 that follows is next). It is not a stale status line.
- **Smallest real fix:** in fix pass 7, add `18-swarm-round7-*.md` to the row (and the fix pass 7 report when it exists), keeping the file at 70 lines.

## 3. Publishing blockers (still open)

| # | Blocker | State and evidence at this audit | Blocks publishing? |
| --- | --- | --- | --- |
| 1 | Revenue cap | None set: `MODEL-LICENCES.md:39-41` "No revenue cap has been set for this project"; `README.md` revenue line; `START.md:147` "none is set yet; the owner must decide any cap before publishing". | **Yes** (project gate before publishing; not for local use). |
| 2 | Embedding and reranker attribution wording | TODO (owner) at `MODEL-LICENCES.md:34`, `LICENSES/README.md:32`, `LICENSES/models/README.md:18`: repos have no `LICENSE` file (HTTP 404, 2026-12-21); base model text stored. | **Yes** (both models are re-shipped). |
| 3 | Ornith Qwen3.5 / Gemma 4 notices | TODO (owner) at `MODEL-LICENCES.md:36`, `NOTICE:29`, `LICENSES/models/README.md:21`: Ornith card says developed on top of Qwen3.5 and Gemma 4; confirm which notices apply. | **Yes**. |
| 4 | NVIDIA CUDA EULA | Three CUDA DLLs ship in `tools\llama.cpp\b13435\`; EULA governs use and redistribution; terms not read line by line (`LICENSES/NVIDIA-CUDA-EULA-NOTE.md:6`, `LICENSES/README.md:31`, `NOTICE:40`, `START.md:145`, `MODEL-LICENCES.md:50`). | **Yes** (decide before public release). |
| 5 | Upstream `llama-connect.exe` copyright string | `tools/llama.cpp/b13435/llama-connect.exe` (11,804,160 B) has one byte hit at offset 8,732,708 inside the embedded third-party MIT notice ("Copyright (c) 2016 ... Creekmore", pem-rs); 0 hits in tracked text, notes, commits and identities; 0 hits in `llama-server.exe` (10,240 B) and `llama-swap.exe` (47,763,968 B); vault check 0 forbidden-name hits. | **No** for the local package; **Yes** for a public release under the literal name rule unless the owner accepts the third-party notice. Do not strip the notice. |
| 6 | Publish target | No remote (`git remote -v` empty), no destination or handles chosen. | **Yes** for publishing; no for local work. |
| 7 | Fresh-start F2 / F3 proof | `GamePlan/00-END-GOAL.md:125` F2 `[ ]`, `:127` F3 `[ ]`; no fresh-start proof log (`logs/*fresh*` none). F2 needs decisions 2, 3 and 4; F3 needs the real 6-step run on a clean copy. | **Yes** for finish and publish sign-off. |

Do not block publishing: the WARNs and NOTEs in section 2, old the project drive paths in historical notes (reader note at `Start Here.md:7`), and live-stack-only checks in section 5.

## 4. Checks that passed (counts and sources compared)

**Counts quoted in notes vs logs on disk**

- Suites (JSON logs, all `pass: true`, checks count = passed count): guard 43/43, graph 20/20, memory 68/68, config 79/79, paths web 40/40, stop ownership 26/26, Phase 8 logic 20/20, Phase 8 smoke 34/34, vault check 7/7. They match `Start Here.md:49`, `Decision - Paths and Setup.md:45-53`, `Phase 9 - Log.md:1258-1275` section 25 and `17-fix-pass6.md` section 4.
- Observation (not a finding): while this audit ran, another runner rewrote the JSON suite logs (times seen 12:56, 13:00, 13:01, 13:39, 13:40) with the same counts; the `logs\fix-pass6-*.out` console copies still hold 12:45–12:46. Section 25 of the log does not quote live log times, so no note contradicts it.

**Files and sizes**

- Website: 4 files / 94,830 B = `index.html` 16,710 + `styles.css` 40,164 + `app.js` 37,451 + `favicon.svg` 505; 6 `role="tab"`, 6 `role="tabpanel"`, 60 ids, `#folders` present. `Trainer Website.md:32,167`, `Fresh Project - Stack.md:19,33`, `Decision - Paths and Setup.md:52`, `Phase 8 - Website.md:23,50` and `Index.md:102` match.
- `config/llama-swap.yaml` 5,911 B; `config` folder 26 files / 68,257 B; `LICENSES` 12 files / 89,643 B; `tools` 148 files / 893,794,053 B (llama.cpp b13435 56 / 845,901,421; llama-swap v284 92 / 47,892,632); `git lfs ls-files` = 33 DLLs; `models` 8 GGUF / 12,707,151,680 B. All match the notes.
- Vault: 42 notes; `Start Here.md` 68 lines, `Index.md` at root; `Decision - Paths and Setup.md` 154 lines; `Phase 9 - Log.md` 1,283 lines; `Trainer Website.md` 182 lines; `Benchmarks.md` 1,071 lines; `Phase 8 - Website.md` 144 lines; `Phase 9 - Tests and Benchmarks.md` 80 lines.
- `README.md` 70 lines, `START.md` 147 lines, `GamePlan/README.md` 70 lines.
- Tracked files: 354 (vault 42, scripts 95, GamePlan 31, config 10, website 4, LICENSES 12, tools 148, root 12). `GamePlan` folder has 31 files (README + 30 reports); this report adds 1 untracked file.
- Stack ports 8080–8089: none open (`open []`); no listener left.

**Other fix pass 6 claims verified**

- Section 25 exists at `Phase 9 - Log.md:1248-1283`: heading, backup `backups\slot1\2026-12-21-pass6` 172 files / 2,845,711 B, backup total 32,566,013 B, changes, fresh counts table, vault-check bullet (207 public files, 1,485 log refs at that time), left-open list, pass commit `18479bacc7d3c463c5b616c12ba67992b6344436`. Matches `17-fix-pass6.md`.
- J-Space note (`vault/40 J-Space/J-Space.md:38,40,83,263-265`), Graph note (`vault/50 Graph/Graph and Graph RAG.md:169,179`), `Memory Overview.md:106` and `Server and Ports.md:39-43` record the fix pass 6 changes as the report says.
- 5,923 appears only in change descriptions; all current lines say 5,911.
- Vault check last result (run during this audit, before this report): `vault notes: 42 bytes: 1268014`, `backup bytes: 32566013`, `public files scanned: 207`, `unresolved wikilinks: 0`, `log refs checked: 1485 missing: 0`, `forbidden personal name hits: 0`, `drive-letter restriction hits: 0`, `RESULT: PASS`, exit 0, floors `{'vault_notes': 20, 'public_files': 50, 'log_refs': 1}`. Final run after this report is quoted below.

## 5. What only a live stack or a browser can confirm

1. **Real 6-step fresh start** on a clean copy with the 8 real GGUF files and Git LFS pulled (END GOAL F3 proof): `Start-Bubba.cmd`, health, load Bubba 4B, chat, memory recall check, `Stop-Bubba.cmd`. No proof log exists yet.
2. **Real launchers and stop path**: `Start-Bubba.cmd`, `Stop-Bubba.cmd`, memory child start and stop on 8085/8086, real llama-swap unload and chat confirmation, real embed and rerank tool calls, memory edit and delete with the real embed model. Existing checks stub the model calls, use temp DB copies or a foreign listener.
3. **GPU work**: real model loads, Mode budgets on a quiet desktop, VRAM and RAM margins, idle unload, speed rows including the 50 tok/s floor and the MTP trade-off.
4. **Real browser view**: the six-tab site including 06 Folders, unload label and confirmation flow, chat, and phone width. No browser was opened in this audit.
5. **Real Hugging Face download** with both download scripts and model SHA-256 on disk (sizes match; hashes were not recomputed here).
6. **A copy in another folder or drive, and a clone without Git LFS**: paths are relative and `llama-swap -validate` passed earlier, but a moved copy was not run here.

---

Final vault check after this report was written (`python -B scripts/phase2_vault_check.py`, run from `the project root`): RESULT: PASS, exit 0, 7/7; 42 vault notes (1,268,014 bytes); 208 public files scanned; log refs checked: 1485 missing: 0; unresolved wikilinks: 0; forbidden personal name hits: 0; drive-letter restriction hits: 0; floors 20/50/1. It rewrote `logs/phase2-vault-check.json`.

Files written by this audit: `GamePlan/18-swarm-round7-c-docs.md` (this report) and `logs/phase2-vault-check.json` (rewritten by the required check; gitignored). No commit, no push. No other project file changed, and no past report was edited.
