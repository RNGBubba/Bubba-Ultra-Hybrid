# Pass 78 outsider audit of pass 76 fine-tuner honesty

Date: 2026-12-25. Auditor: independent read-only review.

This pass made no edits to code, tests, config, website or data files, and made no commit. The only new file is this untracked report. Pass 76 is commit `4d7ce12`; the parallel chat has live uncommitted edits in shared benchmark and website files, which were not touched or staged.

Checks used the current tree and new commands/fixtures written for this audit, not the pass 76 report. Fixtures ran in the system temp folder with fake data and were removed. No model was loaded, no GPU test or real training step ran, no real export or rollback ran, and no full pass 76 test suite was rerun because the shared test files are under live edits. `node --check website/app.js` passed at read time (exit 0).

## 1. No benchmark leakage, for real: FAIL

### What I checked

- Read the guard and all five converters in `scripts/trainer_data.py` and the CLI (`--benchmarks-dir`, `--no-benchmark-filter`).
- Ran my own Python scan over all six `training/data/*/train.jsonl` files against `benchmarks/data` with my own normalization, tokenization, 8-gram hashing and containment index. I stripped underscores in math identifiers too, because `P_0` and `P_{0}` are the same token to a person.
- Ran a separate coverage scan: for each question/user/task part, coverage is shared 8-grams divided by benchmark 8-grams. This catches a benchmark prompt that is given with extra text or small LaTeX edits, which symmetric Jaccard misses.
- Ran new temp fixtures for an exact SuperGPQA prompt through the converter with the default guard, an empty `--benchmarks-dir`, a missing `--benchmarks-dir`, and `--no-benchmark-filter`.
- Checked row counts, manifests, raw counts and timestamps.

### Evidence

- Guard index: 44,929 prompts (`prompts_total`); my independent scan indexed 44,926 prompts with its own parser. Pass 76 normalize keeps underscores (`scripts/trainer_data.py:80-82`), containment requires an exact token sequence (`scripts/trainer_data.py:197-205`), and the near test is 8-shingle Jaccard >= 0.85 on the candidate only (`scripts/trainer_data.py:210-228`).
- Real residual leakage in `training/data/s1k-reasoning/train.jsonl`:
  - Row 381: the question contains the full SuperGPQA prompt from `benchmarks/data/supergpqa/SuperGPQA-all.jsonl:6233` (uuid `cff2b50e6e14418fbf03aabc2b5c33fc`) at token position 0 after underscore-insensitive normalization (66 benchmark tokens inside a 132-token question; the rest is options A-D). It is missed because `P_{0}`/`V_{0}`/`T_{0}` normalize differently under pass 76, the question is longer than the prompt so Jaccard is 0.2361, and containment needs exact tokens. Guard output on this row: `None`.
  - Row 472: near copy of the SuperGPQA prompt from `benchmarks/data/supergpqa/SuperGPQA-all.jsonl` (uuid `b6c79e2296ae4129beade3e06e442922`); pass 76 8-shingle Jaccard is 0.7887, below the 0.85 cutoff; coverage is 0.889. Guard output on this row: `None`.
  - Independent scan summary: `s1k-reasoning` rows 961, exact 0, underscore-insensitive containment 1, coverage >= 0.75 hits 2. The other five sets: exact 0, containment 0, near/coverage hits 0.
