# Pass 142l-gate-3-fixes: release gate 3 blockers closed

Date: 2026-12-29. Branch `main`, start HEAD `15668c8`. Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

Pass 142l-gate-3-fixes closes the three blockers in `GamePlan/Audit-release-gate-final-2026-12-29.md` and runs a personal-path sweep over every tracked text file. The ten personal drive paths in `vault/80 Work on the project/Logs/Phase 9 - Log.md` now read `from the project root`. `scripts/no_hardcoded_pc_test.py` now decides by real git tracking, scans the 7 tracked `GamePlan/Audit-*.md` files, and passes 4/4 with 0 skipped shipped files. `.gitignore` now covers `/temp/` and `/python-packages/` at the project root. The sweep cleaned real personal drive paths from tracked `GamePlan` reports and audit files, including `GamePlan/Audit-freedive-tests.md`. No model was loaded and no GPU work ran. The stack was restarted and left running on all six ports.

## Backup

`python -B scripts/backup.py --label "pre-142l-gate-3"` printed `RESULT: PASS`. Backup `backups/slot1/2026-12-29`, 609 files / 30,872,751 bytes; backups total after = 254,752,223 bytes. The slot held the same-day pass 142k backup, so the old slot copy was rotated after the verified copy.

## What changed

1. **Vault log lines (`vault/80 Work on the project/Logs/Phase 9 - Log.md`).** Lines 1343, 1364, 1385, 1410, 1430, 1453, 1472, 1496, 1509 and 1534 each changed `from \`E:\Bubba\`` to `from the project root`. Line count stayed 1,699 at the blocker fix; the file is 1,709 lines after the new pass section 52 was added. Rerun of `python -B scripts/phase2_vault_check.py`: `RESULT: PASS`.
2. **Guard test skip scope (`scripts/no_hardcoded_pc_test.py`).** `tracked_files()` runs `git ls-files -z` once. In `public_files()` a `GamePlan` audit or draft `.md` is skipped only when its relative path is not in that tracked set. Tracked files are scanned even when their name matches the ignore rule. Check 2 now requires `skipped_shipped == 0` and reports the counts: `skipped_shipped=0 scanned_audit_draft=7 skipped_untracked=14 tracked=2898 scanned=580` (last run with the new report on disk). The 7 tracked files are `GamePlan/Audit-100a-101-code.md`, `Audit-100a-101-docs.md`, `Audit-100a-101-tests.md`, `Audit-131c-recheck.md`, `Audit-freedive-code.md`, `Audit-freedive-docs.md` and `Audit-freedive-tests.md`. Rerun: PASS 4/4 (exit 0).
3. **`.gitignore` root data folders.** Added `/temp/` and `/python-packages/` beside `/models/` and `/model/` (lines 6 and 7). `git check-ignore -v temp/ python-packages/ temp/x python-packages/x` matches `.gitignore:6:/temp/` and `.gitignore:7:/python-packages/`, exit 0; neither can be committed when `scripts/first_start.py:364` and `scripts/first_start.py:492` create them in the chosen project-root folder.

## Personal-path sweep (every tracked text file)

Scanned all 2,641 tracked text files for `E:\`, `E:/`, `F:\`, `F:/`, `C:\Users`, `C:/Users` and the PC's machine name. Initial raw scan had 137 files / 473 lines, including false positives (`CODE:\n` source escapes and `scheme://` URLs) and generic test fixtures. Real personal paths cleaned:

- Tracked `GamePlan/Audit-*.md` files now scanned by the fixed guard: `GamePlan/Audit-freedive-tests.md` lines 3, 29, 33, 61, 64, 67, 245 (FreeDive folder, local Python and Program Files inventory) and the `E:\\freedive-main` README references in `GamePlan/Audit-freedive-code.md` and `GamePlan/Audit-freedive-docs.md`. `GamePlan/Audit-100a-101-*.md` and `GamePlan/Audit-131c-recheck.md` had no personal paths.
- Tracked `GamePlan` reports: 132 tracked report files plus `GamePlan/README.md` and the vault log were edited. Personal paths replaced with plain local wording or relative paths: project-root paths, the old archive file, local clone folders, local scratch folders, local Python and venv paths, local app and cache folders, the FreeDive source folder, and the local profile path in `GamePlan/130-release-dryrun-3.md:93`.
- Result after cleanup: **0** personal `E:`/`F:` drive paths, **0** real `C:\Users` profile paths, **0** `the PC's machine name` hits.

Lone drive-letter mentions with no slash (for example `E: 2 TB HDD` in historical notes) were outside the requested slash and `C:\Users` scan and stay as dated history. Remaining generic hits with a slash (kept and listed, not personal):

