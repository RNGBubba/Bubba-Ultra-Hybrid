# Pass 131b: Bubba Modes A-D, mid-reply model switch, Chat Stop

Date: 2026-12-28. Base HEAD: `9bfc0cfa87ca7e3c4d9983f2556e9317519c2e64` (pass 131a).
Backup: `python -B scripts/backup.py --label "pass 131b modes and stop pre-edit"` -> PASS, slot1/2026-12-28, 517 files, 23,433,531 bytes (total under 400 GB, no other drive).

## 1. Modes A-D in both pickers

| Item | File and line | Proof |
| --- | --- | --- |
| Mode table: A Quick (`bubba-4b`, Low, 0-1 rounds), B Standard default (`bubba-9b`, Low, 2), C Deep (`bubba-9b-long`, Medium-High, 4-5, one self check), D Max (`bubba-9b-long`, High, cap 6, self check + one retry, one sequential sub-agent). Each has a plain name, one-line description and model. | `scripts/modes.py:27` (`MODES`) | `mode_catalog_plain_words_models` |
| Chat Mode row `#chat-mode` above the Model row, Coding Mode row `#cw-chat-mode` above its Model row; options are Auto plus Mode A-D with plain descriptions and model names. Hints under the row. | `website/index.html:201`, `website/index.html:537` | `page_mode_rows_above_model_both_pickers` |
| Picker value saved with chat prefs and restored on reload/new chat/clear; changes save prefs. Coding passes the mode in its chat payload. | `website/app.js:2421`, `website/app.js:7153`, `website/app.js:8957`, `website/app.js:9131` | `website_history_test.py` 44/44, `coding_chat_test.py` 112/112 |
| Server mode resolution and record/pin persistence; response carries `mode`, `mode_badge`, `mode_notice`, `mode_pin`; chat prefs include mode. | `scripts/website_service.py:2955` (`resolve_mode_choice`), `scripts/website_service.py:5567` (`_chat_impl`), `scripts/website_service.py:6511` (`_coding_chat_impl`) | `sticky_mode_per_chat_auto`, `mode_settings_applied`, `api_modes_lists_four`, `invalid_chat_id_refused` |

## 2. Automatic mode choice and fallback

| Item | File and line | Proof |
| --- | --- | --- |
| Rules only, no model call. Integer hundredths: code 30, reasoning 25, technical 25, length 10, simple -5, multi-step 3, question mark 2. Below 0.15 is A; 0.15-0.35 is B; above 0.35 is C. | `scripts/modes.py:126` (`signals`), `scripts/modes.py:153` (`score_message`), `scripts/modes.py:158` (`classify_score`) | `weights_exact`, `boundaries_0_14_0_15_0_34_0_35`, `message_scores_route_modes` |
| Sticky per chat: the chosen mode is saved and kept on later messages until the user changes it. Hand-picked mode and hand-picked model are never overridden. | `scripts/website_service.py:2784`, `scripts/modes.py:252` (`def resolve_mode`) | `sticky_mode_per_chat_auto`, `hand_pick_kept_never_overridden`, `hand_picked_model_not_overridden` |
| Missing mode model falls back D, then C, then B, then A, and one short plain line says so. | `scripts/modes.py:243` (`pick_model`), `scripts/modes.py:252` (`resolve_mode`) | `fallback_chain_d_c_b_a`, `service_fallback_line_plain` |

## 3. Reply badge and separate picker rows

| Item | File and line | Proof |
| --- | --- | --- |
| Small line under every reply: mode, model and reason in plain words (for example "long code question"); raw fields only inside a closed Details foldout. | `scripts/modes.py:329` (`badge_text`), `website/app.js:2341` (`appendModeFooter`), `website/styles.css` (`.msg-mode-line`, `.msg-mode-details`) | `mode_badge_text`, `page_mid_reply_confirm_and_mode_badge_markers` |
| Mode and Model stay separate rows: mode on top, model under it, in Chat and Coding. | `website/index.html:201`, `website/index.html:537` | `page_mode_rows_above_model_both_pickers` |

## 4. Mid-reply model switch

