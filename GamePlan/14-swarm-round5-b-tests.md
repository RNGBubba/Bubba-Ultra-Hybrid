# 14 — Swarm Audit B, Round 5: Tests and Evidence

Date: 2026-12-21 (machine clock 2026-12-20 23:41–23:51). Read-only audit. No GPU work, no model load, no stack start. The only project file written is this note. No project source, config, vault note or Git tracked file was edited; `git status --short` is empty after the audit. Scratch copies lived in `E:\Bubba\tmp\_audit5` (not the system temp folder, because that is on the C: drive, which the owner forbids) and were deleted at the end.

Log note: this audit reran the nine suites at 23:41:28–23:42:23, which rewrote the nine JSON logs. A second full run not started by this audit (23:45:40–23:46:55) then rewrote the same nine logs and `logs/phase9-download-test.txt` with the same counts. The numbers below matched both runs. No process or port was left open after either run.

## 1. Verdict

**NOT CLEAN** — new round 5 findings: **FAIL 1, WARN 3, NOTE 1**.

All nine no-GPU suites pass their fresh run and every claimed number matches the fresh console output and JSON logs. One live vault note still quotes four stale suite counts, the pass-4B report claims numbers no kept log holds, the memory test still touches the live DB sidecar, and the new dummy-parent check does not run any project helper code.

## 2. Claimed numbers against measured output

All nine suites were run with `python -B <script>` from `E:\Bubba` (exit 0 for all). The download harness was run with `--log E:\Bubba\tmp\_audit5\download-rerun.txt` so the kept log was not overwritten by this audit, then the kept log was read.

| Claim | Measured (fresh) | Exit | Log | Result |
| --- | --- | --- | --- | --- |
| Guard 39/39 | 39/39 true, `pass: true` | 0 | `logs/phase9-service-guard-test.json` | match |
| Graph 16/16 | 16/16 true, `pass: true` | 0 | `logs/phase9-graph-tools-test.json` | match |
| Memory 60/60 | 60/60 true, `pass: true` | 0 | `logs/phase9-memory-tools-test.json` | match |
| Config 73/73 | 73/73 true, `pass: true` | 0 | `logs/phase9-config-validate-test.json` | match |
| Paths 31/31 | 31/31 true, `non_bool_checks: []` | 0 | `logs/phase9-paths-web-test.json` | match |
| Stop ownership 21/21 | 21/21 true, `pass: true` | 0 | `logs/phase9-stop-ownership-test.json` | match |
| Logic 20/20 | 20/20 true, `pass: true` | 0 | `logs/phase8-logic-check.json` (+ `.txt`) | match |
| Smoke 34/34 | 34/34 true, `pass: true` | 0 | `logs/phase8-smoke.json` (+ `.txt`) | match |
| Vault check 7/7 | 7/7 true, `pass: true` | 0 | `logs/phase2-vault-check.json` | match |
| 42 vault notes | `vault_notes: 42` | 0 | `logs/phase2-vault-check.json` | match |
| 199 public files | `public_files_scanned: 199` | 0 | `logs/phase2-vault-check.json` | match |
| 1,450 log refs | `log_refs_checked: 1450` (582 forward-slash + 868 backslash; counted independently) | 0 | `logs/phase2-vault-check.json` | match |
| 0 unresolved / 0 missing / 0 forbidden / 0 drive hits | all 0 | 0 | `logs/phase2-vault-check.json` | match |
| Download 12 cases / 55 asserts / 0 failures | 12 `TEST:` blocks, 55 `ASSERT PASS`, 0 `ASSERT FAIL`, `SUMMARY: PASS`; source SHA-256 in the log (`770686db…` sh, `99625954…` cmd) matches the current scripts | 0 | `logs/phase9-download-test.txt` | match |

Live DB hashes after the runs: `memory/memory.db` `6356f90e…`, `graph/graph.db` `03143c71…`, `memory.db-wal` empty (`e3b0c442…`). `memory/memory.db-shm` exists (see W2).

