# Test Suites and How to Run Them

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `70 Tests and benchmarks\Test suites and QA\`.

A **test suite** is a set of checks that one script runs and reports as pass or fail. A **check** is one small question with a yes or no answer, for example "does this bad request get HTTP 403". An **evidence file** is the saved text or JSON result of a run. The hub for measured results is [[Benchmarks]]. Plain meanings are in [[Words - Training, Benchmarks, Safety and Release]].

## Script families

The `scripts\` folder holds several families of tests and helpers. The full list by role is in [[Script Catalog - Tests, QA and Proofs]].

| Family | Examples | What it covers |
| --- | --- | --- |
| `phase*` scripts | `phase2_functional.py`, `phase3_acceptance.py`, `phase5_memory_tests.py`, `phase6_matrix.py`, `phase7_plan.py`, `phase8_smoke.py`, `phase9_bench.py`, `phase9_service_guard_test.py` | Phase proofs and service checks from the build phase that made them. |
| `*_test.py` feature tests | `website_history_test.py`, `website_settings_test.py`, `website_theme_v2_test.py`, `website_mcp_test.py`, `coding_workspace_test.py`, `finetune_bench_test.py`, `do_not_touch_test.py`, `first_start_test.py` | Current feature behaviour, usually with a real service on a temporary port and fake upstream servers. |
| `pass*_test.py` regression tests | `pass142e_test.py`, `pass142f_test.py`, `pass142g_test.py`, `pass142h_test.py`, `pass142q_test.py`, `pass142r_test.py`, `pass142v_test.py`, `pass142w_test.py` | Checks added with one pass to lock a new feature or fix. |
| `qa_*` browser scripts | `qa_132c_theme_browser.py`, `qa_142f_browser.py`, `qa_142k_fresh_clone_browser.py`, `qa_142w_browser.py` | Real headless browser walks with screenshots and console error checks. See [[Browser QA and Headless Checks]]. |
| Fake helpers | `browser_fake_cdp.py`, `mcp_fake_server.py`, `freedive_fake_helper.py` | Stand-ins so light tests never touch a real browser, real MCP server or real computer-use helper. |
| Shared helpers | `bubba_paths.py`, `service_guard.py`, `doc_truth_checks.py`, `vault_local_only.py` | Paths, request guard, doc truth checks and the local-only path allowlist. |
| Gate runners | `phase2_vault_check.py`, `banned_names_scan_test.py`, `no_hardcoded_pc_test.py`, `notices_test.py`, `launcher_check.py`, `run_test_battery.py` | Repo and release checks. |

## How a guarded suite runs safely

A light suite must not touch the live stack. The pattern is:

1. Pick a free port block outside 8080 to 8090, for example from 18080 up. Test port claims live under `tmp\_test_port_claims`, so two runs do not take the same block.
2. Write a temporary config and a temporary data folder under `tmp\` or a temporary project folder, and delete them at the end.
3. Use fake upstream servers instead of llama-swap, memory, J-Space or graph when the test does not need the real service.
4. Never load a model and never use the GPU for a docs-only or light pass.
5. Save the result as JSON and text evidence, and keep a `.fail` copy when the run fails.

A **claim file** is the small lock file that records the process id, label and token of a test that owns a port block. A stale claim whose process is gone can be reclaimed once, one at a time, under a lock. See [[Server and Ports]].

## Commands

Run the docs checks from the project root with the normal Python:

```
python -B scripts/phase2_vault_check.py
python -B scripts/doc_truth_checks.py
python -B scripts/banned_names_scan_test.py
python -B scripts/no_hardcoded_pc_test.py
```

Run a few named suites through the gate runner instead of one at a time:

```
python -B scripts/run_test_battery.py notices_test.py launcher_check.py
```

`run_test_battery.py` runs the named scripts, reads their real check counts, fails loudly if any script fails, and writes the counts file that `doc_truth_checks.py` reads. With no names it runs the default battery, which is the full list used for the release gate. The file `logs\doc-test-counts.json` is runtime output and is not in git. A clean clone falls back to the counts fixed in `doc_truth_checks.py`.

## Worked example: one passing vault check

Run:

```
python -B scripts/phase2_vault_check.py
```

The last line must say `RESULT: PASS`. Above it the output prints the vault note count, the unresolved WikiLink count (must be 0), the log reference count, and the three zero counts: forbidden personal name hits, drive-letter restriction hits and control character hits. The script writes `logs/phase2-vault-check.json`. A failed run exits with code 1 and leaves the previous totals in the JSON.

`python -B scripts/doc_truth_checks.py` runs four checks and prints one `[PASS]` line for each: `report_line_refs_past_end`, `doc_test_counts`, `server_ports_table` and `report_backup_paths`. The summary says 4 of 4 checks and result PASS. See [[Vault Check and Doc Truth]].

## Evidence and failure copies

- A passing run writes the normal JSON and text file.
- A check-only failure exits 1 and writes a `.fail` JSON copy that holds `failure_summary` and `exit_code: 1`.
- A crash-type failure carries the Python traceback.
- Old evidence files are never deleted. Dated failures stay as history. Examples are the pre-fix J-Space run in [[Memory, J-Space and Graph Proofs]] and the kept test-check bug in [[Website and Launcher Proofs]].

## Flow

```
test script
   |
   +--> claim a free port block (tmp/_test_port_claims)
   +--> temp config + temp data folder + fake servers
   +--> run checks
   |
   v
JSON + text evidence ---> PASS (exit 0) or FAIL (.fail copy, exit 1)
   |
   v
real counts read by run_test_battery.py -> doc-truth checks
```

## Rules for doc-only passes

- Do not run GPU suites, load a model or start the live stack for a docs-only change.
- Run only the light checks that cover the change. For vault edits that is the vault check plus the banned-name, no-hardcoded-path and doc-truth checks.
- Never edit a test to hide a failure. Fix the cause, then rerun the same check.
- A new feature adds at least one unit check and one browser check when the page changes. Add the row to [[Regression Map and Test Evidence]] in the same pass.

## Links

- Hub: [[Benchmarks]]
- Siblings: [[Regression Map and Test Evidence]], [[Browser QA and Headless Checks]], [[Vault Check and Doc Truth]]
- Related: [[Script Catalog - Tests, QA and Proofs]], [[Vault Rules - HARD]], [[Vault Maintenance and Style Guide]], [[Benchmarks]], [[Server and Ports]], [[Release Process and Gate]], [[Words - Training, Benchmarks, Safety and Release]], [[Index]]
