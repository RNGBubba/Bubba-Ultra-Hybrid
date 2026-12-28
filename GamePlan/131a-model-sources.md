# Pass 131a - Model sources

Date: 2026-12-28. Base commit: `180d250d3276690862e06a1dac49b7e71be58aa0`.
Backup before edits: `python -B scripts/backup.py --label "pass 131a model sources pre-edit"` -> PASS, slot 1 `backups/slot1/2026-12-27`, 246,958,932 bytes total. No model was loaded, no GPU work, no training. Proof run: `python -B scripts/model_sources_test.py` -> PASS 50/50, log `logs/pass131a-model-sources-test.txt`.

## N6: Python minimum wording in the .cmd files

| Item | File and line | Proof |
| --- | --- | --- |
| `Start-Bubba.cmd` and `Stop-Bubba.cmd` now say Python 3.12 or newer (matching `START.md` and `README.md`) | `Start-Bubba.cmd:6`, `Stop-Bubba.cmd:6` | `grep -n "Python 3.1" Start-Bubba.cmd Stop-Bubba.cmd` shows 3.12 in both; diff is one word each. |

## 1. Add Model row, pop-up, sources, fields, fit pill

| Item | File and line | Proof |
| --- | --- | --- |
| Add Model row at the bottom of both pickers (Chat and Coding) and pop-up state in the page; selecting it resets the picker and opens the in-page pop-up | `website/app.js:797`, `website/app.js:6891`, `website/app.js:9349` | `model_sources_test.py` checks page_markers_add_model_popup_both_pickers and page_markers_details_foldout_and_tool_banner; `node --check website/app.js` passes. |
| Pop-up markup: sources, base address, model id, optional key, context size, tools yes/no, Test connection, Save, More settings link; fit pill spans in both toolbars; Settings > Models page | `website/index.html:205`, `website/index.html:528`, `website/index.html:812`, `website/index.html:818`, `website/index.html:858`, `website/index.html:1004`, `website/index.html:1015` | Same page-marker check; pop-up styles `website/styles.css:3252`; `website_theme_test.py` passes 38/38 with no hardcoded colours. |
| Source presets: file, folder, LM Studio 1234, Ollama 11434, llama-server 9931 then 8080, vLLM 8000, remote | `scripts/model_sources.py:93`, `website/app.js:21` | api_model_sources_lists_all_sources checks exact preset ids and ports. |
| Pop-up logic: source switching, folder scan preview, add local with running-model choice, Test connection, save endpoint, close + refresh picker + select new model + fit pill, More settings opens Settings > Models in-page | `website/app.js:960`, `website/app.js:997`, `website/app.js:1045`, `website/app.js:1082`, `website/app.js:1123`, `website/app.js:1208` | api_scan_folder_preview, api_local_add_warns_when_model_running, api_local_add_unload_first_and_fit_pill, api_endpoint_saved_v1_normalized_key_masked, api_endpoint_test_saves_status in `scripts/model_sources_test.py`. |
| Presets and routes wired in the website service | `scripts/website_service.py:6377`, `scripts/website_service.py:6804`, `scripts/website_service.py:6807`, `scripts/website_service.py:6811`, `scripts/website_service.py:6817`, `scripts/website_service.py:6820`, `scripts/website_service.py:6823` | Real in-process website service with temp data/config in `scripts/model_sources_test.py`. |

## 2. GGUF reading (stdlib only) and folder scan

| Item | File and line | Proof |
| --- | --- | --- |
| GGUF header reader: magic, version, metadata keys, `general.architecture`, context length, block/layer count, head count (and KV head), file type/quant, parameter count from tensor shapes, split naming and first shard | `scripts/gguf_reader.py:206`, `scripts/gguf_reader.py:83`, `scripts/gguf_reader.py:94` | Synthetic GGUF files (no tensors on disk) in `scripts/model_sources_test.py`: gguf_magic_version_metadata, gguf_context_layers_heads_quant, gguf_params_from_shapes, gguf_bad_magic_reports_error, gguf_split_naming_first_shard. |
| Vision projector by file name first, then architecture `clip`/`mtmd` | `scripts/gguf_reader.py:108` | gguf_vision_by_filename_first, gguf_vision_by_architecture_clip_mtmd. |
| Recursive folder scan: spaces in paths, first shard only, mmproj pairing, mmproj skipped as chat model, preview size/context, de-dupe by resolved path | `scripts/gguf_reader.py:338`, `scripts/website_service.py:3243` | folder_scan_recursive_first_shard_only, folder_scan_pairs_mmproj_skips_mmproj_as_chat, folder_scan_preview_size_and_context, folder_scan_dedupes_by_resolved_path, api_scan_folder_preview. |

