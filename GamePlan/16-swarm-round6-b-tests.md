# 16 — Swarm Audit B, Round 6: Tests and Evidence

Date: 2026-12-21 (machine clock 11:23–11:39). Read-only audit. No GPU work, no model load, no stack start: no llama-swap, no llama-server, no service on the stack ports. The only project file written is this note. I ran the nine no-GPU suites, the download harness and broken copies of them; scratch copies lived in `tmp/_audit6` and were deleted at the end. No project source, config, data, vault note or past GamePlan report was edited. Before this note was written `git status --short` showed only the parallel round-6 code note `GamePlan/16-swarm-round6-a-code.md` (untracked, not mine).

Fresh runs rewrite the nine JSON logs (expected for this audit job). A parallel audit in the same workspace also ran suites during this pass; see W1 and the log-time notes below.

## 1. Verdict

**CLEAN — no FAIL items. New findings: FAIL 0, WARN 3, NOTE 3.**

- Every round-5 tests item (FAIL 1, WARN 3, NOTE 1) is CLOSED. Round 4 items T1–T7 are CLOSED (T5 via the real helper check).
- All nine suites pass a fresh sequential run and every suite count matches its console output and its JSON log. The counts quoted as current in the vault, `GamePlan/15-fix-pass5.md` and `Phase 9 - Log.md` section 24 match.
- Every broken copy exits 1 and names the broken check. The vault pills (planted name, planted drive phrase, collapsed vault, missing refs) fail with exit 1. `scripts/backup.py` with a bad `--date` exits 1 with a `RESULT: FAIL` log and no traceback.
- Download evidence reproduces: 12 cases, 55 assertions, 0 failures; both real `--dry-run` runs exit 0 with 8 SKIPPED rows, 12,707,151,680 bytes and `RESULT: PASS`.
- Warnings: W1 the stop-ownership suite shares a fixed temp folder and a fixed log path, so two runs at the same time corrupt each other (I saw one failed fresh run); W2 five vault lines say the live `config/llama-swap.yaml` is 5,923 bytes but the file is 5,911 bytes; W3 three round-1 documentation items (C1, C4, C5) are still open and are not in the fix pass 5 "left open" list.

## 2. Fresh run: console against JSON log against docs

All nine suites were run with `python -B <script>` from `E:\Bubba` at machine time 11:28:24–11:29:25 (the stop suite was then run 10 more times, see W1). Console output, JSON log and claimed counts:

| Suite | Console / JSON checks | `pass` | Exit | JSON log (started) | Claimed in docs | Match |
| --- | --- | --- | --- | --- | --- | --- |
| Service guard | 39/39 true | true | 0 | `logs/phase9-service-guard-test.json` (11:28:24) | 39/39 | yes |
| Graph tools | 16/16 true | true | 0 | `logs/phase9-graph-tools-test.json` (11:28:30) | 16/16 | yes |
| Memory tools | 63/63 true | true | 0 | `logs/phase9-memory-tools-test.json` (11:28:32) | 63/63 | yes |
| Config validate | 79/79 true | true | 0 | `logs/phase9-config-validate-test.json` (11:28:35) | 79/79 | yes |
| Paths web | 40/40 true, `non_bool_checks: []` | true | 0 | `logs/phase9-paths-web-test.json` (11:28:36) | 40/40 | yes |
| Stop ownership | 25/25 true (after W1 reruns) | true | 0 | `logs/phase9-stop-ownership-test.json` (last run 11:37:08) | 25/25 | yes, with W1 |
| Phase 8 logic | 20/20 true | true | 0 | `logs/phase8-logic-check.json` + `.txt` (11:29:04) | 20/20 | yes |
| Phase 8 smoke | 34/34 true | true | 0 | `logs/phase8-smoke.json` + `.txt` (11:29:04) | 34/34 | yes |
| Vault check | 7/7 true | true | 0 | `logs/phase2-vault-check.json` (11:29:24) | 7/7 | yes |

Vault check details of the 11:29 run: 42 vault notes, 203 public files scanned, 1,466 log refs checked (both slash styles), 0 unresolved WikiLinks, 0 missing refs, 0 forbidden-name hits, 0 drive-restriction hits, floors `{vault_notes: 20, public_files: 50, log_refs: 1}`. The parallel code audit later rewrote the same JSON at 11:36:58: 204 public files (its new note), same other totals, 7/7 PASS. Mutable totals are not quoted as current in the docs.

