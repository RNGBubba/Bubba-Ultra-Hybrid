# Pass 76 — fine-tuner honesty audit and fix

Date: 2026-12-25. Scope: the Fine-tuner stack and its page/config (`scripts\finetune_service.py`, `scripts\finetune_worker.py`, the five trainers, `scripts\trainer_common.py`, `scripts\trainer_data.py`, `scripts\auto_merge.py`, `config\finetune.json`, the 07 Fine-tuner parts of `website\app.js` and `website\index.html`). Pass 75 benchmark files were not edited. No model load, GPU test, real training step, torch-heavy import or server start was done in this pass; all proof is fake/temp data only.

## Faults found, evidence and fixes

1. **Unmarked estimates and sample numbers on the Fine-tuner page.**
   - Evidence: `website\app.js` showed the dry-run loss as plain `loss X`; dataset tokens as `~X tokens`; the target card showed `expected peak 7 to 8.5 GB` and `about 50 to 100 MB` without an estimate label, and the file sizes as rounded `639 MB`.
   - Fix: dry-run loss is now `dry-run sample loss (not measured)` on run cards and detail; dataset tokens are `estimated ~X tokens (estimate)`; the download row is `Download size (config source listing, not measured here)`; target notes in `config\finetune.json` say `Plan estimate`; embed and rerank current file sizes are the measured byte counts `639,150,592 bytes` and `639,153,184 bytes`; the sidecar adapter size is marked `estimate ... no adapter file exists yet`.
2. **Finished runs had no held-out loss.**
   - Evidence: no held-out split or eval existed in `finetune_service.py`, `finetune_worker.py` or the trainers; runs recorded only training loss.
   - Fix: `trainer_common.py` adds `make_heldout_split`, `verify_split_no_overlap`, `verify_eval_disjoint` and `write_heldout_eval` (deterministic by seed and content SHA-256, duplicate content stays on one side, row ids `r00001...`). `FinetuneService.start_run` writes `train_split.jsonl`, `heldout.jsonl` and `split.json` before training and gives the trainer `--eval-data {eval_dataset}`. Every trainer measures held-out loss before training (base) and after training with the same rows, scorer and settings, then writes `heldout_eval.json`. A run with fewer than 2 rows says it is too small for a split. Old runs without `split.json` show `No held-out split exists for this run ... No held-out loss is invented or shown.` Dry runs show `Dry run ... no held-out loss was measured ... sample data only`.
3. **Public benchmark prompts leaked into training sets.**
   - Evidence (measured with the new guard over `benchmarks\data`): the normalized prompt index held 44,929 prompts from GPQA Diamond, MMLU-Pro, MMLU-Redux, SuperGPQA, IFEval and HMMT Feb/Nov. `s1k-reasoning` had 39 bad rows: 34 exact MMLU-Pro, 4 containing a SuperGPQA prompt, 1 near-match MMLU-Redux (Jaccard 0.9). `xlam-tool-calling` had 1 exact MMLU-Pro prompt (`Find the LCM of 24 and 36.`). `commitpackft-python`, `memory-notes-sft`, `codex-agent-trajectories` and `codex-subagent-pairs` had 0.
   - Fix: `trainer_data.py` adds an on-by-default benchmark guard (exact normalized hash, shingle Jaccard >= 0.85, full-prompt containment) used by all five converters; each reports `skipped_benchmark`; CLI gets `--benchmarks-dir` and `--no-benchmark-filter` (tests only). The two affected sets were rebuilt: `s1k-reasoning` now has 961 rows, `xlam-tool-calling` 5,000 rows (1 benchmark row and 10 duplicates skipped, refilled from raw); manifests, READMEs and samples updated. A fresh scan of all six `train.jsonl` files gives 0 overlap.
4. **False claim that the next run trains from the merged model.**
   - Evidence: `local_trainer_command` hardcoded `--base E:/Bubba/training/base/Qwen3.5-4B`; auto-merge only swapped the GGUF and never recorded a merged HF base.
   - Fix: `local_trainer_command` uses `{base}`; `FinetuneService.effective_base_hf` returns the active merged HF folder when it has `config.json` and safetensors, else the configured base; `run.json` records `base_hf`, `base_configured_hf` and `base_source`; the run detail shows `Base weights used for training`. `auto_merge.py` records `merged_dir`/`merged_base_hf` from the exporter, exposes `active_base_hf`, and rollback restores the previous base pointer.