## 3. Local models through llama-swap

| Item | File and line | Proof |
| --- | --- | --- |
| One YAML fragment per model in `config\user-models`, id `user-<slug>-<short-hash>`, never reused; fixed command template with quoted model path, context, GPU layers, flash attention, 8-bit cache, `--jinja` unless tools off, `--mmproj` when paired, `${PORT}` and proxy | `scripts/model_sources.py:225`, `scripts/model_sources.py:604`, `scripts/model_sources.py:703` | local_id_format_and_fragment_written, yaml_fragment_fixed_command_template, yaml_fragment_mmproj_and_tools_off, local_id_never_reused, api_local_fragment_in_config_user_models. |
| llama-swap started with `-config-dir config/user-models -watch-config` in launcher, common start and website front-door argv | `scripts/start_bubba.py:306`, `scripts/phase3_common.py:283`, `scripts/website_service.py:665`, `scripts/website_service.py:678` | `finetune_bench_test.py` argv expectation updated and passes that check; `py_compile scripts/*.py` passes. |
| Reload warning: asks `/running` before add; does not silently drop a running model; offers unload-first or keep/add later; unload-first calls `/api/models/unload` then writes the fragment | `scripts/model_sources.py:563`, `scripts/website_service.py:3267` | Fake llama-swap: reload_warning_no_silent_drop, reload_warning_blocks_write, reload_unload_first_unloads_then_adds, api_local_add_warns_when_model_running. |

## 4. Fit warning

| Item | File and line | Proof |
| --- | --- | --- |
| Fit = file size + q8_0 K/V cache for chosen context + about 1 GB overhead vs free GPU memory where readable, else unknown; warn only, never block; default context min(trained, 8192) | `scripts/model_sources.py:143`, `scripts/model_sources.py:150`, `scripts/website_service.py:3207` | fit_estimate_three_pills_and_unknown (fits, may be slow, will not fit, unknown; overhead 1.0 GB), fit_default_context_min_trained_8192, api_local_add_unload_first_and_fit_pill. |

## 5. Endpoints and keys

| Item | File and line | Proof |
| --- | --- | --- |
| Endpoint records normalized to `/v1`; key stored only in owner-only `endpoint-keys.json`; never shown in full, never logged; public view has hint only | `scripts/model_sources.py:261`, `scripts/model_sources.py:301`, `scripts/model_sources.py:358` | endpoint_base_url_with_or_without_v1, endpoint_key_owner_only_file_not_in_records, endpoint_key_masked_never_shown, api_endpoint_saved_v1_normalized_key_masked, endpoint_keys_never_logged. `website_commands_test.py` key assertion now checks the key file and that `endpoints.json` has no secret (51/51). |
| Test connection calls `/v1/models` with short timeout and saves reachable / key rejected / unreachable | `scripts/model_sources.py:400`, `scripts/website_service.py:3302` | Fake chat-completions compatible server: endpoint_test_reachable_key_rejected_unreachable, api_endpoint_test_saves_status. |

## 6. Front-door swap and tool support