## 3. Negative tests: every suite can still fail

Broken copies were made in `tmp/_audit5/neg/copies` with `sys.path` pointed at `scripts/`, evidence output redirected to scratch paths, and the copy deleted after each run. All copies exited 1 and named the failing check.

| Suite | Deliberate break in the copy | Failing check(s) shown | Exit |
| --- | --- | --- | --- |
| guard | Bad-Host check expects 200 instead of 403 | `graph_bad_host_403`, `memory_bad_host_403`, `jspace_bad_host_403` false | 1 |
| graph | Missing-note update expects 200 instead of 404 | `update_missing_note_404: False` | 1 |
| memory | Re-embedded chunk vector compared to a wrong value | `update_fact_chunk_reembedded: False` | 1 |
| config | Memory host rejection probe uses a valid loopback host | `rejects_memory_host_0000: False` | 1 |
| paths | Expected label changed to `Models folder WRONG` | `get_paths_has_root_and_labels: False` | 1 |
| stop ownership | Recorded good entry uses a wrong script path | `recorded_good_entry_allowed`, `recorded_good_entry_posts_shutdown`, `missing_entry_still_refused_after_checks`, `kill_all_leaves_foreign_server_alive_no_post`, `recorded_stop_posts_shutdown_to_own_pid` false | 1 |
| logic | Second graph link repointed to `orchid-room` | `graph_longest_is_two_hop: False` | 1 |
| smoke | `bad_msg` probe sends `"Hi"` instead of `""` | `bad_msg_400` false; `SMOKE RESULT: FAIL` | 1 |
| download harness | Fake root with `exit 0` inserted in the sh copy | 12 `ASSERT FAIL` lines; `SUMMARY: FAIL` | 1 |

Vault check plants (real `phase2_vault_check.main()` run against temporary vault folders, output redirected to scratch; plants removed):

| Plant | Result | Exit |
| --- | --- | --- |
| One note, no refs | PASS 7/7 (`vault_notes: 1`, `log_refs_checked: 0`) — see N1 | 0 |
| Existing refs on both slashes (`logs\phase2-vault-check.json`, `logs/phase9-download-test.txt`) | PASS, `log_refs_checked: 2`, missing 0 | 0 |
| Missing backslash ref `logs\zz-audit5-nosuch.txt` | FAIL, `missing_logs: [["note.md", "logs/zz-audit5-nosuch.txt"]]` | 1 |
| Missing forward-slash ref `logs/zz-audit5-nosuch-fwd.txt` | FAIL, named in `missing_logs` | 1 |
| Forbidden personal name (built from character codes) on line 1 | FAIL, `forbidden_name_hit_count: 1` at `vault/note.md:1` | 1 |
| Drive rule "Never write to C: drive." on line 1 | FAIL, `c_ban_hit_count: 1` at `vault/note.md:1`, rule 1 | 1 |

## 4. Round 4 test items: status

