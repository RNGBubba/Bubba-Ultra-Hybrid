# Pass 142m-gate-4-fixes: release gate 4 blockers closed

Date: 2026-12-29. Branch `main`, start HEAD `6de7461`. Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

Pass 142m-gate-4-fixes closes the three blockers and the test side effect in `GamePlan/Audit-release-gate-4-2026-12-29.md` (read-only audit, gitignored, not edited and not committed). The machine name is gone from `GamePlan/142l-gate-3-fixes.md` and the banned names scanner now rejects the machine name and fails on a scratch copy. `GamePlan/README.md` has the joined row split, the personal drive wording fixed, two older rows merged, and one new row for this pass, at exactly 80 lines. `MODEL-LICENCES.md` line 8 now names the 8 shipped model files with sizes and licences and says plainly that any other `.gguf` added locally is not part of the download or the licence list; the ninth test file on this PC was not deleted. `scripts/no_hardcoded_pc_test.py` check 4 now uses a temporary copy of the config, and `scripts/launcher_check.py` had the same side effect and now isolates its temporary FreeDive bridge config too. Both pass while the real stack stays up on all six ports. No model was loaded and no GPU work ran.

## Backup

`python -B scripts/backup.py --label "pre-142m-gate-4"` printed `RESULT: PASS`. Backup `backups/slot1/2026-12-29`, 609 files / 30,876,129 bytes; backups total after = 254,755,743 bytes. The slot held the same-day pass 142l backup, so the old slot copy was rotated after the verified copy.

## What changed

1. **Machine name in a shipped report and in the scanner.** `GamePlan/142l-gate-3-fixes.md` lines 21 and 25 now say `the PC's machine name` instead of the literal machine name. `scripts/banned_names_scan_test.py` gains the machine name built at run time from short pieces (`:48` `BRAND_RE` neighbour `MACHINE_NAME` / `MACHINE_RE`; no plain literal in the tracked file). It is checked case-insensitively on every tracked text line (`:117` `scan_text`), every tracked path (`:137` `scan_path`), and in the self-test (`:149` `selftest`). Real tree scan: PASS 1/1, 2,899 tracked files, 2,642 text files scanned, 2,899 path names checked, 3 allowlisted licence lines in 2 files, self-test PASS. Scratch proof: a temporary git tree with one tracked `note.txt` holding the runtime-built machine name gave `FAIL: 1 hit(s)`, a `[machine-name]` hit on line 1 of the scratch `note.txt`, `checks: 0/1`, exit 1; the scratch tree was deleted.
2. **`GamePlan/README.md` row repair.** The joined 142k and 142l rows are now two physical rows; the old drive-letter wording now reads `on the project drive`. Two older adjacent rows were merged to keep the cap: 142c with 142d, and 142g with 142h, both descriptions kept in full. One new row for 142m was added. File is exactly 80 lines, six `##` sections.
3. **`MODEL-LICENCES.md` line 8.** Reworded to name the 8 shipped model files with byte sizes and licences: `Qwen3.5-4B-Q4_K_M.gguf` 3,032,091,584 Apache-2.0; `mtp-Qwen3.5-4B-Q4_0.gguf` 436,417,984 Apache-2.0; `mmproj-Qwen3.5-4B-Q8_0.gguf` 366,894,560 Apache-2.0; `Qwen3.5-0.8B-Q4_K_M.gguf` 532,517,120 Apache-2.0; `Qwen3.5-2B-Q4_K_M.gguf` 1,280,835,840 Apache-2.0; `Ornith-1.5-9B-Q4_K_M.gguf` 5,780,090,816 MIT; `Qwen3-Embedding-0.6B-Q8_0.gguf` 639,150,592 Apache-2.0; `qwen3-reranker-0.6b-q8_0.gguf` 639,153,184 Apache-2.0. It now states plainly that any other `.gguf` a user or the developer adds to a local `models\` folder is not part of the download and is not in the licence list. The untracked local test file `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` (491,400,032 bytes) was not deleted and was not committed; `models/` is gitignored.
4. **Test side effect on FreeDive 8090.** `scripts/no_hardcoded_pc_test.py` check 4 now writes a temporary copy of `config/freedive.json` with every data folder under the temp test folder and passes it to the owner-list bridge, so `shutdown()` finds no live service port file; check 4 also asserts the service folder is under the temp folder (`temp_service_dir=True`). `scripts/launcher_check.py` had the same problem: `FreediveBridge` reads its service and shots folders from `freedive.json` relative to the repo root even when the test passes a temp data folder, so a temporary `WebsiteService.shutdown()` stopped the real FreeDive on 8090. Its child website now gets an isolated temp `freedive.json` through a temp `sitecustomize.py` (the real `scripts/website_service.py` command line stays intact for the stop helper), and the in-process `WebsiteService` test 9 patches the bridge constructor to the same temp config and restores it in `finally`.
5. **Line references touched by the scanner edit.** `GamePlan/134b-recheck-fixes.md` refs to `scripts/banned_names_scan_test.py` were re-pointed to the new lines (`BRAND_RE` 48, `scan_text` 117, `tracked_files` 76, `ALLOWED_LINES` 59, `OWNER_NAME_SHA256` 34, `owner_hit` 110, `owner_hit(line)` 130, `owner_hit(rel)` 142, `selftest` 149, `main` 175).

## Proof while the real stack was up

- `no_hardcoded_pc_test.py` with the stack up: 8090 `/health` was 200 before and 200 after the test, no restart. PASS 4/4 (exit 0).
- `launcher_check.py` with the stack up: all six `/health` endpoints (8080, 8084, 8087, 8088, 8089, 8090) were 200 before and 200 after the test, no restart. PASS 35/35 (exit 0).
- Note: one earlier `launcher_check.py` run before the fix did stop the real FreeDive on 8090 (as reported by gate 4); the stack was stopped and started again before the proof runs. That earlier run also called the real shots cleanup; the folder was empty after it, and I do not know whether it held files before.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/phase2_vault_check.py` | `RESULT: PASS` (exit 0): 67 vault notes, 619 public files scanned, 1,879 log refs with 0 missing and 1 local-only expected, 0 unresolved wikilinks, 0 forbidden personal name hits, 0 drive-letter restriction hits, 0 control characters; `report_line_refs` 2,046 refs / 0 misses; `report_line_refs_past_end` 6,311 refs / 0 misses; `doc_test_counts` 34 counts / 0 issues; `readme_shape` 80 lines / 6 sections / order ok |
| `scripts/banned_names_scan_test.py` | PASS 1/1 (exit 0): 2,899 tracked files, 2,642 text files scanned, 2,899 path names checked, 3 allowlisted licence lines in 2 files, self-test PASS including machine-name probes; scratch copy FAIL 0/1 (exit 1) |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 (exit 0): `git_ok=True tracked_audit_draft=7 skipped_shipped=0 scanned_audit_draft=7 skipped_untracked=15 tracked=2899 scanned=581`, `temp_service_dir=True` |
| `scripts/launcher_check.py` | PASS 35/35 (exit 0) |
| `scripts/notices_test.py` | PASS 16/16 (exit 0) |
| `scripts/website_theme_test.py` | PASS 39/39 (exit 0) |
| `scripts/website_theme_v2_test.py` | PASS 44/44 (exit 0) |
| `scripts/pass142g_test.py` | PASS 31/31 (exit 0) |
| `scripts/pass142h_test.py` | PASS 30/30 (exit 0) |
| README shape | root `README.md` 77 lines; `GamePlan/README.md` 80 lines, six sections; `MODEL-LICENCES.md` line 8 reworded |
| Stack | all six `/health` endpoints 200 before and after the guard and launcher runs |

