# Pass 141f: Bench test clean-copy repair

Date: 2026-12-28. Start HEAD: `4411b0751db2ae0e43c64b9ce58b5791a29888ab` (pass 141e), branch `main`. Scope: `scripts/finetune_bench_test.py`, `website/app.js`, `scripts/finetune_worker.py`, `GamePlan/README.md`, this report and the matching vault notes. No model load, no GPU work, no training, no push.

## 1. Backup

`python -B scripts/backup.py --label "pre-141f"` printed `RESULT: PASS`. Backup size: 578 files / 29,771,294 bytes; backups total after: 253,648,354 bytes (cap 429,496,729,600 bytes).

## 2. Result at a glance

| Point | Result | Notes |
| --- | --- | --- |
| Before, clean clone with dry-run ports (pass 141d, HEAD `60da6c8`) | 386 of 408 bool checks passed, 22 failed | 15 local-only skips were not counted in the total; 17 S7-dependent check names were omitted after aborts; 3 sentinel failures were added |
| Before, this PC (HEAD `4411b07`, baseline run before edits) | 428/437 (9 failed) | 3 external-URL assertions, `sa73` em dash, `fd67` runtime config path, and 4 fine-tune checks that cascaded from the worker progress-write race |
| After, shifted clean clone (this pass) | 398 pass, 39 honest skips, 0 fail; all 437 checks accounted | 15 local-only skips, 13 full-system skips with no model GGUFs, 11 S7 tokenizer skips |
| After, this PC (this pass) | PASS 437/437 | 0 skips; all real model, tokenizer and full-system checks ran |

The total is now `len(checks) = 437` on every run: skipped checks are recorded with `SKIP: ...` and count in the total, not in passed. The result line prints `PASS (437/437)` when nothing skips and adds `, N skipped` when checks skip.

## 3. Per-check before and after

| Check or group | Before | After |
| --- | --- | --- |
| `no_external_urls_in_site` | Fail: required mcpHQ credit link flagged as external | Pass on this PC and clean clone |
| `bp71_page_block_poll_and_plain_text` | Fail: same credit link in the page slice | Pass on this PC and clean clone |
| `p97_js_and_css_wire_votes_panels_and_history` | Fail: same credit link in site files | Pass on this PC and clean clone |
| `kw68_url_check_allows_localhost_rejects_outside` | Allowed localhost only; did not prove the credit URL rule | Pass; now proves the exact credit and source URLs are allowed and lookalike host and extra path are rejected |
| `bm_full_options_modes_and_stack`, `bm_full_dry_saved_and_sample_data`, `bm_full_dry_single_mode_own_folder`, `bm_full_router_real_rules_and_no_slot_modes`, `bm_full_options_per_mode_readiness`, `bm_full_real_fake_stack_all_modes`, `bm_full_real_single_mode_record`, `bm_full_api_dry_run_saved_own_folder` | Fail in clean clone (8 checks; no model GGUFs) | Pass on this PC; honest skip in clean clone with reason `local model GGUF files are absent...` |
| `bp71_full_single_modes_true_totals`, `bp71_full_all_four_progress_shape`, `bp71_live_all_four_steps_eta_and_stopped`, `bp71_progress_survives_reload_from_status_file`, `bp71_website_progress_route_docs_and_reload` | Fail in clean clone (5 checks; no model GGUFs) | Pass on this PC; honest skip in clean clone with the same model-file reason |
| `ft62_config_memory_service_commands` | Fail on dry-run ports (expected 8084, configured 18084) | Pass; compares `memory_service_port` to `service_guard.PORTS["memory"]` |
| `fd67_default_launcher_command` | Fail on dry-run ports and on the current runtime launch config | Pass; uses `service_guard.PORTS["llama_swap"]` and expects `config/llama-swap.runtime.yaml` because Bubba Modes A-D add pointable model ids |
| `sa73_page_serving_box_markup_and_js` | Fail: serving JavaScript held an em dash | Pass; `website/app.js` says `not loaded` instead of the em dash |
| `pb86_no_exception` | Fail in clean clone; 8 `pb86_s7_*` names omitted | Replaced by 8 explicit named skips in clean clone; all 8 pass on this PC |
| `pb92_no_exception` | Fail in clean clone; `pb92_f4`, `f5`, `f6`, `f13` omitted | `pb92_f4` records an explicit skip; `f5`, `f6` and `f13` run and pass in clean clone; all 7 pass on this PC |
| `pb93_no_exception` | Fail in clean clone; `pb93_f8` to `f12` omitted | `pb93_f8` and `pb93_f10` record explicit skips; `f9`, `f11` and `f12` run and pass in clean clone; all 6 pass on this PC |
| `ft_run_completes_to_target`, `ft_sessions_recorded`, `ft_export_without_adapter_refused`, `restart_keeps_finetune_runs` | Pass in dry run; fail on this PC baseline after the worker hit `PermissionError` replacing `progress.json` while the site polled it | Pass; `scripts/finetune_worker.py` retries the atomic replace briefly on `PermissionError` |