Where the counts are claimed and checked:

- `vault/Start Here.md:49` and `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:28-53,62,64,66`: memory 63/63, config 79/79, paths 40/40, stop 25/25, guard 39/39, graph 16/16, logic 20/20, smoke 34/34, vault 7/7 — all match. Older counts are dated history.
- `vault/80 Work on the project/Logs/Phase 9 - Log.md:1208-1243` (section 24) and `GamePlan/15-fix-pass5.md` section 4: same nine counts; match.
- `logs/phase9-download-test.txt` counts (12 cases, 55 asserts) match the rerun (section 4).

Live DB hashes after the runs, matching the guard, graph and memory logs and the fix pass 5 record: `memory/memory.db` 434,176 bytes sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph/graph.db` 40,960 bytes sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`. `memory/` and `graph/` hold only their database file (no `-wal`, no `-shm`), as fix pass 5 claims.

## 3. Closure table

### Round-5 tests items (`GamePlan/14-swarm-round5-b-tests.md`)

| ID | Item | Status | Evidence |
| --- | --- | --- | --- |
| FAIL 1 | Stale suite counts (52/52, 61/61, 30/30, 16/16) in the Decision note and vault notes | **CLOSED** | `Decision - Paths and Setup.md:28-53,62,64,66` now carry 63/63, 79/79, 40/40, 25/25 (older counts dated); fresh logs match (section 2). |
| WARN 1 | `13-fix-pass4-b-docs.md:58` claimed 198 files / 1,436 refs matched the kept log | **CLOSED** | `GamePlan/13-fix-pass4-b-docs.md:58` now quotes only the stable 7/7, 42 notes and zero errors; 198/1,436 is labelled the pass-4B run, superseded by the later reruns of the same log. |
| WARN 2 | Memory test opened the live DB without `immutable=1`, creating or touching a sidecar | **CLOSED** | `scripts/phase9_memory_tools_test.py:9,102-103` opens `mode=ro&immutable=1`; checks at `:387-389` compare `-wal`/`-shm` presence before and after. Fresh run 63/63; `memory/` holds only `memory.db`; hash unchanged. |
| WARN 3 | Dummy-parent check was self-referential and called no project helper | **CLOSED** | `scripts/stop_bubba.py:166-176` has `other_python_processes()` (skips own PID and `os.getppid()`); `scripts/phase9_stop_ownership_test.py:244-284` starts a child Python process that imports `stop_bubba`, calls `python_process_lines()` and `other_python_processes()`, and asserts the test PID is in the full list but not in the other list. Fresh run: `dummy_parent_excluded_from_python_count: True`. |
| NOTE 1 | Counts could collapse to 1 note / 0 refs and still pass | **CLOSED** (residual NOTE 1 below) | `scripts/phase2_vault_check.py:37-39,195-201` adds floors (20 notes, 50 public files, 1 log ref); a collapsed vault with 1 note and 0 refs exits 1 and names `vault_notes_found` and `vault_log_refs_exist`. |

### Round-4 tests items (`GamePlan/12-swarm-round4-b-tests.md`)

| ID | Status | Proof |
| --- | --- | --- |
| T1 vault notes 41 stale | **CLOSED** | No 41-notes claim remains; mutable totals point to the JSON log. |
| T2 "561 log refs" stale | **CLOSED** | No 561 claim remains; round-5 W1 wording fix applied. |
| T3 Phase 8 smoke 31/31 quoted as current | **CLOSED** | `vault/60 Website/Trainer Website.md` and `Benchmarks.md:1043` mark it old, current 34/34; fresh log 34/34. |
| T4 keep the download harness | **CLOSED** | `scripts/test_download_scripts.py` reran this pass (section 4); broken copy exits 1. |
| T5 parent PID dummy-parent check | **CLOSED** | Now closes round-5 WARN 3; calls the real helpers. |
| T6 backslash log refs not counted | **CLOSED** | Fresh log counts 1,466 refs across both slashes; planted missing ref in either slash fails and is named. |
| T7 mutable totals in docs | **CLOSED** | Current suite counts are stable and match; mutable vault totals stay in the JSON log. |

### Round-3 items still listed in round 4

