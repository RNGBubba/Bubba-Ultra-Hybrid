# Pass 142n-gate-5-fixes: release gate 5 blockers closed

Date: 2026-12-29. Branch `main`, start HEAD `3cd36a5`. Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

Pass 142n-gate-5-fixes closes the two blockers in `GamePlan/Audit-release-gate-5-2026-12-29.md` (read-only audit, gitignored, not edited and not committed). `GamePlan/README.md` now has every loop-log row on its own line with 3 cells each, the oldest adjacent grouped rows merged, 80 lines and six `##` sections. The FreeDive bridge for a website config that is not the shipped `config/website.json` now uses a temporary `freedive.json` under its own `data_dir`, and `clear_all_shots` deletes only shot ids recorded in its own index (no blind `*.jpg` sweep). The six named suites ran live with the real stack up and all passed. The real `config/freedive.json` hash, `data/freedive/shots` (empty) and the live FreeDive service on 8090 were unchanged, no restart. No model was loaded and no GPU work ran.

## Backup

`python -B scripts/backup.py --label "pre-142n-gate-5"` printed `RESULT: PASS`. Backup `backups/slot1/2026-12-29`, 609 files / 30,884,249 bytes; backups total after = 254,764,005 bytes. The slot held the same-day pass 142m backup, so the old slot copy was rotated after the verified copy.

## What changed

1. **`GamePlan/README.md` joined rows.** The seven joined lines (38, 45, 51, 54, 56, 59 and 62) are split into proper 3-cell rows: `Readiness 69 and kill fix 70`, `history rewrite 93b`, `composer and commands 103a`, `history and search 103b`, `freedive runtime 104b`, `reasoning limits and concurrency 105b`, `skills 107`, `computer use extras 110`, `theme recheck fixes 134b` and `theme loop cleanup 134c` each got their own line with their full text kept. Line 51 had a stray trailing empty cell; line 76 had a missing closing pipe; both are fixed. The oldest 9 loop rows (fix passes 17 to 19, builds 47 to 61, switch safety 62 to 68, readiness 69 and kill fix 70) are merged into one history row, and the next 8 loop rows (benchmarks 71 to 77, diagnostic suites 79 to 87, judge 88, audits 90 to 92, code fix 93, history rewrite 93b, benchmarks page 94 to 96) into one history row; all text kept. New 142n row added. File is 80 lines, six `##` sections, no drive wording.
2. **FreeDive isolation in the product code.** `scripts/website_service.py:2141` (`FreediveBridge`) now gets `config_path=freedive_config_path`. When `self.config_path` is not the shipped `config/website.json`, `WebsiteService` writes a temporary `freedive.json` under `self.data_dir/freedive` with `dataDir`, `homeDir`, `cacheDir`, `tempDir`, `modelsDir` and `shotsDir` all under that temp folder, and `denyListFile` pointing at the temp config folder's copy when present. Bridge state, shots, action logs and the service port/token file therefore stay under the test's own `data_dir`, so `shutdown()` finds no live service port file and cannot stop 8090 or touch `data/freedive/shots`. The real service (shipped website config) keeps the exact current behavior.
3. **Blind shots sweep removed.** `scripts/freedive_bridge.py:577` (`clear_all_shots`) deletes only shot ids present in its own `_shot_index`, with a plain id check, then removes its own `index.json`. The blind `self.shots_dir.glob("*.jpg")` sweep is gone, so files the app did not record are never deleted.
4. **Stale walkthrough test slice fixed.** `scripts/walkthrough_fixes_test.py:430` (`check_f12_empty_send`) looked for the old no-argument function header and a two-space-indented end marker; the product signature changed in pass 142g. The slice now starts at `async function cwSendCodingChat(` and ends at `if (handleLeadingCommand('coding', text)) return;`. This was a stale test check, not a product defect; it made the suite pass 18/18.

## Proof while the real stack was up

Before the suites: all six `/health` endpoints (8080, 8084, 8087, 8088, 8089, 8090) answered 200. `data/freedive/shots` held only `.` and `..`; `config/freedive.json` SHA-256 `ff5cf52a96ee074f9f121e08483b7436861717e437a7c1a8688d921ddc7a38ab`.

