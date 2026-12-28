# 88 — Optional judge layer on diagnostic benchmarks

Date: 2026-12-26. Pass 88. Reads `GamePlan\74b-diagnostic-benchmark-design.md`, `GamePlan\87-diagnostic-suite-s8.md` (newest report and pattern), the S8 sections of `scripts\diagnostic_bench.py` and the diagnostics part of `scripts\benchmark_service.py`. Builds the optional judge layer on all diagnostic suites S1 to S8. No GPU, no model load, no training and no real benchmark run in this pass: all proof uses fake model replies, fake judges and the no-model test suites.

## Step 0: housekeeping

- `git status --short` before edits showed two untracked files only: `GamePlan\74b-diagnostic-benchmark-design.md` and `GamePlan\78-outsider-audit-of-fine-tuner-honesty.md`. Both were left untracked and untouched.
- `GamePlan\README.md` was 80 lines before this pass (limit 80). One blank line under the Test PC heading was removed and the pass 88 loop row was added, so it stays 80 lines with six `##` sections.
- Root `README.md` was 70 lines with six `##` sections before this pass and is left unchanged.

## Verdict per requirement

| Requirement | Verdict | Evidence |
| --- | --- | --- |
| 1. Code scorer always runs, on every suite S1 to S8, every run, and stays the score; a judge can never change it, hide it or run in its place | PASS (fake runs only) | The suite runner in `scripts\benchmark_service.py` (`_run_diagnostic`) runs every code item and saves the run record exactly as before; the judge pass is a separate step that writes only `record["judge"]` and `result["judge"]` (`_judge_saved_run_on_disk`). The code score, code pass/fail rows and failure records are read from disk and never written by the judge. Tests `pb88_judge_off_by_default_code_score_and_old_run_ok`, `pb88_judge_fake_pass_all_on_failing_code_gap_callout_and_agreement` and `pb88_judge_fake_fail_all_keeps_100_code_score_and_gap_line` prove the code score stays 0.0 and 100.0 with a fake judge that passes all items and one that fails all items |
| 2. Optional judge pass, off by default, switched on per run for any suite; local model or chat-completions compatible endpoint (base URL, model name, optional key stored like the serving key); local judge loaded only after the suite run finished and the main model unloaded; endpoint uses no local memory; page and docs say which way is running | PASS (fake runs only) | Judge config defaults to off in `_diag_judge_config` (`scripts\benchmark_service.py`); any suite can send a `judge` object on its run. Local judge calls `_judge_unload_main` (llama-swap `/api/models/unload`, then `/running` confirmed empty) before the first judge call and only after the run record is complete; endpoint judge never calls unload and uses no local model. Endpoint key is saved by `save_judge_key` in `scripts\serving_auth.py` to `config\judge-auth.json` (gitignored), never in `run.json`. The page shows a "Running way:" line, the checkbox and fields in card H, and the record stores `method_label`. Tests check the local unload count (2: before and after the judge), endpoint unload count 0, key file and no key in the run record |
| 3. Judge reads the saved answers of a finished run, never the live run, so it can be re-run later on any stored run without re-running the suite; store each raw judge verdict, judge prompt version id, temperature 0, judge model name and pass or fail per item | PASS (fake runs only) | `_judge_saved_run_on_disk` reads `run.json`, `items.json` and `responses.jsonl` from the run folder. `judge_diagnostic_run` and route `POST /api/benchmarks/diagnostic/judge` judge a stored complete run and refuse a live or incomplete run with plain words. Each verdict stores `raw` (clipped judge reply text), `passed`/`verdict`, `reason`, `judge_model`, `prompt_version` (`judge-answer-pass-v1`), `temperature` (0), `code_passed`, `code_rule` and `job`. Test `pb88_judge_endpoint_key_store_rerun_old_run_no_local_unload` re-runs the judge twice on a stored run with different judge models and rows stay byte-identical |
| 4. Card H shows both scores side by side, labelled exactly `W/O Judge` and `With Judge`, plus agreement rate; runs made before this change keep working and show only `W/O Judge` with no error | PASS (page wiring and markdown only; not viewed in a browser) | `website\app.js` (`renderDiagResult`) shows `W/O Judge: <code score>` always and adds `With Judge: <judge score>` and `Agreement: <rate>` only when a judge summary exists. `render_markdown` in `scripts\diagnostic_bench.py` writes the same labels. An old run or a judge-off run has `judge: null` and writes only `W/O Judge` plus a no-judge line; guard check `pb88_guard_markdown_judge_and_old_run` proves the old-record markdown has `W/O Judge: 50%`, no `With Judge` and no error |
| 5. Gap callout when the judge score and code score differ by 10 points or more: highlighted line naming both numbers, up to three items judge passed and code failed, each with the code rule it broke; 10 is a setting, not a buried constant | PASS (fake runs only) | `JUDGE_GAP_POINTS_DEFAULT = 10.0` and `gap_points` per run in `scripts\benchmark_service.py`; `build_judge_mode_summary` in `scripts\diagnostic_bench.py` computes the gap, its line and up to three items with `code_rule_text` (component plus failed rule names). Page renders it in `.dg-judge-gap` (highlighted CSS). Test `pb88_judge_fake_pass_all_on_failing_code_gap_callout_and_agreement` checks line names `W/O Judge 0%` and `With Judge 100%`, three items and code rules; test `pb88_judge_prompt_parse_and_gap_threshold_setting` proves the threshold is a setting (gap hidden at 60, shown at 50 for a 50-point gap); guard check proves the same |
| 6. Judge counts as a soft second opinion: a judge that passes broken answers shows a low agreement rate; page says in one plain line that the code score is the score and the judge is a second opinion | PASS (fake runs only) | The fake judge that passes all broken items gives agreement 0.0% (0 of 10 items) in test `pb88_judge_fake_pass_all_on_failing_code_gap_callout_and_agreement`. `PLAIN_CODE_IS_SCORE` is "The code score is the score. The judge is a second opinion." in `scripts\diagnostic_bench.py`, rendered in card H (static hint and result line), in the run record and in `run.md`; guard checks assert the exact line in page, markdown and summary |
| 7. Diagnostics never let the judge leak into a score: a fake judge that passes every item keeps the code score the same, and a fake judge that fails every item keeps it the same again | PASS (fake runs only) | Test `pb88_judge_fake_pass_all_on_failing_code_gap_callout_and_agreement`: code score stays 0.0 with judge 100.0. Test `pb88_judge_fake_fail_all_keeps_100_code_score_and_gap_line`: code score stays 100.0 with judge 0.0. Test `pb88_judge_local_model_after_unload_all_pass_keeps_code_score`: code score stays 100.0 with judge 100.0. Guard check `pb88_guard_judge_never_changes_code_score` proves the summary function does not mutate the rows and the service writes only the judge block |
| 8. Add `pb88_*` checks to `scripts\finetune_bench_test.py` and `pb88_guard_*` checks to `scripts\phase9_service_guard_test.py`, including "endpoint unreachable" and "judge model missing" refusals with plain words and no code score change; do not revert any other chat's checks | PASS | Seven `pb88_*` checks in `scripts\finetune_bench_test.py` and five `pb88_guard_*` checks in `scripts\phase9_service_guard_test.py`, all true. `pb88_judge_refusals_endpoint_unreachable_and_model_missing_plain_no_score_change` proves the endpoint refusal says "unreachable" and "code score is unchanged", the blank model refusal says "judge model ... missing", the unlisted model refusal says "missing from the llama-swap model list", and run score/passed/rows stay identical before and after. No other chat's check was removed or weakened |
| Docs: vault note in teaching style (terms defined, related notes linked), GamePlan loop row, this report with verdict rows, real totals and exact clicks; root README 70 to 80 lines and six `##` sections; GamePlan README 80 lines or fewer | PASS | Vault note new section "Diagnostic judge layer (pass 88)" in `vault\60 Website\Fine-tuner and Benchmarks.md` defines judge, code scorer, local model judge, chat-completions compatible endpoint judge, raw judge verdict, judge prompt version id, temperature 0, agreement rate, gap callout, gap setting and soft second opinion, and links [[Benchmarks]], [[Phase 9 - Tests and Benchmarks]], [[Trainer Website]] and [[Words List]]. Root README stays 70 lines with six `##` sections; `GamePlan\README.md` is 80 lines with its pass 88 loop row |
| Checks run and real totals reported from logs | PASS | finetune bench PASS 383/383; guard PASS 190/190; stop ownership PASS 33/33; launcher 26/27 (only the known false `live_website_data_untouched`); vault result below; `node --check website\app.js` exits 0; `py_compile` on the touched Python passes; logs under `logs\pass88-*.txt` and JSON copies |
| Commits per piece, no push, no live config restart | PASS | Core judge layer commit, card H page commit, tests commit and this docs commit; nothing pushed; live config, data and running services untouched |

