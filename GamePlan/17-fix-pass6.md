# 17. Fix pass 6 report (2026-12-21): round-6 audit fixes

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

No GPU work, no model load, no stack start. Work folder `the project root`. Local commits only, no remote, nothing pushed. Backup before edits: `backups\slot1\2026-12-21-pass6` (manual slot copy: `scripts\backup.py` refuses a second date folder named `2026-12-21` while every rotation slot already holds `2026-12-21`, the same reason fix pass 5 used a manual copy; the main backup `backups\main\2026-12-18` was not touched). Copy: vault 46 files / 1,265,970 B, scripts 95 / 1,414,398 B, config 26 / 68,257 B, website 4 / 94,830 B, `backups-README.md` 2,256 B; destination 172 files / 2,845,711 B; trees matched; backup total 29,720,302 -> 32,566,013 B, under the limit in `scripts/backup.py`; log `logs\fix-pass6-backup.txt`, RESULT: PASS.

Inputs (round-6 read-only reports, kept as written):
- `GamePlan\16-swarm-round6-a-code.md` (CLEAN, 0 FAIL / 3 WARN / 4 NOTE)
- `GamePlan\16-swarm-round6-b-tests.md` (CLEAN, 0 FAIL / 3 WARN / 3 NOTE)
- `GamePlan\16-swarm-round6-c-docs.md` (NOT CLEAN, 2 FAIL / 3 WARN / 4 NOTE)

Line numbers below are after the edits in this pass. "Memory update" means `POST /tools/memory_update`; "J-Space" is the workspace tool service on port 8087.

## 1. Code audit items (`16-swarm-round6-a-code.md`)

| ID | Finding | What was done and why | Where |
| --- | --- | --- | --- |
| C-WARN-1 | `jspace_write_step` cut step text over 8,000 chars silently and still returned `ok: true` | **Fixed.** Over-long step text is now refused with HTTP 400 (`ValueError`), the same as over-long task text; no data is lost and the reply is honest. The module docstring records the limit. Guard suite check: 8,001 chars gives 400, 8,000 chars is stored whole | `scripts\jspace_service.py:14-17,336`; `scripts\phase9_service_guard_test.py:189-199` |
| C-WARN-2 | `memory_update` took an 8,000-char fact while save caps facts at 2,000, and took `tags` with no type, count or length check | **Fixed.** New shared `clean_tags()` is used by save and by update; update text is capped at `MAX_FACT_CHARS` (2,000). Update returns 400 for text over 2,000, non-list tags, more than 50 tags, an empty tag and a tag over 200 chars, with no row change. Memory suite adds 5 HTTP 400 checks in the existing no-side-effect block | `scripts\memory_service.py:252-270,792,1211-1213,1224-1225`; `scripts\phase9_memory_tools_test.py:199-203` |
| C-WARN-3 | J-Space 200-workspace cap had no delete or prune path, so it was a dead end | **Fixed.** `jspace_open` no longer raises "workspace limit reached": when `max_workspaces` files exist, it deletes the oldest workspace file (least recently updated, ties by file time then name) before creating the new one, logs `prune workspace=...`, counts `pruned_total` in `/stats`, and lists removed ids in `pruned_workspaces`. Guard suite runs with `max_workspaces=2` and checks the cap holds and the prune is reported. The J-Space vault note is updated | `scripts\jspace_service.py:231-251,270-291,314,398`; `scripts\phase9_service_guard_test.py:133,200-216`; `vault\40 J-Space\J-Space.md:38,40,83,263` |
| C-NOTE-1 | `Stop-Bubba.cmd` ran `pause` then `exit /b 0`, hiding `stop_bubba.py`'s exit code | **Fixed.** The wrapper now checks `if errorlevel 1`, prints a plain failure line, pauses and exits 1; it exits 0 only when the stop script exits 0. Owner already approved this change. Not executed here (it would call the stop path on the live desktop and pause); checked by reading the file | `Stop-Bubba.cmd:10-17` |
| C-NOTE-2 / T-WARN-1 | Suites shared fixed temp folders, test ports and log paths, so two runs collided | **Fixed.** Every Phase 9 suite uses a per-process temp folder (`..._<pid>`) and per-process loopback ports in 20000–47999 (guard/memory/graph/paths web; stop ownership already used a free port); every suite log is written through a per-run temp name and `os.replace` (guard, graph, memory, config, paths web, stop ownership, logic, smoke, vault check), and the Phase 8 logic temp config name carries the PID. The test port and folder strings inside temp configs are derived from the run folder, not hardcoded. The suites ran sequentially, one at a time | `scripts\phase9_service_guard_test.py:23-38`; `phase9_graph_tools_test.py:22-33`; `phase9_memory_tools_test.py:28-39`; `phase9_paths_web_test.py:25-36`; `phase9_config_validate_test.py:30-40`; `phase9_stop_ownership_test.py:27-36`; `phase8_logic_check.py:16-25,103`; `phase8_smoke.py:22-29,256-257`; `phase2_vault_check.py:216-220` |
| C-NOTE-3 | `phase8_clean_stop.py` opened the live graph and memory DBs with `mode=ro` | **Fixed.** Both opens now use `mode=ro&immutable=1`, the read-only copy form used by the other checks, so no `-wal`/`-shm` sidecar files are made beside the live DBs. Stop-ownership suite adds a static check that the file has two `?mode=ro&immutable=1` opens and no plain `?mode=ro` open | `scripts\phase8_clean_stop.py:112-113,137-138`; `scripts\phase9_stop_ownership_test.py:290-293` |
| C-NOTE-4 | Graph service accepted JSON `true`/`false` (or strings/floats) for `hops` and `k` | **Fixed.** `_hops` and the `k` parse now accept only a true integer (not bool); wrong types return HTTP 400 like the memory service. Graph suite adds 4 checks: bool hops, bool k, string hops and float k all give 400 | `scripts\graph_service.py:759-766,815-823`; `scripts\phase9_graph_tools_test.py:109-118` |

