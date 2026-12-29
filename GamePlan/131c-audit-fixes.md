# Pass 131c: audit fixes for the Bubba model system

Date: 2026-12-28. Base commit: `0df4e4cb8397ee1fc3705f0e39dcc998e7a4f489` (pass 132a). This pass fixes every blocker (B1-B3) and every major (M1-M12) reported in `GamePlan/Audit-131-model-system.md`, adds or extends the proving tests, updates the vault notes, and adds a self-review recheck in `GamePlan/Audit-131c-recheck.md`. Backup before edits: `python -B scripts/backup.py --label "pass 131c audit fixes pre-edit"` gave PASS, slot `backups/slot1/2026-12-28` with 529 files and 23,962,161 bytes; all backups on E: total 247,836,313 bytes (about 247 MB, under 400 GB). No model was loaded, no GPU work ran, and tests use stubs or fakes only.

## Blockers

### B1. Stop did not stop a running tool

- **What was wrong:** the cancel flag was checked only before and after a tool call, so a file write or service call that had already started kept going after Stop or after a mid-reply model switch.
- **What changed:** each turn's `TurnControl` now carries a `cancel` token (thread-safe `threading.Event`) and passes it into every tool runner: model HTTP calls through `http_model_call` (`scripts/website_service.py:753`), coding file tools (`run_file_tool` at `scripts/coding_workspace.py:2237`), FreeDive tools (`dispatch` at `scripts/freedive_bridge.py:716`), browser tools (`run_tool` at `scripts/browser_service.py:1260`), tool-server calls (`_mcp_request` at `scripts/website_service.py:3399`) and service HTTP calls through `http_json` (cancel support at `scripts/website_service.py:512`). File writes check the token before side effects and between 1 MiB chunks and before the final swap (`_atomic_write_text` at `scripts/coding_workspace.py:1043`); a stopped tool returns `{"ok": false, "stopped": true, ...}` (`_stopped_tool_result` at `scripts/coding_workspace.py:237`). Chat and coding loops drop a stopped tool result and break without a follow-up model call (chat tool calls pass the token around `scripts/website_service.py:5298`; coding around `scripts/website_service.py:6238`); `stop_turn` waits up to 5 s for the turn to end and returns `ended` (`scripts/website_service.py:2954`), and the page aborts the stream read at once on `ended` (`website/app.js` `stopChatTurn`).
- **Proving test:** `scripts/stop_tool_cancel_test.py` (4/4 checks). `file_write_stopped_mid_write_leaves_old_file` starts a real `write_file` tool and flips a counting cancel token after the first chunk is written (call 5); it asserts `stopped: true`, the old file text unchanged and no temp file left. `file_write_pre_cancelled_no_side_effect` asserts a pre-set token creates no file. End to end, `stop_waits_for_running_tool_turn_to_end` and `stop_mid_tool_drops_result_and_stops_turn` run a chat turn whose fake memory tool blocks in flight, press `POST /api/chat/stop`, release the tool, and assert the tool started, the turn stopped, the late tool result is dropped (`tool_calls: []`, count 0) and the model was called only once. On old code the mid-write test would fail because the whole write finished before the post-tool check.

### B2. Endpoint key file was not owner-only on Windows

- **What was wrong:** `os.chmod` is a no-op on Windows and its error was swallowed, the POSIX temp file was created with normal permissions before the secret was written, and the doc claimed owner-only. The test skipped the assertion on Windows.
- **What changed:** `apply_owner_only` (`scripts/model_sources.py:51`) sets mode 0600 on POSIX and, on Windows, runs `icacls <file> /inheritance:r /grant:r "<USER>:F"` so only the current user has access; any failure raises and is never swallowed. `owner_only_ok` (`scripts/model_sources.py:84`) checks the real permissions (`icacls` output on Windows, mode bits on POSIX). `atomic_write` (`scripts/model_sources.py:114`) creates the temp file with mode 0600, applies the ACL before the secret text is written, writes it, checks permissions, swaps the file into place and checks again; any error deletes the temp file and raises.
- **Proving test:** `scripts/model_sources_test.py` checks `endpoint_key_owner_only_file_not_in_records`, `endpoint_key_real_owner_only_on_windows_or_posix` (asserts `owner_only_ok` true for the key file and false for the normal records file on this OS, with no skip) and `owner_only_write_never_swallows_acl_error` (a forced ACL failure raises and leaves no file). On old code the Windows branch of the assertion would fail because the key file kept inherited permissions.

### B3. YAML fragment quoting broke or injected lines