- `F:` examples, 5 lines in 4 files: `GamePlan/09-swarm-audit-a-code.md:49` (`F:\Bubba` install example), `GamePlan/110k-clear-owner-deny-list.md:140` (`F:\Example Game 1..6`), `GamePlan/128-release-dryrun-2.md:30,50` and `GamePlan/142j-gate-2-fixes.md:22`. The sixth hit, `vault/60 Website/Trainer Website.md:439` (`F:/` accepted-drive test example), cannot be fixed as a line citation: the note was rewritten as a hub in vault batch 2 (2026-12-29) and the example text is no longer in the vault.
- `C:\Users` test fixtures and placeholders, 52 lines in 13 files: `GamePlan/110d-guard-security-review.md` (14), `GamePlan/110j-guard-home-verification.md` (14), `GamePlan/110g-guard-verification.md` (6), `GamePlan/110l-guard-home-holes.md` (3), `GamePlan/113-user-walkthrough.md` (2), `GamePlan/12-swarm-round4-c-docs.md` (2), `GamePlan/127-release-gaps-fixed.md` (1), `vault/60 Website/Trainer Website.md` (1), `vault/85 Computer Use/Do-Not-Touch List.md` (1), `vault/Start Here.md` (1), `scripts/do_not_touch_test.py` (4), `tools/freedive/vendor/venv/Lib/site-packages/click/utils.py` (2), `tools/freedive/freedive/install.ps1` (1). Generic users `Alice`, `other`, `Administrator`, `Public`, `Default`, `tester`, `voce` and `<user>` placeholders only.
- `E:` fixture/sample hits, 5 lines in 4 files: `scripts/finetune_bench_test.py:3648-3649` and `scripts/trainer_data.py:765` (source escapes `CODE:\n`), `scripts/website_settings_v2_test.py:61` (test token list containing `E:\`), `tools/freedive/vendor/venv/Lib/site-packages/isapi/samples/redirector_with_filter.py:127` (vendor sample comment). No real path.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/phase2_vault_check.py` | `RESULT: PASS` (exit 0): 67 vault notes, 617 public files scanned at the last run, 1,879 log refs with 0 missing and 1 local-only expected, 0 unresolved wikilinks, 0 forbidden personal name hits, 0 drive-letter restriction hits, 0 control characters |
| `scripts/banned_names_scan_test.py` | PASS 1/1: 2,898 tracked files, 2,641 text files scanned, 2,898 path names checked, 3 allowlisted licence lines in 2 files, self-test PASS |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 (exit 0): `git_ok=True tracked_audit_draft=7 skipped_shipped=0 scanned_audit_draft=7 skipped_untracked=14` |
| `scripts/notices_test.py` | PASS 16/16 |
| `scripts/website_theme_test.py` | PASS 39/39 |
| `scripts/website_theme_v2_test.py` | PASS 44/44 |
| `git check-ignore -v temp/ python-packages/` | `.gitignore:6:/temp/` and `.gitignore:7:/python-packages/`, exit 0 |
| README shape | root `README.md` 77 lines; `GamePlan/README.md` 80 lines, six sections |

Stack: `python -B scripts/stop_bubba.py` then `python -B scripts/start_bubba.py --no-browser` was run after the checks because FreeDive on 8090 had stopped. All six `/health` endpoints (8080, 8084, 8087, 8088, 8089, 8090) answered 200 afterward, with no model loaded.

## Review and Doc Auditor

- Review sub-agent: done before the Doc Auditor (scores: spec 8, design 8, correctness 7, quality 7). Review found wording artifacts from the sweep, lone drive-letter mentions, and stale report counts; artifacts and counts were fixed. `skipped_shipped` is now a real count of tracked audit/draft candidates minus scanned ones, and the check fails when `git ls-files` fails.
- Doc Auditor: read-only audit of the pass working tree, done after the Review sub-agent. It re-ran vault check PASS (67 notes, 617 public files, 1,879 log refs, 0 missing, 0 forbidden names), `no_hardcoded_pc_test.py` 4/4 (`skipped_shipped=0 scanned_audit_draft=7 skipped_untracked=14`), `git check-ignore` for `temp/` and `python-packages/` exit 0, banned names 1/1, README 77 and `GamePlan/README.md` 80 lines. It confirmed blockers 1 to 3 closed and no remaining real personal paths; it asked for the stack restart and the three report count lines, which were fixed, and the guard metric made real, which was done.

## Limits and what was not tested

- No model was loaded and no GPU work ran.
- No full release-gate re-audit and no fresh clone were run in this pass.
- The sweep used literal text patterns in tracked text files only; binary files and untracked/gitignored local files were not scanned or changed.
- Generic test fixtures and placeholders listed above were left as they are because the tests or docs use them. Lone drive-letter mentions without a slash in historical vault and GamePlan notes were not changed.
- Owner items from the gate audit (release-readiness file, Hugging Face target, revenue cap, two model-licence confirmations, EULA redaction, ninth model test file, Linux/macOS stop) remain open and were not changed.
- Not pushed.