- Row counts verified by `wc`/Python: `s1k-reasoning` 961, `xlam-tool-calling` 5,000, `codex-agent-trajectories` 403, `codex-subagent-pairs` 284, `commitpackft-python` 4,000, `memory-notes-sft` 3,000. Raw counts: s1k 1,000; xlam 60,000. Each current `train.jsonl` SHA-256 matches its `manifest.json`. Timestamps show the other four `train.jsonl` files are dated 2026-12-24 and s1k/xlam 2026-12-25; `_pass66_summary.json` has the same counts for the other four. There is no pre-pass-76 hash for the other four, so "unchanged" is supported by count and mtime, not an old byte hash.
- Guard default and bypass fixtures:
  - Exact SuperGPQA prompt with default guard: filtered all rows (`ValueError: no usable reasoning-cot rows`).
  - Same input with `--benchmarks-dir` pointing to an empty folder or a missing folder: exit 0 and the row is kept (`prompts_total 0`, `skipped 0 benchmark-overlap`). `scripts/trainer_data.py:147` uses `[]` when the folder is not a directory, `scripts/trainer_data.py:165` stores zero prompts, and `find_benchmark_overlap` returns `None` when `prompts_total` is zero (`scripts/trainer_data.py:177`). `_load_benchmark_prompts` silently ignores malformed JSONL lines and read errors (`scripts/trainer_data.py:105,120,124-125`). Real `benchmarks/data/mmlu_pro/test.jsonl:5074-5075` and `benchmarks/data/mmlu_redux/test.jsonl` around lines 3890-3891 and 5340-5341 have malformed physical lines that are skipped.
  - `--no-benchmark-filter` is broken in the fail-safe direction: CLI sets `guard = None` (`scripts/trainer_data.py:781,790,802,811,818`) but every converter treats `guard=None` as not supplied and rebuilds the default guard (`scripts/trainer_data.py:536,593,639,678,699`). Fixture with `--no-benchmark-filter` still filtered all rows and exited 1.
- Rebuild path: each dataset README rebuild command calls `scripts/trainer_data.py --kind ...` without disabling the guard, so the default path is guarded. However the website can save pasted text and run any selected dataset without any guard or guard status: `save_dataset` (`scripts/finetune_service.py:708`), `_prepare_target_dataset` (`scripts/finetune_service.py:872`) and `start_run` (`scripts/finetune_service.py:983`) contain no benchmark check, and the page/config contain no guard status or warning.
- No query-count bypass was found (`--max-examples` counts rows after filtering).

### Verdict

FAIL. The claim in `GamePlan/76-finetuner-honesty-audit.md:15`, `GamePlan/README.md:79` and `vault/60 Website/Fine-tuner and Benchmarks.md:194` that a fresh scan gives 0 overlap in all six sets is false. Two SuperGPQA prompts remain in s1k. The guard can also be silently disabled by an empty, missing or unreadable benchmark folder, and no guard runs on website-saved or owner-picked fine-tune datasets.

## 2. Held-out split is real: FAIL

### What I checked

- Read `make_heldout_split`, `verify_split_no_overlap`, `verify_eval_disjoint`, `_write_split`, worker dataset paths and all five trainers.
- Ran new temp fixtures for a 1-row triple dataset, a near-duplicate pair, row-id/content split, and trainer loading of the written train file.
- Read resume and pause control flow.

### Evidence

