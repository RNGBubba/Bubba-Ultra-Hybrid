# Audit 131 recheck: pass 131c self-review

Reviewed against `GamePlan/Audit-131-model-system.md` (audit of commit `9794fa2`). Base for this pass: `0df4e4cb8397ee1fc3705f0e39dcc998e7a4f489`. Scope asked: all 3 blockers and all 12 majors. Each line below gives a file:line proof from the working tree and the proving test. "Old-code failure" means the new test asserts behaviour the old code did not have; the old code was not run again (no old build was kept).

## Blockers

- **B1 CLOSED.** Cancel token passed into every runner: `http_model_call` at `scripts/website_service.py:638`, coding file tools at `scripts/coding_workspace.py:2237`, chunked write check in `_atomic_write_text` at `scripts/coding_workspace.py:1043`, FreeDive `dispatch` at `scripts/freedive_bridge.py:716`, browser `run_tool` at `scripts/browser_service.py:1260`, tool-server calls at `scripts/website_service.py:3399`; chat tool calls pass the token around `scripts/website_service.py:5298`; stop waits for the turn at `scripts/website_service.py:2954`; page aborts on `ended` in `website/app.js` (`stopChatTurn`). Proof: `scripts/stop_tool_cancel_test.py` 4/4. Old-code failure: the mid-write test would see the full new file because the old write never checked cancel between chunks; the end-to-end stop test would keep the tool result and make a second model call.
- **B2 CLOSED.** `apply_owner_only` at `scripts/model_sources.py:51` (icacls ACL on Windows, mode 0600 on POSIX, errors raise), `owner_only_ok` at `scripts/model_sources.py:79`, and `atomic_write` at `scripts/model_sources.py:108` (temp file locked before secret write, verified before and after swap). Proof: `scripts/model_sources_test.py` checks `endpoint_key_real_owner_only_on_windows_or_posix` and `owner_only_write_never_swallows_acl_error`; no skip. Old-code failure: Windows key file had inherited ACL, so `owner_only_ok` would be false.
- **B3 CLOSED.** `check_yaml_text` at `scripts/model_sources.py:299`, `yaml_quote` at `scripts/model_sources.py:307`, `cmd_arg` at `scripts/model_sources.py:336`, `fragment_text` at `scripts/model_sources.py:341`, `add_local` at `scripts/model_sources.py:735`. Proof: `scripts/model_sources_test.py` hostile-name parse and injection check, escaping check, backslash path check and newline/null rejection check. Old-code failure: the hostile name emitted an unescaped quote and raw newline, breaking parsing and adding a `cmd:` line.

## Majors

