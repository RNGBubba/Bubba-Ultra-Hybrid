# Pass 121 - fine-tuner and benchmark test repair (2026-12-27)

Goal: make `scripts/finetune_bench_test.py` a usable gate again. Repair its stale checks, fix the one real product bug the old checks hid, remove every dependency on a live model, GPU, running stack or internet, keep the pass 72 benchmark invariants covered, and run the whole test suite.

## Backup

- `backups/slot1/2026-12-27/pass121/` (backup rotated out in pass 127) holds the pre-change copies of the test, the services it exercises, the website files and the two benchmark vault notes (2.5 MB).
- `backups/slot1/2026-12-27/pass121/final/` (backup rotated out in pass 127) holds the final pre-rerun copies of the changed files.

## Before state

Run: `python -B scripts/finetune_bench_test.py` -> **FAIL 115/130**, saved in `logs/pass121-before.txt` and `logs/pass121-before.json`.

The 15 failing checks and why:

1. `tabs_07_08_present` - false: old top-bar tab ids (`tab-overview`..`tab-benchmarks`) were replaced by the pass 111 tabs (`tab-chat`, `tab-coding`, `tab-models`, `tab-agents`, `tab-settings`).
2. `ft_target_mtp_ready_vision_blocked` - `mtp` ready, `vision` ready, `pil_present` false: the blocker never showed because the site-packages check missed system Python.
3. `ft_export_embed_plan_wired` - waiting note `"gguf_dump.py (optional metadata check tool) is not in training/llama.cpp..."`: old test required `gguf-dump.exe` and `waiting == []`.
4. `ft_export_rerank_plan_wired` - same optional `gguf_dump.py` waiting note.
5. `ft_target_requires_blocks_with_reason` - vision target status `"ready for dry run only (no trainer command set)"`, blockers `[]`; the missing Pillow/Test Module blockers were hidden by the same path bug.
6. `ft_vision_image_dataset_rows` - refused with `"Local trainer for Fake vision projector is not set up: no trainer command is set..."` instead of `"Test Module is not installed"`.
7. `ft_vision_kind_dataset_rows` - `ValueError: Pillow is not installed in this Python; --kind vision needs Pillow... (ModuleNotFoundError: No module named 'PIL')` while the test expected rows.
8. `ft_export_all_targets_complete_commands` - embedder/reranker plans had the optional `gguf_dump.py` waiting note; test expected `waiting == []`.
9. `ft_export_all_targets_command_flags` - required `gguf-dump.exe`; current plan uses `gguf_dump.py`.
10. `ft58_commands_set_and_scripts_exist` - config commands now start with `{python}` and relative `scripts/...`; old test checked `Path(cmd[0]).is_file()`.
11. `bm_gpu_wait_message_plain` - saw `"GPU is ready through llama-swap. Real tests can run when you press Run on GPU."` because it asked the live stack.
12. `bm_gpu_run_waits_and_does_not_run` - `"GPU stack was reported ready; waiting behavior could not be forced without a model load"`.
13. `bm_wait_creates_no_run` - false: check depended on the live stack waiting state.
14. `bm_full_api_options_stack_down` - `ready: true` from the live stack.
15. `no_exception` - `TimeoutError: timed out` at the old line 2165 `POST /api/benchmarks/run` with `{"kind":"full_system","mode":"A","variant":"base","dry_run":false}` on the live site.

## What changed and why

### One real product bug fixed

- `scripts/finetune_service.py`: `_training_site_packages` only looked at `python.parent.parent/Lib/site-packages` (a venv layout). On system Python (`C:\Python315\python.exe`) it returned `None`, so the `requires` blockers for `Pillow` and `Test Module` never fired and vision targets looked runnable. It now checks both the venv path and `python.parent/Lib/site-packages`.
- Proof: the vision blocker checks `ft_target_mtp_ready_vision_blocked`, `ft_target_requires_blocks_with_reason`, `ft_targets_all_eight_can_start`, `ft_vision_image_dataset_rows` and `ft_vision_kind_dataset_rows` pass with the fix. Vision targets now report `Pillow is not installed in the training Python`, and the fake vision target is refused with `Test Module is not installed`. Before the fix these five checks failed.