- Split construction (`scripts/trainer_common.py:273-321`): deterministic by seed and normalized content SHA-256, all exact duplicate content stays on one side, train/eval row ids and content hashes are separate. Fixture: two near-identical rows with hashes distinct were split 1 train and 1 eval (`r00001`, `r00002`), exact hash overlap 0, 5-word shingle Jaccard 0.867. The split only checks exact normalized content hashes (`scripts/trainer_common.py:291-292`); near duplicates can cross the held-out boundary, so the held-out set is not truly unseen for near copies.
- Trainer data path is real for normal text: `finetune_worker.py:266` passes `run["dataset"]["trainer_path"]` (the train split) as `{dataset}`, and `finetune_worker.py:278` passes the held-out file as `{eval_dataset}`. All five trainer commands in `config/finetune.json` include `--eval-data` and `{base}` and `{dataset}` (checked by script). Trainers load `args.dataset` for training and `args.eval_data` for eval; main trainer rechecks actual train and eval examples by content hash and split.json row-id intersection (`scripts/bubba_trainer.py:304-319`).
- Tiny dataset fault: `_write_split` for fewer than 2 rows uses `dump_small`, which preserves triple rows as `{"query","positives","negatives"}` (`scripts/finetune_service.py:877-888`); the normal split path converts triples to `{"query","positive","negatives"}` (`scripts/finetune_service.py:896-905`). Fixture: 1-row triple split wrote `positives`; `tc.load_triples` on the written `train_split.jsonl` raised `ValueError: dataset line 1 has no positive text`. A 1-row triple embed or rerank run passes `start_run` and then fails in the trainer. Tiny text gives `status: too_small` and `eval.status: too_small` without inventing a loss.
- Resume fault for four target trainers: they load the saved checkpoint before measuring `eval_before`, while the main trainer measures `eval_before` before loading it:
  - `scripts/bubba_mtp_trainer.py:275-296` resume load, `:457` eval_before.
  - `scripts/bubba_embed_trainer.py:151-169` resume load, `:239` eval_before.
  - `scripts/bubba_rerank_trainer.py:166-184` resume load, `:242` eval_before.
  - `scripts/bubba_vision_trainer.py:212-234` resume load, `:337` eval_before.
  - `scripts/bubba_trainer.py:321` eval_before, `:324-328` resume load.
  On a resumed target run, the "before" loss is the partially trained checkpoint, not the base, while the page labels it `before training (base) held-out loss` (`website/app.js:1420`) and the service note says base loss was measured before training (`scripts/finetune_service.py:1155-1168`). Same rows are used before and after within one session, but the before/after comparison is mislabeled for resumed target runs.
- Pause/stop is honest on held-out numbers: pause writes the checkpoint and returns before the final branch in the trainers (`scripts/bubba_trainer.py:534-540`), so no `heldout_eval.json` is written; service reports `not_measured` and shows no number. Resume keeps the same split files. A failed run before final also writes no held-out file.

### Verdict

FAIL. Exact row-id and content-hash overlap are real and normal runs train only on the train split, but near duplicate rows can leak across the split, a 1-row triple dataset produces an unloadable train split, and resumed target runs mislabel the partially trained checkpoint loss as base-before-training.

## 3. The numbers on the page cannot be faked: FAIL

### What I checked

- Read the Fine-tuner rendering code in `website/app.js`, the HTML form in `website/index.html`, `config/finetune.json`, and the service evaluation/comparison/step-time code.
- Ran service fixtures for a run with another run's comparison file, a fabricated `heldout_eval.json`, a dry-only step-time case and a real-run step-time case.

### Evidence that passes

- Dry-run loss is labeled on cards and detail (`website/app.js:1346,1410`), dataset tokens are labeled estimate (`website/app.js:1397`), the target card download row is labeled `config source listing, not measured here` (`website/app.js:1135`), and the embed/rerank byte sizes in config match the actual files on disk (639,150,592 and 639,153,184 bytes). The 3,510-step plan is labeled plan only (`config/finetune.json:689-690`). No old plain `loss ${p.loss` pattern remains.
- Step time fixture: a dry run with `avg_step_time_s: 0.5` gives `measured: False` and the no-step-time note; adding a local run with `avg_step_time_s: 1.234` gives `measured: True, seconds_per_step: 1.234, run_id: ...` (`scripts/finetune_service.py:499-530`). No total time is calculated.
- Dry run on a ready split shows `dry_run` and no held-out loss (`scripts/finetune_service.py:1150-1154`).

### Faults