All twelve closed items plus F2 (stale smoke quote) are **CLOSED**: F2 closed by round-5 T3, the rest verified in round 4 and unchanged. No round-3 test item is open.

### Round-2 items still listed in round 4

| ID | Status | Proof |
| --- | --- | --- |
| R2 W3 real-embed memory search/recall after edit/delete, orphan rows | **OPEN** | Still no real-embed test. `scripts/memory_service.py` `delete_fact` still leaves `raw`, `episodes`, `summaries` rows and `entities.mentions`; `GamePlan/15-fix-pass5.md` "Left open" lists this (N7). |
| R2 W5 clean-stop helper ownership | **CLOSED** | Helpers call `stop_bubba.other_python_processes()` and `stop_bubba.stop_recorded_processes()`; the stop suite is 25/25 and the static check passes. |

### Round-1 items still open (from round 4 section 5)

| ID | Status | Evidence |
| --- | --- | --- |
| C1 quiet Modes A–D 4/4 with no log | **OPEN** | `Benchmarks.md:1043` still quotes "4/4 PASS (pre-audit; log overwritten)". Marked historical, but no log backs the numbers. |
| C2 Ornith XML detector live rerun | **OPEN** | `logs/phase9-preflight.json` / `.txt` mtime is still 2026-12-19 17:52; only the unit checks in the config suite cover the detector. |
| C3 quiet plan 11:48 overwritten | **PARTLY** | Numbers still quoted at `Benchmarks.md:488` area, marked overwritten; no log. |
| C4 cap4096 file not named | **OPEN** | `Benchmarks.md:298` still says "within 4096, 4096 and 8192 tokens" and does not name `logs/phase4-coding-task-cap4096.json`. |
| C5 Phase 5 two GPU fields | **OPEN** | `Benchmarks.md:316` still shows "1521 (before 626)" with no field names. In `logs/phase5-pair-bench.json` point `alone_gpu_rerank`: server `gpu_after_load.used_mib` = 1521, point `loaded_gpu.used_mib` = 1582, `gpu_before.used_mib` = 626. |
| G1 Mode B over 11250 MiB | **OPEN** | `logs/phase9-part3-modes.json`: Mode B 11356 MiB, `all_pass: false`; `Benchmarks.md` keeps the FAIL. |
| G2 crash/restart persistence | **OPEN** | No test or log. |
| G3 graph/memory update/delete | **PARTLY** | No-model graph 16/16 and memory 63/63 (embed stubbed) pass; real-embed edit/delete and search parity open (see W3 above). |
| G4 model-driven memory/graph add/update/delete | **OPEN** | No model test for the new graph/memory tools. |
| G5 RAM soak / Mode B RAM | **OPEN** | No soak test. |
| G6 live error paths | **OPEN** | Offline smoke only. |
| G7 real phones / other browsers / 320 px after the Folders tab | **OPEN** | `logs/phase9-part3-browser.json` is the five-tab UI at 1280×720 and 375×720 only; the six-tab row with the Folders tab has no browser run. |
| G8 concurrency | **PARTLY** | `logs/phase9-part3-website.json` has `multitab` (two concurrent plain chats) and a 10-turn `long_session`; no 3–5 parallel tool chats and no mode swap from two sessions. |
| G9 graph chats in Modes B/C/D | **OPEN** | `logs/phase9-part3-website.json` `mode_chats` has B memory, C graph, D memory (one each, plus plain); no three-run graph chat per mode. |
| G10 website chat matrix per mode | **PARTLY** | Part 3 website 25/25 (Mode A plan) and B/C/D 6/6 pass, on the pre-Folders tab UI; Folders tab in a real browser and repeated runs open. |
| G11 Ornith coding task on Mode B | **OPEN** | `Benchmarks.md:298` is the Phase 4 result; no final-build Mode B coding log. |
| G12 memory/graph near-capacity | **PARTLY** | `logs/phase9-part3-opt-jspace-cap.json` 6/6 (J-Space 200 workspaces / 200 steps); no graph 2,000-note / 8,000-link test and no memory capacity limit test. |
| G13 Ornith edge loop fallback | **OPEN** | No live rerun; `logs/phase9-preflight.json` unchanged. |
| G14 concurrent/interrupted writes | **OPEN** | No test. |
| G15 optional 261k J-Space task | **OPEN** (optional) | `logs/phase9-part3-opt-long261k.json` is a 261k prompt with memory pair + J-Space live (6/6), not a J-Space multi-step task. |

