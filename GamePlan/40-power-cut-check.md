# 40 - Power-cut damage check (2026-12-23)

Read-only check after the reported power cut during fix pass 17. No model was loaded, no GPU work was done, no training ran and nothing was pushed. The only new tracked file is this report. Evidence is under `logs\powercut-*`.

## 1. Result

**CLEAN: no real damage was found.** At the check start the repository was intact at HEAD `a2fd0c230f57ec782ba33f85be12ca36ba01b499`; every tracked file matches HEAD under Git filters; both SQLite databases (SQLite is the local single-file database engine) pass `integrity_check` (SQLite's built-in consistency check) and keep their pre-outage hashes; all backups are readable; all nine suites pass 422/422; the config validates with 7 models; the ports are closed and no Python or llama process is left. No repair or deletion was done.

Timeline note: in the requested window (2026-12-22 22:20 to 2026-12-23 12:05), file mtimes run from 22:24:06 to 23:12:52; the last pre-resume writes are later than the stated 22:26 cut. All tracked files in that window match HEAD under Git filters, so the exact cut minute does not change the result.

## 2. Repository integrity

- `git fsck --full` (Git's object checker; a blob is Git's stored copy of one file version): exit code 0. Exact output:

```text
dangling blob 1d5180a42f1c3383ba7c7bd0a50f0837ef0168df
dangling blob 43c439c65f0ea3128e9d695a68199e72bfb5aa6b
dangling blob b777d2d8319c2e79d00d5e35cddef736e91d03cd
dangling blob d829c93f3c204ce6aeaf2500eefe4da9c0041d4b
```

- The four dangling blobs (a dangling blob is an unreferenced stored blob that no commit points to) are old blobs from 2026-12-20 and 2026-12-21 (an old licence text, old audit and log copies); they are not commit objects and are not corruption. No repair is needed.
- `git status --porcelain`: empty. `git diff HEAD`: empty. `git diff --stat HEAD`: empty. `git diff HEAD --name-only`: empty. `git diff --cached HEAD`: empty. `git diff` (index to working tree): empty.
- At the start of this check, before this report commit, HEAD was `a2fd0c230f57ec782ba33f85be12ca36ba01b499`. There were 44 commits reachable from HEAD and 44 from `--all`; this report commit is the next one. The four pass-17 commits `c889ef3`, `dd0e7f9`, `9210196` and `a2fd0c2` are commit objects and ancestors of the check-start HEAD (full IDs and checks are in `logs\powercut-git.json`). `git cat-file` reads them and fsck checked every object.
- No `index.lock`, `shallow.lock` or `*.lock` file exists in `.git`. Four old `next-index-*.lock` files exist only inside the untouched snapshot `backups\git-before-rebuild-2026-12-21\.git` and are dated 2026-12-15; they are not active repo locks.

## 3. Tracked files against HEAD

- 398 tracked files, 0 missing. Git normal filters (`git hash-object`) match the HEAD blob for all 398 files; index and working tree are equal.
- Raw byte compare: 317 files are byte-identical to the HEAD blob. 81 files differed in checkout form only at check time (80 now after `.gitattributes` was normalized to LF in fix pass 18):
  - 48 text files had CRLF line endings in the working tree and LF in the HEAD blob at check time. CRLF means a carriage return byte (13) followed by a line feed byte (10), the normal Windows line ending; LF means a line feed byte (10); Windows `core.autocrlf=true` checks such files out with CRLF. Replacing CRLF with LF makes each one byte-equal to HEAD; `git diff` is empty. This is normal checkout form, not pass-17 content work. One of the 48, `.gitattributes`, had mixed line endings (one CRLF line and one LF line); fix pass 18 normalized it to LF, so it now equals HEAD byte for byte and the live list has 47 text files (80 files with the 33 DLLs).
  - 33 DLL files under `tools\llama.cpp\b13435\` have a Git LFS pointer blob in HEAD (about 132 bytes) and the full binary in the working tree (for example `cublasLt64_13.dll`, 499,102,832 bytes). Git LFS (Large File Storage) is a Git extension that keeps large files outside the normal Git store; the pointer is a small text file that names the stored large file. Smudge means Git replaces that pointer with the full large file when it checks out the working tree. This is normal Git LFS smudge, not damage.
- No file differs from HEAD by Git content. No pass-17 edit is missing or extra. The full list of the 81 checkout-form files is in Appendix A.

## 4. Partial-write scan

Scanned 10,031 files in the whole project tree. No tracked file, live document or config file is zero-byte or truncated. Findings are old logs or known audit scratch.

### 4.1 Files under tmp or logs with mtime from 2026-12-22 22:20 to 2026-12-23 12:05

All are readable; the JSON files among them parse; the plain-text logs are readable and show no partial-write marker. Ten more files in the same window are tracked pass-17 work and match HEAD under Git filters: four GamePlan reports, `scripts\phase9_service_guard_test.py`, four vault notes and `backups\README.md`.

| Path | What it is | Live references | Keep or remove |
| --- | --- | --- | --- |
| `logs/round17-b-final-state.py` | Round-17 tests audit script; plain text | None | Keep (audit scratch evidence) |
| `logs/round17-b-vault-final.json` | Round-17 tests audit vault JSON; parses | GamePlan\38-swarm-round17-b-tests.md | Keep (audit evidence) |
| `logs/round17-b-vault-final.out` | Round-17 tests audit vault stdout; ends RESULT: PASS | None | Keep (audit evidence) |
| `logs/round17-b-final-state.json` | Round-17 tests audit final-state JSON/text; complete | GamePlan\38-swarm-round17-b-tests.md | Keep (audit evidence) |
| `logs/round17-b-final-state.out` | Round-17 tests audit final-state stdout; complete | None | Keep (audit evidence) |
| `logs/round17-b-final-state.txt` | Round-17 tests audit final-state JSON/text; complete | GamePlan\38-swarm-round17-b-tests.md | Keep (audit evidence) |
| `logs/backup-20261222-222609.txt` | First manual backup attempt; complete FAIL because slot1 date folder existed; the next backup succeeded | None | Keep (history; no live effect) |
| `logs/fix-pass17-backup.txt` | Pass-17 pre-edit backup record; complete; RESULT: PASS; 195 files / 4,191,765 bytes | GamePlan\39-fix-pass17.md; Decision; Phase 9 - Log | Keep (evidence) |
| `logs/fix-pass17-refscan.txt` | Pass-17 checker working or analysis text log from the interrupted session; readable text; no JSON parse applies | None | Keep (history; no live effect) |
| `logs/fix-pass17-proto.txt` | Pass-17 checker working or analysis text log from the interrupted session; readable text; no JSON parse applies | None | Keep (history; no live effect) |
| `logs/fix-pass17-proto2.txt` | Pass-17 checker working or analysis text log from the interrupted session; readable text; no JSON parse applies | None | Keep (history; no live effect) |
| `logs/fix-pass17-findlines.txt` | Pass-17 checker working or analysis text log from the interrupted session; readable text; no JSON parse applies | None | Keep (history; no live effect) |
| `logs/fix-pass17-proto-nofb.txt` | Pass-17 checker working or analysis text log from the interrupted session; readable text; no JSON parse applies | None | Keep (history; no live effect) |
| `tmp/_ref_block.txt` | Scratch copy of a checker function block; plain text; complete ending | None | **Remove** (cut-window temporary scratch; not cited; scope note below) |
| `logs/fix-pass17-misses.txt` | Pass-17 checker working or analysis text log from the interrupted session; readable text; no JSON parse applies | None | Keep (history; no live effect) |
| `logs/fix-pass17-misses-full.txt` | Pass-17 checker working or analysis text log from the interrupted session; readable text; no JSON parse applies | None | Keep (history; no live effect) |
| `logs/fix-pass17-misses-full2.txt` | Pass-17 checker working or analysis text log from the interrupted session; readable text; no JSON parse applies | None | Keep (history; no live effect) |
| `logs/fix-pass17-misses-full3.txt` | Pass-17 checker working or analysis text log from the interrupted session; readable text; no JSON parse applies | None | Keep (history; no live effect) |

This removal advice covers the cut-window files in this table only. `tmp\` also holds 19 older uncited scratch items outside the cut window; fix pass 18 lists them here and leaves them in place (do not delete them as part of this report): `_phase9_stop_ownership_test_5436\`, `probe13.py`, `probe13_headers\`, `probe13_headers.py`, `probe13_sig\`, `probe13b\`, `probe13b.py`, `probe13c.py`, `probe13d.py`, `probe13e.py`, `probe13f.py`, `probe13g.py`, `round13_iso.py`, `round13_neg.py`, `round16_audit_docs.py`, `round16_audit_guard.py`, `round16_audit_vault.py`, `round16_fresh.py` and `round16_stale2.py`. `tmp\phase9-image-red-square.png` is cited evidence and must stay.

### 4.2 Zero-byte files (13)

None is tracked or live state. All are old logs; empty stderr or output is normal for those runs.

| Path | What it is | Live references | Keep or remove |
| --- | --- | --- | --- |
| `logs/phase2-vault-baseline-resets.jsonl` | Baseline reset log; empty because no reset was recorded | Yes: the vault Decision note names it, and `scripts\phase2_vault_check.py` appends to it and reads it only in the rollback path; the empty file is a valid live log | Keep (empty log is valid) |
| `logs/round11-probe-edges.err` | Round-11 probe stderr; empty on success | None | Keep (old log) |
| `logs/round11-probe-guarded.err` | Round-11 probe stderr; empty on success | None | Keep (old log) |
| `logs/round11-probe-vault.err` | Round-11 probe stderr; empty on success | None | Keep (old log) |
| `logs/round12-sidecar-watch-r9-11.jsonl` | Round-12 sidecar watch log; empty means no events | GamePlan\28-swarm-round12-b-tests.md | Keep (old evidence) |
| `logs/round14-proofs-run.out` | Round-14 audit stdout redirect; empty | None | Keep (old log) |
| `logs/round16-cleanup.out` | Round-16 cleanup stdout redirect; empty | None | Keep (old log) |
| `logs/phase4-coding-task/attempt1/response.txt` | Old Phase 4 coding-task empty response | Only `scripts\phase4_coding_task.py` writes this path | Keep (old run record) |
| `logs/phase4-coding-task/attempt1/task_scheduler.py` | Old Phase 4 coding-task empty output | Only `scripts\phase4_coding_task.py` writes this path | Keep (old run record) |
| `logs/phase4-coding-task/attempt1-cap4096/response.txt` | Old Phase 4 coding-task empty response | Only `scripts\phase4_coding_task.py` writes this path | Keep (old run record) |
| `logs/phase4-coding-task/attempt1-cap4096/task_scheduler.py` | Old Phase 4 coding-task empty output | Only `scripts\phase4_coding_task.py` writes this path | Keep (old run record) |
| `logs/phase4-coding-task/attempt2-cap4096/response.txt` | Old Phase 4 coding-task empty response | Only `scripts\phase4_coding_task.py` writes this path | Keep (old run record) |
| `logs/phase4-coding-task/attempt2-cap4096/task_scheduler.py` | Old Phase 4 coding-task empty output | Only `scripts\phase4_coding_task.py` writes this path | Keep (old run record) |

### 4.3 Files named *.tmp, *.tmp-*, *.lock, *.part or *.crdownload

Four files match only `*.lock`, all inside the old backup snapshot `backups\git-before-rebuild-2026-12-21\.git\` (files `next-index-13120.lock`, `next-index-6124.lock`, `next-index-6648.lock`, `next-index-6748.lock`; 38,141 to 45,988 bytes; dated 2026-12-15). They are old backup contents, not active locks; keep the backup untouched. No `*.tmp`, `*.part` or `*.crdownload` file exists in the project.

### 4.4 JSON and Markdown parse failures

JSON: 1842 files outside `.git`, `backups`, `tools` and `models`; 1829 parse and 13 do not. All 13 failures are old audit logs, not live data:

| Path | What it is | Live references | Keep or remove |
| --- | --- | --- | --- |
| `logs/round14-pid-alive.json` | Old probe output: one JSON object followed by a stray `  "pass": true` and `}` fragment; malformed when written | GamePlan\32-swarm-round14-b-tests.md | Keep (old audit log) |
| `logs/round15-scratch/neg_lock/guarded_unit/unique.fail-20261222-184706-4032-1.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_lock/guarded_unit/unique.fail-20261222-184706-4032.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_lock/guarded_unit/unique.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_seed/guarded_unit/unique.fail-20261222-184637-4032-1.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_seed/guarded_unit/unique.fail-20261222-184637-4032.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_seed/guarded_unit/unique.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_seqproc/guarded_unit/unique.fail-20261222-184803-4032-1.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_seqproc/guarded_unit/unique.fail-20261222-184803-4032.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_seqproc/guarded_unit/unique.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_sig/guarded_unit/unique.fail-20261222-184735-4032-1.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_sig/guarded_unit/unique.fail-20261222-184735-4032.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |
| `logs/round15-scratch/neg_sig/guarded_unit/unique.json` | Round-15 scratch test file with plain text `first failure` or `second failure` (intentional bad JSON for a fail-copy name test) | GamePlan\34-swarm-round15-b-tests.md; 34-swarm-round15-c-docs.md | Keep (round-15 scratch) |