- Cross-run comparison in run records: `_build_view` attaches `self._comparisons_for(target)[:1]` to every run of that target (`scripts/finetune_service.py:1234`), not the comparison for the current `run_id`. Fixture: run `ft-MINE` (dry run, no held-out number) returned `compare_before_after[0].run_id = "ft-OTHER"` and `eval.status = "dry_run"`. The run detail then renders another run's before/after block under this run (`website/app.js:1430-1434`, block heading `Before / after stored side by side for this part`). This contradicts the pass 76 claim at `GamePlan/76-finetuner-honesty-audit.md:24` that nothing is carried over. Card D does label `latest run` with the comparison's run id (`website/app.js:914-918`), but the run detail and the run API record attach it to the wrong run.
- Held-out record is unvalidated: `_eval_view` marks status `measured` when `before_loss` and `after_loss` exist, without checking `format`, `disjoint_check.ok`, row count, or that settings match the run (`scripts/finetune_service.py:1155-1169`). `_record_comparison` hardcodes `same_rows_scorer_settings: True` (`scripts/finetune_service.py:1194`). Fixture with `heldout_eval.json` containing `before_loss: 0.1, after_loss: 0.1, disjoint_check: {"ok": false}` returned `status: "measured"` with the note `Held-out loss measured on rows the model did not train on`. The only writer in normal use is the trainer, but the page makes the claim without checking the record says the split passed.
- Unlabelled estimates remain in config notes shown on the page: `runs_on_pc_note` for embedder, reranker, drafter 0.8B and drafter 2B say `1.2 GB`, `1.2 GB`, `1.75 GB`, `4.55 GB` and `fits the 12 GB card easily` without a plan-estimate or source-listing label (`config/finetune.json:153,191,229,267`). Sidecar `method_note` says `bf16 LoRA needs 22 to 24 GB` (`config/finetune.json:302`); MTP notes say `about 3 GB VRAM` and `About 4.5 GB free VRAM needed` (`config/finetune.json:345,347`); vision says `about 6.5 GB free VRAM` (`config/finetune.json:387`). These appear under `Method on this PC` and `Runs on this PC` (`website/app.js:1137-1138`) without an estimate label.
- Base-missing start note says `Download ${t.base_download_gb} GB` with no label (`website/app.js:1124`), while the target card row below has the source-listing label.
- Plan row is hardcoded to say `no total time is shown because no step time was measured yet` (`website/app.js:1148-1150`) even when `state.ftOptions.step_time.measured` is true and the same card shows a measured step time.
- Hardcoded HTML form defaults conflict with config defaults until the async suggestion returns: `website/index.html:382-387` has rank 16, lr 0.0002, batch 1, grad 8, target steps 80, checkpoint every 10. `config/finetune.json` main target defaults are target steps 120, checkpoint every 20 (`:125-126`), and each target has its own batch/grad values. If `/api/finetune/suggest` fails, the page leaves those hardcoded values in place with no fallback label.
- Rounded file sizes remain in config: MTP says current head file is `436 MB` and vision says current projector file is `367 MB` (`config/finetune.json:369,409`). Actual files are 436,417,984 and 366,894,560 bytes; rounding matches decimal MB but is not the exact measured bytes standard used for embed/rerank.

### Verdict

FAIL. The main labels are fixed and step-time filtering works, but a run record can show another run's before/after comparison, a held-out record with a failed disjoint check is accepted as measured, and several estimates/source-listing sizes remain unlabelled.

## 4. Auto-merge and rollback: FAIL

### What I checked

- Read `scripts/auto_merge.py` auto-export, pre-merge snapshot, snapshot/swap, active base pointer, rollback, rotation and cap code.
- Ran new temp fixtures with fake GGUF verification: absent old file rollback, swap with no `merged_dir`, a cap hit, stopped/failed/running/dry runs, and normal keep=5 rotation.
- Checked that all trainer commands use `{base}` and that worker and service use `base_hf`.

### Evidence that passes

- Normal pre-merge order: `create_pre_merge_snapshot` is called before the exporter (`scripts/auto_merge.py:777-781`); export failure removes the pre snapshot (`scripts/auto_merge.py:782-789`); snapshot/swap reuses and hash-checks the pre snapshot (`scripts/auto_merge.py:450-463`). Fixture with paused, stopped, failed, running and completed dry runs all returned `status: skipped` and never called the exporter (`scripts/auto_merge.py:761-770`). Normal rotation with 6 snapshots, keep 5, deleted 1 and kept 5.
- Next-run base works when a valid merged folder is recorded: `active_base_hf` returns the folder only if `config.json` and safetensors exist (`scripts/auto_merge.py:189-201`); `effective_base_hf` uses it (`scripts/finetune_service.py:484-497`); run creation stores it in `base_hf` (`scripts/finetune_service.py:1086,1092`); worker passes `run["base_hf"]` as `{base}` (`scripts/finetune_worker.py:269`), and all trainer commands use `{base}`. Fixture case 2 (valid merged folder) returned the merged folder from `active_base_hf`.
- Rollback copy when an old file existed uses temp copy plus SHA-256 check plus `os.replace` (`scripts/auto_merge.py:690-698`), so no half-written old file path was found. Normal failed export removes the stray pre snapshot.

