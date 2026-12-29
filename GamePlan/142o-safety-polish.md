# Pass 142o-safety-polish: three release-gate 6 leftovers closed

Date: 2026-12-29. Branch `main`, start HEAD `3f484a5`. Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

Pass 142o-safety-polish closes the three leftovers from `GamePlan/Audit-release-gate-6-2026-12-29.md` (read-only audit, gitignored, not edited and not committed) and hardens both FreeDive files against non-shipped configs writing or reading real data. `delete_chat_shots` now skips any shot id that is not `[A-Za-z0-9_-]+`, so a traversal id deletes nothing outside its shots folder. A website config that omits `data_dir` now uses a temporary folder under `tmp/` instead of the real `website/data/freedive`. A non-shipped config with no local `computer-scope.json` copy now uses an empty temp scope file and never reads the real `config/computer-scope.json`. Every write, delete, mkdir and scope read in `scripts/freedive_bridge.py` and `scripts/website_service.py` was checked and any non-shipped path fallback into real data was fixed. The named suites ran live with the real stack up and all passed. The real `config/freedive.json` hash, `config/computer-scope.json` hash, `data/freedive` files and `website/data/freedive/state.json` were unchanged, and the live FreeDive service on 8090 stayed on the same PID with no restart. No model was loaded and no GPU work ran.

## Backup

`python -B scripts/backup.py --label "pre-142o-safety-polish"` printed `RESULT: PASS`. Backup `backups/slot1/2026-12-29`, 609 files / 30,913,686 bytes; backups total after = 254,793,584 bytes. The slot held the same-day pass 142n backup, so the old slot copy was rotated after the verified copy.

## What changed

1. **`delete_chat_shots` id guard.** `scripts/freedive_bridge.py:558` (`delete_chat_shots`) now skips any id that does not match `re.fullmatch(r"[A-Za-z0-9_-]+", str(rid))` before it unlinks `self.shots_dir / f"{rid}.jpg"` and pops the index entry; the returned count is only the safely removed ids. `scripts/freedive_bridge.py:533` (`register_shot`) has the same guard in its `maxShotsPerChat` prune loop, so a bad index id cannot delete a file outside `shots_dir` there either.
2. **Missing `data_dir` uses a temp folder.** `scripts/website_service.py:2008` (`self.data_dir`) now resolves in this order: explicit `data_dir` argument, then `service.data_dir` from the config, then `_temp_website_data_dir` (`scripts/website_service.py:10131`), which creates a unique folder under `tmp/`. The shipped `config/website.json` still names `website/data`, so real users are unchanged. A config with no `data_dir` never writes into `website/data/freedive`.
3. **Non-shipped `denyListFile` never falls back to the real scope file.** `scripts/website_service.py:10097` (`_temp_freedive_config`) now points `denyListFile` at the test config folder's `computer-scope.json` copy when present, else at an empty temp scope file from `_temp_scope_file` (`scripts/website_service.py:10125`) under the temp `freedive` folder. The real `config/computer-scope.json` is not the fallback and is not read by that test config. In `scripts/freedive_bridge.py:93` (`__init__`), a non-shipped config that omits `denyListFile` gets the empty temp scope file via `_empty_scope_file` (`scripts/freedive_bridge.py:1019`); only the shipped `config/freedive.json` keeps the real `config/computer-scope.json` default. A non-shipped config that keeps the relative value `config/computer-scope.json` (a copy of the shipped file) is also redirected to the empty temp scope file, so the real scope file is never read by a test config. The evaluation order is proved by `_is_shipped_freedive_config` (`scripts/freedive_bridge.py:1011`).
4. **Whole-file check for non-shipped real data writes.** In `scripts/freedive_bridge.py`, a non-shipped config that omits `dataDir` and `shotsDir` now defaults to folders under its own `self.data_dir / "freedive"` (service and shots), not the real `data/freedive` and `data/freedive/shots`. All bridge writes (`state.json`, `pending.json`, action logs, shot index, `index.json`, guard log, `_write_config`, temp files, `os.replace`) stay under the passed `data_dir`, the config path or the configured temp service/shots folder. In `scripts/website_service.py`, every data store (`chat`, `coding`, `votes`, `commands`, `endpoints`, `attachments`, `skills`, `mcp`, `marketplace`, `browser`, `model-sources`, `benchmarks`, `usage`, `freedive`, `FrontDoor` data_dir from `WebsiteService`) derives from `self.data_dir`, so the missing-`data_dir` fix covers them. Every place checked is listed below.

