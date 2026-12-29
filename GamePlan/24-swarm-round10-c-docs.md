# 24. Swarm audit round 10 - docs, vault and licence (read-only)

Audited: fix pass 9 (`GamePlan/23-fix-pass9.md`), pass commits `17dcb366`, `d7c34cc7`, `2484c7e7`, `b9dafeb1` (HEAD). Work folder `the project root`.
Read-only audit: no project file was changed except this report. No model was loaded, no stack was started, no GPU work was done. No path outside the project was read; none of the blocked external folders was touched. Git at start: branch `main`, HEAD `b9dafeb`, tree clean, 366 tracked files; no remote, nothing pushed. All commits are by `MrBubba <mrbubba@localhost>`.
Line numbers are current at audit time (machine clock 2026-12-21; vault check run alone at 18:20 and again before this report at the audit's start).

## Verdict

**CLEAN: FAIL 0 / WARN 0 / NOTE 4.**

- All eight fix pass 9 claim groups are true in the files and in the fresh logs, with file:line evidence.
- Three NOTEs are small wording and ordering observations. NOTE 4 is an observation about a concurrent round-10 test runner that rewrote the shared suite logs. None contradicts a current count, a licence, a hash, a path rule, a commit or a test result.

## 1. Fix pass 9 claim checks

| # | Claim | Evidence | Result |
| --- | --- | --- | --- |
| 1 | The three round-9 docs warnings are gone: `Start Here.md:3` and `Phase 8 - Log.md:120` say smoke 35/35, and `Start Here.md` reading list reaches pass 9 and section 28 | `vault/Start Here.md:3` says "current smoke 35/35, 2026-12-21" twice (Phase 8 summary and look-pass summary); `vault/80 Work on the project/Logs/Phase 8 - Log.md:120` says "current smoke **35/35 PASS**, 2026-12-21 (34/34 at fix pass 6)" (the old 34/34 claim at `:120` is now labelled history, and `:58` matches). `vault/Start Here.md:26` item 14 lists fix pass 8 and fix pass 9, says "section 27 holds fix pass 8 and section 28 holds fix pass 9; sections 13 to 28". Section 28 starts at `vault/80 Work on the project/Logs/Phase 9 - Log.md:1366`. No vault line still says "current smoke 34" (line-by-line scan). | **PASS.** |
| 2 | Doubled backslashes gone in `Start Here.md`; the dated pass-6 bullet no longer says "Current no-GPU counts" | `vault/Start Here.md` has 54 single backslashes and 0 doubled backslashes (character scan of the whole file). "Current no-GPU" has 0 hits in all 42 vault notes; the pass-9, pass-8, pass-7, pass-6, pass-5 and pass-3A/2 bullets use "Counts at fix pass 9/8/7/6/5" and "counts at fix pass 2" (`vault/Start Here.md:49-54,56`). | **PASS.** |
| 3 | `19-fix-pass7.md` has evidence or softened wording for the 14:31:17 line, labels 211 as history, and has no stale `phase6_common.py` reference | `GamePlan/19-fix-pass7.md:63`: "the test was corrected after that run (no log exists for the correction itself; it happened before the isolation copies at 14:32:39-14:34:52, which passed)". `:87`: "214 public files scanned (211 at the time this report was first written, kept as history; plus the three round-8 reports)". `:20` cites `scripts\phase6_common.py:21-23`; those lines hold `SERVICE_PORT = 8087`, `SERVICE_URL = ...` and `MEMORY_URL = "http://127.0.0.1:8084"`, the real port literals, and the reference is current. The same paragraph keeps the documented open item round-4 N18. | **PASS.** |
| 4 | `21-fix-pass8.md` item 3 points at the real drift and fail-copy code | `GamePlan/21-fix-pass8.md:15` cites `scripts\phase2_vault_check.py:52-59,152-153,227-266,295-301,312`: `:56-59` are `MIN_VAULT_NOTES = 20`, `MIN_PUBLIC_FILES = 120`, `MIN_LOG_REFS = 500`, `MAX_DROP_SHARE = 0.10`; `:152-153` read the previous run JSON; `:224-266` are the previous/current totals, floor and 10% drop block, reset record and details; `:295` and `:301` are the `sg.write_log(..., failed=...)` calls; `:312` is `print("  DRIFT FAIL:", m)`. Line ranges match the code. | **PASS.** |
| 5 | `jspace_service.py` docstring describes the trash-and-restore rule; `Graph and Graph RAG.md` and `Memory Overview.md` put pass-9 text under its own heading | `scripts/jspace_service.py:15-24`: docstring states the all-or-nothing rule (plan every workspace to remove, oldest first; each must be idle; each moves into a trash folder first; on a still-in-use or move failure nothing is deleted, moved files are restored and the reply is HTTP 409; a vanished file is already gone; restore if the new workspace save fails; delete only after a clean save). `vault/50 Graph/Graph and Graph RAG.md:185` has `## Fix pass 9 (2026-12-21): 1 MB drain, clean close and atomic J-Space prune`; `:177` `## Fix pass 7`, `:181` `## Fix pass 8`. `vault/30 Memory/Memory Overview.md:112` has `## Fix pass 9 (2026-12-21): 1 MB drain, clean close and clearer failure logs`; `:104` `## Fix pass 1`, `:108` `## Fix pass 8`. The pass-8 sentence is gone from the memory fix pass 1 paragraph. | **PASS.** |
| 6 | `GamePlan/README.md` lists the round-9 reports and now the pass-9 report | `GamePlan/README.md:21`: the audits row lists `22-swarm-round9-*.md` ("after fix passes 1 to 8 (rounds 1 to 9, three files each)") and closes "`23-fix-pass9.md` is the fix pass 9 report". `:70` loop row: "fix passes 1 to 9 done. Phase 10 publishing next." File is 70 lines. | **PASS.** |
| 7 | Vault drift floors are written as 20 notes / 120 public files / 500 log refs with the 10% drop rule and a documented `--reset-baseline "reason"`, and the teaching notes explain what the floor means and why it is not tight | Floors: `scripts/phase2_vault_check.py:56-59` (20/120/500, `MAX_DROP_SHARE = 0.10`); docstring `:16-30` explains the low absolute floors, the 10% drop rule as the real guard, the `--reset-baseline "short reason"` command, that it skips the drop check for that run only, records `baseline_reset` and appends one JSON line to `logs/phase2-vault-baseline-resets.jsonl`. Vault: `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:53` writes 20 notes / 120 public files / 500 log refs, the 10% drop rule, the reset option and the reset log; `vault/80 Work on the project/Logs/Phase 9 - Log.md:1382` says "floors (the minimum counts that always fail the check) ... the 10% drop limit against the previous recorded run stays as the real guard" and documents the reset command; `vault/Start Here.md:49` says "the vault floors are 20/120/500 with a documented `--reset-baseline REASON`". The empty reset log `logs/phase2-vault-baseline-resets.jsonl` exists (0 bytes, 0 real resets). The run JSON has `drift_floors {vault_notes:20, public_files:120, log_refs:500}`, `max_drop_share 0.1`, `baseline_reset: null`. The deeper "why the floors are low" wording (an honest smaller vault, for example a public package without GamePlan) is in the script docstring, not in a vault note; see NOTE 1. | **PASS**, with NOTE 1. |
| 8 | Counts are true: guard 62/62, graph 20, memory 68, config 79, paths web 40, stop 28, logic 20, smoke 35, vault 7/7, 42 notes, 219 public files, 1,542 log refs, 359 true checks | Fresh JSON logs read at audit start (all `pass: true`, 0 false checks; the guard time is the pass-9 run time in `GamePlan/23-fix-pass9.md`): `logs/phase9-service-guard-test.json` 62/62 (18:17:35-18:17:56); `phase9-graph-tools-test.json` 20/20; `phase9-memory-tools-test.json` 68/68; `phase9-config-validate-test.json` 79/79; `phase9-paths-web-test.json` 40/40; `phase9-stop-ownership-test.json` 28/28; `phase8-logic-check.json` 20/20; `phase8-smoke.json` 35/35; `phase2-vault-check.json` 7/7. Sum: 62+20+68+79+40+28+20+35+7 = **359 true checks**. Vault check run alone by this audit from `the project root`: `RESULT: PASS`, exit 0; 42 vault notes; 219 public files scanned; 1,542 log refs checked, 0 missing; 0 unresolved wikilinks; 0 forbidden personal-name hits; 0 drive-letter restriction hits; floors 20/120/500; `previous_totals` 42/219/1542; backup bytes 42,921,316. `GamePlan/23-fix-pass9.md` and `vault/80 Work on the project/Logs/Phase 9 - Log.md:1410` quote the same 42 / 219 / 1,542 / 359. `vault/Start Here.md:49` and `Decision - Paths and Setup.md:45,52,142` quote the same per-suite counts. | **PASS.** |

## 2. Findings

### FAIL

None.

### WARN

None.

### NOTE 1 - "Why the vault floors are not tight" is in the script docstring, not in a vault note

- **Where:** `scripts/phase2_vault_check.py:52-55` ("low absolute guard rails so an honest smaller vault (for example a public package without GamePlan) still passes. The 10% drop limit ... is the real guard"). The vault notes give the numbers and the rule (`vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:53`, `vault/80 Work on the project/Logs/Phase 9 - Log.md:1382`, `vault/Start Here.md:49`), and the log says a floor is "the minimum counts that always fail the check" and that the 10% drop limit is the real guard, but no vault note states the "honest smaller vault / public package without GamePlan" reason.
- **Why it is only a NOTE:** claim 7's numbers, 10% rule, reset command and floor meaning are all in the vault; only the short "why low" sentence is missing from a teaching note. Optional wording addition in a later docs pass.

### NOTE 2 - `Phase 9 - Log.md:1337` (section 27, history) still says the stop test was fixed at 14:31

- **Where:** `vault/80 Work on the project/Logs/Phase 9 - Log.md:1337`: "the real 14:30 stop failure (`stop_wrapper_checks_exit_code: false`, test fixed at 14:31)".
- **Why it is only a NOTE:** this is the dated section 27 record and matches what `19-fix-pass7.md` said when that pass was written; fix pass 9 softened the report line (`GamePlan/19-fix-pass7.md:63` now says no log exists for the correction itself). No log in `logs/` is stamped 14:31. The report is now cautious and the old vault log line is history; no change is needed for correctness.

### NOTE 3 - Heading order in `Graph and Graph RAG.md` is Fix pass 7, 8, 9, then Fix pass 1

- **Where:** `vault/50 Graph/Graph and Graph RAG.md`: `## Fix pass 7` at `:177`, `## Fix pass 8` at `:181`, `## Fix pass 9` at `:185`, then `## Fix pass 1` at `:189`.
- **Why it is only a NOTE:** claim 5 holds (pass-9 text is under its own heading), and the placement follows the existing file layout. The order is not chronological, so a reader scrolling down goes from pass 9 back to pass 1. Discoverability only.

### NOTE 4 - Observation: another round-10 test runner rewrote the shared suite logs during this audit

- **What was seen:** another runner (round-10 test side) rewrote the shared nine JSON suite logs during and after this audit; the last read at the end of the audit showed the guard run at 18:27:01-18:27:23 instead of the pass-9 run at 18:17:35-18:17:56, with the same PASS counts (`pass: true`, 359 true checks in total). The vault log was rewritten at 18:26:38 with the same counts (42 notes, 220 public files, 1,542 log refs). No listener was on 8080-8089 and no Python or llama process was left when this audit checked at the end.
- **Why it is only a NOTE:** the counts quoted in this report are the pass-9 fresh run quoted in `GamePlan/23-fix-pass9.md` and in `vault/80 Work on the project/Logs/Phase 9 - Log.md:1410`, and the concurrent reruns produced the same counts. The report's line numbers and counts stay true.

## 3. Whole docs set audit

- **README:** `README.md` = 70 lines, six `##` sections at `:7,14,20,26,31,39` (title + intro + six sections). Install order download first (`:21`) then generator (`:22`); memory check points to `START.md` section 7 step 5 (`:36`); revenue cap line `:69`. `GamePlan/README.md` = 70 lines with the round-9 and pass-9 entries (`:21,70`).
- **Vault tree:** 42 `.md` notes; vault root holds only `Start Here.md` and `Index.md` plus the hidden, ignored `.obsidian/`; numbered folders `00 Start here` to `90 Reference`. `git check-ignore -v` confirms `vault/.obsidian/` is ignored by `.gitignore:21` and `GamePlan/.obsidian/` by `.gitignore:22`; both stay out of the package.
- **Vault links and scans** (vault check run alone from `the project root` before this report): `RESULT: PASS`, exit 0, 7/7; 42 vault notes (1,313,073 bytes); 219 public files scanned before this report; 1,542 log refs, 0 missing; 0 unresolved wikilinks; 0 forbidden personal-name hits; 0 drive-letter restriction hits; floors 20/120/500 met; `baseline_reset` null; backup bytes 42,921,316. Re-run after this report was written: `RESULT: PASS`, exit 0, 7/7; 42 notes; 220 public files (219 plus this report); 1542 log refs; 0 hits; 0 drive hits. It rewrote only `logs/phase2-vault-check.json`.
- **VaultTeaching style:** the project rule file `VaultTeaching.md` (19 lines) asks for teaching text for a zero-knowledge reader, accuracy, preserved history and `[[WikiLinks]]`. The pass-9 vault sections follow it: terms are defined at first use (`.trash`, "victim" (a workspace file that must be removed), `Transfer-Encoding: chunked` (a body sent in size-labelled pieces), `SystemExit`, `.fail` copy, drift floor, `--reset-baseline`), and every `[[WikiLink]]` resolves (vault check: 0 unresolved).
- **Licences and notices:** licence files `LICENSE`, `LICENSES/` are unchanged since commit `c3166f7` (`git diff c3166f7 HEAD -- LICENSE LICENSES` empty). The only change since then in the notice set is one wording line in `NOTICE:10` (`GGUF download repo` column name), not a licence text. SHA-256 on disk match the tables for all nine licence files: `LICENSES/README.md:9-11` (llama-swap `59dd6928...`, llama.cpp `94f29bbe...`, LLVM/OpenMP `fdad1758...`) and `LICENSES/models/README.md:7-12` (Qwen3.5 three files `bbedc3fd...`, Ornith `ba0b4cc4...`, embedding/reranker `832dd9e0...`). `NOTICE` and `MODEL-LICENCES.md` name all six shipped models; open owner confirmations stay at `MODEL-LICENCES.md:34,36`, `LICENSES/README.md:32`, `LICENSES/models/README.md:18,21`, `NOTICE:29`.
- **Package:** 366 tracked files (362 at round 9 plus three round-9 reports and `23-fix-pass9.md`); website 4 files / 94,830 bytes (index 16,710 + styles 40,164 + app.js 37,451 + favicon 505); tools 148 files with 33 LFS DLLs; `git remote -v` empty.
- **Forbidden personal name:** 0 hits in tracked text, configs, notes, scripts, vault, GamePlan and commit identities (`git grep -I`); the only hit remains the upstream MIT notice inside the binary `tools/llama.cpp/b13435/llama-connect.exe` (existing owner decision, not text). Vault check 0 hits.
- **Drive restriction:** 0 `C:`-style path hits in tracked text (`git grep -I`); old the project drive paths in dated notes stay, as explained by the reader note `vault/Start Here.md:7`.
- **Running state:** ports 8080-8089 closed; no Python or llama process left at each audit check. A concurrent round-10 runner rewrote the shared suite logs during the audit with the same PASS counts; see NOTE 4.

### Earlier open items (unchanged in pass 9)

| Item | Status | Exact state |
| --- | --- | --- |
| Round-4 N6 fresh-start proof | OPEN | `GamePlan/00-END-GOAL.md:125` F2 `[ ]`, `:127` F3 `[ ]`; needs a real clean-copy 6-step run (owner/live pass). |
| Round-4 N7 binary copyright string | OPEN (owner decision) | One hit in `llama-connect.exe` (upstream MIT notice); 0 in text, notes or commits. |
| Round-4 N8 launcher logs | PARTLY | `Stop-Bubba.cmd:10-15` passes the exit code; `scripts/start_bubba.py:184,231` still open the launcher logs with mode `"w"`. |
| Round-4 N1, N7, N8, N18 (code side) | OPEN | Router availability config-only; `memory_delete`/`memory_update` recall parity needs the real embed model; no retention policy; old Phase 3-6 helper literals. Recorded open in `23-fix-pass9.md` section 3. |
| Round-4 N14, N17 | PARTLY | Vault check scans a fixed suffix set line by line by design; old pass record is history and is not rewritten. |
| Round-4 W6, N4, N5, N10; round-5 NOTE 5 | OPEN (optional/documented) | Raw `nvidia-smi` line not saved (`START.md:11`); `Words List.md:12-13` measured rows; old closure pointer in `Phase 1 - Log.md:76`; old install paths in dated notes stay. |
| J-Space `.trash` after a hard kill | OPEN (recorded) | Handled errors restore moved files; a hard kill between move and save leaves files in `.trash` with no startup sweep (`23-fix-pass9.md` section 3). |

## 4. Owner decisions still blocking publishing

State at this audit; none was changed by pass 9.

| # | Blocker | Exact state |
| --- | --- | --- |
| 1 | Revenue cap wording | None set. `MODEL-LICENCES.md:39-44`, `README.md:69`, `START.md:147` say the owner must decide before publishing. |
| 2 | Embedding and reranker attribution wording | TODO (owner) at `MODEL-LICENCES.md:34`, `LICENSES/README.md:32`, `LICENSES/models/README.md:18`: both repos have no `LICENSE` file; base model `Qwen/Qwen3-0.6B-Base` Apache-2.0 text is stored; confirm extra attribution wording. |
| 3 | Ornith Qwen3.5 / Gemma 4 notices | TODO (owner) at `MODEL-LICENCES.md:36`, `NOTICE:29`, `LICENSES/models/README.md:21`: confirm with the publisher which notices apply. |
| 4 | NVIDIA CUDA DLL terms | Three CUDA runtime DLLs ship without a licence file; the CUDA Toolkit EULA governs use and redistribution and was not read line by line: `LICENSES/NVIDIA-CUDA-EULA-NOTE.md:6`, `LICENSES/README.md:31`, `NOTICE:40`, `START.md:145`, `MODEL-LICENCES.md:50`. |
| 5 | `llama-connect.exe` copyright string | Existing owner decision for a public release under the literal name rule; not a local blocker. |
| 6 | Publish target | No remote; no destination or handles chosen. |
| 7 | Fresh-start F2 / F3 proof | `GamePlan/00-END-GOAL.md:125,127` unchecked; no fresh-start proof log. |

## 5. What needs a GPU, the live stack or the owner

**Needs a GPU or the real embed/rerank model:** real model loads and budgets; real-embed memory edit/delete/search parity; model-driven graph and J-Space tool calls; Ornith edge prompt live rerun; Mode B budget rerun.

**Needs the live stack, a browser or a clean-copy run:** real 6-step fresh start (F2/F3); live launchers and stop path; graph chats in Modes B/C/D; crash/restart and interrupted writes; browser six-tab and Folders checks; live error paths and concurrency; RAM soak; graph capacity; optional 261k J-Space task; `phase9_jspace_fix_check.py` as a pair.

**Needs only the owner:** the seven decisions in section 4 (revenue cap, two model-licence TODOs, CUDA EULA terms, upstream copyright-string decision, publish target, fresh-start and licence sign-off), plus the optional cleanup of NOTE 1-3 in a later docs pass.

## 6. Checks run (read-only) and final state

- Git: HEAD `b9dafeb1bf4ec3dd7f0d08a3b5f339f244fc5c83`; 366 tracked files; one author identity `MrBubba <mrbubba@localhost>`; no remote; tree clean before this report.
- Four pass-9 commits inspected: `17dcb366` (28 files changed, code, tests, docs, vault and the round-9 reports plus `23-fix-pass9.md`), `d7c34cc7` (record commit: report and section 28 hash), `2484c7e7` (auditor follow-up: vault pointers, refs, docstrings), `b9dafeb1` (record commit: follow-up hash and final vault check).
- Suite logs (read at audit start, all `pass: true`; later rewritten by a concurrent round-10 runner with the same PASS counts, see NOTE 4): guard 62/62, graph 20/20, memory 68/68, config 79/79, paths web 40/40, stop 28/28, logic 20/20, smoke 35/35, vault 7/7; 359 true checks in total.
- Vault check before this report (run alone from `the project root`): `RESULT: PASS`, exit 0, 7/7; 42 vault notes, 1,313,073 bytes; backup bytes 42,921,316; 219 public files; 1,542 log refs, 0 missing; 0 unresolved links; 0 forbidden-name hits; 0 drive hits; floors 20/120/500, 10% drop limit, `baseline_reset` null. Re-run after this report was written: `RESULT: PASS`, exit 0, 7/7; 42 notes; 220 public files (219 plus this report); 1,542 log refs; 0 hits; 0 drive hits. It rewrote `logs/phase2-vault-check.json`.
- Licence hashes: on-disk SHA-256 equal the table values for all nine licence files under `LICENSES/` and `LICENSES/models/`; `LICENSE` and `LICENSES/` unchanged since `c3166f7`.
- State: ports 8080-8089 closed; no Python or llama process left at each audit check (about 18:20 and again at 18:27).

## 7. What this audit wrote

- Wrote only this report: `GamePlan\24-swarm-round10-c-docs.md`.
- The vault check rewrote only the gitignored log `logs/phase2-vault-check.json`.
- Changed no project file, config, vault note, script, licence, backup or git state.

What only the owner can settle: the seven decisions in section 4, especially the revenue cap, the two model-licence TODOs, the CUDA EULA terms, the upstream copyright-string decision, the publish target, and the real fresh-start proof and licence sign-off.

Report location: `GamePlan\24-swarm-round10-c-docs.md`.