Markdown: 268 files outside `.git`, `backups`, `tools` and `models`; 267 are clean and one old scratch note fails the control-character check: `logs\round14-scratch\vault_bad\80 Work on the project\Logs\Phase 9 - Log.md` (1 control character, planted as a bad-vault test copy; referenced by `GamePlan\32-swarm-round14-b-tests.md`; keep as old scratch). Under `backups`, 109 JSON files all parse; 238 Markdown copies were read and one historical copy (`backups\slot2\2026-12-22\vault\80 Work on the project\Logs\Phase 9 - Log.md`) held 12 control characters from before the pass-13 repair. That slot was rotated away by the pass-18 backup rotation (`logs\fix-pass18-backup.txt` records `clearing oldest slot slot2 (old dates ['2026-12-22'] ...)`), so the file no longer exists; pass-18 state is in `GamePlan\42-fix-pass18.md` section G. The live evidence for the count is `logs\fix-pass18-control-scan.txt` and `.json`: a fix pass 18 rerun of the vault scanner `scan_control_file` on the matching Git blob from commit `4c7a0b6` gives 12 hits — line 1501 two 0x02, line 1505 one 0x82 and one 0x0c, line 1507 one lone 0x0d and two 0x0c, line 1509 four 0x0c, line 1511 one 0x02. Here hex byte codes are byte values written in base 16 (`0x0c` is 12). Method counts: the vault scanner gives 12; a count that ignores every carriage return gives 11; a C0-only count that ignores carriage return gives 10 (C0-only means only byte values 0 to 31). The true count is 12 because a lone CR and bytes 0x7f to 0x9f are control characters, while a CR that is part of CRLF is allowed.

