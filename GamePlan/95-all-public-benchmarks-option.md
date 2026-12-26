# 95 — All benchmarks option for public benchmarks

Date: 2026-12-26. Pass 95. No GPU, no model load, no training and no real benchmark run. No browser page was viewed; the page changes were checked in the source files and with `node --check website/app.js` only. The evidence is code, fake models and fixtures.

## 1. Backup first

- Standing rule: one main backup never deleted, 5 rotating slots, hard cap 400 GB.
- Command: `python -B scripts/backup.py --label pass95-pre-edit --log logs\pass95-pre-edit-backup.txt`.
- Result: PASS. Slot1 `2026-12-26`: 276 files, 14,507,638 bytes. Backups total after: 238,377,880 bytes (cap 429,496,729,600 bytes, 429,258,351,720 bytes left). Vault, scripts, config and website trees match the live copies by SHA-256. Log: `logs\pass95-pre-edit-backup.txt`.

## 2. What changed on the 08 Benchmarks tab (card F)

- **Dropdown option:** card F "Run a public benchmark" now starts the Benchmark dropdown (`#pb-run-bench`) with **All benchmarks (one after another)** (value `all`). The seven single-benchmark options and their values stay, in the same order: GPQA Diamond, MMLU-Pro, MMLU-Redux 2.0, SuperGPQA, IFEval, HMMT February 2025, HMMT November 2025. The Mode dropdown is unchanged ("All four modes (A, B, C, D)" first, same meaning). The default pick stays the first benchmark unless `all` was already picked.
- **Form note:** the note under the form lists the fixed order, the Size, Runs through and Mode in force, and says each benchmark saves its own run id, the sweep links them and the progress bar covers the whole sweep. The small label text now says "one benchmark, or all one after another".
- **How-to text:** the folded "How a public run works and what the progress bar shows" panel now explains the All benchmarks option: fixed order, modes A to D per benchmark when All four modes is picked, unload and GPU-clear check between every benchmark and every mode, own child run id and folder with `sweep_run_id`, the sweep listing its child runs, no combined score, items never merged, no judge pass, whole-sweep progress and finish time, and resume by item id.
- **Progress block:** a new line `#pb-progress-benchmarks` shows "Benchmarks: X of Y done" and, while running, "now: benchmark i of N: Title, Mode X". The title for a sweep reads "Public benchmark · All benchmarks · size · mode"; the saved line reads "Sweep saved in <dir> (run.json and run.md); each benchmark has its own run id in the saved runs list." All earlier `#pb-progress*` ids, the bar, elapsed time, estimate, finish time, mode note and saved line stay.
- **Saved runs list:** a sweep entry shows "All benchmarks - <size label>", "X of Y benchmarks done", total correct out of total items across the sweep, the order with the "no single score is combined" note, one line per child (benchmark: state, score, correct of total items, run id, error) and, for a stopped or failed sweep, a **Resume this sweep** button. A finished sweep shows a toast with the sweep run id and how many benchmarks completed.
- **Layout:** the pass 94 compact block layout, real tabs, no login and hand-made look are unchanged. No new CSS was needed; every existing element id used by tests is kept.

## 3. Order (fixed, the dropdown order)

The sweep runs every runnable benchmark that has its official data on disk, in the same order the dropdown lists:

1. GPQA Diamond
2. MMLU-Pro
3. MMLU-Redux 2.0
4. SuperGPQA
5. IFEval
6. HMMT February 2025
7. HMMT November 2025

This is the dropdown order, not a small-sets-first order. A benchmark whose data is not on disk is skipped; the order shown under the form is the same list.

## 4. One press, one after another

- **New module:** `scripts\public_all_sweep.py` has `available_benches`, `start_public_all` and `run_public_all`. `BenchmarkService.start_public_run` hands a request with benchmark `all` to `start_public_all` (lazy import, so no circular import).
- **Settings:** Size, Runs through (Full BubbaAI stack or Model only), Mode, optional Model id and optional Label work as for a single benchmark. Full stack with All four modes runs each benchmark Mode A, then B, then C, then D. Full stack with one mode runs that mode for each benchmark. Model only runs each benchmark on the chosen model.
- **Sequential steps:** the order is benchmark-major: benchmark 1 Mode A, B, C, D, then benchmark 2 Mode A, B, C, D, and so on. Before every step after the first (between modes of one benchmark and between benchmarks) the runner calls llama-swap `/api/models/unload` and polls `/running` until it is empty (GPU clear) before the next step loads. Each step records `unload_before` with `confirmed_clear`, `post_status` and `running_after`; the very first step has no unload before it. Model-only sweeps also unload and check the GPU is clear between benchmarks.
- **Failures:** an unload that cannot be confirmed marks that benchmark (or mode) failed with its plain reason and the sweep carries on to the next benchmark. A model load failure marks that benchmark failed, does not fall back to the bare model and the sweep carries on. A chat failure stops that benchmark at that item, marks it failed and the sweep carries on. The parent error names the failed benchmarks and says "Resume this sweep to finish only the failed benchmark(s)"; if nothing finished it names each benchmark's reason.
- **Refusals:** bad size, configuration or mode, a missing model id, no runnable data on disk, an unconnected full stack chat path, a not-ready stack or model, and a busy GPU all return the same plain messages as a single run and make no run folder. Resume is refused unless the saved run is a stopped or failed all-benchmarks sweep with the same size, configuration, mode and model.

