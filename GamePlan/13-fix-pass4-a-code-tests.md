# Fix pass 4A — code and no-GPU tests (2026-12-21)

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Scope: close the code WARNs and the safe, small code NOTEs in `GamePlan/12-swarm-round4-a-code.md`, close the test WARNs, NOTEs and stale counts in `GamePlan/12-swarm-round4-b-tests.md`, rerun the nine no-GPU suites, and update the vault in the same pass. The separate docs pass (`GamePlan/13-fix-pass4-b-docs.md`, commit `c3166f7`) landed first and already fixed T1–T3 and T7 in the vault and docs.

Backup before edits: `backups/slot1/2026-12-21` (oldest slot rotated; log `logs/backup-20261220-231306.txt`; all backups 26.9 MB, under 400 GB; main backup kept). No GPU work, no model load, no stack start. No port left open, no test process left running. Temp files removed.

## 1. Code items

| Item | Status | Where fixed / current state |
| --- | --- | --- |
| W1 port literals in helper modules and generator | **CLOSED** | `scripts/service_guard.py:116-117` (`PORTS`, `FIXED_PORTS`); generator reserved sets `scripts/phase3_slot_config.py:81-89` (and `:221`, `:247`, `:284`, `:327`), flags check `:92`; `scripts/phase5_common.py:23-25`; `scripts/phase7_common.py:24-27,154`; `scripts/phase8_common.py:21,120`; `scripts/router.py:53-54,59,73,104`; `scripts/memory_service.py` uses `sg.PORTS` for the swap port and messages; `scripts/service_guard.py:251` `swap_healthy(port=None)` defaults from the map. Test: `scripts/phase9_config_validate_test.py:276` `stack_modules_no_literal_ports` passes; no `808x` literal remains in the six modules (grep). |
| W2 `phase2_common.stop_all_llama` kills by image name | **CLOSED** | `scripts/phase2_common.py:113-123` delegates to `stop_bubba.stop_recorded_processes` (no `taskkill`). `scripts/phase9_stop_ownership_test.py:164-166` adds `phase2_common.py` to `stop_sources`; check `scripts/phase9_stop_ownership_test.py:269-270` `phase2_common_stop_uses_recorded_pids`. |
| W3 website status/unload accept any 200 | **CLOSED** | `scripts/website_service.py:486` (`health_payload_ok`, `swap_health_ok`); status swap check `:501`; tool-service status `:548`; unload `:943`. Tests: `scripts/phase9_config_validate_test.py:247-258` (five website health checks). |
| N1 router availability is config-only | **OPEN** (left; behavior matches docstring) | `scripts/router.py:39-63,147-149`; config test `router_rule6_real_state_*` still checks the config-based behavior. |
| N2 generator input weaknesses | **CLOSED** | `scripts/phase3_slot_config.py:106` (`check_flags`: non-empty strings, no newline/quote), `:145-175` `load_ornith` entry checks (key/name/ctx/mtp/ctx integer, path), `:167` entry object non-empty, `:242` quoted alias in generated command. Config tests: `rejects_ornith_entry_ctx_string`, `rejects_ornith_entry_mtp_string`, `rejects_ornith_entry_name_missing`, `rejects_ornith_flag_newline`, `generated_alias_is_quoted` (`scripts/phase9_config_validate_test.py:299`). |
| N3 `backup.py` date, stale stage, README | **CLOSED** | `scripts/backup.py:105-113` date shape + real date + prune stale `.backup-stage-*`; README record appended after a successful backup (`:151-160`, log record). |
| N4 `.gitignore` cache rules | **CLOSED** | `.gitignore` lines 6-7 add `__pycache__/` and `*.pyc`. |
| N5 chat error history and no client timeout | **CLOSED** | `website/app.js:92-105` (`fetchJson` AbortController + timeout), `:764` chat timeout 305000 ms, `:771-776` error history entry kept with the error bubble. |
| N6 unload button label | **CLOSED** (renamed) | `website/app.js:402,809` label "Unload llama-swap models" (the memory pair is unloaded separately; unload still calls llama-swap only, as documented). |
| N7 memory delete orphan rows / update summaries | **OPEN** (left; larger behavior change) | `scripts/memory_service.py:1187-1262` update/delete paths unchanged for raw/episodes/summaries/entities/searches rows. |
| N8 memory search reads all chunks, no retention | **OPEN** (left; design change) | `scripts/memory_service.py:919-1015` search still scores all joined chunks; no retention prune. |
| N9 WAL read-only / old helpers read-write open and `du` | **CLOSED** | `scripts/website_service.py:594-612` graph read uses `PRAGMA query_only=ON`; all five `scripts/phase9_clean_stop_*.py` helpers use `PRAGMA query_only=ON` (`part2a:150`, `part2b:168`, `mem_end:161`, `jspace_fix:182`, `part3:165`), `sg.port_open`/`sg.port_owner` from `sg.FIXED_PORTS`, and `shutil.disk_usage` instead of `du`. |
| N10 stale backup README and manual start command | **OPEN** (docs prose; docs pass scope) | `backups/README.md` and `vault/20 Server and engine/Server and Ports.md` manual start line unchanged by the code pass. `backup.py` now appends new records to `backups/README.md`. |
| N11 long split facts; uncapped session/source/tags | **CLOSED** | `scripts/memory_service.py:219-245` (`MAX_FACT_CHARS=2000`, `MAX_FACTS=50`, `split_facts` clips/chunks long parts), `:760-779` (session/source max 200 chars, tags max 50 items of max 200 chars). Tests: `phase9_memory_tools_test.py` adds 5 bad-HTTP checks, `split_facts_clips_long_part`, `save_long_text_split_ok`. |
| N12 memory child ownership details | **CLOSED** | `scripts/stop_bubba.py:270-335` (`stop_memory_children`: dict entry, model match, `port_owner`, dead-entry prune); `scripts/memory_service.py:398-480` (`_forget_child` tolerates non-int keys, `_process_command` reads the command line, `_cleanup_stale_children` uses `sg.port_owner` + image + model path + port and prunes dead entries). Test: `stale_child_dead_entry_pruned` and stop-ownership 21/21. |
| N13 corrupt PID file crashes stop | **CLOSED** | `scripts/stop_bubba.py:290` `_save_children`/dict checks; `stop_recorded_processes` validates dict values. Test: `corrupt_pid_file_values_refused` (`scripts/phase9_stop_ownership_test.py:272-286`). |
| N14 vault check skips unknown suffixes / line-wrapped names | **PARTLY** | Backslash normalisation fixed (`scripts/phase2_vault_check.py:144`); still scans `TEXT_EXT` only and line by line (unchanged, see note). |
| N15 `read_paths` outside-root / test name | **CLOSED** | `scripts/bubba_paths.py:34-70` `read_paths` now resolves and refuses values outside the root (UNC and `..` already refused); `scripts/phase9_paths_web_test.py:320,322` `bp.read_paths`; `scripts/phase9_paths_web_test.py:321,323` `bp.load_paths`; both checks pass. |
| N16 guard/config tests clean temp only at end | **CLOSED** | `scripts/phase9_service_guard_test.py:94` and `scripts/phase9_config_validate_test.py:46` register `atexit` cleanup of `TEST_DIR`. |
| N17 commit attribution mismatch | **PARTLY** (historical record only) | Old pass hash record not rewritten; this pass's own report and Phase 9 log section 23 carry the true state (commit hash in the final report). |
| N18 old phase scripts keep folder literals/model literal | **OPEN** (left; not in runtime start/stop path) | Old phase scripts (`phase2_common.py`, `phase6_common.py`, older clean-stop helpers) unchanged in folder/literal use; not in the nine-suite runtime path. |