## 4. What changed and why

1. **External URL rule:** `site_external_urls` removes only the exact mcpHQ credit URL `https://github.com/mcpHQ/awesome-mcp-servers` and source JSON URL `https://mcphq.org/api/servers.json` at a boundary. Lookalike hosts, extra path text, `example.com` and `//cdn` links still fail. The pass 68 self-test now asserts both allowed exact URLs and both lookalike rejections.
2. **Full-system model-file skips:** `have_full_models` reads `config/llama-swap.yaml` and checks every configured `model_path` file. The 8 `bm_full_*` and 5 `bp71_*` model readiness checks call `ck_models`: they skip in a clean clone with a plain reason and run the real assertions unchanged when the GGUFs exist.
3. **Configured ports and current launch path:** `ft62` uses `service_guard.PORTS["memory"]`. `fd67` uses `service_guard.PORTS["llama_swap"]` and expects the runtime config path that the current front door selects. No hardcoded 8080 or 8084 remains in those two checks.
4. **S7 tokenizer truth and isolation:** `have_s7_local` checks the real tokenizer files or the llama-tokenize plus model pair instead of only asking whether folders exist. Pass 86's catch handler records the 8 named S7 skips when the tokenizer is absent. Pass 92 skips only `pb92_f4` and continues with `f5`, `f6` and `f13`. Pass 93 skips `pb93_f8` and `pb93_f10` and continues with `f9`, `f11` and `f12`. Passes 67, 73, 86, 92 and 93 now remove their own temp folders in `finally`; the four previously undiagnosed checks had em dash, stale folder detection and aborted-block causes, not shared state.
5. **Missing 29 explanation:** the 437-name map was correct. The clean dry-run total of 408 was 437 minus 15 skipped names recorded as strings (not counted), minus 17 names never recorded because pass 86, 92 and 93 aborted on S7 tokenization (8 + 4 + 5), plus 3 sentinel failures (`pb86_no_exception`, `pb92_no_exception`, `pb93_no_exception`). This pass restores all 17 names: 6 run normally in the clean clone (`pb92_f5`, `pb92_f6`, `pb92_f13`, `pb93_f9`, `pb93_f11`, `pb93_f12`) and 11 are explicit named skips (`pb86_s7_*` eight, `pb92_f4`, `pb93_f8`, `pb93_f10`). With skips counted, all 437 checks are always accounted, so the `doc_truth_checks` map stays `(437, 437)`.
6. **Fine-tune worker race:** the stress proof showed `os.replace` can raise `PermissionError` when the site reads `progress.json` at the same instant the worker writes it on Windows. The worker now retries the replace briefly with the same atomic result. This fixed the 4 cascading fine-tune checks without weakening any check.

## 5. Suites run after the edits

The exact counts from the final runs are in the table below. All named suites and the suites that touch the changed files were run on this PC; the clean clone run used the shifted dry-run ports.

| Suite | Count | Result |
| --- | --- | --- |
| `finetune_bench_test.py` (this PC) | 437/437 | PASS; 0 skipped, 0 failed |
| `finetune_bench_test.py` (shifted clean clone) | 398 pass, 39 skip, 437 total | PASS; 0 failed |
| `pass138c_test.py` | 57/57 | PASS |
| `pass139_test.py` | 44/44 | PASS |
| `pass139b_test.py` | 7/7 | PASS |
| `website_mcp_test.py` | 27/27 | PASS |
| `front_door_swap_test.py` | 41/41 | PASS |
| `pass140_test.py` | 25/25 | PASS |
| `pass141_test.py` | 33/33 | PASS |
| `launcher_check.py` (extra: reads the changed `website/app.js`) | 35/35 | PASS |
| `no_hardcoded_pc_test.py` | 4/4 | PASS |
| `banned_names_scan_test.py` | 1/1 | PASS |
| `phase2_vault_check.py` | RESULT: PASS | PASS; 0 missing refs, 0 unresolved wikilinks, 0 forbidden-name hits |

## 6. Limits and open items

- No check was deleted as obsolete in this pass. The `doc_truth_checks` map entry stays at 437/437 because all 437 real check names now run or record an explicit honest skip on every clone.
- Full-system checks use the existing local model files on this PC without loading a model, using a GPU or training; the clean clone skips those 13 checks with a plain missing-GGUF reason. S7 checks use the real local tokenizer on this PC and skip honestly when the tokenizer and model files are absent in a clean clone.
- All named suites and the extra suites touching changed files were run after the edits; the exact counts are in the table above. No suite remains red. The only files left uncommitted outside this pass are the pre-existing untracked `GamePlan/Audit-*.md` notes, which were not touched.
- The clean-copy proof used a shifted clean-copy folder made from tracked `git archive` files (config, scripts, website, benchmarks, vault, GamePlan and the tool programs), with the current edited files and dry-run ports 18080-18092. It had no models, training data or logs, like a fresh clone.