### Faults

- Cap hit deletes the snapshot just created after a successful swap. The pre-snapshot branch of `snapshot_and_swap` skips the 400 GB cap check (`scripts/auto_merge.py:450-512`; the cap check is only in the non-pre branch at `:479-486`), then after swap calls `rotate_snapshots(..., max_bytes=MAX_BACKUPS_BYTES)` (`scripts/auto_merge.py:574-575`). `rotate_snapshots` can add the newly created snapshot itself to the delete list when total backups exceed the cap (`scripts/auto_merge.py:388-409`). Fixture with the cap set to 1 byte: `swap True`, pre snapshot dir still exists `False`, `snapshots listed 0`, pruned `['...-premerge']`, then `rollback ok False error no snapshots exist for embedder_06b`. The swap reports success and the model is active, but the only rollback backup is gone.
- Rollback with no previous active file leaves the new active file in place. `rollback` only restores the file when `previously_present` is true (`scripts/auto_merge.py:611-625`); otherwise `restored_file` stays false, config lines are restored, and the function returns `ok: True` (`scripts/auto_merge.py:642-656`). The page then shows `Rolled back ${target} to ${snapshotId}.` (`website/app.js:966`). Fixture: previous file absent, swap active bytes `NEW-MERGED-BYTES`, rollback `ok True restored_file False active still exists True active bytes b'NEW-MERGED-BYTES' active_base None`. This is not a byte-for-byte restore of the old state (old state was no file). The pass 76 report claim at `GamePlan/76-finetuner-honesty-audit.md:21` and vault line 195 is overstated for this path.
- Merge can succeed on disk while the base pointer stays on base. `auto_export` passes `merged_dir` only if the exporter returns it (`scripts/auto_merge.py:791-794`); `snapshot_and_swap` stores `merged_base_hf` only when `merged_base_dir` is truthy (`scripts/auto_merge.py:511-512`), and writes it into `active.json` (`scripts/auto_merge.py:566-573`). If the default exporter output parse misses `merged_dir`, or a custom exporter returns no `merged_dir`, or the folder lacks `config.json` or safetensors, the active file is swapped but `active_base_hf` returns `None` and `effective_base_hf` silently falls back to the configured base. Fixture with `merged_base_dir=''`: `swap True pointer merged_base_hf None active_base_hf returns None`, active file bytes `NEW2`. The page then says `configured base` with no warning that a merged folder was expected.
- Pre-merge snapshot failure is not fatal: if `create_pre_merge_snapshot` returns `None` (for example copy hash mismatch at `scripts/auto_merge.py:238-242`), `auto_export` continues to run the exporter (`scripts/auto_merge.py:777-781`) and `snapshot_and_swap` would create a snapshot after the export in its else branch (`scripts/auto_merge.py:464-510`). The "backup before merge" guarantee is not enforced on this path, and the 400 GB cap is also not checked before that pre-snapshot copy.

### Verdict

FAIL. Normal pre-merge order, failed-export cleanup, stopped/dry no-export, byte-checked rollback for an existing old file and keep=5 rotation work, but cap-hit rotation can delete the just-made backup, rollback cannot restore an absent old file, a successful swap can leave the base pointer null, and a failed pre-merge snapshot does not stop the merge.

## 5. Any other honesty hole: FAIL

### Benchmarks tab fine-tuner cards

