# 15. Fix pass 5 report (2026-12-21): round-5 audit fixes

No GPU work, no model load, no stack start. Work folder `the project root`. Local commits only, no remote, nothing pushed. Backup before edits: `backups\slot1\2026-12-21-pass5` (manual copy; every rotation slot already held `2026-12-21`, so `scripts/backup.py` would refuse a duplicate date; the main backup was not touched; vault 46 files / 1,252,276 B, scripts 95 / 1,398,843 B, config 26 / 68,257 B, website 4 / 94,601 B, `backups-README.md` 10,486 B; trees matched; log `logs\fix-pass5-backup.txt`; backups total 29,728,532 bytes, inside the limit in `scripts/backup.py`).

Inputs (round-5 read-only reports, kept as written except one wording line noted under docs NOTE 5):
- `GamePlan\14-swarm-round5-a-code.md` (CLEAN, 0 FAIL / 3 WARN / 4 NOTE)
- `GamePlan\14-swarm-round5-b-tests.md` (NOT CLEAN, FAIL 1 / WARN 3 / NOTE 1)
- `GamePlan\14-swarm-round5-c-docs.md` (NOT CLEAN, FAIL 1 / WARN 3 / NOTE 5)

Line numbers below are after the edits in this pass.

## 1. Code report (`14-swarm-round5-a-code.md`)

| Item | Finding | What was done | Where |
| --- | --- | --- | --- |
| WARN 1 | A bad `--date` called `fail()` before it was defined and crashed with a traceback, with no fail log | **Fixed.** `log_file`, `lines` and `def fail` now come before the two date checks; a bad shape or impossible date exits 1 with a `RESULT: FAIL` log line and no traceback | `scripts\backup.py:106-128`; evidence `logs\fix-pass5-backup-baddate.out`, `logs\fix-pass5-backup-baddate2.out` |
| WARN 2 | Auto-split text silently dropped facts after 50 and still returned `ok: true` | **Fixed.** `split_facts` raises `ValueError` when the split has more than `MAX_FACTS` parts; `POST /tools/memory_save` returns 400 with no side effect. Tests: 55-sentence HTTP save expects 400, 51-sentence save is in the over-cap list, direct 51-sentence split raises and 50 passes | `scripts\memory_service.py:223-254`, call at `:767`; `scripts\phase9_memory_tools_test.py:178,342-347` |
| WARN 3 | Unload could report success without confirmation: `/running` shape not required, `running` reported `[]` when unknown, POST route always 200, browser never checked `res.ok` | **Fixed.** `swap_running_shape()` requires a JSON list; `unload_models()` requires llama-swap `/health` status ok and the `/running` list shape before the POST, confirms when `/running` is a list and empty, sets `ok = (post_status == 200 and confirmed)`, returns `running: null` plus `error` when unknown; the route returns 502 when not ok and 200 only when confirmed; `chat()` requires health status ok and the `/running` shape; the page checks `res.ok === true` and shows a "not confirmed" error when `running` is null | `scripts\website_service.py:134-146,788-820,949-1005,1175-1178`; `website\app.js:814-834`; tests `scripts\phase9_paths_web_test.py:67-220` (9 checks) |
| NOTE 1 | Five clean-stop helpers logged whole-drive used space as backups size | **Fixed.** All five use `bk.dir_bytes(ROOT / "backups") // 1024`; a new test compares `backup.dir_bytes` with a direct folder walk and the static check rejects `shutil.disk_usage` | `scripts\phase9_clean_stop_part2a.py:156`, `scripts\phase9_clean_stop_part2b.py:232`, `scripts\phase9_clean_stop_mem_end.py:184`, `scripts\phase9_clean_stop_jspace_fix.py:323`, `scripts\phase9_clean_stop_part3.py:225` (full helper names and current lines, fix pass 17 audit follow-up); `scripts\phase9_stop_ownership_test.py:284` |
| NOTE 2 | Port literals in `phase3_common.py` and `phase2_common.py`; `phase3_common.health_ok` accepted any 200; both files were outside the literal-port test | **Fixed.** `FRONT`, `DIRECT` and `PORT` come from `sg.PORTS`; `health_ok` calls `sg.swap_healthy` on the llama-swap port and `sg.service_healthy` otherwise (real JSON health, plus `/running` shape on 8080); both modules are in `stack_modules`; new checks prove a plain 200 text reply and a JSON `status: starting` reply are refused and a JSON `status: ok` reply passes | `scripts\phase3_common.py:32-33,170-179`, `scripts\phase2_common.py:21,31`; `scripts\phase9_config_validate_test.py:224-225,299-306` |
| NOTE 3 | Initial HTML button still said "Unload all models" | **Fixed.** Button and footnote now say "Unload llama-swap models" and "Unload llama-swap" | `website\index.html:219,224` |
| NOTE 4 | Memory model flags were not checked for newlines and quotes | **Fixed.** The memory loader checks `mode_flag`, `common_flags`, `gpu_flags` and `cpu_flags` are proper lists of strings and calls `check_flags`; `alias` must be a non-empty string with no newline or double quote | `scripts\phase3_slot_config.py:226-235`; tests `phase9_config_validate_test.py:127-133` (79/79) |