## Review and Doc Auditor

- Review sub-agent: done before the Doc Auditor (read-only). Scores: spec 8, design 8, correctness 7, quality 7. It confirmed all four fixes and re-ran the scanner, the guard test with 8090 up, and a scratch machine-name fail. It found the old drive-letter literal quoted in this report and the vault log, the pending review lines, and a stale `scanned=580` count; all were fixed before the Doc Auditor.
- Doc Auditor: read-only audit of the pass working tree, done after the Review sub-agent (scores: spec 8, design 7, correctness 9, quality 7). It confirmed all four fixes, the real 80-line README, the true `MODEL-LICENCES.md` line 8, the vault and report counts matching saved logs, and all six ports 200. It asked for the exact phrase `the PC's machine name` on line 25 of the 142l report and the final Doc Auditor line here; both were fixed before commit.

## Limits and what was not tested

- No model was loaded and no GPU work ran.
- No full release-gate re-audit, no fresh clone, no browser walk, and not the long suites (`finetune_bench_test.py`, `website_settings_v2_test.py`) in this pass.
- The scratch proof of the machine-name failure ran in a small temporary git tree, not a copy of the whole repo.
- Linux and macOS start and stop were not tested; no GitHub push or Hugging Face upload was done.
- I did not check whether the real `data/freedive/shots` folder held files before the pre-fix `launcher_check.py` run noted above.
- Owner items from the gate audit (release-readiness file, Hugging Face target, revenue cap, two model-licence confirmations, EULA redaction, Linux/macOS stop) remain open and were not changed.
- Not pushed.