## What was built

- **Core judge layer** (`scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`, `scripts\serving_auth.py`, `scripts\website_service.py`, `.gitignore`):
  - Constants `JUDGE_PROMPT_VERSION = "judge-answer-pass-v1"`, `JUDGE_TEMPERATURE = 0`, `JUDGE_GAP_POINTS_DEFAULT = 10.0`, `PLAIN_CODE_IS_SCORE` and the two method labels in `JUDGE_METHODS`.
  - `judge_prompt`, `parse_judge_reply` (unparsed replies count as fail), `code_rule_text` and `build_judge_mode_summary`.
  - `BenchmarkService._diag_judge_config`, `_judge_unload_main`, `_judge_ask`, `_judge_saved_run_on_disk` and public `judge_diagnostic_run`.
  - Route `POST /api/benchmarks/diagnostic/judge`, listed in `/docs`; judge key store `judge-auth.json` in `scripts\serving_auth.py`; `.gitignore` entry `config/judge-auth.json*`.
  - Run record adds `judge` and each result adds `judge`; `diagnostic_bench_state` carries both to the page.
  - `render_markdown` adds a "Judge (second opinion)" block with `W/O Judge`, `With Judge`, `Agreement`, running way, gap callout and the plain line; old runs get `W/O Judge` only.