## 5. Databases and state files

`SHA-256` is a one-way fingerprint hash: a fixed 64-character hexadecimal value computed from file bytes; equal hashes mean the bytes match. `PRAGMA integrity_check` is SQLite's built-in consistency command; `ok` means the database passed.

| Database | Bytes | SHA-256 | PRAGMA integrity_check | Sidecars | Matches pre-outage recorded hash |
| --- | --- | --- | --- | --- | --- |
| `graph/graph.db` | 40960 | `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3` | ok | none | yes |
| `memory/memory.db` | 434176 | `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac` | ok | none | yes |

Only those two SQLite databases exist outside `.git`. Both pass `PRAGMA integrity_check` with `ok` and have no `-wal`, `-shm` or `-journal` files. Their hashes and sizes match the pre-outage record in `logs\round17-b-final-state.json` (mtime 2026-12-22 22:25:17, taken before the cut): `memory\memory.db` 6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac, 434,176 bytes; `graph\graph.db` 03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3, 40,960 bytes. Full check values are in `logs\powercut-state-backups.json`.

- `jspace` holds 137 state JSON files; all parse and there are no hidden files. No live `.seq_counter` or `.seq_counter.lock` exists under `jspace` (no J-Space write has run since the counter feature was added). The 11 `.seq_counter` files that exist are test copies under `logs\round14-scratch\` and `logs\round15-scratch\`; all parse as positive integers 1 to 24.
- All 9 JSON files in `config\` parse with no errors. The J-Space state and config checks are in `logs\powercut-state-backups.json`.

## 6. Backups

| Backup | Files | Bytes | Readable | Zero-byte files |
| --- | --- | --- | --- | --- |
| `backups/config-history` | 4 | 22964 | all files read | 0 |
| `backups/git-before-rebuild-2026-12-21` | 2929 | 12900774 | not read in full (old snapshot) | 0 |
| `backups/main` | 26 | 52953 | all files read | 0 |
| `backups/README.md` | 1 | 3126 | readable | 0 |
| `backups/slot1` | 195 | 4191765 | all files read | 0 |
| `backups/slot2` | 195 | 4059172 | all files read | 0 |
| `backups/slot3` | 195 | 4104142 | all files read | 0 |
| `backups/slot4` | 195 | 4132268 | all files read | 0 |
| `backups/slot5` | 195 | 4154625 | all files read | 0 |

- Rotating slots: slot1 `2026-12-23` 195 files / 4,191,765 bytes; slot2 `2026-12-22` 195 / 4,059,172; slot3 `2026-12-22` 195 / 4,104,142; slot4 `2026-12-22` 195 / 4,132,268; slot5 `2026-12-22` 195 / 4,154,625. Every file in main and all five slots was opened and read with no error; no backup file is zero bytes.
- Main-backup read proof: `logs\powercut-main-backup-read.json` (26 files, 52,953 bytes, 0 zero-byte, 0 unreadable); rotating-slot read results are in `logs\powercut-state-backups.json`.
- The pass-17 backup record `logs\fix-pass17-backup.txt` is PASS and matches slot1 `2026-12-23` (195 files / 4,191,765 bytes). No backup was deleted or overwritten by this check; the main backup and every slot are intact.

## 7. Code health after the cut

| Suite | Script | Checks | True | Exit | Log |
| --- | --- | --- | --- | --- | --- |
| guard | `scripts/phase9_service_guard_test.py` | 114 | 114 | 0 | `logs\powercut-guard.out` / `.json` |
| graph tools | `scripts/phase9_graph_tools_test.py` | 20 | 20 | 0 | `logs\powercut-graph.out` / `.json` |
| memory tools | `scripts/phase9_memory_tools_test.py` | 68 | 68 | 0 | `logs\powercut-memory.out` / `.json` |
| config validate | `scripts/phase9_config_validate_test.py` | 79 | 79 | 0 | `logs\powercut-config.out` / `.json` |
| paths web | `scripts/phase9_paths_web_test.py` | 40 | 40 | 0 | `logs\powercut-paths.out` / `.json` |
| stop ownership | `scripts/phase9_stop_ownership_test.py` | 33 | 33 | 0 | `logs\powercut-stop.out` / `.json` |
| logic | `scripts/phase8_logic_check.py` | 20 | 20 | 0 | `logs\powercut-logic.out` / `.json` |
| smoke | `scripts/phase8_smoke.py` | 36 | 36 | 0 | `logs\powercut-smoke.out` / `.json` |
| vault check | `scripts/phase2_vault_check.py` | 12 | 12 | 0 | `logs\powercut-vault.out` / `.json` |
| **Total** | 9 suites, solo and fresh | **422** | **422** | **0** | `logs\powercut-suites-summary.json` |

- All nine suites ran one at a time with no GPU and no model load: 422/422 true checks, all exit code 0, no traceback. The vault row ran before this report existed (265 public files and 66 docs at that run; 266 public files and 67 docs after this report was added; both numbers are historical). A final live vault check after this report was added also passed 12/12 with 0 misses (`logs\powercut-vault-final.out` / `.json`); fix pass 18 adds check 13 (`vault_current_statement_lines`) for a 13-check vault suite and updates the live counts to 269 public files and 68 docs (see `GamePlan\42-fix-pass18.md`).
- `llama-swap -validate`: exit code 0, `config is valid: 7 model(s), 0 peer(s)` (`logs\powercut-llama-swap-validate.out`). Config only; no server or model started.
- After the suites: ports 8080 to 8089 are all closed; no Python process other than the check script and no llama process is left; the test claim folder is empty (`logs\powercut-post-suite-state.json`).

## 8. Disk health (read-only)

- `Get-PhysicalDisk`: Samsung SSD 850 PRO 256GB Healthy / OK; Samsung SSD 850 PRO 128GB Healthy / OK; ST2000DM008-2FR102 Healthy / OK.
- `Get-Disk`: disk 0 Samsung SSD 850 PRO 128GB Healthy / Online; disk 1 ST2000DM008-2FR102 Healthy / Online; disk 2 Samsung SSD 850 PRO 256GB Healthy / Online.
- Drive mapping from `Get-Partition`: E: is disk 1 (ST2000DM008-2FR102, Healthy / OK / Online, NTFS volume Healthy / OK); F: is disk 2 (Samsung SSD 850 PRO 256GB, Healthy / OK / Online, NTFS volume Healthy / OK). Disk 0 holds the other volumes and is Healthy too. Raw output: `logs\powercut-disk-health.txt`.
- No chkdsk, repair or write to a disk was done.

## 9. Conclusion and recommendations

- No real damage was found, so there is nothing to repair. The only recommendation for the files inside the cut window is to remove the temporary cut-window scratch file `tmp\_ref_block.txt` when convenient; the 19 older uncited `tmp\` items outside the cut window (listed in section 4.1) are left in place and are not part of this recommendation. Keep the logs and the untouched backup snapshot locks. Nothing was deleted in this check.
- Not checked: the content of the huge model files was not hashed (they are untracked and unchanged by this check), no model was loaded or run on the GPU, and no live chat or service was started. The two SQLite databases, all tracked files, configs, state JSON, backups, suites, config validation and disk health were checked.

## Appendix A: 81 files at check time whose raw bytes differ from the HEAD blob (80 now; checkout form only)

All 47 CRLF text files still listed after fix pass 18: replacing CRLF with LF equals the HEAD blob; `git hash-object` equals HEAD for every file. Not pass-17 content work. `.gitattributes` was the 48th at check time; its mixed line endings were normalized to LF in fix pass 18, so it is no longer listed here and now matches HEAD byte for byte.

- `.gitignore`
- `GamePlan/20-swarm-round8-b-tests.md`
- `GamePlan/21-fix-pass8.md`
- `GamePlan/22-swarm-round9-a-code.md`
- `GamePlan/22-swarm-round9-b-tests.md`
- `GamePlan/22-swarm-round9-c-docs.md`
- `GamePlan/24-swarm-round10-a-code.md`
- `GamePlan/24-swarm-round10-b-tests.md`
- `GamePlan/26-swarm-round11-b-tests.md`
- `GamePlan/26-swarm-round11-c-docs.md`
- `GamePlan/28-swarm-round12-a-code.md`
- `GamePlan/28-swarm-round12-b-tests.md`
- `GamePlan/28-swarm-round12-c-docs.md`
- `GamePlan/29-fix-pass12.md`
- `GamePlan/30-swarm-round13-a-code.md`
- `GamePlan/30-swarm-round13-b-tests.md`
- `GamePlan/30-swarm-round13-c-docs.md`
- `GamePlan/32-swarm-round14-a-code.md`
- `GamePlan/32-swarm-round14-b-tests.md`
- `GamePlan/32-swarm-round14-c-docs.md`
- `GamePlan/34-swarm-round15-b-tests.md`
- `GamePlan/34-swarm-round15-c-docs.md`
- `GamePlan/35-fix-pass15.md`
- `VaultTeaching.md`
- `download-bubba.cmd`
- `scripts/jspace_service.py`
- `scripts/phase8_logic_check.py`
- `scripts/phase8_smoke.py`
- `scripts/phase9_config_validate_test.py`
- `scripts/phase9_graph_tools_test.py`
- `scripts/phase9_jspace_fix_check.py`
- `scripts/phase9_memory_tools_test.py`
- `scripts/phase9_part3_selfaudit.py`
- `scripts/phase9_paths_web_test.py`
- `scripts/phase9_service_guard_test.py`
- `scripts/phase9_stop_ownership_test.py`
- `scripts/service_guard.py`
- `vault/00 Start here/Fresh Project - Stack.md`
- `vault/10 Model/Drafter Slot.md`
- `vault/10 Model/Sidecars/Ornith - Bubba 9B.md`
- `vault/20 Server and engine/Server and Ports.md`
- `vault/30 Memory/Memory Overview.md`
- `vault/40 J-Space/J-Space.md`
- `vault/50 Graph/Graph and Graph RAG.md`
- `vault/70 Tests and benchmarks/Benchmarks.md`
- `vault/80 Work on the project/Logs/Phase 4 - Log.md`
- `vault/80 Work on the project/Phases/Phase 4 - Ornith Swap.md`

All 33 Git LFS DLL files: HEAD stores a small LFS pointer, working tree holds the smudged binary; `git hash-object` equals HEAD for every file. Not pass-17 content work.

- `tools/llama.cpp/b13435/cublas64_13.dll`
- `tools/llama.cpp/b13435/cublasLt64_13.dll`
- `tools/llama.cpp/b13435/cudart64_13.dll`
- `tools/llama.cpp/b13435/ggml-base.dll`
- `tools/llama.cpp/b13435/ggml-cpu-alderlake.dll`
- `tools/llama.cpp/b13435/ggml-cpu-cannonlake.dll`
- `tools/llama.cpp/b13435/ggml-cpu-cascadelake.dll`
- `tools/llama.cpp/b13435/ggml-cpu-cooperlake.dll`
- `tools/llama.cpp/b13435/ggml-cpu-haswell.dll`
- `tools/llama.cpp/b13435/ggml-cpu-icelake.dll`
- `tools/llama.cpp/b13435/ggml-cpu-ivybridge.dll`
- `tools/llama.cpp/b13435/ggml-cpu-piledriver.dll`
- `tools/llama.cpp/b13435/ggml-cpu-sandybridge.dll`
- `tools/llama.cpp/b13435/ggml-cpu-sapphirerapids.dll`
- `tools/llama.cpp/b13435/ggml-cpu-skylakex.dll`
- `tools/llama.cpp/b13435/ggml-cpu-sse42.dll`
- `tools/llama.cpp/b13435/ggml-cpu-x64.dll`
- `tools/llama.cpp/b13435/ggml-cpu-zen4.dll`
- `tools/llama.cpp/b13435/ggml-cuda.dll`
- `tools/llama.cpp/b13435/ggml-rpc.dll`
- `tools/llama.cpp/b13435/ggml.dll`
- `tools/llama.cpp/b13435/libomp.dll`
- `tools/llama.cpp/b13435/llama-batched-bench-impl.dll`
- `tools/llama.cpp/b13435/llama-bench-impl.dll`
- `tools/llama.cpp/b13435/llama-cli-impl.dll`
- `tools/llama.cpp/b13435/llama-common.dll`
- `tools/llama.cpp/b13435/llama-completion-impl.dll`
- `tools/llama.cpp/b13435/llama-fit-params-impl.dll`
- `tools/llama.cpp/b13435/llama-perplexity-impl.dll`
- `tools/llama.cpp/b13435/llama-quantize-impl.dll`
- `tools/llama.cpp/b13435/llama-server-impl.dll`
- `tools/llama.cpp/b13435/llama.dll`
- `tools/llama.cpp/b13435/mtmd.dll`