## 2. Test and vault items (round 4 tests audit)

| Item | Status | Where fixed / current state |
| --- | --- | --- |
| T1 vault notes count stale at 41 | **CLOSED** | Fixed by docs pass commit `c3166f7`: `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:53` no longer quotes mutable totals; it points to `logs/phase2-vault-check.json` (fresh log has 42 notes). |
| T2 "561 log refs" stale | **CLOSED** | Same docs pass entry removed the mutable total; fresh vault check counts all backslash + forward-slash refs and reports 0 missing. |
| T3 Phase 8 smoke 31/31 quoted as current | **CLOSED** | Docs pass commit `c3166f7` marks `vault/60 Website/Trainer Website.md:115,123` and `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:1043` as old count, old log overwritten, current 34/34 (2026-12-21); current log `logs/phase8-smoke.json` has 34/34. |
| T4 keep download harness in repo | **CLOSED** | `scripts/test_download_scripts.py` kept under `scripts/`; runs 12 synthetic cases (55 assertions, local HTTP server on 127.0.0.1, no external network, temp under `bp.TEMP`); default log `logs/phase9-download-test.txt` (PASS, 55 asserts, 0 failures, 2026-12-20 23:26:19). |
| T5 parent PID excluded; dummy-parent check | **CLOSED** | Five `scripts/phase9_clean_stop_*.py` helpers exclude the parent PID by reading the parent PID (`os.getppid()`) instead of counting all Python processes; `scripts/phase9_stop_ownership_test.py:206-247` adds `dummy_parent_excluded_from_python_count` and `clean_stop_helpers_parent_pid_read_only`. Stop suite 16 -> 21 checks. |
| T6 backslash log refs not checked | **CLOSED** | `scripts/phase2_vault_check.py:144-146` matches both separators and normalises `\` to `/` before globbing. Fresh run missing 0; all vault refs resolve (1,436 at docs-pass check; totals in the JSON log). |
| T7 mutable totals in docs | **CLOSED** | Docs pass commit `c3166f7` keeps only stable 7/7 and zero counts in docs; this report and Phase 9 log quote fresh numbers and point totals to `logs/phase2-vault-check.json`. |

## 3. Extra test-stability fixes found while rerunning

- `scripts/phase9_graph_tools_test.py:63-64`: the read-only live-DB backup now uses `immutable=1`, so the test no longer creates `-wal`/`-shm` sidecar files on `graph/graph.db` (the live-hash check `live_graph_db_unchanged` failed when sidecars were absent after the config root change; now 16/16 and no sidecars left).
- `scripts/phase9_paths_web_test.py:80`: expected root uses `bp.resolve_root(raw_tmp)` so the paths test accepts the committed `root: "."` in `config/paths.json` (docs pass `c3166f7`); check `get_paths_has_root_and_labels` passes.
- `config/llama-swap.yaml`: kept the docs pass relative-path form (`tools/...`, `models/...`, header note) and added the generator's quoted aliases. `tools/llama-swap/v284/llama-swap.exe -config config/llama-swap.yaml -validate` reports `config is valid: 7 model(s), 0 peer(s)`. Note: the generator still emits absolute quoted paths in its output (config test `generated_quoted_absolute_*` requires this); whether the generator should emit relative paths is left as the docs pass open question.

## 4. Fresh no-GPU suite numbers

All run with `python -B` from `the project root` after the final code/test edits. Machine log times 2026-12-20 23:35–23:38 (vault date 2026-12-21). No GPU, no model, no stack start. Ports 8080–8089 and 18084/18087–18089 closed before and after.

| Suite | Log | Started–finished (log) | Checks | Exit |
| --- | --- | --- | --- | --- |
| `scripts/phase9_service_guard_test.py` | `logs/phase9-service-guard-test.json` | 23:35:12–23:35:19 | **39/39 PASS** | 0 |
| `scripts/phase9_graph_tools_test.py` | `logs/phase9-graph-tools-test.json` | 23:35:19–23:35:21 | **16/16 PASS** | 0 |
| `scripts/phase9_memory_tools_test.py` | `logs/phase9-memory-tools-test.json` | 23:35:21–23:35:23 | **60/60 PASS** (was 52) | 0 |
| `scripts/phase9_config_validate_test.py` | `logs/phase9-config-validate-test.json` | 23:35:23–23:35:24 | **73/73 PASS** (was 61) | 0 |
| `scripts/phase9_paths_web_test.py` | `logs/phase9-paths-web-test.json` | 23:35:24–23:35:25 | **31/31 PASS** (was 30) | 0 |
| `scripts/phase9_stop_ownership_test.py` | `logs/phase9-stop-ownership-test.json` | 23:35:26–23:35:47 | **21/21 PASS** (was 16) | 0 |
| `scripts/phase8_logic_check.py` | `logs/phase8-logic-check.json` | 23:35:48 | **20/20 PASS** | 0 |
| `scripts/phase8_smoke.py` | `logs/phase8-smoke.json` | 23:35:48–23:36:07 | **34/34 PASS** | 0 |
| `scripts/phase2_vault_check.py` | `logs/phase2-vault-check.json` | 23:38:33–23:38:35 | **7/7 PASS**, 42 vault notes, 199 public files, 1,450 log refs, 0 unresolved links, 0 missing log refs, 0 forbidden name hits, 0 drive-restriction hits | 0 |
| `scripts/test_download_scripts.py` | `logs/phase9-download-test.txt` | 2026-12-20 23:26:19 | **PASS**, 12 synthetic cases, 55 assertions, 0 failures | 0 |

Broken-copy proof: a copy of each of the nine suites with one check deliberately broken exited 1 and named the failing check (`broken_copy_probe: False` for the eight check-map suites; vault copy `forbidden personal name hits: 2657`). Temporary broken copies and harness were removed.

Vault update in the same pass: `vault/80 Work on the project/Logs/Phase 9 - Log.md` section 23 (fresh numbers, dates, definitions and links); docs pass `c3166f7` fixed the stale counts (T1–T3, T7) with links to `logs/phase2-vault-check.json` for mutable totals.

## 5. Git

One commit for this code + tests pass, author `MrBubba <mrbubba@localhost>`; no remote, nothing pushed. The commit hash is in the final chat report. The docs pass is the earlier commit `c3166f7`.

## 6. Still needs a GPU or the owner

- **GPU (not run in this pass):** any live model work — real 4B/9B/Ornith chats, Mode A–D budgets, recall with models, live website chat/browser prompts, tok/s rows. All nine suites here are no-GPU only.
- **Owner decisions:** model-licence TODO wording (embedding/reranker and Ornith), NVIDIA CUDA EULA redistribution terms, revenue cap, the fresh-clone 6-step proof for END GOAL F3.
- **Owner/next pass code:** open NOTE items N1, N7, N8, N10 (docs), N14, N17, N18; docs pass open items (`Stop-Bubba.cmd` exit-code wording, `start_bubba.py` log mode, whether the generator should emit relative paths like the committed `config/llama-swap.yaml`).