### Test-only seam

- `scripts/website_service.py`: a test-only `--swap-config` option (also `WebsiteService(swap_config=...)`) points the pass 70 real-site kill tests at an empty temp `models: {}` YAML, so they do not probe the live model ports. The test still runs a real website process, real HTTP `/api/site/kill`, real exit and real kill log.

### Test rewrites (same intent, current stable names and behavior)

- `tabs_07_08_present` -> **renamed** `ft_bm_settings_sections_present`: asserts the stable tab id `tab-settings`, the `page-finetune` and `page-benchmarks` sections and the fine-tune/benchmark labels instead of the old top-bar tab ids.
- `ft_target_mtp_ready_vision_blocked`, `ft_target_requires_blocks_with_reason`, `ft_targets_all_eight_can_start`: conditional on whether the training Python can import Pillow; when Pillow is absent the vision target must be blocked with the Pillow reason, otherwise ready.
- `ft_vision_kind_dataset_rows`: when Pillow is absent, asserts the clear Pillow refusal, that the sample still exists and that the vision target is blocked by Pillow; when present, keeps the row checks.
- Export checks (`ft_export_embed_plan_wired`, `ft_export_rerank_plan_wired`, `ft_export_all_targets_complete_commands`, `ft_export_all_targets_command_flags`): treat the `gguf_dump.py` note as the optional metadata check it is, require the real convert/quantize/verify steps and assert the current `gguf_dump.py` detail instead of the removed `gguf-dump.exe`.
- `ft58_commands_set_and_scripts_exist` and `ft62_config_memory_service_commands`: resolve `{python}` and relative script paths with `command_paths.resolve_command` before checking the real files exist.
- GPU-wait and stack-down checks (`bm_gpu_wait_message_plain`, `bm_gpu_run_waits_and_does_not_run`, `bm_wait_creates_no_run`, `bm_full_api_options_stack_down`, `bm_full_options_modes_and_stack`): added an in-process mini website on a temp port with a stub `BenchmarkService` whose upstreams are unreachable and whose `gpu_wait_state` says down. These checks use that deterministic fake backend; the full-system/stack-down POST can never reach a live model.
- Pass 74 checks: updated for pass 103a where `auto` always attaches memory and graph; added a test-only fake tool hook for `pb74_real_site_chat_path_tool_loop_mode_active` and `pb74_key_on_both_configs_and_wrong_key_refused`; `pb74_website_public_state_and_full_stack_route` runs the full-stack POST on the down mini site.
- Pass 96 checks: stop messages include pass 120's "N of M problems were left" wording (parent `7 of 9`, child `1 of 3`, all-modes `11 of 12`); all-sweep parent score is asserted `None` with `batch_total.score == 66.67`; page wording checks the current pass 120 stop sentence; `pb96_pause_single_run_bar_kept_and_resume_same_run` now calls the idle Stop refusal after the run completes, because pass 125 F6 lets Stop end a paused run; the page check accepts the pass 125 Stop-on-paused wording (`(going || paused)`).
- Pass 97 check `p97_page_auto_option_and_old_ids`: updated for the pass 103/111 page (exact `chat-model` Auto option, `chat-tool`, `chat-reasoning`, five current tabs, model ids populated by `populateModelSelects`).
- Pass 80 check `pb80_page_labels_resumed_session_plan_row_and_defaults`: follows pass 125 F8, which moved the long auto-merge detail from the page hint to `vault/60 Website/Trainer Website.md`; the page checks the two short sentences and the pre-merge/merged-HF guarantees, and the vault note is checked for the moved pre-merge, rotation and no-file rollback wording.
- Pass 95 check `pb95_option_all_first_page_order_and_text`: follows pass 125 F1, which replaced `avail.some(b => b.id === prev)` with `pbFormPick` and `pbReadRunForm` (saved public-run form pick, `prev && choices.has(prev)`).
- Flaky waits fixed: `ft_worker_exited` waits up to 5 s for the worker pid to exit; the live progress gate and the completion wait in the fake fine-tune run use 30 s (under load the fake worker was slower than 8 s to step 5); the pass 62 late-answer bound is 10 s for an 8 s start timeout (the old 7.5 s cap was below the timeout and tripped at 7.63 s).
- Pass 72 invariants stay covered: benchmark count, dropdown lines, no URL or em dash in public JS, and card F, through the existing `pb72_*` checks and the page checks in pass 74/75/96.
- No check was deleted; `tabs_07_08_present` was renamed and rewritten as above.
- Test-count registry: `scripts/doc_truth_checks.py` `DOC_TEST_COUNTS` now records `finetune_bench_test.py` (437/437) and `public_bench_controls_test.py` (10/10). Two old pass 61 and pass 62 lines in `vault/60 Website/Fine-tuner and Benchmarks.md` now say their pass, so the history rule keeps them as history.