## Places checked in the two files

**`scripts/freedive_bridge.py`:**

| Place | What it does | Result |
| --- | --- | --- |
| `__init__` `fd_dir`, `state_file`, `pending_file` | mkdir and write state/pending under the passed `data_dir/freedive` | already under passed `data_dir`; unchanged |
| `__init__` `service_dir` | mkdir and later read port/token file | fixed: non-shipped config with no `dataDir` falls back to `fd_dir/service`, not real `data/freedive` |
| `__init__` `shots_dir`, `shot_index_file` | mkdir, save index, shot files | fixed: non-shipped config with no `shotsDir` falls back to `fd_dir/shots`, not real `data/freedive/shots` |
| `__init__` `deny_file` | read owner scope; guard log under `fd_dir/safety` | fixed: non-shipped config with no `denyListFile` uses empty temp scope file, not real `config/computer-scope.json` |
| `_deny_files` | reads `private/computer-scope.json` when present | read-only, additive owner list; unchanged (required by the owner-PC check) |
| `_write_state` / `_write_config` | write state and config path atomically | writes only the passed state file or config path; for a test config both are under temp |
| `_save_shot_index` | writes `index.json` under `shots_dir` | under temp `shots_dir` for non-shipped config |
| `save_action_log` | writes text log under `fd_dir/action-logs` | under passed `data_dir/freedive`; unchanged |
| `register_shot` | prune unlink of old shot files | fixed: same `[A-Za-z0-9_-]+` guard as `delete_chat_shots` |
| `delete_chat_shots` | unlinks shot files for the chat | fixed: id guard skips traversal ids; deletes nothing outside `shots_dir` |
| `clear_all_shots` | unlinks indexed shot files and own `index.json` | already guarded (pass 142n); unchanged |
| `reload_guard` / `scope_state` | re-read defaults and owner file | reads the resolved `deny_file` (temp empty scope for non-shipped config) |
| `shutdown` | service call, state write, `clear_all_shots` | temp service dir has no port/token file, so it cannot reach live 8090; shots under temp |

**`scripts/website_service.py`:**

| Place | What it does | Result |
| --- | --- | --- |
| `WebsiteService.__init__` `data_dir` | default data root, mkdir | fixed: missing `data_dir` in config uses temp folder under `tmp/` |
| `chat_dir`, `coding_chat_defaults_file`, `attachments_dir`, `votes_file`, `commands_dir`, `endpoints_dir` | create/write/delete chat, coding, attachments, votes, commands, endpoints | all under `self.data_dir`; covered by the missing-`data_dir` fix |
| `skills_dir`, `skills`, `mcp`, `mcp_market`, `skills_market`, `skills_llm`, `browser_svc`, `coding`, `model_sources`, `finetune`, `benchmarks`, usage store | stores and tools under `self.data_dir` or `config_path.parent` | all under the resolved data dir or config folder; checked, no real data write for non-shipped config |
| `_ensure_builtin_commands`, `save_command`, `delete_command` | write/replace/unlink markdown under `commands_dir` | under `self.data_dir/commands` |
| `attachments_delete`, `_delete_attachments_by_ids` | `shutil.rmtree` attachment folders | folders resolved inside `attachments_dir` under `self.data_dir` |
| `FrontDoor` | pid file, runtime config, launch config paths | `WebsiteService` passes `self.data_dir`; standalone default stays for the shipped launcher, writes only pid/log/runtime config on explicit start/stop |
| `_temp_freedive_config` | writes temp `freedive.json`, mkdirs six folders under `data_dir/freedive`, sets `denyListFile` | fixed: no real scope fallback; uses local copy or empty temp scope |
| `_temp_website_data_dir`, `_temp_scope_file` | new helpers | create temp data dir under `tmp/` and empty temp scope file |
| `FreediveBridge` construction (`scripts/website_service.py:2109`) | embeds the bridge with temp config for non-shipped config | unchanged; now receives the temp data dir and temp empty scope |

## Proof while the real stack was up

Before the runs: all six `/health` endpoints (8080, 8084, 8087, 8088, 8089, 8090) answered 200. `config/freedive.json` SHA-256 `ff5cf52a96ee074f9f121e08483b7436861717e437a7c1a8688d921ddc7a38ab`. `config/computer-scope.json` SHA-256 `ccbcd72cd7290e10f7bc2b130e0b2cbd2449d49158391441d60d48bafde5454f`. `website/data/freedive/state.json` SHA-256 `dd454b800a07ff1c4c640cf412b810ea902f8b0382a5512cb9bc2e0b273b802d`. `data/freedive` held only `service-port.txt` and `service-token.txt`; `data/freedive/shots` was empty. Port 8090 was served by the same PID before and after every run with no restart.

