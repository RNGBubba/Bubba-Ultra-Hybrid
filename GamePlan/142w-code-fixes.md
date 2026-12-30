# Pass 142w — code and website audit fixes

Date: 2026-12-29. Source: `GamePlan/Audit-massive-code-website-2026-12-29.md` (69 findings, pinned at `db16f37`). Base: `3bcc2a8e7991d5f990be1c00801a6cd4e4d287f5` (`main`, local only, never pushed). Backup before edits: `python -B scripts/backup.py --label "pre-142w-code-fixes"` → PASS (`backups/slot1/2026-12-29`).

## HIGH findings (13 of 13 fixed)

| Finding | Fix | Proof |
| --- | --- | --- |
| H1 | Coding chat streams (`stream=True` in `_cpost`) and Agent Hub calls `chat()` with a no-op event sink, so Stop keeps `control.partial` in Chat, Coding and Agent Hub. Stop with no text says plain `Stopped.` only when `partial_chars` is 0; `http_model_call` also raises `TurnStopped` when a Stop closes the socket and ends the read. | `scripts/pass142w_test.py` `h1_*` checks |
| H2 | `_edit_chat_records` moved to just before the new user record, after model, mode, reasoning, token and front-door checks, in Chat and Coding. A failed check leaves the live chat intact. | `h2_chat_failed_edit_keeps_live_chat`, `h2_coding_failed_edit_keeps_live_chat` |
| H3 | Transport error with partial text sets `stream_lost`, `stopped`, keeps the text, adds a notice and saves the marker `The connection ended early. The text so far is kept.`; stack-down is used only when no text arrived. | `h3_mid_stream_reset_keeps_partial_not_stack_down` |
| H4 | `apply_config_change` no longer changes live `host`, `port`, `static_dir`, `data_dir`, `log_file` or `request_log`; Settings help says the Listen port needs a restart. | `h4_port_save_keeps_site_reachable` |
| H5 | All four direct select writes use the picker helpers (`histApplySelect('chat-model')`, `cwSetSelectValue('cw-chat-model')`); Pick again refreshes and saves prefs. | `h5_picker_sync_sources` + live browser walk (`h5_reload_picker_label_matches_select`) |
| H6 | Models grid, context controls, mode editor and serving extras skip their rebuild when the signature did not change or an input inside has focus or unsaved input. The grid rebuild guard now skips whenever an editor inside has focus or is dirty, even if the signature changed; the signature updates only after a rebuild, and a successful Save limit / Use default clears the dirty flag. | `h6_h7_poll_guard_sources` + live browser walks (`h6_models_context_input_survives_poll`, `h6_save_limit_clears_dirty`, `h6_use_default_clears_dirty`) |
| H7 | Fine-tuner run list and run detail use the same signature + focus/dirty guard; `#ft-more-steps` keeps typed text across the 1.4 s poll. | `h6_h7_poll_guard_sources` + live browser walk with a seeded paused run (`h7_finetune_run_detail_survives_poll`) |
| H8 | Failed diagnostic rows carry `error_kind` and `scored`; a mode/run where any row failed at the route/tool layer before a model answer is `failed` with `score: null` and a plain error, never `complete` 0%. | `h8_all_route_failures_mark_failed_no_score` |
| H9 | Added `BenchmarkService._release_run`. `start_diagnostic_run`, `start_public_run` (mode-all sweep) and `start_public_all` release `_active`, `_active_gpu` and public controls when planning or setup raises before the run starts. | `h9_sweep_corrupt_dataset_releases_lock`, `h9_diagnostic_pre_run_failure_releases_lock` |
| H10 | MCP, Skills and Browser tests start a local `FakeMemory` server and point `memory`, `jspace` and `graph` at it; no live port 8084/8087/8088 call. | `website_mcp_test.py` 27/27, `website_skills_test.py` 22/22, `browser_service_test.py` 33/33 |
| H11 | `pass142e/f/g/h`, `pass139b`, `pass142q`, `website_data_check_test`, `website_attachments_test` and `notices_test` create `logs/` before writing; missing browser/attachment evidence is skipped with a clear `[SKIP]` line and exit 0; `notices_test` fails if its log write fails. | `h11_browser_suites_clean_clone_skip` (clean copy of tracked files, no `logs/`) |
| H12 | `apply_owner_only` removes inherited and explicit other-account ACEs with `icacls /remove:g` by SID then grants only the current user; `owner_only_ok` also rejects `builtin\administrators`. | `h12_owner_only_with_explicit_parent_aces`, `model_sources_test.py` 63/63 |
| H13 | HTTP behavior checks for Chat edit, branch list, branch restore, regenerate, Coding regenerate; Node harness for the message queue functions (add, remove, drain, error pause, stop hold, resume, persistence). | `h13_chat_edit_branch_restore_regenerate`, `h13_coding_regenerate`, `h13_msg_queue_node_harness` |