- **What was wrong:** a model name with `"` made invalid YAML, a POSIX path with `\` or a newline corrupted the path, and a newline could add lines to `cmd:`.
- **What changed:** `check_yaml_text` (`scripts/model_sources.py:306`) rejects newline, carriage return and null in paths and names; `yaml_quote` (`scripts/model_sources.py:314`) is a real YAML double-quoted scalar emitter that escapes `\`, `"`, `\n`, `\r`, `\t` and control characters; `yaml_name` (`scripts/model_sources.py:338`) collapses names to one line; `cmd_arg` (`scripts/model_sources.py:343`) quotes every command argument and escapes quotes and backslashes; `fragment_text` (`scripts/model_sources.py:348`) uses these for the model id, name, model path, projector path and alias; `add_local` (`scripts/model_sources.py:749`) checks the path, projector path and name before any write.
- **Proving test:** `scripts/model_sources_test.py` `yaml_hostile_name_quotes_backslash_newlines_cmd_injection` adds a model whose name contains quotes, a backslash, newlines and a `cmd:`/`models:` injection attempt, parses the emitted name and key lines back with a YAML double-quoted parser (`json.loads`), and asserts exactly one `cmd:` line and one top-level `models:` line and no injected lines. `yaml_emitter_escapes_quotes_backslash_controls` checks escaping and `yaml_name`. `yaml_fragment_backslash_path_is_escaped_in_cmd` checks a POSIX backslash path in a `cmd:` block. `yaml_rejects_newline_nul_paths_mmproj_and_name` asserts newline model/projector paths and a null name raise `ValueError` and no fragment is written. On old code the hostile name produced unparseable YAML and the injection test would fail.

## Majors

### M1. Mid-reply switch saved the partial reply twice

- **What was wrong:** the stopped old turn saved its partial assistant record and the continuation saved another, so history held two partial copies.
- **What changed:** `switch_chat_model` marks the old turn `ctl.handoff = True` before stopping (`scripts/website_service.py:3049`); chat skips saving the stopped assistant record when `handoff` is set (`scripts/website_service.py:5543`); the stopped partial is saved once via `_save_stopped_partial` on switch failure (`scripts/website_service.py:2984`).
- **Proving test:** `scripts/modes_test.py` `mid_reply_switch_history_no_duplicate_partial` reads the saved history after switch and continuation and asserts exactly one assistant record (the full reply), `stopped: false`, and no stopped record. On old code there were two assistant records.

### M2. Switch stopped the running reply before validating the new model

- **What was wrong:** the old turn was stopped before the new target was checked, so a stale pick killed the answer.
- **What changed:** `switch_chat_model` resolves the new model and mode first (`scripts/website_service.py:3018`) and returns "The new model was not found, so the old model was kept." without touching the running turn; only after validation and unload does it stop the old turn (`scripts/website_service.py:3047`).
- **Proving test:** `scripts/modes_test.py` `stale_switch_validated_before_stopping_reply` streams a reply, posts a switch to a missing model, and asserts 409, the old stream finished all pieces with `stopped: false`, and the missing model was never called.

### M3. Switch ignored the unload result and reported `unloaded=True`

- **What was wrong:** the unload call result was ignored, so the switch went on with two models loaded and reported success.
- **What changed:** `switch_chat_model` counts only HTTP 200 from `/api/models/unload` as success (`scripts/website_service.py:3038`); any other answer returns 409 with `unload_failed: true`, the old model kept, the running reply untouched and no probe/load call.
- **Proving test:** `scripts/modes_test.py` `switch_unload_failure_keeps_reply_and_does_not_load` makes the fake llama-swap unload return HTTP 500 while a reply streams; it asserts 409, `unload_failed: true`, the raw text in Details, no call to the new model, the stream completed with `stopped: false`. The happy path `mid_reply_switch_stops_unloads_loads_new` still asserts `unloaded: true` only with HTTP 200.

### M4. Mode line could name a model that did not answer and showed an unapplied mode

- **What was wrong:** the badge used the mode table's model, not the model that answered, and a hand-picked model still showed the mode line.
- **What changed:** `badge_text` (`scripts/modes.py:329`) builds the line from `answered_model` and, when `applied` is false, writes `Model <name> (<id>) — you picked this model; mode rules were not used`; `_finalize_mode_info` (`scripts/website_service.py:3061`) sets `answered_model`, `applied` and rebuilds the badge after routing; `resolve_mode_choice` (`scripts/website_service.py:3028`) marks `applied` false for a hand-picked model; fallback updates use `apply_mode_fallback` (`scripts/modes.py:372`).
- **Proving test:** `scripts/modes_test.py` `mode_badge_names_answered_model_mapped_endpoint` maps `bubba-9b-long` to endpoint model `remote-z` and asserts the reply model and badge name `remote-z` and not `bubba-9b-long`; `hand_picked_model_not_overridden` asserts `applied: false`, `answered_model: bubba-4b`, the "mode rules were not used" line and no unused mode default; `service_fallback_line_plain` asserts answered model and badge for a fallback.

### M5. Auto could not clear a hand pick