### Round-4 code items after this pass

| Round-4 item | State | Reason / proof |
| --- | --- | --- |
| W3 website status and unload accept any 200 | **CLOSED** | Unload and chat now require llama-swap health and `/running` shape (WARN 3 above). |
| N2 generator input weaknesses | **CLOSED** | Memory flags and alias now go through `check_flags` / alias checks (NOTE 4 above). |
| N3 `backup.py` date shape, stale stage, README | **CLOSED** | Date checks report cleanly (WARN 1); `backups\README.md` rewritten (path from `config\paths.json`, neutral owner-rule wording, stale duplicate paragraph removed, pass-5 record added). |
| N9 WAL read-only / helpers / `du` | **PARTLY** (stays) | `du` is fixed (NOTE 1). The SQLite read stays `PRAGMA query_only=ON` on purpose: tested on temp copies this pass, `mode=ro` leaves `-shm`/`-wal` sidecars on this Windows SQLite build, and `immutable=1` can ignore WAL content. A comment now records that reason (`scripts\website_service.py:620-622`). |
| N10 stale backup README and manual start command | **CLOSED** | `backups\README.md:1-23` rewritten; the manual start command is `START.md` and was checked by the docs pass. |
| N12 memory child ownership details | **CLOSED** | `memory_service._cleanup_stale_children` requires the exact `tools\llama.cpp\b13435\llama-server.exe` image path and a non-empty recorded model (`scripts\memory_service.py:493-506`); `stop_bubba.stop_memory_children` compares the exact image path through `_norm` (`scripts\stop_bubba.py:123-124`). Mocked refusal checks: `phase9_stop_ownership_test.py:141-149,175-190` (wrong path and missing model leave the listener alive). |
| N1 router availability config-only | **OPEN** (left) | Documented behavior; a live HTTP probe would change router contract and needs its own tests and a GPU pass. |
| N7 memory delete orphan rows / update summaries | **OPEN** (left) | Touches recall quality and summaries; needs the real embed model (GPU pass) to prove search parity after update/delete. |
| N8 memory search reads all chunks; no retention | **OPEN** (left) | Works as designed for the current data size; a retention or pruning policy is a design/owner choice and a change needs real-model recall reruns. |
| N14 vault check skips unknown suffixes and line-wrapped names | **PARTLY** (stays) | Backslash refs are checked; the `TEXT_EXT` filter and line-by-line scan are unchanged. The new drift floors close the collapse risk (see tests NOTE 1). |
| N17 commit attribution mismatch (historical) | **PARTLY** (stays) | The old pass record is history and is not rewritten; this pass uses one clean local commit (plus a small follow-up that records its hash). |
| N18 old phase scripts keep folder/model literals | **OPEN** (left) | Not in the Start/Stop runtime path. `phase2_common.py` now takes `PORT` from the port map; other old phase helpers are left for a cleanup pass to keep this pass focused. |

### Post-audit fixes (one auditor run, 2026-12-21)

The single post-pass auditor run found three worthwhile code items and a few wording and reference items; all were fixed and rechecked (`logs\fix-pass5-audit-fixes.txt`, RESULT: PASS):