## 2. Tests audit items (`16-swarm-round6-b-tests.md`)

| ID | Finding | What was done | Where |
| --- | --- | --- | --- |
| T-WARN-1 | Stop-ownership suite used a fixed temp folder and log path | **Fixed.** Per-PID `TEST_DIR` and per-run temp log write, same pattern as C-NOTE-2. A parallel run can no longer delete the other run's marker/children files or mix the JSON log | `scripts\phase9_stop_ownership_test.py:28-36` |
| T-WARN-2 | Five vault lines said `config\llama-swap.yaml` is 5,923 bytes; the file is 5,911 bytes | **Fixed.** All five lines now say 5,911 bytes (the live file size). The validate result is still valid | `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:37,108`; `vault\80 Work on the project\Logs\Phase 9 - Log.md:780,808,945` |
| T-WARN-3 | Round-1 docs items C1, C4, C5 were still open and missing from the fix pass 5 left-open list | **Fixed in the docs (C1, C4, C5) and recorded here.** C4 now names `logs\phase4-coding-task-cap4096.json`. C5 now names the fields: server `gpu_after_load` 1521, point `loaded_gpu` 1582, `gpu_before` 626, `logs\phase5-pair-bench.json` point `alone_gpu_rerank`. C1 now says "no log kept; history only". The wider round-1 live/GPU items stay in the open list in section 6 | `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:298,316,1043` |

## 3. Docs audit items (`16-swarm-round6-c-docs.md`)