| Item | Status | Proof |
| --- | --- | --- |
| T1 vault notes count 41 stale | **CLOSED** | `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md` no longer quotes 41 notes or 561 refs; the test-results table says mutable totals are in `logs/phase2-vault-check.json` (fresh: 42 notes). |
| T2 "561 log refs" stale | **CLOSED** | No 561 claim remains in the vault; fresh log has 1,450 refs. New unsupported claim in `13-fix-pass4-b-docs.md` — see W1. |
| T3 Phase 8 smoke 31/31 quoted as current | **CLOSED** | `vault/60 Website/Trainer Website.md` lines 115/123 and `vault/70 Tests and benchmarks/Benchmarks.md` line 1043 now say "old count, old log overwritten; current 34/34, 2026-12-21"; kept log is 34/34. |
| T4 keep the download harness in the repo | **CLOSED** | `scripts/test_download_scripts.py` exists and reran: 12 cases, 55 asserts, 0 failures, exit 0; kept log's source SHA-256 matches current `download-bubba.sh` and `download-bubba.cmd`; broken copy exits 1. |
| T5 parent PID excluded with a dummy-parent check | **PARTLY** | Code fix is in all five helpers (`phase9_clean_stop_part2a.py:111`, `part2b.py:124`, `mem_end.py:117`, `jspace_fix.py:130`, `part3.py:121` exclude `os.getppid()`). But the new dummy-parent check is self-referential — see W3. |
| T6 backslash log refs not counted | **CLOSED** | `scripts/phase2_vault_check.py:144-146` matches both separators, normalises to `/` and globs; fresh log counts 1,450 refs = 582 forward + 868 backslash; a planted missing backslash ref fails with exit 1 and names the missing file. |
| T7 mutable totals in docs | **CLOSED** (vault-check totals) | Vault note and `13-fix-pass4-a-code-tests.md` no longer quote vault-note/file/ref totals as current. Separate stale suite counts and a pass-4B report claim remain — see F1 and W1. |

## 5. New findings in round 5

| ID | Severity | Finding and evidence | Exact fix |
| --- | --- | --- | --- |
| F1 | **FAIL** | Live vault note `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md` quotes stale suite counts dated 2026-12-21 against the current logs: lines 30 and 47 say memory tools **52/52** (log has **60/60**); lines 31, 50, 62, 66 say stop ownership **16/16** (log has **21/21**); lines 36 and 49 say paths test **30/30** (log has **31/31**); lines 37, 48, 64 say config test **61/61** (log has **73/73**). The tests win; the note is wrong. Guard 39/39 (lines 28, 45), graph 16/16 (line 46), logic 20/20 and smoke 34/34 (line 52) are correct. | Change 52/52 → 60/60, 16/16 → 21/21, 30/30 → 31/31, 61/61 → 73/73 on those lines, or remove the mutable check counts and point each row to its JSON log. Then rerun `scripts/phase2_vault_check.py` and update the Phase 9 log. |
| W1 | **WARN** | `GamePlan/13-fix-pass4-b-docs.md:58` says "198 public files scanned … 1,436 log refs checked … Every number in this report matches that log." The kept `logs/phase2-vault-check.json` holds **199** public files and **1,450** refs (23:38 run before this audit, and both fresh runs). A text search finds 1,436 only in the two GamePlan fix notes; no log has 198/1,436. | Remove the false "every number matches that log" sentence and either mark 198/1,436 as the pass-4B run (superseded by the 4A log) or keep only the stable 7/7, 42 notes and zero-error counts, with the JSON log as the source. |
| W2 | **WARN** | `scripts/phase9_memory_tools_test.py` opens the live `memory/memory.db` with `sqlite3.connect(f"file:{live_db}?mode=ro", uri=True)` (no `immutable=1`). On a clean copy this creates `memory.db-shm` and an empty `-wal`: tested on a temp copy, `mode=ro` gives `before=['memory.db'] after=['memory.db','memory.db-shm','memory.db-wal']`, while `mode=ro&immutable=1` gives `after=['memory.db']`. Live `memory/memory.db-shm` (32,768 bytes, mtime 2026-12-20 23:41) is touched by the suite. The test's `live_memory_db_unchanged` check passes only because `-shm` already exists; in a clean install it would fail after creating the sidecar. The graph test was fixed with `immutable=1`; this test was not. | Use `file:{live_db}?mode=ro&immutable=1` in `scripts/phase9_memory_tools_test.py` (same as `phase9_graph_tools_test.py:63-64`), then rerun the memory suite and confirm `memory/` holds only `memory.db` plus the pre-existing empty `-wal` (no new `-shm`). |
| W3 | **WARN** | Round-4 T5 dummy-parent check is tautological. `scripts/phase9_stop_ownership_test.py:206-238` writes an inline `dummy_count.py` that itself computes `other = [p for p in pids if p not in (own, parent)]` and `other_with_parent = [p for p in pids if p != own]`; the assertion at `:230-238` then checks the parent is in one list and not the other. No project helper or shared function is called, so the check passes even if all five helpers regress. The only real check on the helpers is the substring test `"getppid" in src` at `:240-247`. | Factor the Python-process count expression into one shared function (for example in `stop_bubba.py` or a small helper) and call it from the five clean-stop helpers; in the test, import that function and call it from a child process started by a Python parent, asserting the parent PID is excluded. Keep the static read-only/getppid check as a second guard. |
| N1 | **NOTE** | Counts can drift without failing. `scripts/phase2_vault_check.py` sets `vault_notes_found = len(notes) > 0`, `public_files_scanned = scanned > 0`, and `vault_log_refs_exist = len(missing_logs) == 0` (no floor or expected value). Proof: a temp vault with one plain note and zero refs passes 7/7 (`vault_notes: 1`, `log_refs_checked: 0`). The same pattern is in every suite: `pass = bool(checks) and all(...)` with no expected check count, so a removed check or skipped branch still passes with fewer checks. | Add a small floor where drift is not acceptable (for example `refs_total > 0` in the vault check, since the vault does contain refs), and keep the recorded check counts per suite in the audit log or a small expected-count map so a drop fails or is flagged. Keep mutable vault totals out of docs, as now. |