## MEDIUM findings (27 of 27 closed; M5 server-side cancel stays a stated limit)

| Finding | Status | Fix / reason | Proof |
| --- | --- | --- | --- |
| M1 | Fixed | Bounded HTTP JSON reads: `HTTP_JSON_MAX_BYTES = 8*1024*1024` in `scripts/website_service.py` `_http_json_call` and `scripts/model_sources.py` `_default_http`; `MAX_MCP_MESSAGE_BYTES` cap for MCP stdio and HTTP replies in `scripts/mcp_client.py`. An oversized stdio frame now ends the transport (raise, no clamp-and-read-on). | `m1_response_size_caps` (includes a fake oversized stdio frame); `model_sources_test.py` 63/63 |
| M2 | Fixed | Backup rotation moves the stage into a sibling temp name in the slot, moves the old slot aside before install, renames into place, and restores the old slot on failure instead of deleting it first (`scripts/backup.py`). | `m2_backup_rotation_failure_restores_old_slot` |
| M3 | Fixed | `http_model_call` tracks `[DONE]`/`finish_reason`; a stream that ends without either returns `stream_incomplete`; Chat/Coding mark it stopped/stream lost even when the content is empty, keep any text and add a notice. `finish_reason: "length"` now adds a plain cut-off notice and is recorded. | `m3_incomplete_stream_saved_stopped` (text and empty cases), `m3_finish_reason_length_surfaced` |
| M4 | Fixed | Coding chat `enable_thinking` comes from the chosen Reasoning tier for main, self-check, review and sub-agent calls; `auto`/none leaves it false, matching Chat (`scripts/website_service.py`). | `m4_coding_enable_thinking_follows_tier` (auto asserted false); `coding_chat_test.py` 112/112 |
| M5 | Fixed (plain notice; server call may finish) | Stop now stops waiting for a memory/J-Space/graph tool call, returns a stopped tool result and adds a plain notice that the service may still finish the request and save its change. The server-side transaction is not killed mid-write; that limit is stated in the UI. | `m5_service_tool_stop_notice` |
| M6 | Fixed | Chat service-tool non-ok replies now emit an error event, add a notice and set `ok` false; `website/app.js` labels failed tool rows with the plain error instead of "ok". | `m6_chat_failed_service_tool_notice_and_label` |
| M7 | Fixed | Coding `search_content`, `_search_with_python`, `_search_with_rg` and `_tool_search_files` accept the cancel event and stop with a stopped tool result instead of scanning to the end. | `coding_workspace_test.py` `tool_search_files_honors_cancel` 133/133 + live browser walk `m7_mid_search_cancel_stops` (real slow Python search stopped mid-flight) |
| M8 | Fixed | `state.settingsPage` now follows the open Settings subsection (link, hash and toggle events), and the benchmark-options poll runs only when `page-benchmarks` is open. | `m8_settings_page_state` + live browser walk `m8_settings_page_source_of_truth` |
| M9 | Fixed | Global Escape handles the Add Model popup first, then a busy Chat or Coding reply (`#cw-chat-stop` click via `CW.chatBusy`); Coding tooltip is true now. | `m9_m11_m12_m13_ui_guards` + live browser walk (`m9_escape_closes_popup_first_then_stops_chat`) |
| M10 | Fixed in HIGH pass | Coding and Agent stop timers capture the turn id/controller guard added with streaming in the HIGH commit; a later turn is not aborted by an old timer. | `h1_*` checks, `m9_m11_m12_m13_ui_guards` |
| M11 | Fixed | Add Model popup saves its opener, traps Tab, closes on Escape without triggering the global chat stop, and returns focus to the opener. | `m9_m11_m12_m13_ui_guards` + live browser walk (`m11_popup_trap_escape_focus_return`) |
| M12 | Fixed | Agent-run poll returns early when the page is hidden or the site is closing/closed, shows load errors in plain text, resets that note on the next good poll, and skips rebuilding the list when its signature is unchanged (keeps Stop buttons). | `m9_m11_m12_m13_ui_guards` + live browser smoke `m12_agent_run_poll` (loads `/api/concurrency` and checks the renderer; poll guard is source-checked) |
| M13 | Fixed | The Home link is the `overview` tab (`role=tab`, `aria-controls`, `aria-selected`, `tabindex`, `aria-labelledby`); app.js resolves `overview` to `#home-link` and includes it in tab arrow order. | `m9_m11_m12_m13_ui_guards` + live browser walk (`m13_home_tab_arrow_focus_overview`) |
| M14 | Fixed | `scripts/pass142e_test.py` precedence bug fixed; the suite passes with the corrected condition. | `pass142e_test.py` 24/24 |
| M15 | Fixed in H11 | Missing `logs/` handling and `notices_test` log-write failure behavior are covered by the H11 changes; browser suites skip cleanly in a clean clone and `notices_test` fails if its log write fails. | `pass142w_test.py` H11 clean-clone check; `notices_test.py` 16/16 |
| M16 | Fixed | `website_data_check_test.py` and `website_mcp_test.py` allow an empty clean install where the user copy is missing; `website_mcp_test.py` creates `LOGS`; H11 clean-clone check runs both with exit 0. | `pass142w_test.py` 33/33 (includes H11 clean-clone check); data check 6/6; MCP 27/27 |
| M17 | Fixed | `phase9_config_validate_test.py` runs a clear `[SKIP]` path with exit 0 when no model files exist (or `PHASE9_SKIP_NO_MODELS=1`), and still validates real model config when the files are present. | `m17_clean_install_skip` |
| M18 | Fixed | Node.js is documented as a test prerequisite in `README.md` and `START.md`. | `m18_node_documented` |
| M19 | Fixed | `no_hardcoded_pc_test.py` `Results.check` accepts `skipped=True`; skipped checks are excluded from passed/total, print `[SKIP]` and are recorded as skipped in JSON. | `m19_skip_not_counted_as_pass`; `no_hardcoded_pc_test.py` 5/5 |
| M20 | Fixed | `scripts/run_test_battery.py` is the real release-gate step: it runs the battery, parses real counts from each script's output or fresh result JSON, fails loudly on any failure, and writes `logs/doc-test-counts.json`. `doc_truth_checks.py` reads that file and falls back to embedded clean-clone constants when it is absent. The counts file stays Git-ignored under `logs/` (runtime output); a clean clone uses the fallback until the gate runs. | `m20_counts_from_release_file`, `m20_gate_writer_real_counts`, `m20_gate_fails_on_failed_test` + full gate run |
| M21 | Fixed | `scripts/qa_142w_browser.py` is part of `scripts/pass142w_test.py` and the release-gate battery; it now walks the affected screens live (13/13). | `qa_142w_browser.py` 13/13; `m21_browser_qa_runs_in_suite` |
| M22 | Fixed | `website_settings_test.py` monkeypatches `wset._local_port_open` and tests both free and busy 8080 states against a fake local server, with no live 8080 dependency. | `website_settings_test.py` 27/27; `website_settings_v2_test.py` 48/48 |
| M23 | Fixed | New temp-DB functional test saves and recalls memory (get, search, reload) and opens, writes, reads, lists and reloads J-Space notes. | `pass142w_memory_jspace_test.py` 14/14 (temp-DB memory save/get/search/reload; real J-Space store open/write/read/list/reload on temp files; traced bounded reads) |
| M24 | Fixed | `finetune_service.resume` snapshots the previous run/progress, persists running before spawn, restores both on spawn failure, appends `resume_failed`, and raises `ValueError("Could not start the trainer worker: ...")`. | `m24_resume_spawn_failure_restores_state` |
| M25 | Fixed | `benchmark_service.compare` returns `both_complete`, `same_tests` and `partial`; row delta and average delta are suppressed unless both runs are complete with the same tests, with a plain note; `website/app.js` run picker filters non-complete runs. | `m25_compare_partial_runs_no_fake_delta` (partial and complete-different-tests); `public_bench_controls_test.py` 10/10 |
| M26 | Fixed | Resume route takes `benchmarks.acquire_service_lock(f"finetune-resume-{run_id}")` and returns 409 when busy. | `m26_resume_route_busy_lock_refused` |
| M27 | Fixed | `_sync_state` repairs progress `running` when `run.json` is not running; completed block failures save `comparison_error`, mark auto-export `failed`, and report `export_status` failed. | `m27_sync_state_repairs_progress_and_records_errors` |

