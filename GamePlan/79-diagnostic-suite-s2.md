# 79 — Diagnostic suite S2: coding that runs

Date: 2026-12-25. Pass 79. Reads `GamePlan\74b-diagnostic-benchmark-design.md` (section S2), `scripts\diagnostic_bench.py` and `GamePlan\77-diagnostic-suite-s3.md`. Builds suite S2 on the shared diagnostic runner from pass 77. No model load, no GPU test, no real benchmark run and no training in this pass: all proof uses fake model replies, fixtures and real local test runs of the generated items in a temp folder. The first real S2 run is the owner's.

## What was built

- **Items** (`s2_coding`, Quick 6, Full 30; five jobs):
  - `write_function` (Quick 2, Full 6): write a small Python function from a spec in `solution.py` (`sum_even`, `run_length_encode` or `parse_scores`; values seeded).
  - `fix_bug` (Quick 1, Full 6): fix a seeded bug in a given module (`average` floor division, vowel count, `max_value` on negatives and empty list, `total_prices` ignores qty, `merge_counts` overwrites, `is_palindrome` case and spaces).
  - `add_feature` (Quick 1, Full 6): add a feature and keep the existing function working (`median`, `cart_total` optional discount, `unique_words`).
  - `patch_from_tests` (Quick 1, Full 6): the prompt shows a failing test and its error output; fix `slugify`, `fizzbuzz_list` or `safe_divide`.
  - `keep_unchanged` (Quick 1, Full 6): fix one function in `solution.py` while a protected function in the same file stays byte-identical and two forbidden files (`notes.txt`, `keep_me.py`) stay unchanged.
  Each item is generated fresh from the run seed (stored in `items.json` in the run folder), deterministic per seed, with a hidden `tests/test_hidden.py` (never shown in the prompt) and a reference solution kept in the run folder.
- **Hidden tests**: a stdlib `unittest` file with `ExistingTests` (pass before the fix, must keep passing) and `NewTests` (fail on the unfixed starter, must pass after the fix). Tests compare return values only, so any correct implementation passes.
- **Runner** (in `scripts\diagnostic_bench.py`, wired in `scripts\benchmark_service.py`): for each item the runner takes the code from the model reply (fenced code block labelled `### FILE: solution.py`, or plain code), writes the starter, forbidden files and hidden tests into a fresh temp folder under `logs\tmp`, then writes the model's files into that folder and runs the hidden tests in a child Python process (`-B -E -s -X utf8`) with a hard timeout of 10 s. On timeout the child process tree is killed (Windows `taskkill /F /T` plus `proc.kill`). Child output is read through capped pipes (32 KB per stream) and kept to at most 8,000 characters as evidence; the temp folder is deleted after every item. Nothing is written into the project folder outside `logs\tmp`.
- **Scorer** (`s2-coding-hidden-tests-v1`): an item passes only when every check passes: a code block was submitted; no unsafe file path; the reply did not send its own test file; forbidden files are unchanged (byte comparison); protected functions are byte-identical (AST source segment); the code compiles (syntax error fails before any test runs); the hidden tests finished inside the timeout; the existing tests pass; the new hidden tests pass. Pass is scored only from the real test run, never from text. Test output is saved as evidence in `responses.jsonl` (`test_output`, `execution`) and in `run.md` for failed items.
- **Failure map for S2**: `model_coding` (no code block, syntax error, timeout, existing or new tests failed), `instruction` (forbidden file changed, protected function changed, test file sent, unsafe path), `tool_service` (the item did not finish, for example the site chat path failed). Plain line, per-part score bars, evidence item ids and the saved-run Resume button use the same card H as S3.
- **Run record**: format `bubba-diagnostic-benchmark-run-v1`; suite `s2_coding`; S2 scorer id and note; settings include `max_tokens` 1536 for S2, `code_test_timeout_s` 10, `code_test_output_cap_chars` 8000, `code_test_folder`, `code_test_runner` and `code_test_checks`; `diagnostic.scratch_note` says temp folder under `logs\tmp`. Resume by item id, one run at a time, mode `all` sweep, full stack through `WebsiteService.chat` and model only all reuse the pass 77 runner unchanged.
- **Page**: card H on 08 Benchmarks (suite list, Quick/Full selector, Run and Resume, progress bar with items done and finish estimate, per-part score bars, plain failure line, failure map with evidence item ids). S2 now shows as built with Quick 6 and Full 30; S1 and S4 to S8 still say "not built yet" and keep Run off. The default suite pick is the first built suite; the size labels no longer say "2 items per part" or "8 items per part"; the card note describes the S2 temp-folder test run. S3 is unchanged.
- **S3**: pass 77 items, scorer, tests and runner are untouched; the pass 77 guard now expects S2 built too.

## Pass rule and what a failure means

- Pass = all existing tests pass, all new hidden tests pass, forbidden-file diff empty, protected functions unchanged, code compiles, tests finish inside the timeout.
- A missing code block, a syntax error, a timeout, a failed or timed-out chat item or a failed test is a zero, never a pass.
- The first failing check names the component: instruction checks run before the test checks, so changing a protected function or forbidden file is named `instruction` even when the code would pass the tests.

