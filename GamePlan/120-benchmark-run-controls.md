# Pass 120 - benchmark run controls and All benchmarks (2026-12-27)

Goal: check the public benchmark runner controls first, then add what was missing: real Stop, Pause and Resume, an All benchmarks batch with a batch total, restart-safe paused state, one-suite-at-a-time refusal, and the judge kept off for public runs. No model was loaded, no GPU work was done, no real run was started, and nothing was pushed.

## What already existed before this pass

- **All benchmarks (pass 95):** the public benchmark dropdown already had `All benchmarks (one after another)` (`value: "all"`). It ran the runnable official benchmarks one after another in dropdown order and kept one child run per benchmark and mode, with its own sweep run card. It had no combined score by design, and it did not include the pass 116 public-style suites.
- **Stop, Pause and Resume (pass 96):** buttons `#pb-run-stop`, `#pb-run-pause`, `#pb-run-resume` and status line `#pb-run-controls` already existed on card F. The route `POST /api/benchmarks/public/control` with `pause` and `stop` already existed, and the sweep already had pause and stop at safe points between items. Resume already continued a paused or stopped run or sweep under the same run id and settings. Paused state and progress already lived on disk in the run folder and progress file.
- **Judge rule:** the code scorer already ran on every public suite, and the judge pass was already optional and not added to public runs. The gap callout and With Judge labels already existed on diagnostic runs.
- **Gaps this pass closed:** no batch total for All (it only said no score was combined), no public-style suites in All, no count of problems left in the Stop message or saved record, no explicit judge-off record metadata and W/O Judge labeling on public results and markdown, and no dedicated regression test file for these controls.

## What was added or changed

- **Batch total for All:** the sweep parent record keeps `score: null` so no child suite's number is copied. It now also carries `batch_total`: label `Batch total`, weighted code-scorer score `100 * sum(correct) / sum(items_total)` across completed scored children, with `correct`, `items_total`, `suites_scored`, `suites_total`, `partial` and a plain note. It is shown in progress, the saved run card, `run.md` and the page note with the words "batch total, not one suite's score". If only some children scored, it is marked partial.
- **All includes public-style suites:** `available_benches` now lists the runnable official benchmarks first in their existing fixed order, then the present runnable public-style suites (`livecodebench_style`, `bfcl_style`, `longctx_style`) in fixed suite order. Per-suite child results are kept, and child records carry suite metadata without changing old official child record shape.
- **Stop count and remaining:** new `public_problems_left` and `public_stop_message` helpers set a `remaining` count on the run record when paused, stopped or complete. The Stop message says how many problems were left, for example "1 of 2 problems were left". This is wired for single public runs and for the All sweep parent and children.
- **Judge off on public runs:** new `PUBLIC_JUDGE_OFF` metadata (`enabled: false`, `label: "W/O Judge"`, `status: "off"`) is recorded on single public runs and on the sweep parent. Public markdown and saved cards show `W/O Judge` and "Judge: off", and say With Judge and the gap callout are only on diagnostic runs. Child sweep records do not gain a `judge` key, keeping old sweep child checks valid.
- **Pause survives refresh and server restart:** paused state and the progress index stay on disk; startup only marks runs whose state is `running` as stale, so a paused run stays `paused`. The card reads paused state and progress from disk, shows Paused with its progress line, and Resume targets the paused run and continues from the next unfinished problem under the same run id, settings and one continuous score.
- **One suite at a time:** the existing active-run guard refuses a second Start in plain words without queuing, and All follows the same guard. Page counters for All now include public-style suites, and the help text states the rule and restart behavior.
- **Files changed:** `scripts/benchmark_service.py`, `scripts/public_all_sweep.py`, `scripts/public_bench.py`, `website/app.js`, `website/index.html`, new `scripts/public_bench_controls_test.py`, this report, and the two Benchmarks vault notes. Backup before edits: `backups/slot1/2026-12-27/pass120/` (backup rotated out in pass 127).

## New tests (fake backend only)

New file `scripts/public_bench_controls_test.py` uses temp datasets (2 GPQA items, 3 HMMT items, the shipped BFCL sample) and a fake llama-swap HTTP server. No model is loaded and no GPU is used. 10 checks, all PASS:

1. `pb120_all_available_order_benchmarks_then_suites`: All order lists official benchmarks then suites.
2. `pb120_stop_at_safe_point_keeps_results_and_left_count`: Stop at a safe point keeps scored results, marks stopped and records problems left.
3. `pb120_resume_stopped_single_same_run_one_score`: Resume uses the same run id and settings and produces one continuous score.
4. `pb120_pause_then_resume_one_continuous_run`: Pause after the current item, then Resume continues from the next unfinished item.
5. `pb120_restart_keeps_paused_and_resume_works`: a new service instance after simulated restart reads Paused from disk and Resume finishes the same run.
6. `pb120_second_start_refused_single_and_all_while_running`: a second single or All Start while running is refused in plain words and no queue is made.
7. `pb120_all_batch_order_children_and_batch_total`: All runs children in fixed order and reports a labelled batch total from child results.
8. `pb120_all_pause_resume_same_batch_and_batch_total`: Pause then Resume keeps the same batch and one batch total.
9. `pb120_all_stop_counts_left_and_resume_finishes_same_batch`: Stop counts problems left and Resume finishes the same batch.
10. `pb120_judge_off_public_runs_and_diagnostic_labels_keep`: public runs record judge off and show W/O Judge; diagnostic With Judge and gap labels remain.

## Test runs

- `node --check website/app.js`: exit 0 (only changed JS file).
- `scripts/do_not_touch_test.py`: 327/327 passed (`logs/pass120-do-not-touch.txt`).
- `scripts/coding_workspace_test.py`: 128/128 passed (`logs/pass120-coding-workspace.txt`).
- `scripts/website_settings_v2_test.py`: 35/35 passed (`logs/pass120-settings-v2.txt`).
- `scripts/website_settings_test.py`: 27/27 passed (`logs/pass120-settings.txt`).
- `scripts/freedive_test.py`: 14/14 passed (`logs/pass120-freedive.txt`).
- `scripts/computer_use_extras_test.py`: 18/18 passed (`logs/pass120-computer.txt`).
- `scripts/public_suites_test.py`: 9/9 passed (`logs/pass120-public-suites.txt`).
- `scripts/walkthrough_fixes_test.py`: 3/3 passed (`logs/pass120-walkthrough-fixes.txt`).
- `scripts/notices_test.py`: 16/16 passed (`logs/pass120-notices.txt`).
- `scripts/public_bench_controls_test.py`: 10/10 passed (`logs/pass120-controls-test.txt`).
- `scripts/phase2_vault_check.py`: PASS (`logs/pass120-vault-check.txt`).
- `scripts/finetune_bench_test.py`: **FAIL 115/130** (`logs/pass120-finetune-bench-test.txt`). It still fails for old reasons outside this change, before reaching the public benchmark control checks: page tab assertions from the pass 111 tab move (`tabs_07_08_present` false and related old tab checks), environment GPU-wait/stack-down assertions, and a timeout in a full-system run request. The pass 120 changes do not touch those paths. This old failure is stated plainly, not hidden.

## Limits and notes

- No real browser page was viewed; page and source changes were checked with `node --check` and source assertions in the tests.
- No model was loaded, no GPU work was done, no real benchmark run was started, and no push was made.
- The batch total is a pooled item-weighted code score over completed children and is labelled as a batch total, not a single suite score; a partial batch is marked partial.
- Logs: `logs/pass120-*.txt`.
