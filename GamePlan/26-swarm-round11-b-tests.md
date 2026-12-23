# Round 11 swarm audit (tests and evidence) of BubbaAI

Date: 2026-12-21, ~19:07-19:23 local. Auditor: tests and evidence axis (Buffy), read-only on project files.
Baseline audited: fix pass 10 (`88bd28f5`, record `42303ab7`). Report audited: `GamePlan\25-fix-pass10.md` and the evidence in `logs\`.
No model loaded, no stack started, no GPU work. No project file was edited. Only this report and new logs under `logs\round11-b-*` (ignored by git) were written. Scratch copies were made under `tmp\` and a short-lived `scripts\_r11_neg_guard.py`, and were deleted. Another auditor's `GamePlan\26-swarm-round11-c-docs.md` and other auditors' `tmp\_round11_*` probe files were not touched.

**Verdict: FAIL 1, WARN 1, NOTE 2.** The one FAIL is a test-isolation fault (two copies of the guard suite at once collide when the two PIDs differ by a multiple of 700). The product code and the pass-10 claims held up under fresh runs.

## Fresh run summary

Nine suites, one at a time, `python -B` from `E:\Bubba`, 19:07:30-19:09:04. Console copies `logs\round11-b-<suite>.out`, JSON copies `logs\round11-b-<name>.json`.

| Suite | Result | Time | Evidence |
| --- | --- | --- | --- |
| Service guard | **PASS 74/74** | 19:07:30-19:08:01 | `logs\round11-b-guard.json`, `logs\round11-b-phase9_service_guard_test.out` |
| Graph tools | **PASS 20/20** | 19:08:01-19:08:05 | `logs\round11-b-graph.json` |
| Memory tools | **PASS 68/68** | 19:08:05-19:08:09 | `logs\round11-b-memory.json` |
| Config validate | **PASS 79/79** | 19:08:09-19:08:10 | `logs\round11-b-config.json` |
| Paths web | **PASS 40/40** | 19:08:10-19:08:17 | `logs\round11-b-paths.json` |
| Stop ownership | **PASS 28/28** | 19:08:17-19:08:42 | `logs\round11-b-stop.json` |
| Phase 8 logic | **PASS 20/20** | 19:08:42-19:08:43 | `logs\round11-b-logic.json` |
| Phase 8 smoke | **PASS 35/35** | 19:08:43-19:09:03 | `logs\round11-b-smoke.json` |
| Vault check | **PASS 7/7** | 19:09:03-19:09:04 | `logs\round11-b-vault.json`, `logs\round11-b-phase2_vault_check.out` |

Total 74+20+68+79+40+28+20+35+7 = **371 true checks**, same as `25-fix-pass10.md`. Vault check real counts (`details` in `logs\round11-b-vault.json`): 42 vault notes, 223 public files, 1,560 log refs, 0 missing, 0 unresolved wikilinks, 0 forbidden name hits, 0 drive hits, floors 20/120/500, 10% drop limit, `baseline_updated: true`, vault bytes 1,328,872, backup bytes 45,879,196.

## 1. Guard suite 74/74 and the new checks

`logs\round11-b-guard.json`: 74 checks, all true. The 12 new checks are present and 74 - 12 = 62 old checks. Names (all 12):

`jspace_prune_restore_failure_named`, `jspace_prune_unlink_failure_logged`, `jspace_prune_trash_mkdir_message`, `run_guarded_keyboard_interrupt_fail_copy`, `run_guarded_failure_keeps_previous_details`, `vault_reset_ok_logged`, `vault_reset_failed_keeps_baseline`, `vault_no_reason_keeps_baseline_and_drop_fails`, `reject_reply_connection_close_header`, `chunked_accepted_4kb_200`, `chunked_accepted_over_2mb_413`, `drain_slow_overflow_413_no_abort`.

Each of the 12 was broken in a scratch copy of `scripts\phase9_service_guard_test.py` (check forced false; for the four checks inside the drain-probe `try/except` the forced raise is placed just after that `except`, because the probe catches exceptions inside it). Every run exited **1**, wrote a new `.fail-*.json` copy and a **real traceback** (`Traceback (most recent call last)` and `round11 forced failure at <check>`), and `pass: false`. Summary `logs\round11-b-neg-all.json`; driver logs `logs\round11-b-neg-driver.out`, `-neg2-driver.out`, `-neg3-driver.out`, `-neg4-driver.out`; one console log per check `logs\round11-b-neg-<check>.out`. Scratch copy deleted after every run (`scripts\_r11_neg_guard.py` is gone; `ls scripts` has no `_r11*`).

| Check forced false | rc | New `.fail` copy (under `logs\`) | Traceback |
| --- | --- | --- | --- |
| vault_reset_failed_keeps_baseline | 1 | `phase9-service-guard-test.fail-20261221-191314-4912.json` | real |
| vault_no_reason_keeps_baseline_and_drop_fails | 1 | `phase9-service-guard-test.fail-20261221-191331-5380.json` | real |
| drain_slow_overflow_413_no_abort | 1 | `phase9-service-guard-test.fail-20261221-191713-10684.json` | real |
| reject_reply_connection_close_header | 1 | `phase9-service-guard-test.fail-20261221-191740-8356.json` | real |
| run_guarded_keyboard_interrupt_fail_copy | 1 | `phase9-service-guard-test.fail-20261221-191441-11108.json` | real |
| jspace_prune_restore_failure_named | 1 | `phase9-service-guard-test.fail-20261221-191443-13044.json` | real |
| jspace_prune_unlink_failure_logged | 1 | `phase9-service-guard-test.fail-20261221-191445-9056.json` | real |
| jspace_prune_trash_mkdir_message | 1 | `phase9-service-guard-test.fail-20261221-191447-948.json` | real |
| vault_reset_ok_logged | 1 | `phase9-service-guard-test.fail-20261221-192031-4404.json` | real |
| run_guarded_failure_keeps_previous_details | 1 | `phase9-service-guard-test.fail-20261221-192042-7624.json` | real |
| chunked_accepted_over_2mb_413 | 1 | `phase9-service-guard-test.fail-20261221-192108-1676.json` | real |
| chunked_accepted_4kb_200 | 1 | `phase9-service-guard-test.fail-20261221-192145-2360.json` | real |

Note: the pass-10 stored proof for `chunked_accepted_4kb_200` (`logs\fix-pass10-neg-guard.out`, `logs\phase9-service-guard-test.fail-20261221-185921-5104.json`) was a check-only failure with `failure_summary` and no traceback, exactly as `25-fix-pass10.md` says; the fresh proof above adds the real-traceback case. (lost in the fix pass 13 log cleanup; the file no longer exists; see `GamePlan\31-fix-pass13.md:82` and `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups never copied logs)