## 4. Negative tests: every suite can fail

Broken copies were made in `tmp/_audit6/neg/copies` with `sys.path` pointing at `scripts/`, evidence paths redirected to scratch files, and the copies deleted after the run (all scratch files are gone). Every copy exited 1 and named the broken check.

| Suite | Deliberate break in the copy | Failing check(s) | Exit |
| --- | --- | --- | --- |
| guard | Bad-Host check expects 200 instead of 403 | `graph_bad_host_403`, `memory_bad_host_403`, `jspace_bad_host_403` | 1 |
| graph tools | Missing-note update expects 200 instead of 404 | `update_missing_note_404` | 1 |
| memory tools | Wrong-type no-side-effect check expects 999,999 facts | `save_wrong_types_no_side_effect` | 1 |
| config validate | Memory host rejection probe uses a valid loopback host | `rejects_memory_host_0000` | 1 |
| paths web | Expected label changed to "Models folder WRONG" | `get_paths_has_root_and_labels` | 1 |
| stop ownership | Recorded good entry expects a wrong reason string | `recorded_good_entry_allowed` | 1 |
| phase 8 logic | Second graph link repointed to `lonely` | `graph_longest_is_two_hop` | 1 |
| phase 8 smoke | `bad_msg` probe sends "Hi" instead of "" | `bad_msg_400` false; `SMOKE RESULT: FAIL` | 1 |
| download harness | `exit 0` inserted in the sh copy's FILES block | 12 `ASSERT FAIL`; `SUMMARY: FAIL` | 1 |

Vault check plants (real `phase2_vault_check.py` copy, temp root with 60 harmless script files, temp vault, output to scratch):

| Plant | Result | Exit |
| --- | --- | --- |
| Clean control: 20 notes, 20 valid refs | 7/7 PASS, `vault_notes: 20`, `log_refs_checked: 20` | 0 |
| Collapsed vault: 1 note, 0 refs | FAIL; names `vault_notes_found`, `vault_log_refs_exist` | 1 |
| Forbidden personal name on line 1 | FAIL; `public_no_forbidden_name` false; `forbidden_name_hit_count: 1` | 1 |
| Planted drive-restriction phrase (the banned wording about the system drive) on line 1 | FAIL; `public_no_c_drive_ban` false; `c_ban_hit_count: 1` | 1 |
| Missing backslash ref `logs\zz-audit6-nosuch.txt` | FAIL; `missing_logs: [["note00.md", "logs/zz-audit6-nosuch.txt"]]` | 1 |
| Missing forward-slash ref `logs/zz-audit6-nosuch-fwd.txt` | FAIL; named in `missing_logs` | 1 |

`scripts/backup.py` with bad dates:

- `python -B scripts/backup.py --label "audit6 bad date" --date bad --log <scratch>`: exit 1, `RESULT: FAIL - --date must be YYYY-MM-DD, got 'bad'`, 0 traceback lines.
- The same with `--date 2026-02-30`: exit 1, `RESULT: FAIL - --date must be a real date YYYY-MM-DD, got '2026-02-30'`, 0 traceback lines.

## 5. Download scripts

Rerun with the kept log untouched: `python -B scripts/test_download_scripts.py --log <scratch>`, exit 0; 12 `TEST:` blocks, 55 `ASSERT PASS`, 0 `ASSERT FAIL`, `SUMMARY: PASS (all assertions passed); asserts pass=55 fail=0`.

- Source files on disk: `download-bubba.sh` 332 lines sha256 `770686db9948fa9959b7bd320da850747869707bac4bc189537645d0d21a79cb`; `download-bubba.cmd` 399 lines sha256 `99625954562444a9853f2efb6bc813287e83a5e83f20246a074bd41f7e2b679c`. Both match the source lines in the kept `logs/phase9-download-test.txt`.
- Real dry runs (no network, hashes the 8 model files): `download-bubba.sh --dry-run` exit 0; `download-bubba.cmd --dry-run` exit 0 (run as `cmd.exe /c` with argument conversion off); each printed 8 `SKIPPED` rows, `Total bytes: 12707151680`, `Verified bytes (OK + SKIPPED): 12707151680`, `RESULT: PASS`. Matches the kept log and round 4/5.
- The kept log was not overwritten by this audit (only the scratch log was written). The synthetic cases use the real scripts with only the model list block replaced, so they rerun from the repo.