- **What was wrong:** a hand-picked mode pin stayed forever, so choosing Auto did not return to rule-based choice.
- **What changed:** `resolve_mode` (`scripts/modes.py:252`) uses the sticky pin only when it is an automatic pin (`sticky_used`); a hand-picked pin is ignored when the request asks for Auto, `manual` becomes false (`scripts/modes.py:282`), and Auto then picks by message rules; explicit mode picks still stay.
- **Proving test:** `scripts/modes_test.py` `hand_pick_stays_when_mode_picked` (explicit Mode C stays manual) and `auto_clears_hand_pick` (same chat, Mode Auto picks Mode B from a code message, `manual: false`, badge says Mode B). The old `hand_pick_kept_never_overridden` test that codified the bug was replaced.

### M6. Mode D sub-agent was missing and retry only covered HTTP checks

- **What was wrong:** Mode D was described as one self check plus one retry and one sequential sub-agent, but no sub-agent ran and an empty check answer was accepted.
- **What changed:** chat and coding run one self check (`scripts/website_service.py:5413` chat, `scripts/website_service.py:6410` coding); Mode D retries the check once when it fails (non-200 or exception) or returns empty text, then makes one sequential sub-agent call (`scripts/website_service.py:5453` chat, `scripts/website_service.py:6448` coding). Both reply and saved data include `self_check` and `subagent`; all calls are sequential and respect the cancel token.
- **Proving test:** `scripts/modes_test.py` `mode_c_self_check_single_call` (2 calls), `mode_d_sequential_subagent_call` (3 calls: main, self check with "Self check", sub-agent with "Sequential sub-agent"; `self_check.ran`, `subagent.ran` and `used` true), `mode_d_self_check_retry_once_then_subagent` (call 2 fails HTTP 500; 4 calls total, `self_check.attempt: 2`, `retry: true`, sub-agent ran).

### M7. Two plain-word errors were never raised; model load failure was not the plain error

- **What was wrong:** `stack_down` and `model_missing` were wired, but `model_failed` and `port_in_use` were never raised by a route.
- **What changed:** `_plain_model_failed` (`scripts/website_service.py:3073`) raises the plain `model_failed` error with raw server text in Details for any non-200 model answer in Chat and Coding (for example `scripts/website_service.py:5216`); the front door port-in-use return builds `plain_error("port_in_use", ...)` and adds `error_kind: port_in_use`, `next_step` and `details` while keeping the existing text (`scripts/website_service.py:1091`).
- **Proving test:** `scripts/model_sources_test.py` `front_door_port_in_use_plain_error_with_details` binds a local port, starts the front door and asserts 409, `error_kind: port_in_use`, plain text, `next_step` and raw details; `scripts/modes_test.py` `chat_model_failed_plain_error_with_details` makes the fake model answer 503 and asserts 502, `error_kind: model_failed`, plain "failed to load" text, `next_step` and raw details. The four-name helper test is kept.

### M8. Endpoint that ignores `stream: true` gave an empty reply

- **What was wrong:** a 200 plain JSON answer to a stream request was read as SSE lines, which produced an empty message; the first fix then broke non-stream JSON replies.
- **What changed:** `http_model_call` (`scripts/website_service.py:753`) treats any non-SSE response (200 or error) as a buffered body (`scripts/website_service.py:669`): SSE text that starts with `data:` is still read as a stream, and any other body is parsed as JSON and returned as the full answer.
- **Proving test:** `scripts/model_sources_test.py` `endpoint_200_json_when_stream_requested_not_empty` makes the fake endpoint answer 200 JSON even when `stream: true`, then checks both `http_model_call(..., stream=True)` and a real `/api/chat` reply contain the endpoint text. `website_commands_test.py` and `modes_test.py` non-stream chat checks also pass with JSON replies.

### M9. Reload safety failed open when `/running` errored, was slow or had an odd shape

- **What was wrong:** `/running` errors, timeouts or unexpected shapes were read as "nothing running", so a model could be reloaded out from under a running answer.
- **What changed:** `running_models` (`scripts/model_sources.py:702`) returns `confirmed: true` only for HTTP 200 with a `running` list; 401, timeout and odd shapes give `confirmed: false`; `add_local` raises `ReloadUnsafe` when not confirmed and writes nothing (`scripts/model_sources.py:808`); the site route catches it (`scripts/website_service.py:3779`) and returns 503 with a plain message, `check_failed: true` and `error_kind: stack_down`.
- **Proving test:** `scripts/model_sources_test.py` `reload_running_401_timeout_shape_fail_safe` stubs `/running` with 401, timeout and a wrong shape, asserts `confirmed: false`, `online: false`, `ReloadUnsafe` raised and no fragment written; `api_local_add_reload_unsafe_fails_safe_plain` checks the HTTP 503 fail-safe route.