## 2. The `jspace_requested_*` flake: timing bug in the test (and a weak tie-break in the service), not a race

- Stored evidence of the pass-10 flake: `logs\phase9-service-guard-test.fail-20261221-190046-10640.json` (run 19:00:16-19:00:46, only `jspace_requested_existed_before_prune` and `jspace_requested_pruned_not_reused` false; every other check true, `reject_stress` ok). This failed fresh run is **not** mentioned in `25-fix-pass10.md` (see NOTE 2). (lost in the fix pass 13 log cleanup; the file no longer exists; see `GamePlan\31-fix-pass13.md:82` and `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups never copied logs)
- Probe `logs\round11-b-jspace-tie.json` (150 rounds, two workspaces created back to back through `JSpaceStore`, no HTTP): `same_created_second` 150/150, `same_mtime` 57/150, and **22/150 rounds where the service's oldest-first order differs from creation order**. Example: `ws-...-61ef` created first and `ws-...-214d` second, both `2026-12-21T19:12:45` and both mtime `1797901965.1254385`, sorted list puts `214d` first.
- Cause: `scripts\jspace_service.py:262-277` sorts by `(stamp, mtime, p.name)`; the `created`/`updated` stamp has one-second resolution and the Windows mtime only changes on a clock tick, so a fast pair ties on both and the random hex suffix in the name decides. The guard test (`scripts\phase9_service_guard_test.py:670-696`) creates two workspaces back to back and assumes `p0 = ids[-2]` is the oldest. When the pair ties, the other workspace is pruned and both `jspace_requested_*` checks go false.
- Conclusion: **timing assumption in the test**, not a race or corruption in the service. `open_workspace` runs under `self.lock`; no data is lost and every hash/limit check still holds. It is still a real service limitation worth a note: for workspaces created in the same clock tick "oldest first" is arbitrary (random name), so pruning can drop a newer workspace instead of the older one. Fix direction: make the guard test age its two workspaces (distinct `updated` or a short sleep), and optionally give the service sub-second ordering (or a counter) for tied files.

## 3. Drain and close, six stress rounds

Direct probe `logs\round11-b-drain-probe.json` (scratch J-Space service on a free port, console `logs\round11-b-drain-probe.out`, service log `logs\round11-b-drain-service.log`):

| Probe | Status | Connection header | Client error |
| --- | --- | --- | --- |
| 70 KB rejected (evil Origin) | 403 | close | none |
| 1 MB rejected (evil Origin) | 403 | close | none |
| chunked ~1.12 MB rejected (evil Origin, 70 x 16 KB) | 403 | close | none |
| 2.1 MB accepted-origin body over the 2 MB cap | 413 | close | none |
| accepted chunked 4 KB | 200 (parsed, `ok: true`, task stored) | not sent (normal reply) | none |
| accepted chunked 2.16 MB (132 x 16 KB) | 413 | close | none |
| slow overflow: 2.6 MB in 26 pieces, 0.08 s apart (~2.1 s) | 413 | close | send error none, read error none |

Guard checks in `logs\round11-b-guard.json`: `drain_reject_70kb_no_abort`, `drain_reject_1mb_no_abort`, `drain_reject_chunked_no_abort`, `drain_reject_over_2mb_413_no_abort`, `drain_slow_overflow_413_no_abort`, `reject_reply_connection_close_header` and `reject_post_large_body_no_abort` all true; `reject_stress = {requests: 400, ok: true, errors: []}`.

Six 400-request stress rounds (400 requests each = **2,400 requests, 0 errors, 0 aborts**):
- round 1: `logs\round11-b-guard.json` (`reject_stress` 400 / true / `[]`)
- rounds 2-3: the two simultaneous isolation copies, `logs\phase9-service-guard-test.fail-20261221-190957-1488.json` and `...-191003-8488.json` (both `reject_stress` 400 / true / `[]`, even though other checks failed)
- rounds 4-6: `logs\round11-b-stress-round4.json`, `-round5.json`, `-round6.json` and console `logs\round11-b-stress-round4.out`..`round6.out` (19:17:40-19:19:12), each PASS 74/74 with `reject_stress` 400 / true / `[]`.

## 4. J-Space atomicity

- Locked victim probe `logs\round11-b-jspace-locked.json` (in-process `JSpaceStore`, cap 1, idle grace 300 s, both files idle, one file opened read-only to lock it): with the **oldest** victim locked and with the **newest** victim locked, the open raises `WorkspaceCapBusy`, text starts "workspace limit reached (1) and workspace '...' could not be removed (PermissionError: [WinError 32] ...", all file hashes before == after, `.trash` entries `[]`, no new files created. In both cases.
- Guard unit checks `jspace_prune_locked_file_409`, `jspace_prune_locked_file_restores_all`, `jspace_prune_vanished_file_no_409`, `jspace_prune_failed_save_restores`, `jspace_prune_restore_failure_named`, `jspace_prune_unlink_failure_logged`, `jspace_prune_trash_mkdir_message` are all true in `logs\round11-b-guard.json`.
- Truthful double faults: the restore-failure check requires the 409 to name the stranded id, contain "remain in the trash" and **not** contain "nothing was pruned", with one file still in `.trash` and `pruned_total == 0`; the unlink-failure check requires `trash_left == pruned_workspaces` (2 entries), two `trash unlink failed` log lines and two files left; the blocked-trash check requires the message to contain "trash folder" and not "workspace none". All three were also each forced to fail (table in section 1) and `scripts\jspace_service.py:353-449` confirms the code paths. No unlink failure is swallowed silently any more (logged at `:422`).

## 5. Reset baseline (stored proof)

Script `tmp\_r11_reset.py` ran scratch copies of `scripts\phase2_vault_check.py` with `OUT_JSON`/`RESET_LOG` redirected to `logs\round11-b-reset-*`; a fake previous baseline (100 notes / 400 files / 3,000 refs) was used. Summary `logs\round11-b-reset-summary.json`; JSON outputs `logs\round11-b-reset-ok.json`, `-fail.json`, `-noreason.json`; reset log `logs\round11-b-reset-ok.jsonl`; stdout `logs\round11-b-reset-*.stdout.txt`. The live reset log `logs\phase2-vault-baseline-resets.jsonl` is still 0 bytes (date 17:57, untouched), matching the report's "never run in the live tree".

- **Failing reset** (`--reset-baseline "round11 floor fail"`, floor 50): exit 1, `pass: false`, top-level `baseline_reset: null`, `details` keeps `vault_notes: 100`, `public_files_scanned: 400`, `log_refs_checked: 3000`, `baseline_updated: false`, `current_totals` 42/223/1560, no reset-log file, stdout has `BASELINE RESET: not recorded (run failed; baseline kept)` and `DRIFT FAIL:`; `.fail` copy `logs\round11-b-reset-fail.fail-20261221-191224-12788.json`. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)
- **Missing reason** (`--reset-baseline` alone): exit 1, old totals 100/400/3000 kept, no reset-log file, `.fail` copy `logs\round11-b-reset-noreason.fail-20261221-191224-11892.json`. The **next normal run** exits 1 with `DRIFT FAIL: log refs count 1560 is 48.0% below the previous run (3000)`, `vault notes count 42 ... below the previous run (100)` and `public files ... below the previous run (400)` - the drop check still trips.
- **Passing reset** (`--reset-baseline "round11 proof reset"`): exit 0, `baseline_reset.reason` recorded, `baseline_updated: true`, new totals 42/223/1560 stored, exactly one line in the reset log, `BASELINE RESET:` printed.

## 6. Two copies at once, validate, download harness, backups

- **FAIL 1 - two copies at once: 16/18, not 18/18.** Ran two copies of each of the nine suites at the same time (`logs\round11-b-iso-<suite>-a.out` and `-b.out`, summary `logs\round11-b-isolation-summary.json`). 16 runs exited 0 PASS (graph, memory, config, paths web, stop ownership, logic, smoke, vault check - both copies each). **Both copies of the service guard suite failed**: copy a `jspace_overcap_refusal_deletes_nothing` false, copy b `jspace_prune_refuses_active_409`, `jspace_prune_refusal_keeps_workspace`, `jspace_overcap_refusal_deletes_nothing` false (`logs\round11-b-iso-phase9_service_guard_test-a.out`/`-b.out`; fail copies `logs\phase9-service-guard-test.fail-20261221-190957-1488.json` and `...-191003-8488.json`). Cause: `scripts\service_guard.py:358` picks the base as `20000 + (pid % 700) * 40`; PIDs 1488 and 8488 have the same remainder (88), and `sg.test_port_base(1488, (0,2,4,6))` and `sg.test_port_base(8488, (0,2,4,6))` both return **23520** (proved directly). Both copies then use the same four ports; `start()` sees the other copy's `/health` (200) and attaches to the other copy's J-Space service with the other copy's data folder, so the J-Space checks read the wrong state and fail. This is deterministic whenever two PIDs differ by a multiple of 700 (or 7000, 14000, ...) and both starts probe before either binds. The docstring at `:345-347` only says "Different processes usually get different bases because their PIDs differ"; the probe/start-window explanation at `:349-357` does not cover this collision. It is a test-helper fault, not product code, and the pass-7 "18/18" claim is not a guarantee. Fix direction: add a per-process entropy term (for example PID range wider than 700, or a random start plus the existing free-port step), and extend the docstring sentence in `test_port_base`.
- `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate` exit 0, `config is valid: 7 model(s), 0 peer(s)` (`logs\round11-b-llamaswap-validate.out`).
- Download harness `python -B scripts/test_download_scripts.py --log logs\round11-b-download-test.txt` exit 0: `SUMMARY: PASS (all assertions passed); asserts pass=55 fail=0` (`logs\round11-b-download-test.txt`, `logs\round11-b-download-harness.out`).
- Backups: `backups\main\2026-12-18` is present and untouched; slots 1-5 exist, each holds a `2026-12-21` folder plus the manual pass copies in slot1 (pass5, pass6, pass8, pass9, pass10), slot2 (pass7), slot3 (pass4b). All five slots carry the same date `2026-12-21`, so `backup.pick_slot` picks slot1 by slot order - the report's "slot1 is the oldest slot" is true in effect. `backup.dir_bytes("backups")` = **45,879,196 bytes** (same as vault check `backup_bytes`), well under the 400 GB cap (`scripts\backup.py:35`: `MAX_BYTES = 400 * 1024 ** 3`). The manual copy `backups\slot1\2026-12-21-pass10` really has 168 files / 2,957,880 bytes; component sizes in the report (vault 1,313,073; scripts 1,479,464; config 68,257; website 94,830; `backups-README.md` 2,256) add up to the same total. `logs\fix-pass10-backup.txt` ends `RESULT: PASS`; `logs\fix-pass10-backup-attempt.out` shows the refused `backup.py` attempt (`RESULT: FAIL - E:\Bubba\backups\slot1\2026-12-21 already exists`).

## 7. Evidence hygiene of `25-fix-pass10.md`

Verified good:
- **Counts**: fresh 74 / 20 / 68 / 79 / 40 / 28 / 20 / 35 / 7 and 371 total match the report; "62 -> 74" matches 74 checks minus the 12 new names = 62.
- **Console logs**: all nine `logs\fix-pass10-*.out` exist, end in `RESULT: PASS` (smoke `SMOKE RESULT: PASS`), and their mtimes follow the claimed run windows: guard 19:03:46, graph 19:03:51, memory 19:03:56, config 19:03:57, paths 19:04:04, stop 19:04:29, logic 19:04:29, smoke 19:04:49, vault 19:05:52. The pass commit is 19:05:29 and the record commit 19:05:49; the vault console log at 19:05:52 is the post-report final check that section 29 of [[Phase 9 - Log]] describes. No log is older than the run it describes.
- **Line references**: every `file:line` in items 1-11 checked against the files and matched (`phase2_vault_check.py:22,63,164,252,317,318,350`; `service_guard.py:40,41,232,246,299,341,368,484,531,550,592`; `jspace_service.py:353,382,383,386,408,412,421,422,448,449,562`; `graph_service.py:907`; `memory_service.py:1327`; `website_service.py:1052`; `phase8_smoke.py:35`; `phase9_stop_ownership_test.py:41`; `phase9_jspace_fix_check.py:54`; guard test `:258,286,302,392,457,491,510,530,749,758,767,771`; Graph note `:177,181,185,189,193`; `GamePlan\README.md:21,70`; `23-fix-pass9.md:14,15,20,58` with `232-304` and `reset-no-reason.out` twice; `Decision - Paths and Setup.md:53,151`).
- **Report's broken-copy claim**: `logs\fix-pass10-neg-guard.out` shows rc 1 with only `chunked_accepted_4kb_200` false, and `logs\phase9-service-guard-test.fail-20261221-185921-5104.json` has `failure_summary` and no `traceback` key, as the report states. (lost in the fix pass 13 log cleanup; the file no longer exists; see `GamePlan\31-fix-pass13.md:82` and `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups never copied logs)
- **Backup and git**: backup log and attempt log exist; backup copy counts/sizes match; `git show --stat 88bd28f` is 24 files, 1,075 insertions, 85 deletions as stated; author MrBubba; record commit `42303ab7`. Live DB hashes unchanged (`6356f90ec758a688...`, `03143c7154ba9a0f...`), no `-wal`/`-shm` sidecars, no listener on 8080-8089, no Python or llama process left at the end of this audit; `tmp\` holds only `phase9-image-red-square.png` plus the other auditors' `_round11_*` probe files.

Findings:
- **NOTE 1 - one unbacked sentence in the vault log.** `vault\80 Work on the project\Logs\Phase 9 - Log.md:1445` (section 29) says: "A broken config suite copy with `test_port_base(..., start=65000)` still exits 1 with a real traceback and `.fail` copy." No log or `.fail` copy for that run exists: a scan of `logs\` for files written 18:46-19:06 finds only `logs\backup-20261221-184624.txt` besides the pass-10 logs, there is no `logs\phase9-config-validate-test.fail-*`, and the only `start=65000` traceback logs are `logs\fix-pass9-neg-portbase*` from pass 9. `25-fix-pass10.md` does not repeat this claim. Either drop the sentence or store the proof next time.
- **NOTE 2 - the intermediate guard failure and the test-port weakness are not recorded in the pass-10 report.** The pass-10 fresh guard run at 19:00:16 failed on the two `jspace_requested_*` checks (fail copy `logs\phase9-service-guard-test.fail-20261221-190046-10640.json`); the report and section 29 only show the later passing run, so the flake and its cause are invisible to a reader of the report (WARN in section 2). The report's "Left open" keeps only the probe/start window; it does not mention the PID-modulo-700 base collision that breaks two copies at once (FAIL 1). (lost in the fix pass 13 log cleanup; the file no longer exists; see `GamePlan\31-fix-pass13.md:82` and `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups never copied logs)

## What needs a GPU, live stack, browser or the owner

Not run in this pass by rule, so not verified here: any model-loaded tool call, the real llama-swap proxy with a model, the website pages in a browser, the full stack start/stop through `Start-Bubba.cmd`/`Stop-Bubba.cmd`, and the owner decisions (revenue cap, two model-licence TODOs, CUDA EULA terms, upstream copyright string, publish target, fresh-start proof and licence sign-off).

## Say plainly

One FAIL, one WARN, two NOTEs were found. The product-side fixes of pass 10 all held under fresh runs: 74/74 guard with all 12 new checks shown to fail loudly, 371/371 across nine suites, truthful drain/close (including a slow 2.6 MB sender and 2,400 stress requests with zero errors), truthful J-Space trash behaviour, and the reset-baseline protections. The failures are in the test harness: two copies of the guard suite collide when their PIDs differ by a multiple of 700, and the `jspace_requested_*` pair is a timing flake in the guard test (plus a random tie-break for same-tick workspaces in the service).