- **Card H page** (`website\index.html`, `website\app.js`, `website\styles.css`):
  - Optional judge checkbox (off by default), judge way picker (local model or chat-completions compatible endpoint), judge model name, endpoint base URL and key (key stored, not shown), and a dynamic running-way note.
  - Result shows `W/O Judge` and `With Judge` side by side, agreement rate, running way, judge model/prompt/temperature, highlighted gap callout with up to three items and the code rule each broke, and the plain line.
  - Saved complete runs get "Run judge on this run" / "Re-run judge on this run".
- **Tests**: seven `pb88_*` checks and five `pb88_guard_*` checks as listed above.

## Exact clicks

**Turn the judge on for one suite:**
1. Open the **08 Benchmarks** tab.
2. In **Card H, Diagnostic benchmarks (what to work on)**, pick the **Suite**, **Size**, **Runs through** and **Mode** as usual.
3. Tick the checkbox **Add optional judge pass**.
4. Pick **Judge way**: **Local model** (type a llama-swap model id in **Judge model name**) or **chat-completions compatible endpoint** (type the **Judge model name**, the **Endpoint base URL**, and the optional **Endpoint key**; leave the key blank to reuse the stored key).
5. Press **Run diagnostic suite**. The code suite runs first as always; after it finishes the judge reads the saved answers and the result shows `W/O Judge`, `With Judge` and `Agreement`.

**Re-run the judge on an old run (no suite re-run):**
1. Open **08 Benchmarks** tab.
2. In **Card H**, tick **Add optional judge pass** and fill in the judge way, model name (and base URL/key for endpoint) as above.
3. Scroll to **Saved diagnostic runs**, find a run with state **complete**, and press **Run judge on this run** (or **Re-run judge on this run**).
4. The judge pass reads the saved `responses.jsonl` of that run, saves the new judge block, and leaves the code score and code rows unchanged.

## Real totals from the logs

| Check | Result | Log |
| --- | --- | --- |
| `scripts\finetune_bench_test.py` | PASS 383/383 | `logs\pass88-finetune-bench-test.txt` |
| `scripts\phase9_service_guard_test.py` | PASS 190/190 | `logs\pass88-guard-test.txt` |
| `scripts\phase9_stop_ownership_test.py` | PASS 33/33 | `logs\pass88-stop-ownership-test.txt` |
| `scripts\launcher_check.py` | FAIL 26/27, only `live_website_data_untouched` (long-standing known false) | `logs\pass88-launcher-check.txt` |
| `scripts\phase2_vault_check.py` | PASS 14/14 | `logs\pass88-vault-check.txt` |
| `node --check website\app.js` | exit 0 | command output |
| `py_compile` on the touched Python | exit 0 | command output |

## What is still unproven until the owner runs the judge on his real PC

- A real local judge model loading through llama-swap after the main model unload, and its real judge speed and replies.
- A real chat-completions compatible endpoint call (base URL, model name, stored key) and a real endpoint outage.
- Real judge scores, real agreement rates and real gap callouts on real model answers.
- The card H judge controls and gap callout were wired and checked by tests and source checks only; no browser view was taken in this pass.

## Anything needed from the owner

- For the local judge way: the llama-swap model id to use as judge (for example `bubba-9b`) and a finished suite run to judge.
- For the endpoint way: the endpoint base URL, the judge model name and, if the endpoint needs it, the API key typed once into the Endpoint key box (it is stored in `config\judge-auth.json`).