- Checked `website/app.js` benchmark run and compare rendering: dry run run cards say `Dry run: every score here is sample data only. No model was loaded.` (`website/app.js:3379`), select options mark dry runs `dry run, sample data/scores` (`:3397`), and base/fine compare warns when either run is dry (`:3461-3462`). No unmarked sample or copied number was found in those cards by static read. Limitation: the Base/Fine-tuned label is chosen manually in the run form (`website/index.html:487-497`), not linked to a fine-tune run id; a base run can be labeled fine-tuned by mistake. I did not open the page in a browser because the parallel chat has live edits in the shared website files.

### Fine-tuner path remaining holes

- Website-saved/picked datasets bypass the benchmark guard entirely (see section 1).
- `step_time_summary` passes the dry/local fixture, but a resumed run's `avg_step_time_s` and `measured_steps` are session-local (trainers reset `step_times` each session), while the page says `measured in run <id>` (`website/app.js:1146`). This is a small wording gap, not a fake number.
- `website/index.html:437` footnote says `A finished run shows held-out loss ... never only the training loss`; a finished dry run, a too-small run or an old run does not show a held-out loss. The same footnote later qualifies dry/no-split runs, but the first sentence is too broad.

### Reports and docs

- `GamePlan/76-finetuner-honesty-audit.md:15`, `GamePlan/README.md:79`, `vault/60 Website/Fine-tuner and Benchmarks.md:194`: claim six sets have 0 overlap; false for `s1k-reasoning` rows 381 and 472 against SuperGPQA.
- `GamePlan/76-finetuner-honesty-audit.md:21` and vault line 195: claim rollback restores the active file byte for byte and previous base pointer; false when no old file existed and false when cap hit deletes the snapshot; pointer also stays null when `merged_dir` is absent.
- `GamePlan/76-finetuner-honesty-audit.md:24`: claim nothing is carried over unlabeled in comparison; run detail attaches the latest target comparison to every run, even a dry run with no held-out measurement.
- `GamePlan/76-finetuner-honesty-audit.md:32`: claim auto-merge keeps the 400 GB cap and rotation; cap-hit path can delete the current snapshot.
- `GamePlan/76-finetuner-honesty-audit.md:5` / item 2: says every trainer measures before training; resumed target trainers measure after loading the checkpoint.
- `GamePlan/76-finetuner-honesty-audit.md` item 1 says target notes are labeled plan estimate; several capacity notes remain unlabelled (section 3).

### Verdict

FAIL. Benchmarks tab dry-run labels are honest by static read, but several pass 76 report and vault claims are wrong, and the fine-tuner path still has unlabelled estimates and the website dataset guard gap.

## Faults found, worst first