- **M1 CLOSED.** `ctl.handoff = True` at `scripts/website_service.py:3049`; chat skips the stopped assistant record when `handoff` is set at `scripts/website_service.py:5543`; one saved partial on switch failure. Proof: `scripts/modes_test.py` `mid_reply_switch_history_no_duplicate_partial`.
- **M2 CLOSED.** Validation first at `scripts/website_service.py:3018`; stop only after validation and unload at `scripts/website_service.py:3047`. Proof: `scripts/modes_test.py` `stale_switch_validated_before_stopping_reply`.
- **M3 CLOSED.** Only HTTP 200 from unload is accepted at `scripts/website_service.py:3038`; otherwise 409 with `unload_failed` and no load. Proof: `scripts/modes_test.py` `switch_unload_failure_keeps_reply_and_does_not_load`.
- **M4 CLOSED.** `badge_text` at `scripts/modes.py:295` uses `answered_model` and the "mode rules were not used" line; `_finalize_mode_info` at `scripts/website_service.py:2874`; `resolve_mode_choice` at `scripts/website_service.py:2849` marks `applied`. Proof: `scripts/modes_test.py` `mode_badge_names_answered_model_mapped_endpoint`, `hand_picked_model_not_overridden`, `service_fallback_line_plain`.
- **M5 CLOSED.** Sticky hand pick ignored on Auto at `scripts/modes.py:233`; `manual` false at `scripts/modes.py:282`. Proof: `scripts/modes_test.py` `auto_clears_hand_pick` and `hand_pick_stays_when_mode_picked`.
- **M6 CLOSED.** Chat self check at `scripts/website_service.py:5413`, chat sequential sub-agent at `scripts/website_service.py:5453`; coding self check at `scripts/website_service.py:6410`, coding sub-agent at `scripts/website_service.py:6448`; one retry on failed or empty check. Proof: `scripts/modes_test.py` `mode_c_self_check_single_call`, `mode_d_sequential_subagent_call`, `mode_d_self_check_retry_once_then_subagent`.
- **M7 CLOSED.** `_plain_model_failed` at `scripts/website_service.py:2886`; front-door port-in-use plain error with `error_kind` at `scripts/website_service.py:1098`. Proof: `scripts/modes_test.py` `chat_model_failed_plain_error_with_details`; `scripts/model_sources_test.py` `front_door_port_in_use_plain_error_with_details`.
- **M8 CLOSED.** Non-SSE buffered response handling at `scripts/website_service.py:638` and `scripts/website_service.py:669`. Proof: `scripts/model_sources_test.py` `endpoint_200_json_when_stream_requested_not_empty`.
- **M9 CLOSED.** `running_models` at `scripts/model_sources.py:688`; `confirmed` gate and `ReloadUnsafe` at `scripts/model_sources.py:808`; `ReloadUnsafe` class at `scripts/model_sources.py:616`; route fail-safe at `scripts/website_service.py:3779`. Proof: `scripts/model_sources_test.py` `reload_running_401_timeout_shape_fail_safe`, `api_local_add_reload_unsafe_fails_safe_plain`.
- **M10 CLOSED.** Shard sum at `scripts/gguf_reader.py:229` and `scripts/gguf_reader.py:238`. Proof: `scripts/model_sources_test.py` `gguf_split_total_size_sums_all_shards`.
- **M11 CLOSED.** Same-folder pairing at `scripts/gguf_reader.py:414`; vision-architecture projector skipped and listed at `scripts/gguf_reader.py:443`. Proof: `scripts/model_sources_test.py` `folder_scan_mmproj_same_folder_only_and_clip_skipped`.
- **M12 CLOSED.** `_mode_available_models` at `scripts/website_service.py:2838`; `_mode_load_fallback` at `scripts/website_service.py:2895`; chat fallback retry at `scripts/website_service.py:5182`; coding fallback retry at `scripts/website_service.py:6099`; lower-first fallback at `scripts/modes.py:255`; `fallback_from` at `scripts/modes.py:321`; `apply_mode_fallback` at `scripts/modes.py:336`. Proof: `scripts/modes_test.py` `mode_mapping_removed_falls_back_lower`, `mode_load_failure_falls_back_lower_and_retries`.

## Audit test items and docs

- **T1** fixed: `boundary_messages_exact` in `scripts/modes_test.py` now asserts exact scores, signals and boundary classes (no `or` tautology).
- **T3** extended: the four plain errors are now also exercised through routes (`front_door_port_in_use_plain_error_with_details`, `chat_model_failed_plain_error_with_details`).
- **T4** fixed: owner-only is asserted on this OS with no Windows skip; an ACL failure is also shown to raise.
- **T5** extended: switch history duplicate (M1), unload failure (M3), stale switch (M2), Stop mid-tool (B1).
- **T6** extended: hostile YAML inputs (B3), endpoint stream-ignored JSON (M8), `/running` 401/timeout/wrong shape (M9), split total size (M10), cross-folder projector and clip skip (M11).
- **T7** fixed: the old `hand_pick_kept_never_overridden` test was replaced by `hand_pick_stays_when_mode_picked` plus `auto_clears_hand_pick` (M5).
- **T8** extended: unload failure and load failure paths are exercised (M3, M12).
- **D1/D2** updated in `vault/60 Website/Models and Endpoints.md` and `vault/60 Website/Bubba Modes and Stop.md`; stale line references in `GamePlan/98-coding-workspace.md`, `GamePlan/131b-modes-and-stop.md` and `GamePlan/132a-theme-engine.md` were corrected to current lines. **D3** (`GamePlan/131a-model-sources.md`) was not rewritten in this pass; it is outside the blocker/major scope.

## Not done in this pass (out of scope)

- Minors m1-m12 from the audit were not all addressed; m11 (sticky Auto reason) is partly affected by the M5 change but no dedicated fix or test was added. m6 (coding Stop partial) was not changed.
- No real model was loaded, no GPU work, no browser screenshots, and `scripts/phase5_memory_tests.py` was not run.
- `finetune_bench_test.py` result is recorded in the pass report and commit message after it finishes.

## Recheck verdict

All 3 blockers and all 12 majors are CLOSED with a proving test in the working tree. No blocker or major remains OPEN.
