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
| H6 | Models grid, context controls, mode editor and serving extras skip their rebuild when the signature did not change or an input inside has focus or unsaved input. The grid rebuild guard now skips whenever an editor inside has focus or is dirty, even if the signature changed; the signature updates only after a rebuild, and a successful Save limit / Use default clears the dirty flag. | `h6_h7_poll_guard_sources` + live browser walk (`h6_models_context_input_survives_poll`) |
| H7 | Fine-tuner run list and run detail use the same signature + focus/dirty guard; `#ft-more-steps` keeps typed text across the 1.4 s poll. | `h6_h7_poll_guard_sources` (not live-walked: needs a run detail card; no model/GPU) |
| H8 | Failed diagnostic rows carry `error_kind` and `scored`; a mode/run where any row failed at the route/tool layer before a model answer is `failed` with `score: null` and a plain error, never `complete` 0%. | `h8_all_route_failures_mark_failed_no_score` |
| H9 | Added `BenchmarkService._release_run`. `start_diagnostic_run`, `start_public_run` (mode-all sweep) and `start_public_all` release `_active`, `_active_gpu` and public controls when planning or setup raises before the run starts. | `h9_sweep_corrupt_dataset_releases_lock`, `h9_diagnostic_pre_run_failure_releases_lock` |
| H10 | MCP, Skills and Browser tests start a local `FakeMemory` server and point `memory`, `jspace` and `graph` at it; no live port 8084/8087/8088 call. | `website_mcp_test.py` 27/27, `website_skills_test.py` 22/22, `browser_service_test.py` 33/33 |
| H11 | `pass142e/f/g/h`, `pass139b`, `pass142q`, `website_data_check_test`, `website_attachments_test` and `notices_test` create `logs/` before writing; missing browser/attachment evidence is skipped with a clear `[SKIP]` line and exit 0; `notices_test` fails if its log write fails. | `h11_browser_suites_clean_clone_skip` (clean copy of tracked files, no `logs/`) |
| H12 | `apply_owner_only` removes inherited and explicit other-account ACEs with `icacls /remove:g` by SID then grants only the current user; `owner_only_ok` also rejects `builtin\administrators`. | `h12_owner_only_with_explicit_parent_aces`, `model_sources_test.py` 63/63 |
| H13 | HTTP behavior checks for Chat edit, branch list, branch restore, regenerate, Coding regenerate; Node harness for the message queue functions (add, remove, drain, error pause, stop hold, resume, persistence). | `h13_chat_edit_branch_restore_regenerate`, `h13_coding_regenerate`, `h13_msg_queue_node_harness` |

## MEDIUM findings (20 of 27 fixed)