### M10. Split GGUF fit estimate counted only the first shard

- **What was wrong:** `size_bytes` came from shard one only, so the fit pill underestimated a split model.
- **What changed:** `read_header` sums every shard file into `size_bytes` and records `shards` (`scripts/gguf_reader.py:229`, `scripts/gguf_reader.py:238`); the scan preview and `add_local` fit estimate use that total.
- **Proving test:** `scripts/model_sources_test.py` `gguf_split_total_size_sums_all_shards` pads three synthetic shards (1000, 2000 and 3000 extra bytes after the first shard), reads the first shard and asserts `size_bytes` equals the sum of all three files, `shards: 3`, and `size_gb` matches the rounded total.

### M11. Folder scan paired an unrelated projector across folders and kept vision-architecture files as chat models

- **What was wrong:** a projector in another folder could pair with a model, and a `clip`/`mtmd` GGUF without "mmproj" in the name was listed as a chat model.
- **What changed:** `scan_folder` pairs a projector only when it is in the same folder as the model (`pick_mmproj` at `scripts/gguf_reader.py:414`) and skips files whose header architecture is `clip`/`mtmd` (or whose name is an mmproj) as chat models, listing them in `skipped_mmproj` (`scripts/gguf_reader.py:443`).
- **Proving test:** `scripts/model_sources_test.py` `folder_scan_mmproj_same_folder_only_and_clip_skipped` builds three folders: a model with its same-folder projector, a model whose projector sits in another folder, and a `clip` projector named `projector.gguf`; it asserts the same-folder pair is set, the other model has `mmproj: null` and `vision: false`, and `projector.gguf` is skipped and not listed as a chat model.

### M12. Mode fallback ignored mappings and real load results

- **What was wrong:** the mode fallback chain only looked at the raw `chat_models` config list, so a mapping to a removed local model was still treated as available and a failed mode load did not fall to a lower mode.
- **What changed:** `_mode_available_models` (`scripts/website_service.py:3017`) keeps only ids whose mapping resolves through `_resolve_model_choice`; `fallback_from` (`scripts/modes.py:357`) and `apply_mode_fallback` (`scripts/modes.py:372`) return the next lower mode; `_mode_load_fallback` (`scripts/website_service.py:3082`) switches to that lower mode on a 5xx in round 1 and retries once in Chat (`scripts/website_service.py:5182`) and Coding (`scripts/website_service.py:6099`); `resolve_mode` now tries lower modes first and only then higher modes (`scripts/modes.py:255`). A local mapped model id is also used as the payload model for explicit picks.
- **Proving test:** `scripts/modes_test.py` `mode_mapping_removed_falls_back_lower` maps `bubba-9b` to a gone local model and asserts Mode B falls to Mode A with the plain line and only `bubba-4b` called; `mode_load_failure_falls_back_lower_and_retries` makes `bubba-9b` return 503 and asserts Mode B falls to Mode A, two calls (`bubba-9b`, then `bubba-4b`), plain notice, answered model and Mode A badge.

## Suite results

All suites named in the pass brief were run after the fixes, one at a time, with fake stubs only. The live-service suites (browser, coding mission, MCP, skills, finetune bench) ran against temporary fake tool services on 8084, 8087 and 8088 which were stopped and removed afterwards. `scripts/phase5_memory_tests.py` was not run (it loads real models). Results are in `logs/_131c_*.out`.

| Suite | Result |
| --- | --- |
| model sources | PASS 62/62 |
| modes and stop | PASS 37/37 |
| stop tool cancel (new) | PASS 4/4 |
| website commands | PASS 51/51 |
| website history | PASS 44/44 |
| coding chat | PASS 112/112 |
| coding workspace | PASS 128/128 |
| website settings | PASS 25/25 |
| website settings v2 | PASS 35/35 |
| website theme | PASS 38/38 |
| website theme v2 | PASS 29/29 |
| walkthrough fixes | PASS 18/18 |
| website reasoning | PASS 13/13 |
| website limits | PASS 14/14 |
| website usage | PASS 28/28 |
| website agents | PASS 22/22 |
| website concurrency | PASS 16/16 |
| website data check | PASS 6/6 |
| browser service | PASS 33/33 |
| coding mission | PASS 46/46 |
| website MCP | PASS 27/27 |
| website skills | PASS 22/22 |
| finetune and benchmarks | PASS 437/437 |
| do not touch | PASS 327/327 |
| computer use extras | PASS 18/18 |
| notices | PASS 16/16 |
| freedive | PASS 14/14 |
| public bench controls | PASS 10/10 |
| public suites | PASS 9/9 |
| no hardcoded PC | PASS 4/4 |
| launcher check | PASS 27/27 |
| phase2 vault check | PASS |
| phase9 config validate | PASS |
| phase9 service guard | PASS |
| py_compile and node --check | PASS |