## After state

- `python -B scripts/finetune_bench_test.py` -> **PASS 437/437** (`logs/pass121-after8.txt`, JSON `logs/finetune-bench-test.json` with `pass: true`). All 15 before failures are fixed; no model was loaded, no GPU work was done and no live upstream was needed.
- Intermediate runs: `after5` 429/437 and `after6`/`after7` 433/437 were spoiled by another chat editing `website/*` and `scripts/benchmark_service.py` during the run and by pass 125 wording changes. The after-list of checks that failed at some point and now pass: `ft_run_progress_live`, `ft_pause_clean_with_checkpoint`, `ft_checkpoint_files_present`, `ft_checkpoint_readable_dry_run`, `ft_sessions_recorded`, `ft_worker_exited`, `ft62_switch_service_answers_late`, `pb80_page_labels_resumed_session_plan_row_and_defaults`, `pb95_option_all_first_page_order_and_text`, `pb96_pause_single_run_bar_kept_and_resume_same_run`, `pb96_page_buttons_states_wording_and_card_h_finding`, plus the 15 before failures.
- Regression suites (all pass, logs `logs/pass121-<script>.txt`):

| Suite | Result |
|---|---|
| `scripts/finetune_bench_test.py` | 437/437 PASS |
| `scripts/do_not_touch_test.py` | 327/327 |
| `scripts/coding_workspace_test.py` | 128/128 |
| `scripts/website_settings_v2_test.py` | 35/35 |
| `scripts/website_settings_test.py` | 27/27 |
| `scripts/website_commands_test.py` | 51/51 |
| `scripts/freedive_test.py` | 14/14 |
| `scripts/computer_use_extras_test.py` | 18/18 |
| `scripts/public_suites_test.py` | 9/9 |
| `scripts/walkthrough_fixes_test.py` | 18/18 |
| `scripts/notices_test.py` | 16/16 |
| `scripts/public_bench_controls_test.py` | 10/10 |
| `scripts/phase2_vault_check.py` | PASS (`logs/pass121-phase2_vault_check.txt`) |
| `node --check website/app.js` | exit 0 (no JS file changed by pass 121) |

## Vault and commit

- `phase2_vault_check.py`: PASS after the history wording fix (0 unresolved wikilinks, 0 missing log refs).
- Matching vault notes: `vault/60 Website/Fine-tuner and Benchmarks.md` and `vault/70 Tests and benchmarks/Benchmarks.md` have the pass 121 section.
- Commit: `e308dc6a138e01985be10ee399b265d5b6f913b1` (`121: repair finetune bench test`), local only, not pushed.

## Limits

- No real browser page was opened; page checks are source and endpoint assertions.
- Pillow is still absent from the training Python on this PC, so the vision row path was only checked through the documented Pillow refusal and the blocked-target path; on a Python with Pillow the checks assert the ready/row path.
- No model was loaded, no GPU work was done, no benchmark was started, no push was made.