- `scripts\backup.py:199-209`: slot rotation now clears every child of the rotated slot (dated backups and manually copied folders alike). Before, a manual folder such as `slot1\2026-12-21-pass5` stayed in the slot while `total_after` counted it as removed. A temp-folder simulation with a manual folder in slot1 shows the slot holds only the new date, and the reported total plus the README record appended after it equals the actual folder size.
- `scripts\memory_service.py:223-249`: the three inner `len(out) > MAX_FACTS` breaks in `split_facts` are replaced by the single check at the end (text is capped at 8,000 chars); 50 sentences give 50 facts and 51 sentences raise `ValueError`.
- `website\app.js:826-834`: the unreachable `res.running === null` branch was removed. A non-2xx reply is thrown by `fetchJson` with the server error text and shown by the catch; a 200 reply that is not confirmed shows the "not confirmed" text (the 502 reply carries the same text).
- Wording and references: `vault\Start Here.md:54` now says backups follow `scripts/backup.py`; `backups\README.md` no longer lists slot counts; the stale line citation (`Phase 9 - Log.md:805,1169`) and the suite-run time sentence in this report were corrected.
- Not changed (design suggestions, no defect): the health plus `/running` check stays inline in `chat()` and `unload_models()`; the unload and chat fake-upstream checks stay in `phase9_paths_web_test.py`; the Log section 24 summary stays detailed.

## 2. Tests report (`14-swarm-round5-b-tests.md`)

