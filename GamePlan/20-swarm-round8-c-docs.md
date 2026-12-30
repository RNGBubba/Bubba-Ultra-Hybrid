# 20. Swarm audit round 8 - docs, vault, package, publishing (read-only)

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Audited: fix pass 7 (`GamePlan/19-fix-pass7.md`), pass commit `aa82414a265a5717e35692ba30e1e4d989a7f4d3`, record commit `8247856d7f3cc08dbe9a9db04ff75c21f08c4002`. Work folder `the project root`.
Read-only audit: no project file was changed by this audit except this report. No model was loaded, no stack was started, no GPU work was done. No `C:` path was read outside the project (the only drive reference in this report is the vault check's drive-letter scan). Git at start: branch `main`, HEAD `8247856`; author and committer of all 23 commits is `MrBubba <mrbubba@localhost>`; no remote, nothing pushed; tree clean. No partial round-8 docs report existed at start.

Line numbers are current at audit time (machine clock 2026-12-21).

## Verdict

**CLEAN: FAIL 0 / WARN 2 / NOTE 7.**

- Every fix pass 7 doc and vault claim in the brief can be shown in a file, with the small exceptions listed as WARN/NOTE below. None of them misstates a test result, a licence, a path rule, the commit, or a current count in a main status line.
- The two WARNs are stale pass-5/current-log wording in the pass-record text of `Decision - Paths and Setup.md`; the pass-7 fix wrote them and did not clean them.
- The one binary hit for the forbidden personal name is an upstream third-party MIT notice in `llama-connect.exe`; it is an owner decision (existing round-4 N7), not a project failure.

## 1. Fix pass 7 claim checks

| # | Claim | Evidence | Result |
| --- | --- | --- | --- |
| 1 | `Decision - Paths and Setup.md` pass list and log section pointer are current | `:1` title "Paths and Setup (Fix Passes 1 to 7)"; `:3` "fix passes 1 to 7 ... Current counts are in [[Phase 9 - Log]] section 26 (section 25 holds the fix pass 6 counts)"; `:45,50,52` current counts 48/48, 28/28, 35/35 with earlier counts kept; `:83` points to section 26; `:128` heading "Fix passes 4A, 4B, 5, 6 and 7"; `:130` pass-7 summary names section 26 and `GamePlan\19-fix-pass7.md`. | **PASS**, with WARN 1 and WARN 2 on pass-record lines `:137` and `:25`. |
| 2 | `Phase 9 - Log.md` section pointers at `:3,812,914` are correct and section 26 exists and matches pass 7 | `:3` status "current counts in section 26; section 25 holds fix pass 6 counts"; `:812` and `:914` both say current counts in section 26 (section 25 = pass 6, section 24 = pass 5); also `:1101,1203,1245`. Section 26 starts at `:1284` ("## 26. Fix pass 7 ..."), ends at `:1321` (file has 1,321 lines). It records backup `backups\slot2\2026-12-21-pass7`, the J-Space 409/drain/per-run helper changes, the nine fresh counts, isolation, left-open items, commit `aa82414a...` and the vault check line. | **PASS**, with NOTE 3 on `:1101,1203`. |
| 3 | `Trainer Website.md:22-24` says six tabs and 60 IDs; `Phase 8 - Website.md:49` quotes 94,830 B | `Trainer Website.md:24` (index.html row): six tab items (01 Overview ... 06 Folders), six panels with ids `overview, chat, models, services, graph, folders`, five inactive panels, **60 unique IDs**, 16,710 B; `:23` styles.css 40,164 B, six equal phone tabs; `:24` app.js 37,451 B. Real files: `website/index.html` 16,710 B, `styles.css` 40,164 B, `app.js` 37,451 B, `favicon.svg` 505 B = **94,830 B**; 6 `role="tab"`, 6 `role="tabpanel"`, 60 unique `id="..."`. `Phase 8 - Website.md:49` last cell: "current `logs\phase8-smoke.txt` / `.json` holds the **35/35 PASS** run of 2026-12-21 on six tabs (4 files / **94,830 B**; 34/34 before the fix pass 7 check)"; `:50` current row PASS 35/35, 94,830 bytes. `:3,115,123,167` of Trainer Website give current 35/35 with 31/31 kept as dated history. | **PASS.** |
| 4 | `17-fix-pass6.md` line refs and byte figure are correct; `GamePlan\README.md:21` has a round 7 row and a pass 7 row | `17-fix-pass6.md:37` cites `Phase 9 - Tests and Benchmarks.md:22`; that line starts "- **Part 3 (done 2026-12-20):**". `:44` cites `Phase 9 - Log.md:1101,1203,1245`; all three lines exist and hold the later-rerun notes. `:94` final paragraph has no vault-byte figure; it points to `logs\phase2-vault-check.json`. `GamePlan\README.md:21` names `18-swarm-round7-*.md` and `19-fix-pass7.md`; `:70` says "fix passes 1 to 7 done"; file is 70 lines. | **PASS**, with NOTE 2 on `:44`. |
| 5 | `GamePlan\19-fix-pass7.md` exists and every line matches the code, the log and the real numbers | File exists, 86 lines. Current JSON suite logs are `pass: true` with the counts in `:58-66`: guard 48/48, graph 20/20, memory 68/68, config 79/79, paths web 40/40, stop 28/28, logic 20/20, smoke 35/35, vault 7/7 (the shared logs were rewritten again during this audit by a concurrent round-8 test runner, same PASS result). Backup slot `backups/slot2/2026-12-21-pass7` = 172 files / 2,864,283 B; sum of files under `backups/` = 35,430,296 B over 4,335 files. Negative proof copy `logs\phase9-service-guard-test.fail-20261221-144025-6112.json` exists; 18 `logs\fix-pass7-iso-*.out` console logs all contain PASS. Code refs spot-checked against the files: `scripts\jspace_service.py:14-21,145-147,174-176,300-331,532-543,575-576`; `scripts\service_guard.py:222-247,250-266,268-291`; `scripts\phase8_smoke.py:27-42,53-95`; `scripts\phase9_jspace_fix_check.py:35-55,62-71`; `scripts\memory_service.py:316-329,1329,1382-1391`; `scripts\graph_service.py:964-974`; `scripts\website_service.py:1157-1166`; `scripts\phase9_stop_ownership_test.py:291-310`; `Stop-Bubba.cmd:10-15` (runs stop script, `if errorlevel 1` pauses and exits 1, then pause and exit 0). `llama-swap.exe -config config/llama-swap.yaml -validate` exits 0: "config is valid: 7 model(s), 0 peer(s)". Live memory log last write 14:05:46, requests 14:05:51 (no test entries from pass 7). `tmp\` holds only `phase9-image-red-square.png`. | **PASS**, with NOTE 1 (`:86` bytes) and NOTE 6/7 (observations). |
| 6 | Vault counts are true | 42 `.md` notes (`find vault -name '*.md'`). Root notes: only `Start Here.md` and `Index.md`. Folders: `00 Start here`, `10 Model`, `20 Server and engine`, `30 Memory`, `40 J-Space`, `50 Graph`, `60 Website`, `70 Tests and benchmarks`, `80 Work on the project`, `90 Reference` (numbered), plus hidden ignored `vault/.obsidian/` (4 JSON files; `.gitignore:19`). Vault check log: 0 unresolved wikilinks, 0 missing logs, 0 forbidden personal-name hits, 0 drive-restriction hits. 0 vault lines contain a `C:\` or `C:/` path; 5 lines contain "Mode C:" (a model mode, not a drive). 37 vault notes keep old a local scratch folder paths as dated history. | **PASS**, with NOTE 4 (`.obsidian`). |
| 7 | README.md about 70 lines, six sections, one idea per line, vault links; licence texts untouched and matching hashes | `README.md` = 70 lines; six `##` headings at `:7,14,20,26,31,39`; all 15 local links resolve to existing files (words list, START, NOTICE, Benchmarks, LICENSE, LICENSES/README, MODEL-LICENCES, vault Start Here, vault Index). Licence files unchanged since commit `c3166f7` (`git diff c3166f7 HEAD -- LICENSE LICENSES` empty). SHA-256 on disk match the tables: `LICENSES/README.md:9-11` (llama-swap `59dd6928...`, llama.cpp `94f29bbe...`, LLVM/OpenMP `fdad1758...`) and `LICENSES/models/README.md:7-12` (Qwen3.5 three files `bbedc3fd...`, Ornith `ba0b4cc4...`, embedding/reranker `832dd9e0...`). `LICENSES/llama-swap-v284-LICENSE.md` and `LICENSES/llama.cpp-b13435-LICENSE-LLVM-OpenMP` are byte-identical to the copies in `tools\`. | **PASS.** |
| 8 | Package: 346 tracked files, 33 LFS DLLs, tools included, no real first name, author MrBubba, no remote | `git ls-files` = **358** tracked files: tools 148, scripts 95, vault 42, GamePlan 35, LICENSES 12, config 10, website 4 = 346 under the seven folders, plus 12 root files (`.gitattributes`, `.gitignore`, `LICENSE`, `MODEL-LICENCES.md`, `NOTICE`, `README.md`, `START.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `VaultTeaching.md`, `download-bubba.cmd`, `download-bubba.sh`). `git ls-files '*.dll'` = 33 LFS DLLs; `.gitattributes` `tools/**/*.dll filter=lfs diff=lfs merge=lfs -text`; all 148 tool files tracked (`START.md:41`). `git log` = 23 commits, all `MrBubba <mrbubba@localhost>`; `git remote -v` empty. Forbidden personal-name scan of all tracked files: 0 in tracked text, configs, notes and commit identities; 1 hit in `tools/llama.cpp/b13435/llama-connect.exe` at offset 8,732,699 inside the embedded upstream pem-rs MIT notice ("Copyright (c) 2016 <third-party contributor>"); 0 in `llama-server.exe` and `llama-swap.exe`. | **PASS**, with NOTE 5 (346 vs 358). |

## 2. Findings

### FAIL

None.

### WARN 1 - Pass-5 test counts appear unlabeled under the "Fix passes 4A, 4B, 5, 6 and 7" heading

- **Where:** `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:137`: "Tests: memory 63/63, graph 16/16, guard 39/39, config 79/79, paths web 40/40, stop ownership 25/25, logic 20/20, smoke 34/34, vault check 7/7 ...".
- **Why it is a WARN:** the heading at `:128` covers passes 4A to 7, and `:130` describes rounds 4 to 7, but `:137` gives the fix-pass-5 counts (memory 63, graph 16, guard 39, stop 25) with no pass-5 label. In the same section, the table rows `:45-52` give current counts (48/48, 20/20, 68/68, 79/79, 40/40, 28/28, 20/20, 35/35, 7/7, section 26). A reader can take `:137` for current state.
- **Fix pass 7 status:** the pass rewrote `:128-130` and left this pass-5 bullet as it was. It was already an unlabeled pass-5 bullet before pass 7, under a heading that already covered passes 4A, 4B and 5.
- **Smallest real fix (for a later pass):** label `:137` "Fix pass 5 counts:" or point it to section 24.

### WARN 2 - Pass-2 record says "Phase 8 smoke 34 on the current log"

- **Where:** `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:25`: "Counts at fix pass 2 ... guard 39 (38; reported 28 in pass 1), memory tools 52 (32; reported 21), Phase 8 smoke 34 on the current log (33 at pass 2; earlier log had 31), config validate 61 (48; ...), paths web 30 (24; ...), stop ownership 16 (11; new)."
- **Why it is a WARN:** the sentence starts "Counts at fix pass 2", but the unbracketed numbers are the fix-pass-5 rerun values (39, 52, 34, 61, 30, 16); the pass-2 values are in brackets. "34 on the current log" was true at fix pass 5 only. The current smoke log is 35/35 (section 26, `:52`). The note does say "logs were later rerun; current counts in section 26", so the risk is limited.
- **Fix pass 7 status:** pass 7 changed "section 24" to "section 26" on this line and kept the old wording. The round-7 WARN 1 listed `:25` as a pointer fix only.
- **Smallest real fix (for a later pass):** say "Counts at fix pass 5 from the 2026-12-21 logs (pass-2 counts in brackets; current counts in section 26)" and drop "on the current log".

### NOTE 1 - `19-fix-pass7.md:86` quotes a stale vault-byte snapshot

- **Where:** `GamePlan/19-fix-pass7.md:86`: "42 vault notes (1,280,808 bytes; mutable, see `logs\phase2-vault-check.json`)".
- **State:** the vault check log on disk after pass 7 (and after this report's start) reads `vault_bytes` 1,280,832, `vault_notes` 42. The line labels the number mutable and points to the log, so this is the same kind of snapshot note that round 7 raised as NOTE 2 against `17-fix-pass6.md`; pass 7 removed that one but added a new snapshot here. The other numbers on the line (35,430,296 backup bytes, 211 public files, 1,503 log refs, 0 hits, floors 20/50/1) matched the pass-7 log.
- **Smallest real fix (for a later pass):** drop the byte figure and keep the pointer to `logs\phase2-vault-check.json`.

### NOTE 2 - `17-fix-pass6.md:44` says the notes point to "section 25"

- **Where:** `GamePlan/17-fix-pass6.md:44` (D-NOTE-5): "A later-rerun note ... points to section 25 (and section 24 for fix pass 5)."
- **State:** this is a true record of what fix pass 6 wrote. After fix pass 7 those notes (`Phase 9 - Log.md:1101,1203,1245`) point to section 26, with section 25 kept as fix pass 6. Dated report; no change needed.

### NOTE 3 - Doubled brackets in two log notes

- **Where:** `vault/80 Work on the project/Logs/Phase 9 - Log.md:1101` and `:1203`: "... current counts are in section 26 (fix pass 6 counts in section 25) (fix pass 5 counts are in section 24)."
- **State:** both pointers are correct; the second bracket group is a style slip from the pass-7 edit. No count is wrong.

### NOTE 4 - Vault root has a hidden ignored `.obsidian/` folder

- **Where:** `vault/.obsidian/` holds `app.json`, `appearance.json`, `core-plugins.json`, `workspace.json`; ignored by `.gitignore:19` (`vault/.obsidian/`). Not tracked, not a note, not listed in the vault note count. The 42 notes and the two root notes (`Start Here.md`, `Index.md`) are as claimed; the numbered-folder rule holds for notes and tracked folders only.

### NOTE 5 - Package has 358 tracked files, not 346

- **Where:** `git ls-files` = 358. The brief's 346 equals the seven content folders only (tools 148 + scripts 95 + vault 42 + GamePlan 35 + LICENSES 12 + config 10 + website 4); the 12 root files bring the total to 358. Round 7 recorded "Tracked files: 354 (... root 12)" (`GamePlan/18-swarm-round7-c-docs.md:106`); pass 7 added the round-7 report, `19-fix-pass7.md` and the new `20` report slot (358 before this report, 359 after). No project doc states 346, so this is a brief-count correction, not a project defect. No ignored files are tracked.

### NOTE 6 - Observation: another round-8 runner was active during this audit

- **What was seen:** another runner (round-8 test side) ran the no-GPU suites at 16:27-16:28 and briefly created `tmp\_phase8_smoke_10832`; it removed the folder after the run. The shared JSON logs and `logs/phase2-vault-check.json` were rewritten by that runner with the same PASS results. At the end of this audit `tmp\` holds only `phase9-image-red-square.png`, no listener is on 8080-8089, and no Python or llama process remains. This audit's own vault check was run alone after that runner stopped (section 5).

### NOTE 7 - Second failed-run copy in `logs\`

- **Where:** `logs\phase9-stop-ownership-test.fail-20261221-143042-11772.json` exists beside the guard fail copy named in `19-fix-pass7.md:85`. It comes from the two-copy isolation run (the first stop pair hit a Windows `PermissionError` on the shared JSON replace, as section 26 says). This matches the fail-copy mechanism (Tests N4); the report names only the guard copy as the negative proof, which is correct.

## 3. Earlier open items (round 6, round 7 and older)

### Round-6 docs items (`GamePlan/16-swarm-round6-c-docs.md`)

All closed by fix passes 6 and 7; re-checked in the files:

| Item | Status | Evidence |
| --- | --- | --- |
| D-FAIL-1 start pass list | CLOSED | `Start Here.md:3` lists passes 1, 2, 3A, 3B, 4A, 4B, 5, 6 and 7; `:26` and `:57` agree. |
| D-FAIL-2 "Part 3 remains" | CLOSED | `Phase 9 - Tests and Benchmarks.md:22` says "Part 3 (done 2026-12-20)"; `17-fix-pass6.md:37` cites `:22`. |
| D-WARN-1 stale graph "open" lists | CLOSED | `Phase 9 - Tests and Benchmarks.md:39`; `Benchmarks.md:1042` (works done since). |
| D-WARN-2 README install order | CLOSED | `README.md:21` download first, `:22` copy/generator after download. |
| D-WARN-3 website size / smoke / `#folders` | CLOSED | Current lines say 6 tabs, 94,830 B, 35/35; dated 31/31 and 94,022 kept as history (`Trainer Website.md:3,167`; `Phase 8 - Website.md:49-50`; `Fresh Project - Stack.md:19,33`; `Decision - Paths and Setup.md:52`; `Index.md:102`). |
| D-NOTE-1 GamePlan README row | CLOSED | `GamePlan/README.md:21` names round 7 and pass 7. |
| D-NOTE-2 52/52 line | CLOSED | `Memory Overview.md:106` gives memory 68/68 and fix pass 6 caps. |
| D-NOTE-3 launcher start/stop block | CLOSED | `Server and Ports.md:39-43` use `Start-Bubba.cmd`/`Stop-Bubba.cmd`; per-service commands marked as original Phase notes. |
| D-NOTE-4 README "step 5" | CLOSED | `README.md:36` says "`START.md` section 7, step 5". |
| D-NOTE-5 section 21 later-rerun note | CLOSED | `Phase 9 - Log.md:1101,1203,1245` point to section 26 (section 25 for fix pass 6). |
| T-WARN-1 to T-WARN-3 | CLOSED | Per-process temp names; 5,923 -> 5,911 (only change descriptions keep 5,923); C1/C4/C5 wording at `Benchmarks.md:298,316,1043`. |

### Round-7 docs items (`GamePlan/18-swarm-round7-c-docs.md`)

| Item | Status | Evidence |
| --- | --- | --- |
| WARN 1 Decision title/status/history at pass 5 | CLOSED | `Decision - Paths and Setup.md:1,3,25,83,128,130`; residue is WARN 1/2 above. |
| WARN 2 Log `:3,812,914` pointers | CLOSED | All three now point to section 26. |
| WARN 3 old five-tab text and 94,022 B | CLOSED | `Trainer Website.md:22-24`; `Phase 8 - Website.md:49-50`. |
| NOTE 1 `17-fix-pass6.md` wrong line refs | CLOSED | `:37` cites `:22`; `:44` cites `:1101,1203,1245`. |
| NOTE 2 `17-fix-pass6.md` vault-byte snapshot | CLOSED | `:94` has no byte figure. Pass 7 introduced the same pattern in `19-fix-pass7.md:86` (NOTE 1 here). |
| NOTE 3 GamePlan README row | CLOSED | `GamePlan/README.md:21,70`. |

### Older items still OPEN or PARTLY (round 1 to round 5 docs items)

| Item | Status | Exact state |
| --- | --- | --- |
| Round-4 W6 test-PC numbers lack a raw log | PARTLY | `START.md:11` and `Benchmarks.md:23` say no raw `nvidia-smi` line is in `logs/`; TODO (owner) to save one if a public raw log is wanted. Values are dated and attributed to the test PC. |
| Round-4/round-1 N4 `Words List.md:12-13` measured rows | OPEN (optional) | The two measured mode-budget rows are still in the words table. |
| Round-4 N5 old closure pointer | OPEN (optional) | `vault/80 Work on the project/Logs/Phase 1 - Log.md:76` still says `GamePlan\README.md` says "Awaiting audit 4"; the history line is kept as written. |
| Round-4 N6 fresh-start 6-step proof | OPEN | `GamePlan/00-END-GOAL.md:125` F2 `[ ]`, `:127` F3 `[ ]`; no fresh-start proof log in `logs/`. Needs a real clean-copy run (owner/live pass). |
| Round-4 N7 binary copyright string | OPEN (owner decision) | One hit in `llama-connect.exe` at offset 8,732,699, inside the upstream pem-rs MIT notice; 0 in text, notes, commits, identities; 0 in the other two binaries. Do not strip the notice; the owner decides if the literal string is acceptable for a public release. |
| Round-4 N8 `Stop-Bubba.cmd` exit code / launcher logs | PARTLY | `Stop-Bubba.cmd:10-15` now passes the exit code; `scripts/start_bubba.py:184,231` still opens the launcher logs with mode `"w"` (old log overwritten on each start; optional). |
| Round-4 N9 read-only DB helper opens | CLOSED | Stop suite `clean_stop_helpers_immutable_read_only` (`scripts/phase9_stop_ownership_test.py:291-302`); clean-stop helpers and `phase9_graph.py` use `mode=ro&immutable=1`. |
| Round-4 N10 docs side: launcher block and old the project drive paths | docs side CLOSED, old paths stay | `Server and Ports.md:43` marks the per-service commands as original Phase notes; 37 vault notes keep old a local scratch folder paths as dated history (reader note `Start Here.md:7`). Round-5 NOTE 5 (optional cleanup) stays OPEN by design. |
| Round-4 N14 vault checker scope | PARTLY | `scripts/phase2_vault_check.py:71-72` scans a fixed `TEXT_EXT` suffix set plus `.gitignore`; it scans line by line and strips quoted spans per line (`:164-184`). Documented design; no change in pass 7. |
| Round-4 N17 commit identity history | PARTLY | Current 23 commits all `MrBubba <mrbubba@localhost>`; an old pass record in history is not rewritten. |
| Round-4 N1, N7, N8, N18 (code side, recorded in `19-fix-pass7.md:72-76`) | OPEN | Router availability is config-only; `memory_delete`/`memory_update` recall parity needs the real embed model; no retention policy chosen; old Phase 3-6 helper scripts keep folder/model literals. Recorded open, not docs defects. |

No round-6 or round-7 docs item is left open. No earlier docs item was newly fixed in pass 7 except round-4 N9 (tests-side) and the docs-side part of N10.

## 4. Owner decisions still blocking publishing

State at this audit; none was changed.

| # | Blocker | Exact state | Blocks publishing? |
| --- | --- | --- | --- |
| 1 | Revenue cap wording | None set. `MODEL-LICENCES.md:39-44` ("No revenue cap has been set ... The owner must decide the revenue-cap terms before publishing"); `README.md:69` "none is set yet; the owner must decide any cap before publishing"; `START.md:147` same. | **Yes** (before publishing). |
| 2 | Embedding and reranker attribution wording | TODO (owner) at `MODEL-LICENCES.md:34`, `LICENSES/README.md:32`, `LICENSES/models/README.md:18`: both repos have no `LICENSE` file (HTTP 404, 2026-12-21); base model `Qwen/Qwen3-0.6B-Base` Apache-2.0 text is stored; confirm if extra copyright/attribution wording applies. | **Yes**. |
| 3 | Ornith Qwen3.5 / Gemma 4 notices | TODO (owner) at `MODEL-LICENCES.md:36`, `NOTICE:29`, `LICENSES/models/README.md:21`: Ornith card says developed on top of Qwen3.5 and Gemma 4 (both Apache-2.0 by its card/notice); confirm with the publisher which notices apply. | **Yes**. |
| 4 | NVIDIA CUDA DLL terms | Three CUDA runtime DLLs ship in `tools\llama.cpp\b13435\` without a licence file; the CUDA Toolkit EULA governs use and redistribution and its terms were not read line by line: `LICENSES/NVIDIA-CUDA-EULA-NOTE.md:6`, `LICENSES/README.md:31`, `NOTICE:40`, `START.md:145`, `MODEL-LICENCES.md:50`. | **Yes** (owner must read the terms before release). |
| 5 | `llama-connect.exe` copyright string | One byte hit at offset 8,732,699 in the embedded upstream pem-rs MIT notice ("Copyright (c) 2016 <third-party contributor>"); 0 hits in tracked text, notes, commits, identities; 0 in `llama-server.exe` and `llama-swap.exe`; vault check 0 forbidden hits. | **Owner decision** for a public release under the literal name rule; **not** a local blocker. |
| 6 | Publish target | `git remote -v` empty; no destination, host or handles chosen. | **Yes** for publishing; no for local use. |
| 7 | Fresh-start F2 / F3 proof | `GamePlan/00-END-GOAL.md:125` F2 `[ ]`; `:127` F3 `[ ]`; no fresh-start proof log in `logs/`; no clean-copy 6-step run. | **Yes** for finish and publish sign-off. |

Do not block publishing: the WARNs, NOTEs, old the project drive paths in dated notes, and the live/GPU/browser checks that no-GPU passes cannot run.

## 5. Checks run (read-only) and final state

- Git: `git log --oneline -3` = `8247856`, `aa82414`, `a1068a4`; `git status --short` empty before this report; `git remote -v` empty; 23 commits all `MrBubba <mrbubba@localhost>`.
- Tracked counts: 358 before this report; 33 DLLs; tools 148; LICENSES 12 files / 89,643 B.
- Website: `index.html` 16,710 + `styles.css` 40,164 + `app.js` 37,451 + `favicon.svg` 505 = 94,830 B; 6 tabs, 6 panels, 60 unique IDs.
- Licences: SHA-256 match for 3 tool texts and 6 model texts; `git diff c3166f7 HEAD -- LICENSE LICENSES` empty.
- Backups: slot `backups\slot2\2026-12-21-pass7` 172 files / 2,864,283 B; sum under `backups/` 35,430,296 B (4,335 files).
- Tests (no suites run by this audit except the vault check): JSON logs read `pass: true`; counts guard 48, graph 20, memory 68, config 79, paths web 40, stop 28, logic 20, smoke 35, vault 7 (logs rewritten by the concurrent round-8 test runner with the same PASS results).
- `llama-swap.exe -config config/llama-swap.yaml -validate` exit 0: "config is valid: 7 model(s), 0 peer(s)".
- Vault check (run alone from `the project root` after writing this report): `RESULT: PASS`, exit 0, 7/7; 42 vault notes (1,280,832 bytes); backup bytes 35,430,296; 212 public files scanned (211 before this report); 1,503 log refs checked, 0 missing; 0 unresolved wikilinks; 0 forbidden personal name hits; 0 drive-letter restriction hits; drift floors 20/50/1 met. It rewrote `logs\phase2-vault-check.json`.
- Ports 8080-8089: no listener. No Python or llama process left by this audit.

## 6. Owner decisions (plain list)

1. Revenue cap terms (none set today).
2. Embedding and reranker attribution wording (Qwen).
3. Ornith Qwen3.5 / Gemma 4 notices (Ornith publisher).
4. NVIDIA CUDA Toolkit EULA redistribution terms.
5. Whether the upstream `llama-connect.exe` copyright string is acceptable in a public release.
6. Publish target and handles (no remote set).
7. F2 licence sign-off and F3 fresh-start 6-step proof.

## 7. What this audit wrote

- Wrote only this report: `GamePlan\20-swarm-round8-c-docs.md`.
- The vault check rewrote only the gitignored log `logs\phase2-vault-check.json` (and no project file).
- Changed no project file, config, vault note, script, licence, backup or git state.

What only the owner can settle: the seven decisions in section 6, especially the revenue cap, the two model-licence TODOs, the CUDA EULA terms, the upstream copyright-string decision, the publish target, and the real fresh-start proof and licence sign-off.
