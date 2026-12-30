# Pass 142e b-release-gate: stop path, docs truth and git ignore

Note: the temporary `AI` start names were removed before release; this report uses the final `Start-Bubba.cmd` and `Start-Bubba.sh` names.

Date: 2026-12-29. Repo: `the project root`, branch `main`, start HEAD `d411c8a`, local only, never pushed. Commit stays on `main` as MrBubba; pushed: no.

## Outcome

Pass 142e-b closes the five release gate items from the read-only audit at `1c1f30e` and confirms the already-fixed finding (the uncommitted pass-142d files) is fixed. No new feature was added, no model was loaded and no GPU work was done. The owner stack was stopped with the new `Stop-Bubba.sh` under Git Bash on this Windows PC, all ports were verified closed, and the stack was started again and verified healthy on 8080, 8084, 8087, 8088, 8089 and 8090.

## Backup

`python -B scripts/backup.py --label "pre-142e-b-release-gate"` printed `RESULT: PASS`. Log: `logs/backup-20261229-001106.txt`; backup folder `backups/slot1/2026-12-29`; size 597 files / 30,375,261 bytes; backups total after = 254,253,445 bytes (cap 429,496,729,600).

## Already-fixed audit finding

The audit finding "pass-142d work is uncommitted" was already fixed by commit `a8577f8` (pass 142d) and `d411c8a` (pass 142e). Confirmed now: `Start-Bubba.cmd`, `Start-Bubba.sh`, `scripts/first_start.py` and `scripts/first_start_test.py` are tracked, and `git status` shows no uncommitted pass-142d file. The three stale line refs from the audit were also already corrected by those two commits; item 1 below records the verification.

## The five gate items

1. **Vault stale line refs: verified true, check PASS.** The three refs from the audit are already true at this HEAD. `GamePlan/134b-recheck-fixes.md:102` cites `scripts/doc_truth_checks.py:192` for `server_ports_table_check`; the def is at line 192 (it moved there when pass 142d merged a count entry). `GamePlan/142d-first-start.md:22` cites `scripts/start_bubba.py:489` for `__main__` (line 489 is `if __name__ == "__main__":`) and `scripts/start_bubba.py:345` for the `PYTHONPATH` update (line 345 sets `PYTHONPATH`; line 343 reads it). `scripts/phase2_vault_check.py:356` calls `server_ports_table_check`. `python -B scripts/phase2_vault_check.py` printed `RESULT: PASS`. No file edit was needed for this item.
2. **Linux stop path: added `Stop-Bubba.sh`.** The new script matches `Start-Bubba.sh` in style: it finds `python3` or `python` 3.12 or newer, runs `python -B scripts/stop_bubba.py "$@"`, prints a plain failure line and exits nonzero when a port stays open. `README.md` and `START.md` now name `bash Stop-Bubba.sh` beside `Stop-Bubba.cmd`.
3. **README tab number: fixed and full tab check done.** `README.md:10` now says `02 Coding` (was `03 Coding`). Every numbered tab in `README.md` and `START.md` was checked against the five top bar tabs in `website/index.html`: `01 Chat`, `02 Coding`, `03 Models`, `04 Agents`, `05 Settings`. All numbers and names match. Every relative link in `README.md` and `START.md` resolves (0 missing).
4. **START.md byte counts: recomputed from the files on disk.** `START.md:37` llama-swap v284 is 92 files and 47,892,884 bytes (was 47,892,632). `START.md:43` llama.cpp b13435 plus llama-swap v284 is 150 files and 894,024,202 bytes (was 894,023,950): 58 files and 846,131,318 bytes under `tools/llama.cpp/b13435` plus the 92 llama-swap files. The counts 2,307 tracked tool files, 150 tool files and 54 LFS DLLs were also rechecked and match.
5. **Untracked audit reports, drafts and tmp scratch files: ignored.** `.gitignore` now has `GamePlan/Audit-*.md` and `GamePlan/*draft*.md`; the existing `tmp/` rule on line 10 already covers tmp scratch files. `git check-ignore` confirms the 12 untracked `GamePlan/Audit-*.md` reports and drafts and `tmp/untracked-audits/Audit-release-gate-2026-12-29.md` are ignored. No report was deleted and none was committed; `tmp/untracked-audits/` stays where it is. The 7 older `Audit-*.md` files that are already tracked stay tracked.

## Banned names fix found during proof

The banned names scan failed with 2 hits in tracked `GamePlan/142e-qol-1.md` (lines 26 and 70) where the old wording named a banned product word. Both lines now say "chat-completions compatible", the neutral wording used elsewhere. No other tracked text changed for this.