| Item | File and line | Proof |
| --- | --- | --- |
| Mapping table `app model id -> shipped | local llama-swap id | endpoint + model id`, one resolver used by every chat and coding path, mapping re-read every request, Settings > Models UI per app id | `scripts/model_sources.py:734`, `scripts/model_sources.py:783`, `scripts/website_service.py:3346`, `scripts/website_service.py:3411`, `website/app.js:1208` | resolver_shipped_local_endpoint, resolver_re_reads_map_every_call, resolver_missing_local_and_endpoint_plain, api_map_endpoint_resolves_on_chat_no_restart. |
| Tool flag from capability for own/local models; endpoint one-time dummy tool probe plus manual yes/no; banner where tools would be used; 400 about tools retries once with tools off | `scripts/model_sources.py:460`, `scripts/model_sources.py:862`, `scripts/model_sources.py:896`, `scripts/model_sources.py:904`, `scripts/website_service.py:3360`, `scripts/website_service.py:4514`, `scripts/website_service.py:4574`, `scripts/website_service.py:5230`, `scripts/website_service.py:5307`, `website/app.js:2261` | tool_probe_yes_and_no_on_400_about_tools, tool_flag_capabilities_and_endpoint_manual_probe, service_reads_llama_swap_capability_flag, chat_retries_once_with_tools_off_on_400 (two calls: first with tools, second without; banner and `tools_retry` true), chat_known_no_tools_sends_no_tools_and_banner. |

## 7. Plain-word errors

| Item | File and line | Proof |
| --- | --- | --- |
| Four errors: stack down, model missing, model failed to load, port in use. Each has cause, next step and raw text in Details (closed foldout). | `scripts/model_sources.py:112`, `scripts/website_service.py:3385`, `scripts/website_service.py:3403`, `website/app.js:2254` | four_plain_errors_cause_next_step_details, chat_stack_down_plain_error_with_details (503, next step, details with raw text), chat_model_missing_plain_error_with_details, page_markers_details_foldout_and_tool_banner. |

## Tests and docs

- New test: `scripts/model_sources_test.py` (50 checks, fake chat-completions compatible server with models list / SSE stream / tool call / 400 error, fake llama-swap with `/health`, `/running`, `/v1/models` capabilities and `/api/models/unload`, fake tool service, real in-process website service on temp dirs). No test skipped. Log: `logs/pass131a-model-sources-test.txt` and `.json`.
- `scripts/finetune_bench_test.py` expectation updated for the new llama-swap argv (`-config-dir` + `-watch-config`); `scripts/website_commands_test.py` key assertion updated for the key file.
- Vault: new `vault/60 Website/Models and Endpoints.md`; updated `vault/60 Website/Settings.md` and `vault/20 Server and engine/Server and Ports.md`. README stays inside 70-80 lines (74 lines, model sources bullet at `README.md:13`).
- Old doc truth kept: `GamePlan/13-fix-pass4-a-code-tests.md` line reference for `health_payload_ok` moved from 432 to 439 after the new class was added above it; `doc_truth_checks.py` and `phase2_vault_check.py` pass.
- Suites this pass: `model_sources_test.py` 50/50; `website_commands_test.py` 51/51; `website_settings_test.py` 25/25; `website_settings_v2_test.py` 35/35; `walkthrough_fixes_test.py` 18/18; `coding_workspace_test.py` 128/128; `do_not_touch_test.py` 327/327; `computer_use_extras_test.py` 18/18; `notices_test.py` 16/16; `freedive_test.py` 14/14; `public_bench_controls_test.py` 10/10; `public_suites_test.py` 9/9; `no_hardcoded_pc_test.py` 4/4; `website_theme_test.py` 38/38; `website_agents_test.py` 22/22; `website_concurrency_test.py` 16/16; `website_data_check_test.py` 6/6; `website_limits_test.py` 14/14; `website_usage_test.py` 28/28; `website_reasoning_test.py` 13/13; `coding_chat_test.py` 112/112; `freedive_runtime_test.py` 8/8; `phase9_stop_ownership_test.py` PASS; `phase2_vault_check.py` PASS. Environment-only failures (live tool service on 8084 not running in this test session): `finetune_bench_test.py` stopped at `sa73` with 262/263 due to `memory service is not running at http://127.0.0.1:8084`; `browser_service_test.py`, `coding_mission_test.py`, `website_mcp_test.py`, `website_skills_test.py` fail the checks that call that live service; `website_history_test.py` fails 3 date-bucket checks because the test runs after local midnight (`ago(1, 60)` becomes two days ago). None of these touch model sources.

## Left for pass 131b

- A-D modes (the auto modes and their picker), mid-reply model switch, and Chat Stop.