| Finding | Status | Fix / reason | Proof |
| --- | --- | --- | --- |
| M1 | Fixed | Bounded HTTP JSON reads: `HTTP_JSON_MAX_BYTES = 8*1024*1024` in `scripts/website_service.py` `_http_json_call` and `scripts/model_sources.py` `_default_http`; `MAX_MCP_MESSAGE_BYTES` cap for MCP stdio and HTTP replies in `scripts/mcp_client.py`. An oversized stdio frame now ends the transport (raise, no clamp-and-read-on). | `m1_response_size_caps` (includes a fake oversized stdio frame); `model_sources_test.py` 63/63 |
| M2 | Fixed | Backup rotation moves the stage into a sibling temp name in the slot, moves the old slot aside before install, renames into place, and restores the old slot on failure instead of deleting it first (`scripts/backup.py`). | `m2_backup_rotation_failure_restores_old_slot` |
| M3 | Fixed | `http_model_call` tracks `[DONE]`/`finish_reason`; a stream that ends without either returns `stream_incomplete`; Chat/Coding mark it stopped/stream lost even when the content is empty, keep any text and add a notice. `finish_reason: "length"` now adds a plain cut-off notice and is recorded. | `m3_incomplete_stream_saved_stopped` (text and empty cases), `m3_finish_reason_length_surfaced` |
| M4 | Fixed | Coding chat `enable_thinking` comes from the chosen Reasoning tier for main, self-check, review and sub-agent calls; `auto`/none leaves it false, matching Chat (`scripts/website_service.py`). | `m4_coding_enable_thinking_follows_tier` (auto asserted false); `coding_chat_test.py` 112/112 |
| M5 | Not fixed | Server-side memory/J-Space/graph tool calls cannot be cancelled safely mid-transaction; Stop still drops the result. Left as a design decision for a later pass. | — |
| M6 | Fixed | Chat service-tool non-ok replies now emit an error event, add a notice and set `ok` false; `website/app.js` labels failed tool rows with the plain error instead of "ok". | `m6_chat_failed_service_tool_notice_and_label` |
| M7 | Fixed | Coding `search_content`, `_search_with_python`, `_search_with_rg` and `_tool_search_files` accept the cancel event and stop with a stopped tool result instead of scanning to the end. | `coding_workspace_test.py` `tool_search_files_honors_cancel` (129/129) |
| M8 | Not fixed | `state.activeTab` refresh/poll ownership needs a Settings subsection model; the two polls still run on Settings pages without the dead refresh being used. Left for the next pass. | — |
| M9 | Fixed | Global Escape handles the Add Model popup first, then a busy Chat or Coding reply (`#cw-chat-stop` click via `CW.chatBusy`); Coding tooltip is true now. | `m9_m11_m12_m13_ui_guards` + live browser walk (`m9_escape_closes_popup_first_then_stops_chat`) |
| M10 | Fixed in HIGH pass | Coding and Agent stop timers capture the turn id/controller guard added with streaming in the HIGH commit; a later turn is not aborted by an old timer. | `h1_*` checks, `m9_m11_m12_m13_ui_guards` |
| M11 | Fixed | Add Model popup saves its opener, traps Tab, closes on Escape without triggering the global chat stop, and returns focus to the opener. | `m9_m11_m12_m13_ui_guards` + live browser walk (`m11_popup_trap_escape_focus_return`) |
| M12 | Fixed | Agent-run poll returns early when the page is hidden or the site is closing/closed, shows load errors in plain text, resets that note on the next good poll, and skips rebuilding the list when its signature is unchanged (keeps Stop buttons). | `m9_m11_m12_m13_ui_guards` (source guard; not live-walked) |
| M13 | Fixed | The Home link is the `overview` tab (`role=tab`, `aria-controls`, `aria-selected`, `tabindex`, `aria-labelledby`); app.js resolves `overview` to `#home-link` and includes it in tab arrow order. | `m9_m11_m12_m13_ui_guards` + live browser walk (`m13_home_tab_arrow_focus_overview`) |
| M14 | Fixed | `scripts/pass142e_test.py` precedence bug fixed; the suite passes with the corrected condition. | `pass142e_test.py` 24/24 |
| M15 | Fixed in H11 | Missing `logs/` handling and `notices_test` log-write failure behavior are covered by the H11 changes; browser suites skip cleanly in a clean clone and `notices_test` fails if its log write fails. | `pass142w_test.py` H11 clean-clone check; `notices_test.py` 16/16 |
| M16 | Fixed | `website_data_check_test.py` and `website_mcp_test.py` allow an empty clean install where the user copy is missing; `website_mcp_test.py` creates `LOGS`; H11 clean-clone check runs both with exit 0. | `pass142w_test.py` 30/30 (clean clone); data check 6/6; MCP 27/27 |
| M17 | Not fixed | `phase9_config_validate_test.py` still needs real model files on this PC to validate model config; making placeholder model files would not test real header config. Left for the next pass. | — |
| M18 | Not fixed | Node is still an undocumented test prerequisite; a clear skip/check message needs its own pass. | — |
| M19 | Fixed | `no_hardcoded_pc_test.py` `Results.check` accepts `skipped=True`; skipped checks are excluded from passed/total, print `[SKIP]` and are recorded as skipped in JSON. | `m19_skip_not_counted_as_pass`; `no_hardcoded_pc_test.py` 5/5 |
| M20 | Not fixed | Documented counts are still checked against `scripts/doc_truth_checks.py` constants updated from real test runs; deriving totals from live test output needs a release-gate design. | — |
| M21 | Not fixed | General browser QA is not yet run by the test suite; this pass added `scripts/qa_142w_browser.py` and ran it live for the affected screens (7/7). | `qa_142w_browser.py` 7/7 |
| M22 | Fixed | `website_settings_test.py` monkeypatches `wset._local_port_open` and tests both free and busy 8080 states against a fake local server, with no live 8080 dependency. | `website_settings_test.py` 27/27; `website_settings_v2_test.py` 48/48 |
| M23 | Not fixed | Memory recall quality and J-Space functional flow still have no deterministic temp-DB test; left for the next pass. | — |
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