## Checks run (real counts)

- Backup: PASS (numbers above).
- `python -B scripts/phase2_vault_check.py`: PASS. Vault notes 67; public files scanned 598; log refs 1875 with 0 missing and 1 local-only expected; 0 unresolved wikilinks; 0 forbidden personal name hits; 0 drive-letter restriction hits; 0 control character hits; `readme_shape` PASS; `doc_test_counts` PASS (0 issues); `report_line_refs` 0 misses; `report_line_refs_past_end` 0 misses; `server_ports_table` PASS. Evidence: `logs/142eb-vault.txt`.
- Doc truth checks (`report_line_refs`, `report_line_refs_past_end`, `doc_test_counts`, `server_ports_table`): all PASS, 0 misses and 0 issues.
- `python -B scripts/banned_names_scan_test.py`: PASS 1/1; tracked files 2882 with the two new files staged; scanned text files 2625; path names checked 2882; 3 allowlisted licence lines in 2 files; self-test PASS. Evidence: `logs/142eb-banned.txt`.
- `python -B scripts/launcher_check.py`: PASS 35/35, including `live_website_data_untouched`. Evidence: `logs/142eb-launcher.txt`.
- `Stop-Bubba.sh` under Git Bash: `bash -n` PASS; shim run passed `--probe` to `scripts/stop_bubba.py` and exited 0, and a fake failing exit returned 1 with the failure line; real run stopped website, graph, j-space, memory and llama-swap (FreeDive already stopped), printed `Stop verified: ports 8080, 8084, 8085, 8086, 8087, 8088, 8089, 8090 are closed`, exit 0; socket check after stop returned `[]`. `Start-Bubba.cmd --no-browser` then started all six services and socket check showed 8080, 8084, 8087, 8088, 8089 and 8090 open with 8085 and 8086 clear.
- Pass 142e live walk check: not rerun because no file under `website/` was touched in this pass (only docs, `.gitignore`, the new `.sh` launcher, the report and the vault).

## Review and Doc Auditor

- Review sub-agent (before the Doc Auditor): 1 HIGH, 2 MEDIUM, 3 LOW. HIGH: the report claimed 2883 tracked files before staging; corrected to the real 2882 after staging. MEDIUM: `scripts/stop_bubba.py` uses Windows process tools (`tasklist` and PowerShell), so real Linux stop is unproven; the limits now say this plainly. MEDIUM: review and auditor placeholders; filled here and below. LOW: redundant `/tmp/` rule dropped (existing `tmp/` rule covers it); `START.md` size date updated to 2026-12-29; the already-fixed wording now names the stale refs as already corrected too. All other checks were CLEAN: refs true, README 77 lines, `GamePlan/README.md` 80 lines with the new row, tabs match, byte counts match, ignore rules work, no banned words.
- Doc Auditor: PASS. It ran the vault check (PASS, 67 notes, 598 public files, 1875 log refs, 0 line-ref misses), the banned names scan (PASS 1/1, 3 allowlisted licence lines in 2 files, self-test PASS) and the launcher check (PASS 35/35); it confirmed the cited lines, all tab numbers/names and links, the recomputed byte sizes, the ignore rules and `tmp/untracked-audits/` intact, README 77 lines and GamePlan README 80 lines with the new row. It found one gap before commit (this line still had a placeholder) and noted the Windows-only process tools in `scripts/stop_bubba.py` as a known limit already stated in the report and vault.

## Limits and what could not test

- `Stop-Bubba.sh` was run under Git Bash on this Windows PC, not on a real Linux or macOS machine. `scripts/stop_bubba.py` uses Windows process tools (`tasklist` and PowerShell) to check and stop recorded processes, so real Linux stop is unproven and may fail to stop a process or free port 8080. The Python version check and argument passing were tested with shims.
- No model was loaded and no GPU work was done, so no model reply or benchmark was run.
- No browser walk was run because no web file changed; the pass 142e walk results from `logs/pass142e-browser.json` were not re-measured.
- The tabs were checked by reading `website/index.html` and the docs, not by opening every tab in a browser.
- Older tracked `Audit-*.md` files in `GamePlan/` are still tracked; the new ignore rules stop new untracked reports, drafts and `tmp/` files only.

## Owner items

- Nothing is needed to use the build. On Linux or macOS, stop the stack with `bash Stop-Bubba.sh`. On Windows, `Stop-Bubba.cmd` stays the stop.
- The release gate owner decisions from the audit stay open and are not changed by this pass: revenue cap, licence and notice owner confirmations, Hugging Face target and upload list, and the missing `plans/release-readiness.md`.
