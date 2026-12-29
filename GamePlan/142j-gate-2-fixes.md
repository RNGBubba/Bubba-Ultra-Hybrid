# Pass 142j-gate-2-fixes: release gate 2 blockers closed

Date: 2026-12-29. Branch `main`, start HEAD `d12ae1f`. Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

Pass 142j-gate-2-fixes closes the three blockers in `GamePlan/Audit-release-gate-2-2026-12-29.md` and leaves product theme code alone. The default first-start folder `/model/` is now gitignored, so no file a new user creates under the default `model` folder can be committed. The personal drive-letter mention is gone from `START.md` and `.gitignore`, and the shipped docs and vault notes now hold no personal drive letter or machine name. The retained browser theme QA script now selects Light mode before its edits and passes 17/17 against the current dark-default page. No model was loaded and no GPU work ran. One stack was stopped and started cleanly and is left running on all six ports.

## Backup

`python -B scripts/backup.py --label "pre-142j-gate-2"` printed `RESULT: PASS`. Backup `backups/slot1/2026-12-29`, 607 files / 30,831,316 bytes; backups total after = 254,710,499 bytes. The slot held the same-day pass 142i backup, so the old slot copy was rotated after the verified copy.

## What changed

1. **Default first-start folder ignored (`.gitignore` line 5).** Added `/model/` beside `/models/`. Nothing on disk was deleted. `git check-ignore -v` proves all seven default paths are ignored by `.gitignore:5`:
   - `model/models/x.gguf`, `model/logs/a.log`, `model/memory/a.db`, `model/graph/a.db`, `model/temp/x`, `model/python-packages/x`, `model/training/x` each print `IGNORED` with `.gitignore:5:/model/`.
   - The default folder name comes from `scripts/first_start.py:701` (`install_root / "model"`), and `scripts/first_start.py:484` to `:499` creates the subfolders inside it.
2. **Personal drive mention removed from shipped text.**
   - `START.md:174` now reads `This is a large download (the main 4B base is about 9.3 GB); nothing downloads by itself.` The old sentence named the author's drive.
   - `.gitignore:32` comment now reads `# and run folders stay local.` and no longer names a drive.
   - Root shipped docs (`README.md`, `START.md`, `NOTICE`, `MODEL-LICENCES.md`, `THIRD-PARTY-NOTICES.md`, `LICENSES/`, `config/`, `website/`, `VaultTeaching.md`, `.gitignore`) now find 0 personal drive-letter or machine-name hits. `config/phase3-snapshots/` is gitignored local data and was not changed.
   - Vault scan found and fixed 93 personal drive-letter mentions across 35 notes (for example "on the personal drive" became "on the local drive", and two local clone folders and one local venv folder became plain placeholders). Line counts did not change. After the fix, a vault scan finds 0 "on C/D/E/F:" mentions, 0 drive-path hits and 0 machine-name hits. Generic Windows examples (for example an "other user" profile example in the do-not-touch note, and accepted test inputs like `C:/Bubba` and `F:/` in a pass 128 drive-rule test line) stay because they are test or documentation examples, not this PC. Historical `GamePlan` report headers were already accepted as report text in the earlier audit and were not changed.
3. **Stale theme browser QA script (`scripts/qa_132c_theme_browser.py` lines 178 to 179).** After the built-in Light copy is duplicated and before the first edit, the script now clicks `#theme-mode-light` and waits for `state.themeMode === 'light'`. The page default stays System (dark on this PC), and no product theme code changed. Rerun against the live site on `http://127.0.0.1:8089`: `BROWSER QA: PASS`, 17/17 checks, 0 page or script errors; evidence `logs/pass132c-browser-qa.json` and the three screenshots in `logs/qa/`. `light_save.head` shows `mode: light` and `root: light`; the fresh-browser check still shows the saved dark mode wins.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/qa_132c_theme_browser.py` (live) | PASS 17/17, 0 page/script errors |
| `scripts/phase2_vault_check.py` (vault + doc truth checks) | PASS (exit 0): 67 vault notes, 613 public files scanned, 1,879 log refs with 0 missing and 1 local-only expected, 0 unresolved wikilinks, 0 forbidden names, 0 drive-letter restriction hits, 0 control characters; `doc_test_counts` 34 counts / 0 issues, `report_line_refs` and `report_line_refs_past_end` 0 misses, README shape 77 lines (root) and 80 lines (`GamePlan/README.md`) |
| `scripts/banned_names_scan_test.py` | PASS 1/1 (2,895 tracked files, 2,638 text files scanned, 3 allowlisted licence lines) |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4. `public_files()` now skips the gitignored `GamePlan/Audit-*.md` and `GamePlan/*draft*.md` files (`.gitignore:42`), so the read-only audit file on disk that quotes owner-private names in its own text is no longer treated as shipped text. The shipped tree itself had 0 hits before this small scope fix. |
| `scripts/notices_test.py` | PASS 16/16 |
| `scripts/website_theme_test.py` | PASS 39/39 |
| `scripts/website_theme_v2_test.py` | PASS 44/44 |

Stack: `python -B scripts/stop_bubba.py` closed all ports, then `python -B scripts/start_bubba.py --no-browser` started memory (8084), J-Space (8087), graph (8088), website (8089), FreeDive (8090) and llama-swap (8080). All six `/health` endpoints answered 200 after the QA run, with no model loaded.

## Review and Doc Auditor

- Review sub-agent: done before the Doc Auditor (scores: spec 9, design 8, correctness 7, quality 8). It confirmed the three blockers, the live QA 17/17, the ignore proof 7/7 and the clean scans. Fixes made: `scripts/no_hardcoded_pc_test.py` now skips gitignored audit/draft reports in `GamePlan/` so the shipped-tree check passes 4/4 with the audit file on disk; the report's stale `.gitignore` line number and scanned-file count were corrected; the drive-scan wording was narrowed to the root docs and vault notes so accepted `GamePlan` historical report text is not overclaimed.
- Doc Auditor: `python -B scripts/phase2_vault_check.py` printed `RESULT: PASS` after the review fixes.

## Limits and what was not tested

- No model was loaded and no GPU work ran.
- The browser QA is headless at 1920x1080 and 390x844. No physical phone or second browser engine was tested.
- `no_hardcoded_pc_test.py` now skips gitignored audit and draft reports, which is a small scope fix to the test made in this pass; tracked files and other working-tree files were not re-scoped.
- Historical `GamePlan` report headers and accepted test-fixture drive paths in docs were not rewritten; only real shipped docs, vault notes and `.gitignore` were cleaned.
- A fresh clone and a full release-gate re-audit were not run in this pass.
- Owner items from the audit (release-readiness file, Hugging Face target, revenue cap, two model-licence confirmations, EULA redaction, ninth model test file, Linux/macOS stop) remain open and were not changed.
