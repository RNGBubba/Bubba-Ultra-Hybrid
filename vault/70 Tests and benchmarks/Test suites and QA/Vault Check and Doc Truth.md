# Vault Check and Doc Truth

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `70 Tests and benchmarks\Test suites and QA\`.

The **vault check** is the script `scripts\phase2_vault_check.py`. It proves the notes are well formed and the public files are clean. **Doc truth** is the rule that a count, a line reference or a port in a document matches the real code or the real test result. The hub is [[Benchmarks]]. Plain meanings are in [[Words - Training, Benchmarks, Safety and Release]].

## What the vault check verifies

| Check | What it means |
| --- | --- |
| WikiLinks resolve | Every `[[Note name]]` opens a note or an alias in the vault. Names are matched by basename, so moves between folders do not break a link. Text in backticks is ignored. |
| No control characters | Every public text file is read as strict UTF-8 and scanned. A stray terminator or escape fails the run. A carriage return is allowed only as part of a Windows line ending. |
| Log references exist | Every `logs\...` or `logs/...` path named in a note must exist on disk or be on the local-only allowlist. |
| Forbidden personal name | The private first name is built from character codes inside the script, so the script never carries it. Any hit fails the run. |
| Drive-letter rule | The scan fails if a public file states a rule that bans a drive letter. Historical evidence lines are not the target. |
| Drift guard | Vault notes, public files and log references must stay above low floors (20, 120 and 500) and must not drop more than 10% against the previous recorded run. |
| README shape | `GamePlan\README.md` stays 50 to 80 lines with six `##` sections in order, a non-empty body, the line-reference rule and a Loop log row for the last three fix passes. |
| Current pass statements | The four summary notes name the latest fix pass (fix passes 1 to 19) and its log section (section 42). |
| Line references | Every `file:line` reference in a GamePlan report or vault note points inside the file, and a nearby symbol matches. |
| Doc test counts | A test count next to a script name matches the real count from the battery run or the clean-clone fallback. |
| Server ports table | The port table in [[Server and Ports]] matches `scripts\start_bubba.py` and `scripts\service_guard.py`. |
| Backup paths | A backup path cited in a report exists or is a declared local-only path. |

The script writes `logs/phase2-vault-check.json`. A failed run exits 1 and writes a `.fail` copy that holds `failure_summary` and `exit_code: 1`. It never silently skips a bad previous run file. To start a new baseline after an intended shrink, run it once with `--reset-baseline "short reason"`. That skips the 10% drop check for that run only, records the reset in the JSON and appends a line to a reset log.

## What the doc truth script verifies

`scripts\doc_truth_checks.py` runs four checks from the vault check and also on its own:

| Check | What it means |
| --- | --- |
| `report_line_refs_past_end` | Every line reference in every GamePlan report (including audit reports) points inside its file. |
| `doc_test_counts` | A doc line that names a test script and a count must match the real count. Dated history lines are skipped. |
| `server_ports_table` | The port table in [[Server and Ports]] matches the code ports. |
| `report_backup_paths` | A backup path named in a report exists or is marked local only. |

Run it alone with:

```
python -B scripts/doc_truth_checks.py
```

It prints one `[PASS]` line for each of the four checks and a summary with 4 of 4 checks and result PASS when all pass.

## Related checks

- `scripts\banned_names_scan_test.py` scans every tracked text file and every tracked file name and folder name for banned product names, the machine name and the private first name (by word hash). Three licence notice lines are allowlisted.
- `scripts\no_hardcoded_pc_test.py` proves shipped configs use placeholders and relative paths and that the public tree holds no owner drive rule or private folder name.
- `scripts\notices_test.py` proves every notice entry has its licence file on disk.
- `scripts\history_name_check.py` scans every object in the git store and every ref name for the private first name. Counts only are printed; exit 0 means every count is zero.

## What it does not check

- Heading anchors such as `[[Note#Heading]]`. The checker resolves a link to the note by basename only. Verify anchors by hand after a heading rename.
- Term definitions and first-use style. Check those by reading. See [[Vault Maintenance and Style Guide]].
- Semantic truth. A note can pass every check and still state an old fact. Compare current facts with the code and configs.
- Live service behaviour. That belongs to the test suites in [[Test Suites and How to Run Them]].

## Worked example: fix a failing WikiLink

A new note links to `[[Memory Store Schema]]` as `[[MemorySchema]]`. The check prints an unresolved WikiLink line with the note path and the bad target, and ends with `RESULT: FAIL`. Fix the target to the exact note basename, `[[Memory Store Schema]]`, run the check again, and it ends with `RESULT: PASS`.

## Passing output shape

The printout starts with the drift floors and the max drop share, then prints the vault note count and bytes, backup bytes, public files scanned, unresolved WikiLink count, log refs checked and missing, forbidden name hits, drive-letter hits and control character hits, then `RESULT: PASS`. The JSON holds the same values in a `details` object plus a `checks` map with one true or false entry per check.

## Check pipeline

```
vault notes + public files
        |
        +--> WikiLinks, control chars, log refs, names, drive rule
        +--> drift guard against last JSON
        +--> README shape and summary statements
        +--> line refs, doc test counts, ports table, backup paths
        |
        v
logs/phase2-vault-check.json (or a .fail copy) --> RESULT: PASS or FAIL
```

## Links

- Hub: [[Test Suites and How to Run Them]]
- Siblings: [[Regression Map and Test Evidence]], [[Browser QA and Headless Checks]]
- Related: [[Vault Rules - HARD]], [[Vault Maintenance and Style Guide]], [[Script Catalog - Tests, QA and Proofs]], [[Server and Ports]], [[Decision - Paths and Setup]], [[Release Process and Gate]], [[Index]]