## 6. Honesty check of `GamePlan/15-fix-pass5.md`

| Claim | Check | Result |
| --- | --- | --- |
| Backup `backups\slot1\2026-12-21-pass5`: vault 46 / 1,252,276 B, scripts 95 / 1,398,843 B, config 26 / 68,257 B, website 4 / 94,601 B, `backups-README.md` 10,486 B; trees matched; log `logs\fix-pass5-backup.txt` | Log matches those numbers; the folder holds 172 files / 2,824,463 bytes = the five parts summed; log `logs\fix-pass5-backup.txt` has `RESULT: PASS`. | true |
| Backups total 29,728,532 bytes | Current total is 29,720,302 bytes. The difference is 8,230 bytes in `backups\README.md`, rewritten by the post-audit fix (slot-count wording removed) after the backup log was written. The log number was true when written; no slot backup changed. | true at the time (NOTE 3) |
| `logs\fix-pass5-negative-checks.txt` exists and says all nine broken copies, plants and bad dates behave | File exists, `RESULT: PASS`, lists guard 3 checks, graph, memory, config, paths, stop dummy-parent, logic, smoke, 12 download asserts; vault collapsed / missing refs / name / drive rule; bad-date logs. This audit reproduced all of these with its own broken copies. | true |
| `logs\fix-pass5-audit-fixes.txt` PASS (backup rotation with a manual folder, `split_facts` 50/51, `app.js` unload branch) | File exists with those three checks and `RESULT: PASS`. | true |
| Bad-date logs `logs\fix-pass5-backup-baddate.out` and `logs\fix-pass5-backup-baddate2.out` | Both exist; `RESULT: FAIL` lines for `bad` and `2026-02-30`, no traceback. | true |
| `memory\memory.db-shm` and empty `-wal` removed; `memory\` holds only `memory.db`; hash unchanged | `memory/` holds only `memory.db` (434,176 B, `6356f90e…`); `graph/` only `graph.db` (`03143c71…`). | true |
| All nine suites rerun on final files with the section 4 counts | This audit's fresh run matches every count (section 2). The stop suite is sensitive to a second concurrent run (W1). | true sequentially |
| `config\llama-swap.yaml` and `config\paths.json` unchanged; validate exits 0 | File unchanged since commit `c3166f7`; `llama-swap.exe -validate` exit 0, `config is valid: 7 model(s), 0 peer(s)`. Byte size differs from vault docs — see W2. | true |
| `python -B scripts/phase2_vault_check.py` PASS 7/7; README 70 lines; `GamePlan\README.md` 70 lines | Fresh run 7/7; both files are 70 lines. | true |
| Git: commits `19dece1`, `ec72a66`, then a post-audit fix commit; author MrBubba; nothing pushed | `git log`: `7574919` (post-audit fixes), `ec72a66`, `19dece1`; no remote in use; tree clean apart from the parallel code note. | true |

No claim in `15-fix-pass5.md` was found without a backing log or file, except the byte-size wording it repeats from the vault (W2).

## 7. Findings

| ID | Severity | Finding and evidence | Why it matters | Smallest real fix |
| --- | --- | --- | --- | --- |
| W1 | **WARN** | **Stop-ownership suite (and the other suites with a fixed `TEST_DIR`) cannot run twice at the same time.** My first fresh run in the loop (11:24:09) exited 1 with `recorded_stop_posts_shutdown_to_own_pid: False`, `recorded_stop_kills_own_pid: True`, `RESULT: FAIL`; the JSON log from that minute listed `kill_all_leaves_foreign_server_alive_no_post` and `recorded_stop_posts_shutdown_to_own_pid` false while the console listed only the second. `scripts/phase9_stop_ownership_test.py:44` sets `TEST_DIR = bp.TEMP / "_phase9_stop_ownership_test"` (fixed name; `:374-376` deletes it on exit), and the JSON path is fixed too. The parallel round-6 code audit was running the same suites at that time (`GamePlan/16-swarm-round6-a-code.md` appeared at 11:37), so two instances shared the helper, marker file and log. Ten sequential reruns after that all passed (`RESULT: PASS`, 25/25). | Two audits or a rerun during a session can produce a false FAIL (exit 1) and a log that contradicts the console. The `TEST_DIR` pattern is in all nine suites. | In each suite make the temp folder per process (`bp.TEMP / f"_phase9_stop_ownership_test_{os.getpid()}"`, and the same for the other eight), or refuse to start when the folder already exists; keep the JSON output path as is. Then rerun the nine suites. |
| W2 | **WARN** | **Vault docs quote the wrong size for the live config.** `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:37` and `:108`, and `vault/80 Work on the project/Logs/Phase 9 - Log.md:780`, `:808`, `:945` say `config/llama-swap.yaml` is **5,923 bytes** "measured on disk 2026-12-21". The file is **5,911 bytes** (mtime 2026-12-20 23:30:34; same 5,911 bytes in HEAD `c3166f7`). `llama-swap.exe -validate` is still valid: `config is valid: 7 model(s), 0 peer(s)`. | A measured-size claim that does not match the file is exactly the kind of number this loop exists to keep true. | Change 5,923 to 5,911 in those five lines (or drop the byte count and keep the validate output and the file path). Rerun the vault check. |
| W3 | **WARN** | **Three round-1 documentation items are still open and are missing from the fix pass 5 "Left open" list.** `vault/70 Tests and benchmarks/Benchmarks.md:298` (C4: "within 4096, 4096 and 8192 tokens", no `logs/phase4-coding-task-cap4096.json`), `:316` (C5: "1521 (before 626)" with no field names; in `logs/phase5-pair-bench.json` point `alone_gpu_rerank` the 1521 is the server `gpu_after_load.used_mib`, the point `loaded_gpu.used_mib` is 1582, and `gpu_before.used_mib` is 626), and `:1043` (C1 still quotes the overwritten quiet-desktop Modes A–D "4/4 PASS"). `GamePlan/15-fix-pass5.md` section 5 lists only code NOTEs and owner items, and the round-5 tests report closed only T1–T7. | A reader cannot repeat C4 or C5 from the rows because the log file and the field are not named; C1 quotes a result with no log. | One doc edit: name `logs/phase4-coding-task-cap4096.json` in the C4 row; write "server `gpu_after_load` 1521 (point `loaded_gpu` 1582; `gpu_before` 626)" in the C5 row; mark the C1 line as "no log; history only" or remove the numbers. Add C1/C4/C5 to the left-open list. |
| N1 | **NOTE** | **Vault drift floors are minimums.** `scripts/phase2_vault_check.py:37-39` uses 20 notes, 50 public files and 1 log ref. My clean control (20 notes, 20 refs, 60 dummy script files) passes 7/7; a vault trimmed to 20 plain notes with 1 valid ref also passes. Accepted as designed from round 5 (a per-suite expected-count map was declined). | A large loss of notes or refs above the floor would still pass. Low risk while the vault is edited by passes that rerun the check. | Optional: record the last known totals in the JSON and warn when a run drops more than a set share (for example 10%). |
| N2 | **NOTE** | **The download harness needs a `bash` on PATH.** `scripts/test_download_scripts.py` resolves `bash` with `shutil.which("bash")`; on this PC that is the Freebuff-bundled Git bash (in the kept log, under the user profile). Without it the harness catches the error and exits 1 with a clear message, but the 12 synthetic cases then cannot rerun. Related: in Git Bash, `cmd /c` arguments get path-converted, so run the real cmd dry run as `MSYS2_ARG_CONV_EXCL='*' cmd.exe /c "E:\Bubba\download-bubba.cmd --dry-run"` (it then exits 0). | Portability and repeatability of the download evidence on a machine without Git bash or from Git Bash. Not a defect in the download scripts. | Add one line to `START.md`/the harness docstring that Git bash (or any bash) must be on PATH, and use the `MSYS2_ARG_CONV_EXCL` form in the docs; the harness already reports the missing bash clearly. |
| N3 | **NOTE** | **Fix-pass backup total drift is from the README edit.** `logs/fix-pass5-backup.txt` says backups total 29,728,532 bytes; the folder now totals 29,720,302 bytes. The difference is `backups\README.md` (rewritten after the audit fix, slot-count wording removed); the slot copies are unchanged. | A reader comparing the log with `backup.dir_bytes` sees an 8,230-byte gap. | No code change; optionally add one sentence in `backups\README.md` or the Phase 9 log that the README edit changed the total after the backup log was written. |

No FAIL item was found in this round for tests and evidence.

## 8. Looks good (no finding)

- The round-5 fixes are real in code and in fresh output: `immutable=1` read with a sidecar check, the real `other_python_processes()` called from a child process, drift floors, backup bad-date fail log, slot rotation clearing manual folders, `split_facts` 50/51 boundary.
- A glance at the other suite scripts shows the same check-map pattern `pass = bool(checks) and all(...)` and `sys.exit(main())`; broken copies exit 1 for all eight code suites.
- Live DBs are untouched by every suite and hold only their database file. No llama or Python process was left, and no stack or test port was open after the runs.

## 9. Missing evidence a user would try (GPU / live-stack list for the next pass)

These need a model, the real stack, or a real browser; no-GPU work above cannot close them. Order: one model set at a time, clean stop between loads.

1. **Memory edit/delete with the real embed model (R2 W3 / G3).** On a temp DB copy: save a fact, `memory_update` it, run `memory_search` (new text found, old text not), `memory_delete` it (search and recall no longer return it); decide the orphan `raw`, `episodes`, `summaries` rows and stale `entities.mentions`.
2. **Model-driven tool calls (G4).** Real 4B calls of `memory_save/update/delete/search` and `graph_add_note/link`, `graph_update_note/link`, `graph_delete_note/link` on temp copies, then read back.
3. **Crash/restart and interrupted writes (G2, G14).** Memory write → stop → restart → recall; parallel save + search; kill a service during a save and check SQLite integrity and row counts.
4. **Website (G7, G10).** Folders tab Browse/Save in a real browser; six-tab row at 320, 360, 375 and 1280 px with no horizontal overflow and zero console errors; full chat matrix (plain, memory, graph, J-Space; 3 runs each) in Modes B/C/D; multi-tab and long session with the new six-tab UI; real phones and a second browser.
5. **Live error paths and concurrency (G6, G8).** Kill one tool service mid-chat, kill llama-swap mid-chat, force a timeout, recover; 3–5 parallel tool chats from two sessions; one mode swap from two sessions.
6. **RAM soak (G5).** 50+ sequential tool chats with per-process RAM sampling.
7. **Mode B (G1, G11).** Quiet-desktop budget rerun against 11250 MiB and 19.2 GB with the desktop idle clarified (baseline was 11170 MiB with 730 MiB desktop apps); Ornith coding task on Mode B with the final build (3 thinking-off + 1 thinking-on).
8. **Mode C / Ornith edge (C2, G13).** Run the Ornith edge prompt through the website chat with graph tools attached, check the loop stops with a clear answer or error; rerun `scripts/phase9_preflight.py` so the fixed XML detector is proven live.
9. **Graph chats in Modes B/C/D (G9).** Three runs each with read-back on a temp graph copy.
10. **Capacity (G12).** Fill a temp graph DB to 2,000 notes / 8,000 links and check refusals and latency; decide and test a memory capacity limit; J-Space 200/200 is already covered.
11. **Launchers (new, no model).** Run `Start-Bubba.cmd`, check health on 8080, 8084, 8087, 8088, 8089 (8085/8086 closed until a memory model loads), run `Stop-Bubba.cmd`, check ports close and no process stays; stop a real recorded `llama-server.exe` memory child on 8085/8086 with `stop_bubba.py`.
12. **Optional (G15).** One J-Space multi-step task at 261k context in Mode D.
13. **Owner items (unchanged):** licence TODO wording, NVIDIA CUDA EULA redistribution decision, revenue cap, `llama-connect.exe` upstream notice, optional `Stop-Bubba.cmd` exit-code and launcher log-mode changes, the real 6-step fresh-start proof.

## 10. Final state after the audit

- Scratch folder `tmp/_audit6` deleted; `tmp/` holds only the pre-existing `phase9-image-red-square.png`. No broken copy, temp vault or scratch file remains.
- No llama-server, llama-swap or test service was started; no stack or test port is open; no Python test process is left.
- The kept nine JSON logs were rewritten by this audit's fresh runs (11:28–11:29, stop suite last 11:37:08); the vault check JSON was then rewritten by the parallel code audit at 11:36:58 (204 public files, same pass). `logs/phase9-download-test.txt` was not touched.
- No source, config, data, vault note or past report was edited. `git status --short` before this note showed only the parallel `GamePlan/16-swarm-round6-a-code.md`.
