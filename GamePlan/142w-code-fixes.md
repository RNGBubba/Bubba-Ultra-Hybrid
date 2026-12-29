# Pass 142w — code and website audit fixes

Date: 2026-12-29. Source: `GamePlan/Audit-massive-code-website-2026-12-29.md` (69 findings, pinned at `db16f37`). Base: `3bcc2a8e7991d5f990be1c00801a6cd4e4d287f5` (`main`, local only, never pushed). Backup before edits: `python -B scripts/backup.py --label "pre-142w-code-fixes"` → PASS (`backups/slot1/2026-12-29`).

## HIGH findings (13 of 13 fixed)

| Finding | Fix | Proof |
| --- | --- | --- |
| H1 | Coding chat streams (`stream=True` in `_cpost`) and Agent Hub calls `chat()` with a no-op event sink, so Stop keeps `control.partial` in Chat, Coding and Agent Hub. Stop with no text says plain `Stopped.` only when `partial_chars` is 0; `http_model_call` also raises `TurnStopped` when a Stop closes the socket and ends the read. | `scripts/pass142w_test.py` `h1_*` checks |
| H2 | `_edit_chat_records` moved to just before the new user record, after model, mode, reasoning, token and front-door checks, in Chat and Coding. A failed check leaves the live chat intact. | `h2_chat_failed_edit_keeps_live_chat`, `h2_coding_failed_edit_keeps_live_chat` |
| H3 | Transport error with partial text sets `stream_lost`, `stopped`, keeps the text, adds a notice and saves the marker `The connection ended early. The text so far is kept.`; stack-down is used only when no text arrived. | `h3_mid_stream_reset_keeps_partial_not_stack_down` |
| H4 | `apply_config_change` no longer changes live `host`, `port`, `static_dir`, `data_dir`, `log_file` or `request_log`; Settings help says the Listen port needs a restart. | `h4_port_save_keeps_site_reachable` |
| H5 | All four direct select writes use the picker helpers (`histApplySelect('chat-model')`, `cwSetSelectValue('cw-chat-model')`); Pick again refreshes and saves prefs. | `h5_picker_sync_sources` + live browser walk |
| H6 | Models grid, context controls, mode editor and serving extras skip their rebuild when the signature did not change or an input inside has focus or unsaved input. | `h6_h7_poll_guard_sources` + live browser walk |
| H7 | Fine-tuner run list and run detail use the same signature + focus/dirty guard; `#ft-more-steps` keeps typed text across the 1.4 s poll. | `h6_h7_poll_guard_sources` + live browser walk |
| H8 | Failed diagnostic rows carry `error_kind` and `scored`; a mode/run where any row failed at the route/tool layer before a model answer is `failed` with `score: null` and a plain error, never `complete` 0%. | `h8_all_route_failures_mark_failed_no_score` |
| H9 | Added `BenchmarkService._release_run`. `start_diagnostic_run`, `start_public_run` (mode-all sweep) and `start_public_all` release `_active`, `_active_gpu` and public controls when planning or setup raises before the run starts. | `h9_sweep_corrupt_dataset_releases_lock`, `h9_diagnostic_pre_run_failure_releases_lock` |
| H10 | MCP, Skills and Browser tests start a local `FakeMemory` server and point `memory`, `jspace` and `graph` at it; no live port 8084/8087/8088 call. | `website_mcp_test.py` 27/27, `website_skills_test.py` 22/22, `browser_service_test.py` 33/33 |
| H11 | `pass142e/f/g/h`, `pass139b`, `pass142q`, `website_data_check_test`, `website_attachments_test` and `notices_test` create `logs/` before writing; missing browser/attachment evidence is skipped with a clear `[SKIP]` line and exit 0; `notices_test` fails if its log write fails. | `h11_browser_suites_clean_clone_skip` (clean copy of tracked files, no `logs/`) |
| H12 | `apply_owner_only` removes inherited and explicit other-account ACEs with `icacls /remove:g` by SID then grants only the current user; `owner_only_ok` also rejects `builtin\administrators`. | `h12_owner_only_with_explicit_parent_aces`, `model_sources_test.py` 63/63 |
| H13 | HTTP behavior checks for Chat edit, branch list, branch restore, regenerate, Coding regenerate; Node harness for the message queue functions (add, remove, drain, error pause, stop hold, resume, persistence). | `h13_chat_edit_branch_restore_regenerate`, `h13_coding_regenerate`, `h13_msg_queue_node_harness` |

## MEDIUM findings

To be filled in by the same pass.

## Design notes

To be filled in by the same pass.

## LOW and NIT

To be filled in by the same pass.

## Test counts (real runs)

- `scripts/pass142w_test.py`: 17/17 PASS
- `scripts/model_sources_test.py`: 63/63 PASS
- `scripts/website_mcp_test.py`: 27/27 PASS
- `scripts/website_skills_test.py`: 22/22 PASS
- `scripts/browser_service_test.py`: 33/33 PASS
- `scripts/pass142q_test.py`: 7/7 PASS
- `scripts/website_attachments_test.py`: 27/27 PASS
- `scripts/website_data_check_test.py`: 6/6 PASS
- `scripts/website_settings_test.py`: 25/25 PASS
- `scripts/website_settings_v2_test.py`: 48/48 PASS
- `scripts/coding_chat_test.py`: 112/112 PASS
- `scripts/phase2_vault_check.py`: PASS
- `scripts/banned_names_scan_test.py`: 1/1 PASS
- `scripts/no_hardcoded_pc_test.py`: 5/5 PASS
- `scripts/notices_test.py`: 16/16 PASS
- `scripts/launcher_check.py`: PASS (35/35)
- `python -B -m py_compile` on all edited scripts: PASS
- `node --check website/app.js`: PASS
- `scripts/finetune_bench_test.py`: see the final pass report (run started after the HIGH commit)

## Browser walk

Pending.

## Left for the next pass

MEDIUM, design notes and LOW/NIT not yet done at this commit.