## Design notes (3 of 3 implemented)

| Note | Owner | Proof |
| --- | --- | --- |
| One port map owner | `service_guard.port_map_for_base` / `apply_port_map`; `phase3_slot_config` applies the map through `sg.apply_port_map(sg.DEFAULT_PORT_BASE)` instead of assigning `sg.PORTS` itself. | `design_notes_single_owners`; `phase9_config_validate_test.py` |
| One worker ownership check | `trainer_common.worker_owned_by_run` used by `stop_bubba.py` and `finetune_service._kill_pid` (through `stop_bubba.process_info`), so a PID reused by another process cannot be killed. The run folder must be a whole command-line argument, so a prefix collision (`run` vs `run10`) is refused. | `design_notes_single_owners` (prefix case); `phase9_stop_ownership_test.py` PASS |
| One HF base path rule | `trainer_common.resolve_hf_base` used by `fetch_trainer_bases.py` and `finetune_service._base_folder`. | `design_notes_single_owners`; `finetune_bench_test.py` |

## LOW and NIT (all 25 LOW and 4 NIT addressed)

The leftovers commit fixed L1-L8, L10, L12-L15, L17-L25 and N1-N4; the finish commit fixed L9 (failed turn saves an assistant error record with `error`, `stopped` and `error_record` and re-raises), L11 (paged read tools stream lines with a Stop check every 128 lines instead of `Path.read_bytes`; editor ranged/full reads use the same streaming reader without a Stop handle), and L16 (memory search uses bounded `fetchmany(256)` chunk reads and targeted SQL graph queries; the global lock still covers the whole search call, including bounded reads and graph queries, because the model child processes and unload state are shared). Proof: `scripts/pass142w_leftovers_test.py` 24/24 (source/behavior guards for M17, M18, M20, L7, L25, L15, L1 and the LOW/NIT fixes), `scripts/pass142w_test.py` L9 checks, `scripts/coding_workspace_test.py` 133/133, `scripts/pass142w_memory_jspace_test.py` 14/14. Several LOW/NIT items are covered by source guards plus their existing tests, not each by a new live walk.