## LOW and NIT (not fixed in this pass)

All 25 LOW findings and 4 NIT findings are left for the next pass; no code was changed for them in this pass. The report keeps the reason short: they are independent small items (timeout threads, HTTP 200 on failed POSTs, query strings in request logs, endpoint body cap, paged reads, agent/memory and UI polish) and the pass stops after HIGH, MEDIUM, design notes and the browser walk. M5, M8, M17, M18, M20, M21 and M23 are also left with the reasons in the table above.

## Test counts (real runs)

- `scripts/pass142w_test.py`: 30/30 PASS (includes H11 clean-clone runs)
- `scripts/qa_142w_browser.py`: 7/7 PASS (live headless browser walk on a temp site and fake upstream; screenshots in `logs/qa/pass142w/`, JSON `logs/pass142w-browser.json`)
- `scripts/finetune_bench_test.py`: 438/438 PASS (rerun after the review fixes finished 2026-12-29 17:20; `logs/finetune-bench-test.txt` and `.json`)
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
- `scripts/coding_workspace_test.py`: 129/129 PASS
- `scripts/coding_chat_test.py`: 112/112 PASS
- `scripts/website_reasoning_test.py`: 13/13 PASS
- `scripts/stop_tool_cancel_test.py`: 6/6 PASS
- `scripts/pass142v_test.py`: 49/49 PASS
- `scripts/phase9_config_validate_test.py`: PASS
- `scripts/public_bench_controls_test.py`: 10/10 PASS
- `scripts/phase9_stop_ownership_test.py`: PASS
- `scripts/phase9_service_guard_test.py`: PASS (rerun after the vault line-ending fix)
- `scripts/phase2_vault_check.py`: PASS
- `scripts/banned_names_scan_test.py`: 1/1 PASS
- `scripts/no_hardcoded_pc_test.py`: 5/5 PASS
- `scripts/notices_test.py`: 16/16 PASS
- `scripts/launcher_check.py`: PASS (35/35)
- `python -B -m py_compile` on all edited scripts: PASS
- `node --check website/app.js`: PASS

## Browser walk

Done live with `scripts/qa_142w_browser.py` against a temp-port copy of the website and a fake local model upstream; no real stack, no model load, no GPU work. Result 7/7 PASS: site load, M13 Home tab arrow focus, M11 popup Tab trap/Escape/focus return, M9 Escape closes popup first then stops a busy Chat reply, H5 saved-chat reload keeps the visible picker label equal to the hidden select, H6 Models context input keeps its value and focus across the status poll, and no page errors. Screenshots: `logs/qa/pass142w/chat_loaded.png`, `m13_overview_home_focus.png`, `m11_popup_open.png`, `m11_popup_closed_focus.png`, `h5_after_pick_again.png`, `h6_models_after_poll.png`. H7 Fine-tuner live walk was not done because it needs a real run detail card; its guard is source-checked only. M12 Agent-run poll is source-checked only.

## Left for the next pass

MEDIUM: M5, M8, M17, M18, M20, M21, M23 (see table). LOW: L1-L25. NIT: N1-N4. H7 and M12 live browser walk. No launcher file was renamed or changed for this pass; nothing was pushed.
