# 18. Swarm audit round 7B: tests and evidence

Date: 2026-12-21 (machine clock 13:38-14:12). Read-only audit of tests and evidence. No GPU work, no model load, no stack start. The only project file written is this report. Scratch copies, broken copies, temp vaults and logs lived in the system temp folder and were deleted at the end. No source, config, data, vault note or past report was edited. `git status --short` before this report showed only the two parallel round-7 reports `GamePlan/18-swarm-round7-a-code.md` and `GamePlan/18-swarm-round7-c-docs.md` (untracked, not mine). HEAD `a1068a4`, branch `main`, no remote.

Two other audits ran suites in this workspace during this pass (about 12:56 and 13:40-13:42); they rewrote the shared JSON logs under me. My evidence is the captured console output of every run and copies of each JSON log taken right after its suite finished. The live logs hold my final run C (14:05:41-14:06:45). The runs rewrite the nine JSON logs, as in every audit pass.

## 1. Verdict and fresh counts

**CLEAN: no FAIL items. New findings: FAIL 0, WARN 3, NOTE 4.**

All nine no-GPU suites pass, run one at a time with `python -B` from `E:\Bubba`. Every count matches the fix pass 6 table, the console output and the JSON log. Run C is the clean evidence after the isolation tests (run B at 13:48:45-13:49:50 had the same result).

| Suite | Result | Time (machine clock) | Fix pass 6 count | Match | Log |
| --- | --- | --- | --- | --- | --- |
| Service guard | **PASS 43/43** | 14:05:41-14:05:48 | 43 | yes | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** | 14:05:48-14:05:50 | 20 | yes | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** | 14:05:50-14:05:53 | 68 | yes | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | 14:05:53-14:05:54 | 79 | yes | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | 14:05:54-14:05:59 | 40 | yes | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 26/26** | 14:05:59-14:06:23 (JSON 14:06:00-14:06:23) | 26 | yes | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | 14:06:23-14:06:23 | 20 | yes | `logs\phase8-logic-check.json` and `.txt` |
| Phase 8 smoke | **PASS 34/34** | 14:06:24-14:06:43 | 34 | yes | `logs\phase8-smoke.json` and `.txt` |
| Vault check | **PASS 7/7** (42 notes) | 14:06:44-14:06:45 | 7/7 (42 notes) | yes | `logs\phase2-vault-check.json` |

Every run exited 0. Each JSON log has `pass: true`, only boolean checks, and the same count as its console output. The counts quoted in `vault\Start Here.md:49`, `vault\80 Work on the project\Logs\Phase 9 - Log.md` section 25 (lines 1269-1277) and `GamePlan\17-fix-pass6.md` section 4 match.

**Vault check line and counts (Run C):** 42 vault notes, 1,268,014 bytes; 209 public files scanned; 1,485 log refs checked, 0 missing; 0 unresolved wikilinks; forbidden personal name hits 0; drive-letter restriction hits 0; floors `{vault_notes: 20, public_files: 50, log_refs: 1}`; `RESULT: PASS`, exit 0. 1,268,014 bytes is 1,267,706 + 308 from the follow-up commit `a1068a4` edit to the Phase 9 log. 209 public files = 207 at fix pass 6 plus the two parallel round-7 reports; this report will make 210. A final check after this report was written: 210 public files, 42 notes, 1,268,014 bytes, 1,485 refs, 0 hits, PASS 7/7.