1. **Residual SuperGPQA benchmark leakage in `s1k-reasoning` rows 381 and 472.** `training/data/s1k-reasoning/train.jsonl:381,472`; guard miss at `scripts/trainer_data.py:80-82,197-228`. Pass 76 report says 0 overlap; independent scan finds containment 1.000 and near coverage 0.889. Severity: high.
2. **Cap-hit rotation deletes the snapshot just created after a successful swap, then rollback has no snapshots.** `scripts/auto_merge.py:450-512,574-575,388-409`. Fixture: swap True, snapshot gone, rollback False. Severity: high.
3. **Resumed target runs measure before loss after loading the checkpoint but label it base-before-training.** `scripts/bubba_mtp_trainer.py:275-296,457`; `scripts/bubba_embed_trainer.py:151-169,239`; `scripts/bubba_rerank_trainer.py:166-184,242`; `scripts/bubba_vision_trainer.py:212-234,337`; page `website/app.js:1420`. Severity: high.
4. **Run record attaches the latest comparison for the target to every run, including other runs and dry runs.** `scripts/finetune_service.py:1234`; rendered at `website/app.js:1430-1434`. Severity: high.
5. **Rollback when the old active file was absent leaves the new active file in place and still returns ok true; page says rolled back.** `scripts/auto_merge.py:611-625,642-656`; `website/app.js:966`. Fixture proves active bytes remain `NEW-MERGED-BYTES`. Severity: high.
6. **Successful merge can leave the base pointer null, so the next run silently trains from configured base.** `scripts/auto_merge.py:791-794,511-512,566-573`; fallback `scripts/finetune_service.py:484-497`. Fixture: swap True, pointer `merged_base_hf None`. Severity: medium-high.
7. **Benchmark guard silently disabled by empty, missing or unreadable benchmarks folder; website-saved datasets never pass the guard.** `scripts/trainer_data.py:105,120,124-125,147,165,177`; `scripts/finetune_service.py:666,824,949,967`. Fixtures: empty/missing dir keeps exact SuperGPQA prompt; default guard filters it. Severity: high.
8. **Pre-merge snapshot failure (returns None) does not stop export, and the pre-snapshot branch skips the 400 GB cap check.** `scripts/auto_merge.py:238-242,450-512,777-781`. Severity: medium.
9. **Service accepts fabricated or failed-disjoint `heldout_eval.json` as measured and hardcodes `same_rows_scorer_settings: True`.** `scripts/finetune_service.py:1155-1169,1194`. Fixture: `disjoint_check.ok False` returned `measured`. Severity: medium.
10. **1-row triple dataset writes train split with `positives` key instead of `positive`; trainer fails to load it.** `scripts/finetune_service.py:877-888,896-905`; `scripts/trainer_common.py:110-151`. Fixture: `ValueError dataset line 1 has no positive text`. Severity: medium.
11. **Held-out split checks exact normalized content hash only; near duplicates can land on opposite sides.** `scripts/trainer_common.py:273-321`. Fixture: near pair Jaccard 0.867 split 1 train / 1 eval. Severity: medium.
12. **Unlabelled estimates remain on the Fine-tuner page/config, plus hardcoded form defaults and a plan row that stays false after a measured step time.** `config/finetune.json:153,191,229,267,302,345,347,369,387,409`; `website/app.js:1124,1148-1150`; `website/index.html:382-387` vs `config/finetune.json:125-126`. Severity: medium-low.
13. **Malformed benchmark JSONL lines are silently skipped by the guard loader.** `scripts/trainer_data.py:120-125`; `benchmarks/data/mmlu_pro/test.jsonl:5074-5075`; `benchmarks/data/mmlu_redux/test.jsonl` around 3890-3891 and 5340-5341. Severity: low (coverage gap).
14. **`--no-benchmark-filter` does not actually disable the guard.** `scripts/trainer_data.py:781,790,802,811,818` vs `:536,593,639,678,699`. Fail-safe direction, but the CLI flag and help are wrong. Severity: low.
15. **Reports, GamePlan README and vault repeat the false 0-overlap, cap/rollback and comparison claims.** `GamePlan/76-finetuner-honesty-audit.md:15,21,24,32`; `GamePlan/README.md:79`; `vault/60 Website/Fine-tuner and Benchmarks.md:194-195`. Severity: documentation honesty.

## Not run and why

- No model load, GPU test, real training step, real held-out measurement, real step time, real merge/export, real auto-merge swap, real rollback on model files, or live embedder switch. These need the owner's GPU, the real model files and a real run; this pass was read-only and fixtures only.
- No browser or dev server render of the Fine-tuner or Benchmarks tabs. The parallel chat has live uncommitted edits in `website/app.js`, `website/index.html`, `website/styles.css` and `scripts/website_service.py`; I only read the current file contents and ran `node --check website/app.js` (exit 0).
- The pass 76 full test suites were not rerun. Shared test files are under live edits and this pass used new independent fixtures instead. The pass 76 logs were not used as proof for any verdict.
- The other four training sets' "unchanged" state cannot be proven by a pre-pass-76 hash because `_pass66_summary.json` stores counts and folder bytes, not the old `train.jsonl` SHA-256; counts, current manifest hashes and 2026-12-24 mtimes were checked instead.