## 5. Child runs, linking and no combined score

- **Sweep run:** the sweep has its own `pb-...` run id and folder under `benchmarks/runs` with `run.json`, `run.md`, `progress.json` and no `responses.jsonl` of its own. Its record has `format: "bubba-public-benchmark-all-sweep-v1"`, `kind: "public_bench"`, `benchmark: "all"`, `benchmark_title: "All benchmarks"`, `all_sweep: true`, `score: null`, `partial_score: null`, `results: []`, `order`, `order_titles`, and a `children` list. Its markdown says no single score is combined and has a "Child runs (each benchmark is its own run id)" table plus the order and linking note.
- **Child runs:** each benchmark is saved as its own normal public run id and folder (own `run.json`, `run.md`, `responses.jsonl`, `progress.json`). A full-stack all-four-modes child uses the same `sweep.modes` and results shape as a single-benchmark all-modes run; a single-mode or model-only child uses the normal single-run shape. Card E's chart and compare tables pick the children up the same way as any single run because they are ordinary saved public runs with their own benchmark and configuration.
- **Linking:** each child `run.json` carries `sweep_run_id` (the sweep run id), `sweep_index`, `sweep_total`, `sweep_mode_index` and `sweep_mode_total`. The sweep's `children` entries carry the same `run_id` with benchmark, state, score, items done and total, correct count, error and `run_file`. The link is two-way: parent lists children, each child names the parent.
- **No combined score:** the sweep score stays null; each child keeps the score from its own official code scorer over its own items only. Items from two benchmarks are never merged into one score, and no judge pass is added to public runs.

## 6. Progress bar, finish time and resume

- **Whole-sweep progress:** the sweep runs one parent progress record whose total is the sum over benchmarks of items times steps. The progress view carries the usual bar fields plus `public.all_sweep` with the benchmark list, `benchmarks_done`, `benchmarks_total`, `order`, `current_benchmark`, `current_benchmark_title`, `current_benchmark_index`, `current_mode`, `current_mode_name`, `mode_label`, `size_label` and per-benchmark entries.
- **Text:** the now line reads "Benchmark X of N: Title, Mode A of 4 (Mode A: name), item i of n", or "Benchmark X of N: Title, Mode A of 4 (Mode A: name): loading its models" while loading. The finish line for a complete sweep reads "Done: X of Y benchmarks, P of T items correct, total time <span>". A single-benchmark run keeps its old finish line "Done: X of Y checks passed".
- **Live updates:** the parent progress record and file are updated per item and at every step boundary (start, mode complete, benchmark complete). A snapshot taken mid-sweep shows the real part-sweep percent, measured ETA, finish time, benchmarks done and the benchmark and mode now running.
- **Resume by item id:** a stopped or failed sweep can be resumed from the saved runs list or with `resume_run_id`. The sweep keeps the same sweep run id and the same child run ids, skips every item already saved for a mode (by item id), skips completed modes and completed benchmarks without rewriting their files, unloads once before the first resumed step, warms only the modes it still has to run, and finishes only what is missing. Progress is seeded from the saved rows so the bar starts at the true done count. A completed sweep, a non-sweep run id or a child run id is refused in plain words.

## 7. Files changed

| File | Change |
| --- | --- |
| `scripts\public_all_sweep.py` | New pass 95 module: available benchmarks in dropdown order, validation and refusals, busy check and run registration, sweep loop with unload and GPU-clear checks between every benchmark and mode, child run records and linking, parent record and markdown, whole-sweep progress, resume by item id. |
| `scripts\benchmark_service.py` | Dispatches `benchmark == "all"` in `start_public_run` to `public_all_sweep.start_public_all`. `progress_now_text` formats the all-benchmarks line and the loading line; `build_progress_view` adds the all-sweep finish line and the between-benchmarks-and-modes note. |
| `scripts\public_bench.py` | `render_public_markdown` handles benchmark `all`: "All benchmarks" title, the no-single-score line, and the child-runs table with order and linking note. |
| `website\app.js` | New first option in `renderPublicPick`; `pbSyncStartButton`, `updatePublicRunNote` and `startPublicRun` handle `all` (note, labels, request body, toast); `pbProgressTitle` all-sweep title; `renderPublicProgress` benchmarks line, note and saved line; `renderPublicRuns` sweep entry with child lines and Resume this sweep. |
| `website\index.html` | New `#pb-progress-benchmarks` line; card F label small text; how-to text for the All benchmarks option. |
| `scripts\finetune_bench_test.py` | 7 new `pb95_*` checks with fixtures and fake llama-swap, chat and stack servers. |
| `GamePlan\89-closing-audit-code.md`, `90-closing-audit-integrity.md`, `92-code-fix-pass.md`, `93-code-fix-pass-2.md` | Line references into `benchmark_service.py` re-pointed for the 20-line shift from this pass edit; vault check `report_line_refs` passes. |
| `GamePlan\README.md` | Pass 95 loop row added; stays 80 lines with six sections. |
| `vault\70 Tests and benchmarks\Benchmarks.md` | Pass 95 section added. |
| `vault\60 Website\Fine-tuner and Benchmarks.md` | All benchmarks public sweep (pass 95) section added. |
| `GamePlan\95-all-public-benchmarks-option.md` | This report. |