| ID | Finding | What was done | Where |
| --- | --- | --- | --- |
| D-FAIL-1 | `Start Here.md:3` said "fix passes 1, 2 and 3", missing 3A, 3B, 4A, 4B, 5 | **Fixed.** Line 3, the reading-list item and the Phase 9 line now list passes 1, 2, 3A, 3B, 4A, 4B, 5 and 6; a new Fix pass 6 current-state bullet holds the new counts | `vault\Start Here.md:3,26,49,56` |
| D-FAIL-2 | `Phase 9 - Tests and Benchmarks.md:22` said "Part 3 remains" (the line ref was corrected in fix pass 7) | **Fixed.** The sentence now says Part 3 is complete (2026-12-20) and points to Phase 9 log section 12 | `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md:22` |
| D-WARN-2 | `README.md:21-22` ran the config generator before the model download | **Fixed.** The model download is now the first Install bullet; the copy/root/generator bullet says to run the generator once after the model download. README stays 70 lines and six sections | `README.md:21-22` |
| D-WARN-3 | Notes gave the website as 4 files / 94,022 bytes and smoke as "latest 31/31"; the hash list missed `#folders` | **Fixed.** Current claims now say 4 files / **94,830 bytes** (index 16,710 + CSS 40,164 + JS 37,451 + favicon 505; source `logs\phase8-smoke.json`, 34/34, 2026-12-21): Trainer Website current line and new fix pass 5 record, Fresh Project - Stack lines 19 and 33, Decision test row, Phase 8 - Website lines 23 and 50, Index Phase 8 row (new fix pass 5 record). Trainer Website line 3 now labels 31/31 as dated tabs-pass history and gives current 34/34. The hash list at line 14 now includes `#folders`. Fix pass 1 records stay at 94,022 bytes as history | `vault\60 Website\Trainer Website.md:3,14,32,165-167`; `vault\00 Start here\Fresh Project - Stack.md:19,33`; `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:52`; `vault\80 Work on the project\Phases\Phase 8 - Website.md:23,50`; `vault\Index.md:102` |
| D-NOTE-1 | `GamePlan\README.md:18` (line 21 at pass 6 before the fix pass 17 trim) stopped at round 5 | **Fixed.** The row names `16-swarm-round6-*.md` and `17-fix-pass6.md`; loop row says fix passes 1 to 6. File stays 70 lines | `GamePlan\README.md:18,65` (rows re-pointed after the fix pass 17 trim) |
| D-NOTE-2 | `Memory Overview.md:106` said 52/52 at fix pass 1 | **Fixed.** Now 52/52 at fix pass 2; current counts 68/68 memory and 43/43 guard with fix pass 5 counts kept in brackets; the paragraph also records the fix pass 6 update caps | `vault\30 Memory\Memory Overview.md:106` |
| D-NOTE-3 | `Server and Ports.md:41` still had the old absolute-path manual start command with no redirect | **Fixed.** The block now tells the reader to start with `Start-Bubba.cmd` (launcher log under `logs\`, `START.md` section 6) and stop with `Stop-Bubba.cmd`; the per-service commands below are marked as original Phase notes. No log file name was invented: a first edit named a log that does not exist yet, the vault check caught it, and the text was changed to the launcher log folder | `vault\20 Server and engine\Server and Ports.md:39-43` |
| D-NOTE-4 | `README.md:36` said "START.md step 5" | **Fixed.** Now "`START.md` section 7, step 5" | `README.md:36` |
| D-NOTE-5 | `Phase 9 - Log.md:1091-1099` section 21 table had no later-rerun note | **Fixed.** A later-rerun note after the table says the counts are the section 21 record and points to the current counts section (section 27 after fix pass 8; section 26 held fix pass 7 and section 24 holds fix pass 5). The section 23 and section 24 notes also point to the current counts section (the line refs were corrected in fix pass 7) | `vault\80 Work on the project\Logs\Phase 9 - Log.md:1101,1203,1245` |
| Extra: docs WARN 1 (not in the fix list) | Stale "Still open / Not yet" graph lists named done work | **Fixed too.** Phase 9 Tests note and Benchmarks line 1042 no longer list graph tool chats in B/C/D or note/link update/delete as open; both record them as done (9/9, website 6/6; 20/20) | `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md:39`; `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:1042` |

### Other sync edits

- New vault record: `Phase 9 - Log.md` section 25 (fix pass 6 summary, backup, fresh counts, commit). J-Space note updated for the new step-text 400 and prune-at-cap behaviour (`vault\40 J-Space\J-Space.md:38,40,83,263`). Graph note current counts and hops/k wording updated (`vault\50 Graph\Graph and Graph RAG.md:169,179`). Graph and memory test rows in the Decision note updated for the new checks and per-run test port.
- Run report reference: `logs\fix-pass6-*.out` console copies were kept for each suite; the nine JSON logs and `.txt` logs were rewritten by the fresh runs.

## 4. Fresh logs, counts and checks

All nine no-GPU suites were run **sequentially** with `python -B` from `the project root` on 2026-12-21 after all edits (machine clock). Console copies are `logs\fix-pass6-*.out`.

| Suite | Result | Time (started–finished) | Log |
| --- | --- | --- | --- |
| Service guard | **PASS 43/43** (was 39) | 12:45:17–12:45:23 | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** (was 16) | 12:45:24–12:45:27 | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** (was 63) | 12:45:27–12:45:30 | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | 12:45:30–12:45:30 | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | 12:45:31–12:45:36 | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 26/26** (was 25) | 12:45:36–12:46:00 | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | 12:46:00–12:46:00 | `logs\phase8-logic-check.json` and `.txt` |
| Phase 8 smoke | **PASS 34/34** | 12:46:00–12:46:20 | `logs\phase8-smoke.json` and `.txt` |
| Vault check | **PASS 7/7** (see below) | 12:46:20–12:46:21 then rerun | `logs\phase2-vault-check.json` |

- One guard run at 12:40 failed once with `ConnectionAbortedError` on the first new J-Space check before any check value was wrong; it passed at 12:45 and in a separate rerun. Cause was not isolated; the check code uses the same HTTP helper as the rest of the guard suite. Recorded here so the next audit can look if it happens again.
- Vault check quote after the docs fix (206 public files, before this report): `vault notes: 42 bytes: 1263658`, `public files scanned: 206`, `unresolved wikilinks: 0`, `log refs checked: 1475 missing: 0`, `forbidden personal name hits: 0`, `drive-letter restriction hits: 0`, `RESULT: PASS`, exit 0. Floors met: `{'vault_notes': 20, 'public_files': 50, 'log_refs': 1}`. The check was run again after this report was written: see the final line below.
- `tools\llama-swap\v284\llama-swap.exe -config config/llama-swap.yaml -validate` exits 0: `config is valid: 7 model(s), 0 peer(s)`.
- `config\llama-swap.yaml` and `config\paths.json` were not changed. Live DBs were not edited; the suites hash the live memory and graph DBs before and after (all unchanged, no sidecar files).
- No listener on 8080–8089 (or test ports) was left open; no Python or llama process started by this pass was left. A check after the suites returned `open_ports []` for the stack port map.
- Suites were not run in parallel at any point in this pass.

## 5. Left open (not closed here, with reasons)

Code and test items that need a GPU, a real embed/rerank model, the live stack or a browser:
- **Round-4 N1** router availability stays config-only (no live HTTP probe by design).
- **Round-4 N7 and round-2 W3**: `memory_delete` leaves `raw`, `episodes`, `summaries` rows and `entities.mentions`; `memory_update` does not refresh summaries or re-extract entities. **Real-embed memory edit/delete/search parity** is still not run (no real embed model in this pass).
- **Round-4 N8** memory search reads all chunks; no retention/pruning policy.
- **Round-4 N18** old Phase 3–6 helper/test scripts keep folder/model literals (not in the Start/Stop path).
- **Round-4 N9 PARTLY** (WAL read-only handling — the one residual `phase8_clean_stop.py` open is fixed here; the larger policy stays PARTLY), **N14 PARTLY** (vault check still skips unknown suffixes and scans line-by-line), **N17 PARTLY** (old pass record is history and is not rewritten).
- **Graph service live checks**: model-driven `graph_add_note`/`graph_add_link`/update/delete calls, graph tool chats in Modes B/C/D on the final build, and near-capacity graph storage were not run here.
- **Round-6 tests report live/GPU list** stays open: real-embed memory checks; model-driven tool calls; crash/restart and interrupted writes; Folders tab and six-tab browser checks at all widths; live error paths and concurrency; RAM soak; Mode B budget rerun (kept FAIL against 11250 MiB); Ornith edge prompt live rerun; graph chats in Modes B/C/D; graph capacity; launchers live start/stop run; optional 261k J-Space task.
- **Round-4/round-1 docs items not in this pass's fix list**: fresh-start 6-step proof (N6), `Words List` measurement rows (N4), old closure pointers (N5), raw `nvidia-smi` line (W6), old the project drive paths in historical notes (round-5 NOTE 5), round-1 live items C2/C3/G1–G15 except the doc rows C1/C4/C5 fixed above.
- **Owner decisions**: revenue cap; embedding/reranker attribution wording; Ornith Qwen3.5 / Gemma 4 notices; NVIDIA CUDA EULA terms; upstream `llama-connect.exe` copyright string; publish targets and handles; fresh-start proof and licence sign-off.

No new FAIL or WARN was left from the round-6 lists in sections 1–3. The only deferred new item is the single unreproduced guard `ConnectionAbortedError` noted above (three guard runs this pass: the first new-code run failed once, then it passed twice, including the final 43/43 run).

## 6. Git

Local commits by `MrBubba <mrbubba@localhost>`, no remote, nothing pushed. Pass commit: `18479bacc7d3c463c5b616c12ba67992b6344436` ("Fix pass 6: round-6 audit fixes for code, tests and docs"); a follow-up record commit adds this hash to `vault\80 Work on the project\Logs\Phase 9 - Log.md` section 25 and to this section. The pass commit includes the three round-6 audit reports, this report, the code/tests/docs/vault edits and `Stop-Bubba.cmd`; logs and backups are ignored and stay untracked.

Final vault check after this report was written (`python -B scripts\phase2_vault_check.py`): `RESULT: PASS`, exit 0, 7/7; 42 vault notes (vault bytes are mutable: see `logs/phase2-vault-check.json`); 207 public files scanned; 1,485 log refs checked, 0 missing; 0 unresolved wikilinks; 0 forbidden-name hits; 0 drive-restriction hits; floors 20/50/1. It rewrote `logs\phase2-vault-check.json`.