After all suites and checks: all six `/health` endpoints still answered 200 on the same PIDs. The hashes above are byte-identical, `data/freedive` holds only the same two files, and `data/freedive/shots` is still empty (no `index.json`, no `.jpg`). The new test's own fingerprint check compares `config/freedive.json`, `config/computer-scope.json`, the whole `data/freedive` tree and the whole `website/data/freedive` tree before and after: `same=True`.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/pass142o_safety_polish_test.py` | PASS 9/9 (exit 0), temp config and temp data folders |
| `scripts/freedive_test.py` | PASS 20/20 (exit 0) |
| `scripts/computer_use_extras_test.py` | PASS 18/18 (exit 0) |
| `scripts/do_not_touch_test.py` | PASS 327/327 (exit 0) |
| `scripts/walkthrough_fixes_test.py` | PASS 18/18 (exit 0) |

## Other checks (real counts)

| Check | Result |
| --- | --- |
| `scripts/phase2_vault_check.py` | `RESULT: PASS` (exit 0): 67 vault notes (2,233,731 bytes), 624 public files scanned, 1,879 log refs with 0 missing and 1 local-only expected, 0 unresolved wikilinks, 0 forbidden personal name hits, 0 drive-letter restriction hits, 0 control characters; `readme_shape` 80 lines / 6 sections / order ok / latest pass 19; `report_line_refs` 2,067 refs / 0 misses; `report_line_refs_past_end` 6,392 refs / 0 misses; `doc_test_counts` 34 counts / 0 issues; `server_ports_table` ok; `report_backup_paths` 185 paths / 0 missing |
| `scripts/banned_names_scan_test.py` | PASS 1/1 (exit 0): tracked text and file/folder names clean, self-test PASS (case, identifier, path, machine-name probes) |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 (exit 0): `temp_service_dir=True`; 2,901 tracked, 584 scanned |
| `scripts/notices_test.py` | PASS 16/16 (exit 0) |
| Stack after all runs | 8080, 8084, 8087, 8088, 8089, 8090 all `/health` 200; 8090 PID 5552 before and after, no restart |

## Review and Doc Auditor

- Review sub-agent (read-only, run before the Doc Auditor): scores spec 8, design 6, correctness 7, quality 7. It confirmed the new test 8/8 at that time, the README shapes, the listed checks, and the real hashes and 8090 PID. It found one gap: a non-shipped bridge config that keeps the relative `denyListFile` value `config/computer-scope.json` (a copy of the shipped file) still read the real scope file. Fixed in `scripts/freedive_bridge.py:93` (`__init__`) by redirecting that path to the empty temp scope file, and covered by new check 3c in `scripts/pass142o_safety_polish_test.py` (now 9/9).
- Doc Auditor (read-only, run after the Review sub-agent): scores spec 9, design 6, correctness 8, quality 7. It confirmed the report, README and vault truth (9/9 in all docs, no stale 8/8), the README shapes (77 and 80 lines), every claimed line ref, the real hashes, the empty shots folder, six ports 200 and 8090 PID 5552. It required the two audit lines filled before commit (this text) and the "four hashes" wording fixed; both are done. No blocker remains.

## Limits and what was not tested

- No model was loaded and no GPU work ran.
- No fresh clone, no browser walk, no live 8090 toggle, and not the full release-gate re-audit in this pass.
- Linux and macOS start and stop were not tested; no GitHub push or Hugging Face upload was done.
- The real `data/freedive/shots` folder stayed empty, so the traversal proof uses temp files in the new test, not real shot files. `freedive_test.py` and `computer_use_extras_test.py` still exercise real bridge screenshot creation, limits, chat delete and shutdown in temp folders.
- The `private/computer-scope.json` owner list is still read by the bridge on this PC (read-only, additive, expected by the owner-PC check); the fix covers the real shipped `config/computer-scope.json` fallback only.
- A missing-`data_dir` temp folder under `tmp/` is not deleted automatically (it stays until the user or a test removes it). `FrontDoor(data_dir=None)` keeps its default for standalone launcher use; `WebsiteService` always passes its resolved data dir.
- Owner items from the gate audit remain open and were not changed.
- Not pushed.