5. **Pre-merge backup and rollback proof.**
   - Evidence: the old snapshot was made after the exporter finished (after the merge), so no backup existed before the merge.
   - Fix: `create_pre_merge_snapshot` copies the active file and config lines before the exporter runs; `snapshot_and_swap` reuses and re-checks that copy; a failed export removes the stray pre-merge snapshot so the snapshot count is unchanged. Rollback restores the active file byte for byte (SHA-256 checked) and returns the base pointer. A pure-Python fixture `merge_lora_fixture` proves the merge arithmetic (delta lands on its tensor; other base tensors are untouched). The real merge stays owner-run only.
6. **Before/after comparison could not be read per part.**
   - Evidence: no comparison record existed; training loss was the only loss shown.
   - Fix: completed runs with `heldout_eval.json` write `website\data\finetune\comparisons\<target>\<run_id>.json` with two labeled stages (base before training, merged weights after training), gain, training loss labeled `training split only; not held-out`, and the protocol (`rows`, `tokens`, `scorer`, `settings`, `split_sha256`, `same_rows_scorer_settings: true`). The run detail and card D show the latest comparison with its run id; nothing is carried over unlabeled.
7. **Step time and plan honesty.**
   - Evidence: the page/config had no measured step time and no plan statement about the six-set plan; adding a total from an estimate would be fake.
   - Fix: trainers record `last_step_time_s`, `avg_step_time_s` and `measured_steps` in `progress.json`; `FinetuneService.step_time_summary` uses only real non-dry runs with a positive measured value and otherwise says `No step time was measured yet on this GPU. No total time is shown or estimated.` Card A shows step time only from a measured run. `config\finetune.json` records the owner plan `about 3,510 steps` as a plan only, with no total time.

## What was already right

- Dry runs load no model and do no GPU work; dry-run runs never auto-export; failed or stopped runs never auto-export.
- Auto-merge verifies the new GGUF before swap, snapshots the old file/config, swaps with one `os.replace`, verifies rollback copies by SHA-256, and keeps the 400 GB backup cap and rotation.
- `training\data` sets already had manifests, raw data and converters; four of the six sets had zero benchmark overlap.
- No saved fine-tune runs existed on disk, so no old run needed a made-up held-out number.

## Proof and test counts

- `scripts\finetune_bench_test.py`: **PASS 311/311** (20 new `ft76_*` checks; `logs\finetune-bench-test.txt`, `logs\finetune-bench-test.json`, run log `logs\pass76-test-run7.txt`). New checks cover: split zero overlap, injected duplicate caught, injected benchmark prompt caught, converter skips benchmark row, six sets zero overlap, service split files zero overlap, dry-run/no-held-out labels, completed run held-out loss and gain, identical comparison settings/rows, per-part comparison in models state, measured step time only and no total time, old run without split invents no loss, pre-merge backup before export, next run base from merged folder, byte-for-byte rollback and base pointer restore, failed export leaves no snapshot, merge arithmetic fixture and page/config honesty labels.
- `scripts\phase9_service_guard_test.py`: **PASS 128/128** (`logs\pass76-guard-test.txt`).
- `scripts\launcher_check.py`: **26/27**, the one long-standing false `live_website_data_untouched` because the owner's real partial run sits in `website\data` (`logs\pass76-launcher-check.txt`).
- `scripts\phase2_vault_check.py`: **PASS 14/14** at 13:54 before the parallel pass 75 chat edited its own uncommitted `scripts\phase9_service_guard_test.py`. A later rerun after this report edit fails only `report_line_refs`: 10 stale refs in older reports (`25`, `27`, `29`, `39`) point at guard-test lines shifted by that uncommitted pass 75 file; no pass 76 file is in the miss list. `node --check website\app.js` passes; `py_compile` passes on changed scripts.
- Fixture and fakes only; no real model, no GPU training, no real export run.

## Still needs the owner's own real run

- Every real training run (smoke and full) including the held-out loss measurement and measured step time on this GPU.
- Every real auto-merge export, live model switch, merged-folder next run and rollback on real model files.
- Real recall/quality checks for the embedder switch and real benchmark numbers for the merged models.
- Static-only code in the trainers has not been executed on the GPU in this pass; any error from a real run should be fixed from its log.

## Links

- `GamePlan\README.md`
- `vault\60 Website\Fine-tuner and Benchmarks.md`
- `vault\60 Website\Trainer Sidecars Build.md`