After all six suites: all six `/health` endpoints still answered 200, no restart (live service process stayed the same from 06:14). `config/freedive.json` SHA-256 still `ff5cf52a96ee074f9f121e08483b7436861717e437a7c1a8688d921ddc7a38ab`. `data/freedive/shots` still empty (no `index.json`, no `.jpg`). `data/freedive` held only `service-port.txt` (4 bytes, SHA-256 `f87d55b553de02175a3e925ded8cff81bdc289308ce6a5e090e2d240d76b6487`) and `service-token.txt` (32 bytes, SHA-256 `01fbbd3b4f08df3001dc79198d80c6fc868bd89c3ca08fb030f0615fce49d861`), byte-identical before and after. No test deleted a real file.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/finetune_bench_test.py` | PASS 437/437 (exit 0) |
| `scripts/walkthrough_fixes_test.py` | PASS 18/18 (exit 0) |
| `scripts/do_not_touch_test.py` | PASS 327/327 (exit 0) |
| `scripts/website_settings_v2_test.py` | PASS 48/48 (exit 0) |
| `scripts/website_theme_test.py` | PASS 39/39 (exit 0) |
| `scripts/website_theme_v2_test.py` | PASS 44/44 (exit 0) |

## Other checks (real counts)

| Check | Result |
| --- | --- |
| `scripts/phase2_vault_check.py` | `RESULT: PASS` (exit 0): 67 vault notes, 621 public files scanned, 1,879 log refs with 0 missing and 1 local-only expected, 0 unresolved wikilinks, 0 forbidden personal name hits, 0 drive-letter restriction hits, 0 control characters; `report_line_refs` 0 misses; `report_line_refs_past_end` 0 misses; `doc_test_counts` 0 issues; `readme_shape` 80 lines / 6 sections / order ok |
| `scripts/banned_names_scan_test.py` | PASS 1/1 (exit 0): tracked text and file/folder names clean, self-test PASS |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 (exit 0): `temp_service_dir=True`; 8090 `/health` 200 before and after |
| `scripts/notices_test.py` | PASS 16/16 (exit 0) |
| `scripts/pass142g_test.py` | PASS 31/31 (exit 0) |
| `scripts/pass142h_test.py` | PASS 30/30 (exit 0) |
| `scripts/freedive_test.py` | PASS 20/20 (exit 0) |
| `scripts/computer_use_extras_test.py` | PASS 18/18 (exit 0) |
| `scripts/launcher_check.py` | PASS 35/35 (exit 0): all six `/health` endpoints 200 before and after, no restart |
| Stack after all runs | 8080, 8084, 8087, 8088, 8089, 8090 all `/health` 200 |

## Review and Doc Auditor

- Review sub-agent: done before the Doc Auditor (read-only). Scores: spec 9, design 8, correctness 9, quality 8. It confirmed the README 80 lines / six sections / 3-cell rows, the FreeDive isolation helper before the script entry point, the indexed-only shots cleanup, the walkthrough slice fix, the report and vault counts and refs, and the real config hash, empty shots folder and six ports 200. No blocking defect; only minor style notes were left as is.
- Doc Auditor: read-only audit done after the Review sub-agent (scores: spec 9, design 8, correctness 9, quality 8). It confirmed the README shape and rows, the FreeDive isolation and indexed-only shots cleanup, the walkthrough slice repair, the report and vault counts and refs, the expected working-tree files, the real config hash, the empty shots folder and all six ports 200. No blocker before commit.

## Limits and what was not tested

- No model was loaded and no GPU work ran.
- No fresh clone, no browser walk, and not the full release-gate re-audit in this pass.
- Linux and macOS start and stop were not tested; no GitHub push or Hugging Face upload was done.
- I did not create real screenshot files in `data/freedive/shots`; the folder was empty before and after, so the proof is that it stayed empty and no `index.json` appeared, plus the code read of the isolation. A test that creates a shot in a temp folder was covered by the existing `computer_use_extras_test.py`.
- Owner items from the gate audit remain open and were not changed.
- Not pushed.