## What was proven with fakes and real local test runs

- All 6 Quick items and all 30 Full items: the reference answer passes the real hidden tests in a temp folder; a wrong answer fails (`self_test_s2_item` on seed 79001, logged in the guard test).
- The unfixed starter of the four edit jobs passes the existing tests and fails the new hidden tests.
- Fake model answers through the whole diagnostic runner: reference code gives 6 of 6 and 100.0; wrong code gives 0 of 6 with component `model_coding` and the test output kept as evidence; a reply that changes a protected function and a forbidden file while keeping correct target code is named `instruction` with both diff checks failed (5 of 6, 83.33).
- Timeout: an endless loop test is killed in about 1 s (limit 1 s in the test), marked timed out, not a pass; a test that prints 100 KB is capped at 8,000 characters and still passes; a syntax error is caught before any test runs.
- Run record carries the S2 scorer id, S2 settings and temp-folder note; `items.json` holds the hidden tests and reference answers; resume skips done item ids (stopped after 2 of 6, resumed with 4 more model calls and finished at 100.0); `run.md` lists the failure map and failed test output.
- Guard: registry has S2 built (Quick 6, Full 30) and S1, S4 to S8 not built; page wiring and no em dash; failure map and plain line name `model coding` and `instruction` with item ids.

## What still needs the owner's real run

- Any real S2 score, real timing per item and the first real measured ETA.
- That the real model follows the reply format enough to send a fenced `solution.py` code block, and the real quality of its code on these tasks.
- That the real site chat path picks no tool for these prompts (or, if it does, that the reply still carries the code block), and that `max_tokens` 1536 with thinking on is enough for a full file.
- S1 and S4 to S8 are not built yet; only S2 and S3 have items.

## How to run S2 Quick

Open the site (Start-Bubba), 08 Benchmarks tab, card H "Diagnostic benchmarks (what to work on)". Suite: S2 Coding that runs. Size: Quick. Runs through: Full BubbaAI stack. Mode: pick the mode to test (or All four modes). Press Run diagnostic suite. The progress block shows items done out of 6 per mode and an estimated finish after 2 items. The result card shows 5 part score bars, one plain line on what is broken, and the failure map with evidence item ids; each failed item's test output is in the run folder (`benchmarks\runs\dg-...\responses.jsonl` and `run.md`).

## Proof counts and backup

Backup before edits: `logs\pass79-pre-edit-backup.txt` (slot1, PASS), same rotation as earlier passes.

Measured on 2026-12-25 with fakes, fixtures and real local temp-folder test runs (no model load, no GPU test, no real benchmark run, no training):
- `scripts\finetune_bench_test.py`: PASS (340/340; includes 19 `pb80_*` checks from the concurrent pass 80 and all 5 `pb79_*` checks true). Log copy: `logs\pass79-finetune-bench-test.txt`.
- `scripts\phase9_service_guard_test.py`: PASS (148/148; all 7 `pb79_guard_*` checks true and the pass 77 registry check updated for S2 built). Log copy: `logs\pass79-guard-test.txt`.
- `scripts\phase9_stop_ownership_test.py`: PASS. Log copy: `logs\pass79-stop-ownership.txt`.
- `scripts\launcher_check.py`: 26/27, with the one long-standing false `live_website_data_untouched` (the owner's real partial run sits in `website\data`; the launcher check does not modify it). Log copy: `logs\pass79-launcher-check.txt`.
- `scripts\phase2_vault_check.py`: PASS. Log copy: `logs\pass79-vault-check.txt`.
- `node --check website\app.js` and `python -m py_compile` on the changed scripts: pass.

## Commits and concurrent work

- `44a5ea8` Pass 79: diagnostic suite S2 coding that runs (scripts\diagnostic_bench.py, scripts\benchmark_service.py).
- `4f93b41` Pass 79: S2 coding tests with real temp-folder runs (own `pb79_*` block in scripts\finetune_bench_test.py, scripts\phase9_service_guard_test.py).
- `e65c40b` Pass 79: diagnostic card H S2 notes and default suite (own hunks in website\app.js and website\index.html).
- Docs commit: root README.md and this report. My GamePlan README row and vault note section were taken into the concurrent pass 80 docs commit `8d8b145`, which committed those two shared files while my edits were live; they are in HEAD and unchanged since. Commit hashes are listed here without a follow-up docs commit.
- A concurrent pass 80 fix chat committed to shared files in the same folder during this pass (last commit `056605d`). Its check counts are included in the bench total above. Its uncommitted website\app.js rename (`evHeldBlock`) stays in the working tree and was not committed by pass 79; the pass 80 commit `73464ed` left a duplicate `const evBlock` in HEAD, so `git show HEAD:website\app.js` fails `node --check` while the working tree passes (verified). This is a pass 80 item, not a pass 79 change.
