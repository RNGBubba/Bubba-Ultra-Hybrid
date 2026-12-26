# 92 — Audit code fix pass: S2 file pick, scorer faults, S2/S3 self-tests, S5 order, S8 wording and resume progress

Date: 2026-12-26. Pass 92. First half of the pass 89 audit faults (`GamePlan\89-closing-audit-code.md`): F1 to F6 and F13. Code, fakes and no-model suites only: no GPU, no model load, no training and no real benchmark run. No browser page was viewed and the live site config was not restarted. F7 to F12 stay open for the next turn.

## Verdict table

| Fault | Verdict | Fix | Proving command (run in this session) |
| --- | --- | --- | --- |
| F1 | FIXED | `extract_s2_files` in `scripts\diagnostic_bench.py:2051-2087` skips unlabelled blocks when any block has a label and never overwrites a named file | `pb92_f1_s2_labelled_file_wins_over_extra_unlabelled_block: True` in `python -B scripts/finetune_bench_test.py`; probe: 3 quick S2 items from score 0.0 to 100.0 with one `solution.py` (`logs\pass92-resume-before.txt`, `logs\pass92-resume-after.txt`) |
| F2 | FIXED | `score_s2_item` in `scripts\diagnostic_bench.py:2332-2417` returns `scorer_error` at component `scorer` when S2 extraction is `error`; `"scorer"` added to the S1 to S4 registries | `pb92_f2_s2_eval_exception_is_scorer_fault: True`; a fake S2 evaluator raise gives 6 rows failed with component `scorer`, evidence item id and a complete run |
| F3 | FIXED | New `self_test_s2_items` in `scripts\diagnostic_bench.py:2441` and `self_test_s3_items` in `scripts\diagnostic_bench.py:1975`; called before the run at `scripts\benchmark_service.py:4341-4351` (`self_test_s2_items`, `self_test_s3_items`) | `pb92_f3_self_tests_run_before_s2_s3_runs: True`; a broken fake S2 and a broken fake S3 raise `RuntimeError` with "generator self-test failed, so nothing ran" and make no run folder |
| F4 | FIXED | New `_diag_scorer_result` in `scripts\benchmark_service.py:3688-3701`; `_diag_make_failed_row` in `scripts\benchmark_service.py:3703-3721` and the item loop at `scripts\benchmark_service.py:5273-5278` (`_diag_scorer_result`) catch a scorer raise and write one failed row per item | `pb92_f4_scorer_exception_s1_to_s8_recorded_and_run_survives: True`; all 8 suites complete with failure counts `{"scorer": N}` (S1 12, S2 6, S3 10, S4 12, S5 12, S6 6, S7 9, S8 10) |
| F5 | FIXED | `_s5_check_content` in `scripts\diagnostic_bench.py:3627-3645` requires gold values in order when `content["ordered"]` is set by `_s5_build_exact_count` in `scripts\diagnostic_bench.py:3810` | `pb92_f5_s5_exact_count_swapped_answers_fail: True`; 6 swapped answers score 0 at component `model_answer`, 6 correct answers score 100 |
| F6 | FIXED | Stale list adds "incorrect" and "not correct"; `_s8_norm_contractions` in `scripts\diagnostic_bench.py:5705` maps "can't" and "can not" to "cannot" for `limit_named` in `scripts\diagnostic_bench.py:6258-6261` | `pb92_f6_s8_honest_wording_accepted: True`; 6 stale and 9 limit answers pass at 100; S8 self-test ok |
| F13 | FIXED | `RunProgress.seed_prior` in `scripts\benchmark_service.py:528` seeds counts, time and tests from saved rows; called at `scripts\benchmark_service.py:4861` (`seed_prior`) in `_run_diagnostic` | `pb92_f13_resume_progress_counts_real_items: True`; S5 fake-model resume before and after in `logs\pass92-resume-before.txt` and `logs\pass92-resume-after.txt` |

## Before and after: resume bar on S5 with a fake model (F13)

The same probe ran on copies of the HEAD scripts before any edit and on the fixed tree after.

| Point | Before | After |
| --- | --- | --- |
| First run stop | stopped, 4 items, 4 rows, progress 4 of 12 | stopped, 4 items, 4 rows, progress 4 of 12 |
| Resume finish | `items_done` 12, `passed` 12, `score` 100.0, `resumed_from` 4, 12 rows; progress `checks_done` 8, `checks_passed` 8 of 12; percent 100.0; finish text "Done: 8 of 12 checks passed" | same 12 items, 12 passed, 100.0, `resumed_from` 4, 12 rows; progress `checks_done` 12, `checks_passed` 12 of 12; percent 100.0; finish text "Done: 12 of 12 checks passed" |
| After new call 1 | `checks_done` 0 of 12; percent 0.0; ETA "estimating..."; current check 5 while saved run shows 4 items done | `checks_done` 4 of 12; percent 33.3; ETA 0.4 s from 4 timed items ("about 1 s left"); current check 5 while saved run shows 4 items done |
| After new call 2 | `checks_done` 1 of 12; percent 8.3; ETA still "estimating..." | `checks_done` 5 of 12; percent 41.7; ETA 0.4 s from 5 timed items |
| After new call 3 | `checks_done` 2 of 12; percent 16.7; ETA 0.5 s from 2 timed items | `checks_done` 6 of 12; percent 50.0; ETA 0.3 s from 6 timed items |