## 6. What needs a GPU or the owner

No-GPU items are covered above; the next fix pass can do F1, W1, W2, W3 and optionally N1 without a model.

**Needs the GPU (unchanged from round 4):** real-embed memory edit/delete and search/recall after edit/delete (W3/G3); model-driven memory and graph tool calls (G4); website chat matrix and Folders tab in a real browser, six tabs at 320/360/375/1280 px (G7/G10); live error paths (G6); concurrency (G8); RAM soak (G5); crash/restart and interrupted writes (G2/G14); Mode B budget rerun and Ornith coding task (G1/G11); graph chats in Modes B/C/D (G9); Mode C XML detector live rerun (C2/G13); graph 2,000-note/8,000-link capacity (G12); optional 261k J-Space task (G15); the 6-step fresh-clone proof (F3).

**Needs the owner:** licence TODO wording for Qwen3-Embedding/Reranker and Ornith; NVIDIA CUDA EULA redistribution decision; revenue cap; `llama-connect.exe` upstream notice decision; optional `Stop-Bubba.cmd` exit-code and launcher log-mode changes; optional publish targets.

## 7. Final state after the audit

- Ports 8080–8089 and 18084/18087–18088 were closed before and after every run; last check: `open ports: []`.
- No Python or llama process was running at the end.
- `tmp/` holds only the pre-existing `phase9-image-red-square.png`; all audit copies, temp vaults and scratch files were deleted.
- `git status --short` is empty; only this note was added.

## 8. Top five actions for the next fix pass

1. Fix F1: update the stale counts in `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md` (memory 60/60, config 73/73, paths 31/31, stop ownership 21/21, or replace counts with JSON-log pointers), then rerun the vault check.
2. Fix W1: correct `GamePlan/13-fix-pass4-b-docs.md:58` so it stops claiming 198 files / 1,436 refs match the kept log (kept log: 199 / 1,450).
3. Fix W2: open the live memory DB with `mode=ro&immutable=1` in `scripts/phase9_memory_tools_test.py`; verify no `memory.db-shm` is created or touched; rerun the memory suite.
4. Fix W3: make the dummy-parent check call the real helper process-count function instead of an inline script; keep the static guard.
5. Add the N1 drift floor/expected-count check, then rerun all nine suites and the vault check and record the fresh numbers in `vault/80 Work on the project/Logs/Phase 9 - Log.md` (new section 24) with links to the JSON logs.

**Verdict: NOT CLEAN — FAIL 1 (F1), WARN 3 (W1, W2, W3), NOTE 1 (N1).**