| Item | Finding | What was done | Where |
| --- | --- | --- | --- |
| FAIL 1 | Stale current suite counts (52/52, 61/61, 30/30, 16/16) in the Decision note and vault notes | **Fixed.** Current lines show memory 63/63, config 79/79, paths web 40/40, stop ownership 25/25 (guard 39/39, graph 16/16, logic 20/20, smoke 34/34, vault 7/7); earlier counts stay only as dated history | `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:30,31,36,37,45-53,62,64,66,83`; `vault\Start Here.md:49,53-55`; `vault\Index.md:23,103,106`; `vault\30 Memory\Memory Overview.md:106`; `vault\50 Graph\Graph and Graph RAG.md:85` |
| WARN 1 | `13-fix-pass4-b-docs.md:58` claimed 198 files / 1,436 refs matched the kept log | **Fixed.** Line rewritten: stable counts only (7/7, 42 notes, zero errors); 198/1,436 marked as the pass-4B run and superseded by the pass-4A and pass-5 reruns of the same log | `GamePlan\13-fix-pass4-b-docs.md:58` |
| WARN 2 | Memory test opened the live DB without `immutable=1`, creating or touching `memory.db-shm` | **Fixed.** Live DB is opened with `mode=ro&immutable=1`; a new check compares `-wal`/`-shm` presence before and after. Stale `memory\memory.db-shm` and the empty `-wal` from earlier tests were removed; after the fresh 63/63 run `memory\` holds only `memory.db` and the hash is unchanged | `scripts\phase9_memory_tools_test.py:9,102-103,387-389` |
| WARN 3 | Dummy-parent check was self-referential and never called project helper code | **Fixed.** `stop_bubba.py` now has `python_process_lines()` and `other_python_processes()` (excludes own PID and `os.getppid()`); the five clean-stop helpers call them. The test starts a child Python process that imports `stop_bubba`, calls both real helpers, and proves the test's PID is in the full list but not in the "other" list, and the child's own PID is excluded. The static check stays and also requires `sb.other_python_processes()`, `bk.dir_bytes(`, `PRAGMA query_only=ON` and no `du`/`shutil.disk_usage`/`LISTENING` | `scripts\stop_bubba.py:152-176`; helpers `scripts\phase9_clean_stop_part2a.py:102`, `scripts\phase9_clean_stop_part2b.py:116`, `scripts\phase9_clean_stop_mem_end.py:109`, `scripts\phase9_clean_stop_jspace_fix.py:122`, `scripts\phase9_clean_stop_part3.py:113`; test `scripts\phase9_stop_ownership_test.py:244-284` |
| NOTE 1 | Counts can collapse to 1 note / 0 refs and still pass 7/7 | **Fixed.** Drift floors added: at least 20 vault notes, 50 public files and 1 log ref; floors are printed and stored in the JSON details. The collapsed-vault plant (1 note, 0 refs) now exits 1 and names `vault_notes_found` and `vault_log_refs_exist`. A per-suite expected-count map was not added; the recorded check counts are in section 4 and in `Phase 9 - Log.md` section 24 | `scripts\phase2_vault_check.py:37-39,195-201,222` |

Round-4 tests items: T1, T2, T3, T4, T6 and T7 stay CLOSED; T5 is now CLOSED (the dummy-parent check calls the real helper code).

## 3. Docs report (`14-swarm-round5-c-docs.md`)

| Item | Finding | What was done | Where |
| --- | --- | --- | --- |
| FAIL 1 | Current test counts in public vault notes contradicted the logs | **Fixed.** See tests FAIL 1 above; every current line matches the fresh pass-5 logs | vault notes listed above; `logs\phase9-*.json`, `logs\phase2-vault-check.json` |
| WARN 1 | Owner backup-rule wording and stale owner path wording in public notes | **Fixed.** Public notes now say the size limit is enforced in `scripts\backup.py` (owner rule stays only in `private\machine-rules.md`); `config/paths.json` root is described as `"."`; the old archive and folder names were removed from the vault organization log; `backups\README.md` no longer states slot counts or the size limit | `Decision - Paths and Setup.md:9,21,33`; `Start Here.md:54`; `Phase 9 - Log.md:805,1169`; `Vault Organization Log - 2026-12-18.md:37`; `backups\README.md:1-23` |
| WARN 2 | Phase 9 Log still said the NVIDIA DLLs "are redistributable" | **Fixed.** Line now says the NVIDIA CUDA Toolkit EULA governs use and redistribution, notes that fix pass 4B corrected the note, and records that the earlier wording was removed | `Phase 9 - Log.md:890` |
| WARN 3 | Stale pass summaries and missing `GamePlan` row for fix pass 4A | **Fixed.** Pass lists now include 3A, 3B, 4A, 4B and 5; `GamePlan\README.md` row covers `13-fix-pass4-a-code-tests.md`, `14-swarm-round5-*.md` and `15-fix-pass5.md`; still 70 lines | `Start Here.md:26`; `Index.md:23,103,106`; `GamePlan\README.md:18,65` (rows re-pointed after the fix pass 17 trim; the file was 70 lines at pass 5) |
| NOTE 1 | `.gitignore` `models/` also ignored `LICENSES/models/` | **Fixed.** Changed to `/models/`. `git check-ignore -v --no-index LICENSES/models/README.md` prints nothing; `git check-ignore -v --no-index models/x.gguf` reports `.gitignore:4:/models/` | `.gitignore:4` |
| NOTE 2 | `NOTICE:10` said "last column"; `README.md:8` said "quantizer is named" | **Fixed.** `NOTICE` says the `GGUF download repo` column; `README.md` says "used as downloaded; the publishing repository is named in NOTICE"; README stays 70 lines and six sections | `NOTICE:10`; `README.md:8` |
| NOTE 3 | Old phase helper hard-coded two drive letters | **Fixed.** Drives are listed from `c.ROOT.anchor` and `c.MODELS.anchor` | `scripts\phase4_clean_stop.py:62-64` |
| NOTE 4 | Historical tables point to logs whose counts changed | **Done.** History notes added in the dated sections pointing to `Phase 9 - Log.md` section 24; old tables keep their pass-dated counts | `Phase 9 - Log.md:812,914,1202`; `Decision - Paths and Setup.md:83` |
| NOTE 5 | Old `...` paths remain in older vault notes | **Left (optional).** The reader notes at `Start Here.md:7` and `Index.md:5` explain them; history is kept. One wording line in the new round-5 docs report (`14-swarm-round5-c-docs.md:141`) was reworded so the public drive-letter check passes; its findings are unchanged. | `Start Here.md:7`; `Index.md:5` |

## 4. Fresh logs, counts and checks

All nine no-GPU suites and the download harness were rerun on the final files after the audit fixes, with `python -B` from `the project root` on 2026-12-21 (machine clock; started times are in each JSON log); console copies are `logs\fix-pass5-*.out`.

| Suite | Result | Log |
| --- | --- | --- |
| Service guard | **PASS 39/39** | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 16/16** | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 63/63** (was 60) | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** (was 73) | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** (was 31; `non_bool_checks: []`) | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 25/25** (was 21) | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | `logs\phase8-logic-check.json` and `.txt` |
| Phase 8 smoke | **PASS 34/34** | `logs\phase8-smoke.json` and `.txt` |
| Vault check | **PASS 7/7** (floors met; 42 notes; 0 unresolved links; 0 missing log refs; 0 forbidden name hits; 0 drive-restriction hits; mutable totals in the JSON log) | `logs\phase2-vault-check.json` |
| Download harness | **PASS**, 12 cases, 55 assertions, 0 failures | `logs\phase9-download-test.txt` |

- Negative checks (`logs\fix-pass5-negative-checks.txt`, RESULT: PASS): a broken copy of each of the nine suites exits 1 and names the broken check (guard 3 checks, graph, memory, config, paths web, stop ownership dummy-parent, logic, smoke, download harness 12 failed assertions); the collapsed-vault plant exits 1; missing backslash and forward-slash log refs fail and name the missing file; the forbidden-name plant and the drive-rule plant fail with 1 hit at the planted line; bad backup dates exit 1 with a `RESULT: FAIL` log. Scratch files were removed. The negative checks ran before the audit-fix edits; the edited code paths were rechecked by the post-audit checks above.
- Post-audit checks (`logs\fix-pass5-audit-fixes.txt`, RESULT: PASS): backup rotation with a manual folder in a slot, `split_facts` 50/51 boundaries, `node --check website\app.js` exit 0 and the unload branch check.
- Live DB hashes unchanged: `memory\memory.db` `6356f90e...`, `graph\graph.db` `03143c71...`; `memory\` and `graph\` hold only their database file; no port 8080-8089 or 18080-18089 open before or after; no Python or llama process left.
- `llama-swap.exe -config config/llama-swap.yaml -validate` exits 0: `config is valid: 7 model(s), 0 peer(s)`. `config\llama-swap.yaml` and `config\paths.json` (`root` `"."`) are unchanged.
- `python -B scripts\phase2_vault_check.py` after all edits: PASS 7/7. README 70 lines; `GamePlan\README.md` 70 lines.

## 5. Left open and owner decisions

- **Left open in code, with reasons:** N1 (router availability stays config-only), N7 (memory delete orphan rows / summary refresh; needs real embed model), N8 (memory search reads all chunks, no retention policy), N14 (vault check suffix/line-wrap limits), N17 (historical pass record not rewritten), N18 (old phase scripts keep folder/model literals).
- **Needs the owner:** revenue cap; embedding and reranker attribution wording (Qwen3-Embedding-0.6B, Qwen3-Reranker-0.6B); Ornith Qwen3.5 / Gemma 4 upstream notices; reading of the NVIDIA CUDA Toolkit EULA redistribution terms (beyond removing the "are redistributable" line); the upstream `llama-connect.exe` copyright string decision; publish targets and handles (nothing pushed, no remote set); the real 6-step fresh-start proof before ticking END GOAL F2/F3; optional items (one raw `nvidia-smi` line in a public log, `Stop-Bubba.cmd` exit code and launcher log append mode, Words List measurement rows, old closure pointers).
- **Not checked (needs GPU or a live stack):** real stack start and stop, real llama-swap unload and chat, real memory child start/stop on 8085/8086, real-embed memory edit/delete and recall, model-driven tool calls, the website chat matrix and browser checks, Mode B budget rerun.

## 6. Git

Local commits by `MrBubba <mrbubba@localhost>`: pass commit `19dece1` (code, tests, docs, vault, round-5 reports and this report), record commit `ec72a66` (adds the hash to `vault\80 Work on the project\Logs\Phase 9 - Log.md` section 24 and to this report), and a post-audit fix commit (backup rotation, `split_facts` cleanup, unload UI branch, wording and reference fixes). Nothing pushed; no remote.