## Test counts (real runs, full release gate)

- `scripts/pass142w_test.py`: 33/33 PASS (includes H11 clean-clone runs and the browser QA sub-check)
- `scripts/pass142w_leftovers_test.py`: 24/24 PASS
- `scripts/pass142w_memory_jspace_test.py`: 14/14 PASS
- `scripts/qa_142w_browser.py`: 13/13 PASS (live headless browser walk on a temp site and fake upstream; screenshots in `logs/qa/pass142w/`, JSON `logs/pass142w-browser.json`)
- `scripts/finetune_bench_test.py`: 438/438 PASS (full gate rerun; `logs/finetune-bench-test.txt` and `.json`)
- `scripts/model_sources_test.py`: 63/63 PASS
- `scripts/website_mcp_test.py`: 27/27 PASS
- `scripts/website_skills_test.py`: 22/22 PASS
- `scripts/browser_service_test.py`: 33/33 PASS
- `scripts/pass142q_test.py`: 7/7 PASS
- `scripts/website_attachments_test.py`: 27/27 PASS
- `scripts/website_data_check_test.py`: 6/6 PASS
- `scripts/website_settings_test.py`: 27/27 PASS
- `scripts/website_settings_v2_test.py`: 48/48 PASS
- `scripts/pass142e_test.py`: 24/24 PASS
- `scripts/coding_workspace_test.py`: 133/133 PASS
- `scripts/coding_chat_test.py`: 112/112 PASS
- `scripts/website_reasoning_test.py`: 13/13 PASS
- `scripts/stop_tool_cancel_test.py`: 6/6 PASS
- `scripts/pass142v_test.py`: 49/49 PASS
- `scripts/phase9_config_validate_test.py`: PASS
- `scripts/public_bench_controls_test.py`: 10/10 PASS
- `scripts/phase9_stop_ownership_test.py`: PASS
- `scripts/phase9_service_guard_test.py`: PASS (rerun after the vault line-ending fix)
- `scripts/banned_names_scan_test.py`: 1/1 PASS
- `scripts/no_hardcoded_pc_test.py`: 5/5 PASS
- `scripts/notices_test.py`: 16/16 PASS
- `scripts/doc_truth_checks.py`: PASS (4/4 checks; standalone CLI and called by `phase2_vault_check.py`)
- `scripts/phase2_vault_check.py`: PASS
- `scripts/run_test_battery.py`: PASS (33/33 scripts; writes `logs/doc-test-counts.json`, Git-ignored)
- `scripts/launcher_check.py`: PASS (35/35)
- `python -B -m py_compile` on all edited scripts: PASS
- `node --check website/app.js`: PASS