## 8. Checks

| Check | Command | Result | Log |
| --- | --- | --- | --- |
| Fine-tuner and benchmark tests | `python -B scripts/finetune_bench_test.py` | `RESULT: PASS (404/404)`, exit 0; the 397 earlier checks stay true and 7 new `pb95_*` checks pass | `logs\pass95-finetune-bench-test.txt` |
| Vault check | `python -B scripts/phase2_vault_check.py` | `RESULT: PASS`; unresolved wikilinks 0, missing log refs 0, forbidden personal name hits 0, drive-letter hits 0, control character hits 0; vault notes 47, public files 356, log refs checked 1783 | `logs\pass95-vault-check.txt` |
| Launcher check | `python -B scripts/launcher_check.py` | `RESULT: FAIL (26/27)`; only `live_website_data_untouched` is False (long-standing known false); the other 26 are True | `logs\pass95-launcher-check.txt` |
| Website script syntax | `node --check website/app.js` | exit 0 | `logs\pass95-node-check.txt` |

The 7 new `pb95_*` checks:

1. `pb95_option_all_first_page_order_and_text`: the dropdown adds `all` first and keeps the runnable loop after it; default pick rule; note and order strings; Mode list unchanged; `#pb-progress-benchmarks` exists once; all kept ids exist once; no em dash and no external URL in the card E and F slice and the public progress function slice.
2. `pb95_progress_math_all_sweep_view`: sweep progress view counts, percent, benchmark and mode now line (running and loading), benchmarks done and total, all-sweep finish line, single-run finish line unchanged.
3. `pb95_full_stack_all_modes_sweep_order_and_children`: fake full stack sweep over three benchmarks with all four modes; fixed order, benchmark-major mode sequence A, B, C, D, 11 unloads between the 12 steps (all confirmed clear, none before the first step), child scores 66.67, 33.33 and 100.0, no parent score or results, child ids, child files, `sweep_run_id` and index fields, responses rows per child only, mid-sweep snapshot, card E compare groups and measured modes for all four modes, saved runs and markdown table.
4. `pb95_model_only_sweep_order_unload_and_children`: fake model-only sweep over three benchmarks; three child runs, unload and GPU-clear check between benchmarks, all requests to the chosen model, whole-sweep totals and finish line, measured model-only compare row.
5. `pb95_resume_by_item_skips_done_benchmarks`: a chat failure in benchmark 2 Mode B leaves benchmark 1 and 3 complete and benchmark 2 failed at 10 of 12; resume keeps the same sweep and child ids, leaves finished child files untouched, sends only the two missing items, unloads once before the resumed mode and completes at 36 of 36.
6. `pb95_unload_fail_carries_on_then_resume_finishes`: unload failure before benchmarks 2 and 3 marks them failed with plain reasons while benchmark 1 stays complete; resume unloads, warms and finishes only the missing benchmarks.
7. `pb95_refusals_bad_input_no_data_busy_and_resume_rules`: bad size, configuration, mode and model; no data on disk; unconnected stack; not-ready llama-swap; busy GPU; resuming a completed sweep, a child run id and an unknown benchmark; no run folder is made by any refusal.

## 9. Vault, GamePlan log and commits

- Vault notes updated: [[Benchmarks]] (Pass 95 section: option, order, sequential steps, child runs, no combined score, progress, resume, checks) and [[Fine-tuner and Benchmarks]] (All benchmarks public sweep pass 95 section).
- `GamePlan\README.md` got the pass 95 loop row and stays 80 lines.
- Code commit: `8a9e0be` (scripts and website files). One docs commit follows this report, the GamePlan line-reference updates, the GamePlan README row, the pass 95 report and the vault notes. Nothing is pushed.

## 10. Limits and what still needs the owner

- No browser was opened. The dropdown first option, the order note under the form, the `#pb-progress-benchmarks` line, the sweep entry in the saved runs list with its child lines and Resume this sweep button were not seen on screen; the owner should open the 08 Benchmarks tab, pick All benchmarks, check the note and the progress lines, then run it for real.
- No GPU, model load, training or real benchmark run was done. The sweep was proved only with fake llama-swap, fake stack chat and fixture datasets; the first real All benchmarks sweep is the owner's step.
- The launcher check keeps its long-standing `live_website_data_untouched` False line; the other 26 launcher checks pass.