**Live DB hashes unchanged:** `memory\memory.db` 434,176 bytes sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` 40,960 bytes sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`. Checked at 13:38, 13:40 (before run A), 13:41 (after run A), 13:48 (before run B), 13:50 (after run B), 14:06 (after run C) and 14:12 (final): identical. `memory\` and `graph\` hold only their database file (no `-wal`, no `-shm`). The guard, memory and graph JSON logs of run C record the same hashes with `-wal: null`, `-shm: null`, as round 6 recorded.

## 2. Isolation tested for real

### 2.1 Two copies of the same suite at the same time (13:45:17-13:46:06)

Two processes of each suite were started together. Every pair passed in both instances:

| Suite (x2) | Exit codes | Result | Mid-run proof |
| --- | --- | --- | --- |
| Service guard | 0 / 0 | PASS 43/43 both | `tmp\_phase9_guard_test_3344` and `_phase9_guard_test_380` |
| Graph tools | 0 / 0 | PASS 20/20 both | `tmp\_phase9_graph_tools_test_12236` and `_8812` |
| Memory tools | 0 / 0 | PASS 68/68 both | `tmp\_phase9_memory_tools_test_8184` and `_9168` |
| Config validate | 0 / 0 | PASS 79/79 both | per-PID `_phase9_config_validate_test_<pid>` (fast suite, folder removed before the snapshot) |
| Paths web | 0 / 0 | PASS 40/40 both | `tmp\_phase9_paths_web_test_6924` and `_7208` |
| Stop ownership | 0 / 0 | PASS 26/26 both | `tmp\_phase9_stop_ownership_test_11892` and `_9696` |
| Phase 8 logic | 0 / 0 | PASS 20/20 both | per-PID `tmp\_phase8_logic_website_<pid>.json`, removed |
| Vault check | 0 / 0 | PASS 7/7 both | atomic `phase2-vault-check.json.<pid>.tmp` replace |

Each suite's JSON log after the pair had `pass: true` and the full count (guard 43, graph 20, memory 68, config 79, paths web 40, stop 26, logic 20, vault 7), started and finished times matching the pair.

**Test ports in a guard pair (13:46:32-13:46:40):** two guard copies ran in folders `tmp\_phase9_guard_test_10760` and `tmp\_phase9_guard_test_11560`, both exit 0, 43/43 true. The live memory service log shows the two temp memory services listening in the same seconds: port 34400 with `data=...\_phase9_guard_test_11560\memory\memory.db` and port 30400 with `data=...\_phase9_guard_test_10760\memory\memory.db` (formula `20000 + (pid % 700) * 40`; 11560 % 700 = 360, 10760 % 700 = 260). A second guard pair at 13:47:20-13:47:28 also passed 43/43 in both copies with folders `_11044` and `_11580`.

### 2.2 Smoke pair (13:46:39-13:47:00): still collides

- Run a: exit 0, `SMOKE RESULT: PASS`, 34/34.
- Run b: exit 1, `SMOKE ERROR: ConnectionResetError: [WinError 10054]`, JSON checks 2 (stack_ports_free true, no_error false).
- Both printed `website start` health from the same service on port 8089. `logs\phase8-smoke-website.stdout.log` holds one bind traceback: `OSError: [WinError 10048] Only one usage of each socket address ... is permitted` from the losing website service. The kept `logs\phase8-smoke.json` was the failing run b (written last, 13:47:00). See W1.

### 2.3 Residual shared memory logs

The guard pair's temp memory services appended listening and stop lines to the live `logs\phase5-memory-service.log`, and guard probes appended `/admin/unload` and `/admin/shutdown` rows to the live `logs\phase5-memory-requests.jsonl` (seen at 13:46:34-37 with the two temp DB paths). See W2.

### 2.4 Cleanup from the stopped earlier attempt and after this pass

At 13:38, before any fresh run: no `GamePlan\18-swarm-round7-b-tests.md`; `tmp\` held only `phase9-image-red-square.png`; no `python.exe`, `llama-server.exe` or `llama-swap.exe` process; no listener on 8080-8089. After every batch in this pass (pairs, smoke pair, stress, negative copies, runs A, B and C), `tmp\` held only that PNG, no stack or test port stayed open, and no Python or llama process was left. Scratch folders were outside the project and were deleted at the end.

## 3. Closure table

### 3.1 Fix pass 6 items (`GamePlan\17-fix-pass6.md`)

| ID | Item | Status | Evidence |
| --- | --- | --- | --- |
| C-WARN-1 | J-Space `write_step` silently cut text over 8,000 chars | **CLOSED** | `scripts\jspace_service.py:335-336` raises `ValueError` (HTTP 400). Guard 43/43 includes `jspace_write_step_long_text_400` and `jspace_write_step_max_text_ok`. A broken copy of the service that cuts the text instead exits 1 and names `jspace_write_step_long_text_400` (section 5). |
| C-WARN-2 | `memory_update` took an 8,000-char fact and unchecked `tags` | **CLOSED** | `scripts\memory_service.py:252-270,1211-1225` share `clean_tags()` and the 2,000-char cap. Memory 68/68 includes the 5 update 400 checks. A broken service copy without the update cap and tag checks exits 1 and names all 5 (section 5). |
| C-WARN-3 | J-Space 200-workspace cap had no prune path | **CLOSED** | `scripts\jspace_service.py:231-251,270-291,398` deletes the oldest workspace and reports it. Guard 43/43 includes `jspace_prune_keeps_limit` and `jspace_prune_reported` (config `max_workspaces=2`). A broken copy that raises at the cap exits 1 and names both (section 5). |
| C-NOTE-1 | `Stop-Bubba.cmd` ran `pause` then `exit /b 0` | **CLOSED** (tested by temp copies; no suite check, see N1) | Good copy + dummy stop script exit 1: wrapper exits 1 and prints `Stop FAILED...`. Broken copy without the errorlevel block: exits 0 and hides the failure. Good copy + dummy exit 0: exits 0. `Stop-Bubba.cmd:10-17`. |
| C-NOTE-2 / T-WARN-1 | Suites shared fixed temp folders, test ports and log paths | **CLOSED with residuals W1, W2** | Eight same-suite pairs pass in both instances with per-PID folders and test ports (section 2.1); JSON logs are written by per-run temp name + `os.replace`. Smoke still uses fixed port 8089 and fixed logs (W1); guard and memory still append to the live memory service/request logs (W2). |
| C-NOTE-3 | `phase8_clean_stop.py` opened the live DBs with plain `mode=ro` | **CLOSED** | `scripts\phase8_clean_stop.py:112-113,137-138` have two `?mode=ro&immutable=1` opens. Stop 26/26 includes `phase8_clean_stop_immutable_read_only` (`scripts\phase9_stop_ownership_test.py:291-293`). A broken copy with two plain `?mode=ro` opens exits 1 and names the check (section 5). |
| C-NOTE-4 | Graph accepted bool/string/float for `hops` and `k` | **CLOSED** | `scripts\graph_service.py:759-766,815-823`. Graph 20/20 includes the 4 new 400 checks. A broken copy that coerces `hops`/`k` exits 1 and names all 4 (section 5). |

### 3.2 Round-6 tests items (`GamePlan\16-swarm-round6-b-tests.md`)

| ID | Item | Status | Evidence |
| --- | --- | --- | --- |
| T-WARN-1 (round-6 W1) | Stop-ownership suite shared a fixed temp folder and log path | **CLOSED** (residuals in W1, W2) | Stop x2 both PASS 26/26 with `_phase9_stop_ownership_test_11892` and `_9696`; per-PID JSON temp write. |
| T-WARN-2 (round-6 W2) | Five vault lines said `config\llama-swap.yaml` is 5,923 bytes | **CLOSED** | The only remaining "5,923" in the vault is the section 25 sentence that describes the fix (`GamePlan\17-fix-pass6.md` also quotes the old number as history). `Decision - Paths and Setup.md` (2 lines) and `Phase 9 - Log.md` (3 lines plus that sentence) say 5,911 bytes; the live file is 5,911 bytes (mtime 2026-12-20 23:30). |
| T-WARN-3 (round-6 W3) | Round-1 docs items C1, C4, C5 open and not listed | **CLOSED** | `Benchmarks.md:298` names `logs\phase4-coding-task-cap4096.json`; `:316` names server `gpu_after_load` 1521 (point `loaded_gpu` 1582, `gpu_before` 626) and `logs\phase5-pair-bench.json` point `alone_gpu_rerank`; `:1043` says "no log kept; history only; log overwritten" for the quiet Modes A-D 4/4. |
| N1 (round-6) | Vault drift floors are minimums | **OPEN** (carried as N4) | Clean control (20 notes, 20 refs, 80 public files) passes 7/7; a collapsed vault (1 note, 0 refs) fails and names `vault_notes_found` and `vault_log_refs_exist`. |
| N2 (round-6) | Download harness needs a `bash` on PATH | **OPEN** (unchanged) | The harness found bash on this PC and passed (12 tests, 55 asserts). No change to the harness. |
| N3 (round-6) | Fix-pass backup total drift | **CLOSED** | `logs\fix-pass6-backup.txt`: before 29,720,302, after 32,566,013 bytes; vault check `backup_bytes` is 32,566,013. |

### 3.3 Earlier open tests items

| ID | Status | Evidence |
| --- | --- | --- |
| Round-2 W3 real-embed memory search/recall after edit/delete, orphan rows | **OPEN** | Still no real-embed test; `memory_update`/`memory_delete` parity with the real model stays in the live-stack list. |
| Round-2 W5 clean-stop helper ownership | **CLOSED** | Stop suite 26/26 includes `dummy_parent_excluded_from_python_count`, `clean_stop_helpers_parent_pid_read_only` and the recorded-PID stop checks; x2 pair passed. |
| Round-1 C1, C4, C5 | **CLOSED** | Verified at `Benchmarks.md:298,316,1043` (T-WARN-3 above). |
| Round-1 C3 quiet plan 11:48 overwritten | **PARTLY** | Numbers stay marked overwritten; no log. |
| Round-1 C2, G1-G15 (live stack, GPU, real embed, browser) | **OPEN / PARTLY** as in round 6 | No GPU, live-stack, real-embed or browser run in this pass; list in section 9. |

### 3.4 Honesty check of `GamePlan\17-fix-pass6.md`

| Claim | Check | Result |
| --- | --- | --- |
| Backup `backups\slot1\2026-12-21-pass6`: 172 files / 2,845,711 B; total 32,566,013 B; `logs\fix-pass6-backup.txt` PASS | Log matches every number; vault check `backup_bytes` = 32,566,013 | true |
| All nine counts 43/20/68/79/40/26/20/34/7 | Fresh runs A, B and C match every count | true |
| `logs\fix-pass6-*.out` console copies were kept for each suite | Nine copies exist, 12:45:17-12:46:21, one per suite. The 12:40 failed guard run has no copy: the earliest guard copy is the 12:45 pass (N2). | true for the final run |
| Final vault check: 42 notes 1,267,706 bytes, 207 public files, 1,485 refs, 0 errors | Current: 42 notes 1,268,014 bytes (+308, commit `a1068a4` edit to the Phase 9 log), 209 public files (two parallel round-7 reports), 1,485 refs, 0 errors | true at the time, consistent now |
| `llama-swap -validate` exits 0; config and paths unchanged; live DBs unchanged | validate exit 0 `config is valid: 7 model(s), 0 peer(s)`; hashes unchanged; no sidecars | true |
| Suites were not run in parallel in that pass | Console copies are sequential (12:45:17-12:46:21); absence of other runs cannot be proven from logs | not verifiable; nothing contradicts it |
| Commits `18479ba`, `a1068a4`; local only; tree clean | `git log`: both present; `18479ba` 33 files, +1019/-141; `a1068a4` 2 files; no remote; status clean apart from the two parallel round-7 reports | true |

## 4. Findings

| ID | Severity | Finding and evidence | Why it matters | Smallest real fix |
| --- | --- | --- | --- | --- |
| W1 | **WARN** | **`phase8_smoke.py` cannot run twice at the same time.** It starts the website on the fixed live port 8089, logs to the fixed `logs\phase8-smoke-website.stdout.log`, and writes the fixed `logs\phase8-smoke.json` / `.txt` (atomic replace, last writer wins). Its `stack_ports_free` check is a start-time probe only, and `LocalService.start()` accepts health from any listener on 8089, so both copies print a successful start while one child has died. Evidence: pair at 13:46:39-13:47:00; run a exit 0 PASS 34/34, run b exit 1 `ConnectionResetError [WinError 10054]` with JSON checks 2 (pass false); stdout log holds `OSError: [WinError 10048]` bind failure; the kept `logs\phase8-smoke.json` at that moment was the failing run b. The other eight suites passed their pairs. | Two audits, or a rerun during a session, can give a false FAIL and leave the failing JSON as the kept smoke log. | Keep the smoke on 8089 if its port checks must stay, but add an exclusive single-instance guard (create a lock file under `logs\` with exclusive create; a second run exits 1 at once with "another smoke run is active"; remove it in `finally`), use a per-PID stdout log name, and after `svc.start()` check `svc.proc.poll() is None` so a foreign listener cannot pass for your own service. The fuller form is a temp website config on a per-run port and expectations read from that port. |
| W2 | **WARN** | **Guard and memory suites still write to the shared live memory logs.** `scripts\memory_service.py:61` sets `REQUESTS_LOG = LOGS / "phase5-memory-requests.jsonl"` and `:314` defaults the service log to `bp.LOGS / "phase5-memory-service.log"`; `main()` accepts only `--config --host --port` (`:1427-1429`). The guard temp config changes only `database` and `data_dir` (`scripts\phase9_service_guard_test.py:130-131`), and `config\memory.json` has no log path keys. Evidence: guard pair at 13:46:34-13:37 wrote both temp services' start/stop lines with `tmp\_phase9_guard_test_<pid>` DB paths into the live service log, and the live request log got the `/admin/unload` and `/admin/shutdown` probe rows. Both runs still passed. | Test entries mix with live service records, and two runs (or a live memory service and a test) append to the same files. No failure was seen, but the log evidence is shared, so log-name isolation is not complete as fix pass 6 claims. | Read `service.log_file` and `service.request_log` from the config in `memory_service.py` (or add `--log-file` / `--request-log` arguments), and set both in the guard temp config; in the memory suite, point `ms.REQUESTS_LOG` at `TEST_DIR` before the in-process server starts. |
| W3 | **WARN** | **Rejected POSTs can abort the client connection (`ConnectionAbortedError`).** Services reply 403 or 415 for a bad Host, Origin or Content-Type before reading the POST body, then close the HTTP/1.0 connection; unread bytes make Windows abort the connection. Evidence: stress test of 2,040 requests (section 6) raised `ConnectionAbortedError [WinError 10053]` once, on a bad-Origin POST with an 8 KB unread body (1 in 540 of that kind; 1 in 2,040 overall). The guard suite sends the same rejected-POST shapes, which fits the single 12:40 failure in fix pass 6 on the first new J-Space check; 19 guard runs this pass passed 43/43. | A rare network-level flake can fail the guard suite or any future client with an exception instead of the expected 403/415, and the error depends on timing, not on the code under test. | Add a small shared helper in `scripts\service_guard.py` that reads and discards the request body up to a cap (for example 64 KB) when a POST is rejected, and call it in the memory, J-Space, graph and website handlers before the 403/415 reply. Alternatively, have the suites' `request()` helpers retry once on `ConnectionAbortedError` / `ConnectionResetError` for the expected-reject probes. The drain helper fixes the cause for every client. |
| N1 | **NOTE** | **No suite checks `Stop-Bubba.cmd` or `Start-Bubba.cmd` exit codes.** `grep` over `scripts\*.py` finds no reader of `Stop-Bubba.cmd` (only `scripts\start_bubba.py:247` prints a stop hint). The fix pass 6 change is real (section 5) but is covered only by reading and by my temp-copy run. | A later edit could drop the `if errorlevel 1` block and no suite would fail. | Add one static check in the stop-ownership suite: `Stop-Bubba.cmd` contains `python -B scripts\stop_bubba.py`, then `if errorlevel 1`, then `exit /b 1` before `pause` and `exit /b 0`. Optionally run a temp copy with a dummy failing stop script (exit 1 expected), as in section 5. |
| N2 | **NOTE** | **The 12:40 failed guard run has no console log.** `logs\fix-pass6-*.out` has 9 files (12:45-12:46) for the final pass; the earliest guard copy is the 12:45:17 pass. The 12:40 failure survives only as the fix pass 6 report sentence. | Evidence for the one failure cannot be re-read; the stress test of this pass is now the closest evidence. | No code change needed; if wanted, have each suite or a wrapper save the console text of a failed run (the JSON log already records `error`, but this run's JSON was later overwritten by a pass). |
| N3 | **NOTE** | **Test port scheme can collide and does not probe.** `20000 + (os.getpid() % 700) * 40 + {0, 2, 4, 6}` (`phase9_service_guard_test.py:27-30`, graph `:26`, memory `:32`, paths web `:29`) gives the same ports to PIDs that differ by a multiple of 700; a service on a busy port exits through `require_port_free` ("already in use") and the suite fails with an error. Observed pairs had distinct PIDs (for example 34400 and 30400 for 11560 and 10760). | Low chance, but a collision gives a false FAIL with no retry. | Before starting, step the base by 40 (or pick a free base with `sg.port_open`) until the three or four ports of the run are free. |
| N4 | **NOTE** | **Vault drift floors are minimums (carried from round 6 N1).** Floors stay 20 notes, 50 public files, 1 log ref. Clean control with 20 notes and 80 files passes; collapsed vault fails. | A large loss of notes or refs above the floor would still pass. | Optional: record the last totals in the JSON and warn on a drop over a set share, for example 10%. |

No FAIL item was found in this round for tests and evidence.

## 5. Negative proof: broken copies fail and name the check

Copies lived in the system temp folder with `sys.path` pointing at `E:\Bubba\scripts` and JSON evidence redirected to scratch. The 5 new J-Space/memory/graph/clean-stop breaks are code-side regressions (the suite runs against a broken copy of the service or helper), not just changed expectations. Every copy exited 1 and named the broken check. Scratch outputs were deleted at the end; the project JSON logs from run C were not touched by these runs.

| Broken copy | Deliberate break | Failing check(s) | Exit |
| --- | --- | --- | --- |
| guard + `jspace_cap_broken.py` | `write_step` cuts text over 8,000 chars and returns 200 (old behaviour) | `jspace_write_step_long_text_400` | 1 |
| guard + `jspace_prune_broken.py` | `open_workspace` raises "workspace limit reached" again instead of pruning | `jspace_prune_keeps_limit`, `jspace_prune_reported` | 1 |
| memory suite + `memory_service.py` copy | update drops the 2,000-char cap and takes raw list tags without checks | `http_update_text_too_long_400`, `http_update_tags_wrong_type_400`, `http_update_too_many_tags_400`, `http_update_tag_too_long_400`, `http_update_tag_empty_400` | 1 |
| graph suite + `graph_int_broken.py` | `_hops` and `k` coerce with `int()` (bool, string, float accepted) | `search_rejects_bool_hops_400`, `search_rejects_bool_k_400`, `search_rejects_string_hops_400`, `search_rejects_float_k_400` | 1 |
| stop suite + `phase8_clean_stop_broken.py` | two `?mode=ro` opens instead of `?mode=ro&immutable=1` | `phase8_clean_stop_immutable_read_only` | 1 |
| config suite | memory host probe uses a valid loopback host instead of `0.0.0.0` | `rejects_memory_host_0000` | 1 |
| paths web suite | expected label changed to "Models folder WRONG" | `get_paths_has_root_and_labels` | 1 |
| logic check | second graph link target changed to `lonely` | `graph_longest_is_two_hop` | 1 |
| smoke | `bad_msg` probe sends "Hi" instead of "" | `bad_msg_400` false; `SMOKE RESULT: FAIL` | 1 |
| download harness + sh copy | `exit 0` inserted after `set -u` in the copy of `download-bubba.sh` | 12 `ASSERT FAIL` lines plus 1 `IndexError` on the empty request list; `asserts pass=5 fail=13`, `SUMMARY: FAIL` | 1 |

`Stop-Bubba.cmd` copies (temp folder with a dummy `scripts\stop_bubba.py`, `pause` fed from stdin):

| Copy and dummy stop script | Output | Exit |
| --- | --- | --- |
| Current `Stop-Bubba.cmd`, dummy exits 1 | `Dummy stop script exit 1`; `Stop FAILED: one or more stack ports are still open. See the FAIL lines above.` | 1 |
| Broken copy (errorlevel block removed), dummy exits 1 | `Dummy stop script exit 1` only; failure hidden | 0 |
| Current `Stop-Bubba.cmd`, dummy exits 0 | `Dummy stop script exit 0` | 0 |

Vault check plants (copy of `phase2_vault_check.py` with root, vault and output from env; temp root with 60 harmless script files and a temp vault):

| Plant | Result | Exit |
| --- | --- | --- |
| Clean control: 20 notes, 20 valid refs | 7/7 PASS; 80 public files, 20 notes, 20 refs | 0 |
| Collapsed vault: 1 note, 0 refs | FAIL; names `vault_notes_found`, `vault_log_refs_exist` | 1 |
| Forbidden personal name on line 1 of `scripts/x000.py` (built from chr codes in the builder) | FAIL; `public_no_forbidden_name` false; 1 hit at `scripts/x000.py:1` | 1 |
| Drive-letter restriction wording on line 1 of `scripts/x000.py` | FAIL; `public_no_c_drive_ban` false; 1 hit, rule 1 | 1 |
| Missing backslash ref `logs\zz-audit7-nosuch.txt` | FAIL; `vault_log_refs_exist` false; `missing_logs: [["note00.md", "logs/zz-audit7-nosuch.txt"]]` | 1 |
| Missing forward-slash ref `logs/zz-audit7-nosuch-fwd.txt` | FAIL; named in `missing_logs` | 1 |

## 6. The `ConnectionAbortedError` in the first new J-Space check

**Reproduced once under stress; not seen in any suite run.** This pass ran 19 guard runs (runs A, B and C; three guard pairs; 10 sequential repeats) and all passed 43/43.

Stress: a temp J-Space service on a free loopback port, 4 threads x 60 rounds of six requests plus a 300-round single-thread burst: 2,040 requests in 2.3 s. Results: 8,001-char `write_step` 540/540 gave 400; 8,000-char `write_step` 200/200 gave 200 then 40 gave 400 (step limit 200 reached); bad-Origin 8 KB POST 539 gave 403 and 1 raised `ConnectionAbortedError [WinError 10053] An established connection was aborted by the software in your host machine`; text/plain 8 KB POST 240/240 gave 415; bad-Host 8 KB POST 240/240 gave 403; bad-Origin `jspace_open` 240/240 gave 403.

Mechanism, consistent with the 12:40 report: the service rejects a POST (403 or 415) before reading the body (bad Host, bad Origin, wrong Content-Type), then closes the HTTP/1.0 connection. With unread bytes in the receive buffer, Windows aborts or resets the connection, and the client's `http.client` call can raise `ConnectionAbortedError` or `ConnectionResetError`. The guard suite sends the same kind of rejected POSTs (with small bodies) on memory, graph and J-Space, so the race can land on any check; the 12:40 report places it at the first new J-Space check. Whether that exact run failed this way cannot be proven because its console log was not kept (N2). The stress set had six request kinds; the one exception was on the bad-Origin POST with the 8 KB unread body, 1 in 540 of that kind and 1 in 2,040 requests overall. See W3 for severity and fix.

## 7. Download harness, validate, ports and processes

- **Harness:** `python -B scripts\test_download_scripts.py --log <temp log>` exit 0; 12 `TEST:` blocks, 55 `ASSERT PASS`, 0 `ASSERT FAIL`, `SUMMARY: PASS (all assertions passed); asserts pass=55 fail=0; started 2026-12-21 14:03:02`. The kept `logs\phase9-download-test.txt` was not overwritten (15,967 bytes, mtime 11:17). Source files: `download-bubba.sh` 332 lines sha256 `770686db9948fa9959b7bd320da850747869707bac4bc189537645d0d21a79cb`; `download-bubba.cmd` 399 lines sha256 `99625954562444a9853f2efb6bc813287e83a5e83f20246a074bd41f7e2b679c`; both match round 6.
- **Real dry runs (no network, hash the 8 model files):** `bash download-bubba.sh --dry-run` exit 0; `download-bubba.cmd --dry-run` exit 0 (run as `cmd.exe /c` with argument conversion off). Each printed 8 `SKIPPED` rows, `Total bytes: 12707151680`, `Verified bytes (OK + SKIPPED): 12707151680`, `RESULT: PASS`.
- **`llama-swap -validate`:** `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)`. `config\llama-swap.yaml` is 5,911 bytes.
- **Ports and processes:** no listener on 8080-8089 before the runs, mid-run (except the test's own website on 8089 during smoke), or after; after run C: 0 `python.exe`, 0 `llama-server.exe`, 0 `llama-swap.exe`; `tmp\` holds only `phase9-image-red-square.png`. The other audits' Python suites were active at 12:56 and 13:40-13:42; their runs are not mine.

## 8. Looks good (no finding)

- The new fix pass 6 checks catch real regressions: code-side broken copies for the J-Space 8,000-char cap, workspace prune, memory update cap and tags, graph integer checks and the clean-stop immutable read all exit 1 and name the exact checks.
- Same-suite isolation works for the eight suites that have per-PID folders and ports: both copies pass, folders and test ports differ, and JSON logs are replaced atomically. Stop-ownership x2 and guard x2 were clean.
- `Stop-Bubba.cmd` passes the stop script exit code through, prints a clear failure line and exits 1; a broken wrapper exits 0 on the same failure.
- The live memory and graph DBs are byte-identical after every run, with no sidecar files; all DB-reading suites copy or open with `immutable=1`.
- Docs counts match the fresh logs (Start Here line 49; Phase 9 log section 25; fix pass 6 report), and the three round-6 doc items checked here are fixed.
- Download evidence reproduces: 12 cases, 55 assertions, 0 failures; both real dry runs exit 0 with 8 SKIPPED rows, 12,707,151,680 bytes and `RESULT: PASS`; `llama-swap -validate` exits 0.

## 9. Missing evidence a user would try (live stack, GPU, real embed, browser)

These need a model, the live stack or a real browser; no-GPU work above cannot close them. Order: one model set at a time, clean stop between loads.

1. **Memory edit/delete with the real embed model (R2 W3 / G3).** On a temp DB copy: save a fact, `memory_update` it, run `memory_search` (new text found, old text not), `memory_delete` it (search and recall no longer return it); decide the orphan `raw`, `episodes`, `summaries` rows and stale `entities.mentions`.
2. **Model-driven tool calls (G4).** Real 4B calls of `memory_save/update/delete/search` and `graph_add_note/link`, `graph_update_note/link`, `graph_delete_note/link` on temp copies, then read back.
3. **Crash/restart and interrupted writes (G2, G14).** Memory write, stop, restart, recall; parallel save and search; kill a service during a save and check SQLite integrity and row counts.
4. **Website (G7, G10).** Folders tab Browse/Save in a real browser; six-tab row at 320, 360, 375 and 1280 px with no horizontal overflow and zero console errors; full chat matrix (plain, memory, graph, J-Space; 3 runs each) in Modes B/C/D; multi-tab and long session with the six-tab UI; real phones and a second browser.
5. **Live error paths and concurrency (G6, G8).** Kill one tool service mid-chat, kill llama-swap mid-chat, force a timeout, recover; 3-5 parallel tool chats from two sessions; one mode swap from two sessions.
6. **RAM soak (G5).** 50+ sequential tool chats with per-process RAM sampling.
7. **Mode B (G1, G11).** Quiet-desktop budget rerun against 11250 MiB and 19.2 GB with the desktop idle clarified (baseline was 11170 MiB with 730 MiB desktop apps); Ornith coding task on Mode B with the final build (3 thinking-off + 1 thinking-on).
8. **Mode C / Ornith edge (C2, G13).** Run the Ornith edge prompt through the website chat with graph tools attached; rerun `scripts\phase9_preflight.py` so the fixed XML detector is proven live.
9. **Graph chats in Modes B/C/D (G9).** Three runs each with read-back on a temp graph copy.
10. **Capacity (G12).** Fill a temp graph DB to 2,000 notes / 8,000 links and check refusals and latency; decide and test a memory capacity limit; J-Space 200/200 is already covered.
11. **Launchers live (no model).** Run `Start-Bubba.cmd`, check health on 8080, 8084, 8087, 8088, 8089 (8085/8086 closed until a memory model loads), run `Stop-Bubba.cmd` on the real stack, check ports close and no process stays (this also exercises the new exit-code block with real stop results); stop a real recorded `llama-server.exe` memory child on 8085/8086 with `stop_bubba.py`.
12. **Optional (G15).** One J-Space multi-step task at 261k context in Mode D.
13. **Owner items (unchanged):** licence TODO wording, NVIDIA CUDA EULA redistribution decision, revenue cap, `llama-connect.exe` upstream notice, the real 6-step fresh-start proof. Optional follow-ups from this report: single-instance lock for smoke (W1), memory log path keys (W2), drain-body helper and a stress rerun with one full guard pass (W3), static `Stop-Bubba.cmd` check (N1).

## 10. Final state after the audit

- Only project file written: this report. The nine JSON logs and `.txt` logs hold run C (14:05:41-14:06:45); the shared memory and website logs got entries from the suites as in any run. The kept `logs\phase9-download-test.txt` was not touched.
- Scratch copies, temp vaults, stress logs and the earlier scratch folder were deleted; `tmp\` holds only `phase9-image-red-square.png`. No broken copy, temp vault or scratch file remains in the project.
- No llama-server, llama-swap or test service was started; no stack or test port is open; no Python or llama process is left.
- No source, config, data, vault note or past report was edited. `git status --short` after this report shows only `GamePlan\18-swarm-round7-a-code.md`, `GamePlan\18-swarm-round7-c-docs.md` (not mine) and this report.