## Browser walk

Done live with `scripts/qa_142w_browser.py` against a temp-port copy of the website and a fake local model upstream; no real stack, no model load, no GPU work. Result 13/13 PASS. Walks: site load; M13 Home tab arrow focus; M11 popup Tab trap, Escape and focus return; M9 Escape closes the popup first then stops a busy Chat reply; H5 saved-chat reload keeps the visible picker label equal to the hidden select; H6 Models context input keeps focus and text across the 5 s poll; H6 Save limit and Use default clear the dirty flag (the save call is stubbed in the page so real config is untouched); M8 Settings page state drives the benchmark poll; M12 Agent-run smoke checks `/api/concurrency` and the renderer (poll guard is source-checked); H7 seeded paused Fine-tuner run detail keeps the `#ft-more-steps` input, focus and Resume button across the 1.4 s poll; M7 a real slow Python `search_files` starts, Stop is clicked mid-flight, the search exits with cancel set in under 5 s and the saved reply is stopped; no page errors. Screenshots in `logs/qa/pass142w/` include `h6_save_clear_dirty_path.png`, `h7_finetune_run_detail.png` and `m7_after_stop.png`; JSON `logs/pass142w-browser.json`.

## Left for the next pass

No open audit finding from this report. One stated design limit remains: M5 Stop stops waiting for a server-side memory/J-Space/graph tool call but cannot kill a write already in progress on the server; the UI says so in plain words. No launcher file was renamed or changed for this pass; nothing was pushed.