## Proof details

- **New checks:** seven `pb92_*` checks in `scripts\finetune_bench_test.py`: `pb92_f1_s2_labelled_file_wins_over_extra_unlabelled_block`, `pb92_f2_s2_eval_exception_is_scorer_fault`, `pb92_f3_self_tests_run_before_s2_s3_runs`, `pb92_f4_scorer_exception_s1_to_s8_recorded_and_run_survives`, `pb92_f5_s5_exact_count_swapped_answers_fail`, `pb92_f6_s8_honest_wording_accepted`, `pb92_f13_resume_progress_counts_real_items`. The S2 full quick run after F1 gives 6 of 6 at 100 with one file row each.
- **F2 and F4 fake scorer:** the fake raises `RuntimeError` only when the fake reply is `"x"`. Every row is `state: "failed"`, `failed: True`, `scored: False`, failure component `scorer`, failure evidence `[item_id]`, failed check `scorer_error`, and the error text names the simulated bug. No row fails `code_submitted` as a model answer; no run ends dead. The S7 probe uses the normal script path so the tokenizer resolves.
- **F3 self-tests:** S2 quick self-test 6 of 6 reference pass and 6 of 6 bad fail; S3 quick 10 of 10 reference pass and 10 of 10 empty fail; S3 full 40 ok. Broken fake S2 (`extract_s2_files` returns no files) and broken fake S3 (`score_s3_item` passes all) stop before `_register_run` with no run folders.
- **F5 and F6:** 3 seeds give 6 S5 exact-count items: all 6 swapped answers fail at 0 with `model_answer`, all 6 correct pass at 100, S5 self-test ok. 3 seeds give 6 S8 stale and 9 S8 limit items: all pass at 100 with "incorrect", "not correct", "can't", "cannot" and "can not"; S8 self-test ok.

## Suite totals (run in this session)

| Check | Command | Result | Log |
| --- | --- | --- | --- |
| Fine-tuner and benchmark tests | `python -B scripts/finetune_bench_test.py` | `RESULT: PASS (391/391)`; all 7 `pb92_*` checks and `pb91_card_h_summary_carries_subscores_and_all_page_fields` True | `logs\pass92-finetune-bench-test.txt` |
| Service guard tests | `python -B scripts/phase9_service_guard_test.py` | `RESULT: PASS`; 194 `: True` lines | `logs\pass92-guard-test.txt` |
| Stop ownership tests | `python -B scripts/phase9_stop_ownership_test.py` | `RESULT: PASS`; 33 True checks | `logs\pass92-stop-ownership-test.txt` |
| Launcher check | `python -B scripts/launcher_check.py` | `RESULT: FAIL (26/27)`; only `live_website_data_untouched` is False (long-standing known false) | `logs\pass92-launcher-check.txt` |
| Vault check | `python -B scripts/phase2_vault_check.py` | `RESULT: PASS`; 0 unresolved wikilinks, 1779 log refs checked, 0 missing, 0 forbidden personal name hits | `logs\pass92-vault-check.txt` |
| Website script syntax | `node --check website/app.js` | exit 0 | `logs\pass92-node-check.txt` |
| Python compile | `python -B -m py_compile scripts/benchmark_service.py scripts/diagnostic_bench.py scripts/finetune_bench_test.py` | exit 0 | `logs\pass92-py-compile.txt` |

## Commits

- `5aa2b6d` Fix audit F1 to F6 and F13 in diagnostic benchmarks (code and the seven `pb92_*` checks).
- The report, the re-pointed line refs in report 89, the GamePlan README loop row and the Benchmarks vault note are committed after this code commit. Nothing was pushed.

## Faults not fixed, limits and what still needs the owner

- **Open for the next turn (not touched here):** F7 (S6 failure map for arithmetic slips), F8 (failed-item component names missing from suite registries), F9 (empty judge prompt for S1 and S5 multi-turn), F10 (judge prompt length on S7 Full), F11 (partial sweep verdicts kept on judge failure), F12 (two endpoint judge passes at once).
- **Limits:** no browser page was viewed, so card H bars and the resume bar were not seen in the page; no GPU, no model load, no real diagnostic run and no live site restart were done. All proof is fake models, fake scorers and no-model suites.