| Item | File and line | Proof |
| --- | --- | --- |
| While a reply streams, the Model picker stays usable. Picking another model asks once, plainly: "Stop the current reply and let <model> carry on from the same prompt and the text so far?" On No the picker goes back and nothing changes. | `website/app.js:3288` (`handleChatModelChange`), `website/app.js:3238` (`performModelSwitch`) | `page_mid_reply_confirm_and_mode_badge_markers` |
| On Yes: server stops the current turn cleanly, unloads the old local model through llama-swap, probes/loads the new model; endpoint target skips the unload. | `scripts/website_service.py:3320` (`switch_chat_model`), `scripts/website_service.py:708` (`http_model_call`), `scripts/website_service.py:651` (`TurnStopped`) | `mid_reply_switch_stops_unloads_loads_new`, `mid_reply_switch_endpoint_no_unload` |
| Continuation sends the same conversation with the partial reply as assistant prefix, includes the prefix in the final reply, and writes a join marker in the transcript. | `scripts/website_service.py:4700`, `website/app.js:2332` (`appendJoinMarker`), `website/app.js:3154` (`runChatStream`) | `partial_prefix_handoff_and_join_marker` |
| Load failure keeps the old model, says so plainly, offers Retry loading <model>, raw error only in Details. | `scripts/website_service.py:2862`, `website/app.js:3238` | `mid_reply_switch_load_failure_plain_and_retry` |

## 5. Chat Stop

| Item | File and line | Proof |
| --- | --- | --- |
| Stop button `#chat-stop` while streaming; Escape also stops. | `website/index.html:243`, `website/app.js:7153` (listeners), `website/app.js:3109` (`stopChatTurn`) | `page_mode_rows_above_model_both_pickers`, `page_mid_reply_confirm_and_mode_badge_markers` |
| Stop ends the server-side turn: cancels the upstream model call through TurnControl, drops a half-finished tool step, keeps partial text, marks stopped, chat usable at once. Coding Stop also calls the server stop route. | `scripts/website_service.py:546`, `scripts/website_service.py:3282` (`stop_turn`), `scripts/website_service.py:7316` (`/api/chat/stream`), `scripts/website_service.py:7365` (`/api/chat/stop`), `scripts/website_service.py:7581` (`/api/coding/chat/stop`) | `stop_ends_server_turn_fake_stops_early`, `stop_keeps_partial_and_marks_stopped`, `stopped_transcript_marker_saved`, `stop_no_turn_plain` |
| Plain-word stopped marker in the reply and in saved history; the partial text is not altered. | `scripts/modes.py` marker helper, `website/app.js` (`appendAssistantMessage` / stream finalize) | `stop_keeps_partial_and_marks_stopped`, `stopped_transcript_marker_saved` |

## Routes

`GET /api/modes` (`scripts/website_service.py:6966`), `POST /api/chat/stream` (:7316), `POST /api/chat/stop` (:7365), `POST /api/chat/switch-model` (:7368), `POST /api/coding/chat/stop` (:7581); listed in `/docs` (:7217).

## Tests and docs

- New test: `scripts/modes_test.py`, 24/24 PASS. Fake llama-swap/chat-completions compatible server with slow SSE chunks, unload counter, bad-model failure and endpoint record; real in-process `WebsiteService` on temp dirs; no real model load. Log: `logs/pass131b-modes-test.txt` and `.json`.
- `scripts/website_history_test.py`: date-bucket harness made clock-safe (`dayAt` local calendar day instead of `ago(1, 60)`), 44/44 PASS.
- Suites this pass (all fake/model-free unless noted): `modes_test.py` 26/26; `model_sources_test.py` 50/50; `website_commands_test.py` 51/51; `website_history_test.py` 44/44; `coding_chat_test.py` 112/112; `website_theme_test.py` 38/38; `website_settings_test.py` 25/25; `website_settings_v2_test.py` 35/35; `walkthrough_fixes_test.py` 18/18; `website_reasoning_test.py` 13/13; `website_limits_test.py` 14/14; `website_usage_test.py` 28/28; `website_agents_test.py` 22/22; `website_concurrency_test.py` 16/16; `website_data_check_test.py` 6/6.
- Five tool-service suites run with lightweight fake memory/J-Space/graph stub servers up on 8084/8087/8088 (stdlib only, no model load): `browser_service_test.py` 33/33; `coding_mission_test.py` 46/46; `website_mcp_test.py` 27/27; `website_skills_test.py` 22/22; `finetune_bench_test.py` 437/437 PASS (that run also caught invalid chat_id no longer refused after the auto chat_id change; fixed in `chat` and `coding_chat`, and `invalid_chat_id_refused` added to `modes_test.py`).
- Vault: new `vault/60 Website/Bubba Modes and Stop.md`; updated `Models and Endpoints.md`, `Chat Model Choice Votes Panels.md`, `Trainer Website.md`, `vault/20 Server and engine/Server and Ports.md`. README stays inside 70-80 lines (75 lines, pass 131b bullet).
- `phase5_memory_tests.py` mode sections start the real llama-swap/memory models and touch the GPU; under this pass's ban on model load and GPU work they were not run with model loading. Existing prior logs are from 2026-12-18.
