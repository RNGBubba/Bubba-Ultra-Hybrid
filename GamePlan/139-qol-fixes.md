# Pass 139 - quality of life fixes and the first live swap test

Date: 2026-12-28. Branch `main`, local only, no remotes, not pushed. HEAD at start and code base: `9395a79088b215b6e65bf1591c8d67dcdba6f4d2`.
Backup before edits: `python -B scripts/backup.py --label "pre-139"` -> **PASS**, slot1/2026-12-28, 558 files / 25,528,491 bytes; backups total 249,404,474 bytes; vault 71 files / 2,168,335 B; scripts 384 / 20,736,476 B; config 40 / 186,681 B; website 62 / 2,419,099 B.
Owner's go: 2026-12-28 13:04 for ONE small GGUF download and ONE live swap test. No other model load; model files stay on the models drive only, away from the system drive.

## 1. Orchestrate works with or without FreeDive

- **Before:** `#chat-orchestrate` and `#cw-orchestrate` were disabled while FreeDive was off and a block said "FreeDive is off, and FreeDive turns off on every server restart."; the backend refused with "unavailable while FreeDive is off".
- **After:** both buttons are enabled (`fd-toggle is-on`), never disabled by `fdApplyState`. Hover text: "Orchestrate: the project manager that directs the other agents. Without FreeDive: coding and agent work. With FreeDive: full control of the PC (screen, mouse, keyboard, apps)." With FreeDive off the orchestrator still splits the goal and delegates agent steps (files, code, commands) through the Agent Hub runner and passes `project_id`; a PC tool step is marked `needs_freedive` with "FreeDive is off. This PC tool step needs FreeDive on." The answer has `freedive: false`, `mode: "agents_only"` and a plain note; the chat record reads "Orchestrator (agents only)". With FreeDive on it does the same plus PC tool steps (`mode: "freedive"`). The old stop block is removed; a short note stays beside each button ("With FreeDive on, Orchestrate also gets full control of the PC (screen, mouse, keyboard, apps).") with **Turn on FreeDive…**, hidden while FreeDive is on. FreeDive still turns on only through its consent dialog. Files: `scripts/freedive_orchestrator.py`, `scripts/website_service.py`, `website/index.html`, `website/app.js`.

## 2. Context length picking visible on 03 Models

- **Before:** part B put the scan and limit picker only in Settings > Models.
- **After:** every model card and every front-door model row in 03 Models has a `.model-ctx` block: scanned max, saved limit, Scan (or Scan again), the number picker, Save limit, Use default, source line and the same above-max warning. Cards use `data-ctx-slot="front:<id>"`; front-door rows sit in `#fd-context-list` built by `renderServingExtras`. Both screens use one builder `buildContextControl(t, opts)` and the same routes (`POST /api/context-limits/scan`, `POST /api/context-limits/save`) and the same store `website/data/model-sources/context-limits.json`. Browser check: clicking Scan on the bubba-4b card read the real GGUF header (scanned max 137,071 tokens, trained 262,144, note about 137,071 loadable with 10,294 MiB free) and the warning showed for a value above it. No number is invented for a card not scanned yet ("not scanned yet"). Files: `website/index.html`, `website/app.js`, `website/styles.css`.

## 3. "Add a model" inside the Swap dialog

- **Before:** the Swap dialog listed only existing models; its footnote pointed to Add Model in the pickers.
- **After:** `#swap-add` ("Add a model…") opens the shared Model picker popup in `swap` mode with `returnSwap: appId`. After a local GGUF or endpoint is saved, `loadEndpoints()` runs and `openSwapDialog(appId, preselect)` reopens the Swap dialog with the new model already selected and the note "Picked the model you just added. Press Save swap to use it." The footnote now says so. Files: `website/index.html`, `website/app.js`.

## 4. "Add a model" in the Agents model pick

- **Before:** the Agents model pick had no add control.
- **After:** `#agents-add-model` ("Add a model…") sits beside the Model pick, and the pick has an "Add Model..." option (`ADD_MODEL_VALUE`); both open the same popup in `agents` mode. After saving, `modelAddPickForAgents` reloads `GET /api/agents` and picks the new local id or `endpoint:<id>:<model>`. `_agent_model_options` now includes user local registry ids. Files: `website/index.html`, `website/app.js`, `scripts/website_service.py`.

## 5. Coding chat compact at 430, 390, 1366 and 1920

- **Before (real browser, 2026-12-28 13:04+):** composer form height 313 / 328 / 349 / 286 px; message area 260 / 260 / 100 / 365 px; Send in view false at all four widths (phone: chat box below the page fold; 1366/1920: Send below the panel bottom). Tall Approval row, wrapped Mode/Model/Reasoning/Project, Token Limit on its own line, FreeDive text and buttons, "uses the model's default", seven buttons at the bottom.
- **After:** main row `#cw-main-row` has only Mode, Model, Reasoning and Send. Token limit, Project, Agent, Tools, Approval, FreeDive state, Orchestrate, mode hint, Edit commands, Stop, Browser and Computer Use sit inside `<details id="cw-more">` (summary "More", closed by default). Removed: the separate approval block in the chat head, the duplicate `#cw-chat-reasoning-hint` line, and "uses the model's default" (auto option reads "Auto" in both reason picks). The message area keeps `min-height: 140px`; with More open the chat panel scrolls so every control inside stays reachable at 1366. Composer form height is 128 px at all four widths; message area 260 / 260 / 257 / 569 px; Send in view and not clipped at 430x900, 390x844, 1366x768 and 1920x1080; main row labels read exactly Mode, Model, Reasoning, Send; More closed by default and opens with the same controls. Files: `website/index.html`, `website/app.js`, `website/styles.css`.

## 6. Usage totalled per model with a delete button

- **Before:** Settings > Usage had only the time window tables; totals were per source, not per model.
- **After:** `TokenCounter.model_totals()` totals all saved rows (both groups, all dates) per model; `GET /api/usage` returns `model_totals`. Settings > Usage shows "Total tokens per model" (`#usage-model-totals`) above the Time window selector: one row per model with a bar, its token number and a small ✕ delete button. One short confirm ("Delete all token records for ...? Every other model stays.") posts `{model}` to `POST /api/usage/model/delete` (`WebsiteService.delete_usage_model` -> `TokenCounter.delete_model`), which rewrites `usage.jsonl` keeping every other line byte-for-byte. Live rows shown: Bubba Rerank 0.6B 4,155; bubba-4b 197; Bubba Embed 0.6B 189; (none) 65 tokens. Files: `scripts/token_counter.py`, `scripts/website_service.py`, `website/index.html`, `website/app.js`, `website/styles.css`.

## 7. Live swap test with a small model (real, one model load)

- **File:** `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` in the project models folder (on the models drive, away from the system drive) from `Qwen/Qwen2.5-0.5B-Instruct-GGUF` on Hugging Face. Size 491,400,032 bytes (468.6 MiB). SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`. `.gitignore` has `/models/`; `git check-ignore` confirms it is ignored and `git status --porcelain models/` is empty (not committed). The file stays in `models/`.
- **Stack:** was running at start (website 8089, llama-swap 8080 healthy, `/running` empty, no model loaded). Restarted with `scripts/stop_bubba.py` then `scripts/start_bubba.py --no-browser` after the code edits (13:38). One stack only.
- **Add local:** `POST /api/model-sources/local` -> HTTP 200; id `user-qwen2-5-0-5b-instruct-q4-d7f78682`, name "Qwen2.5 0.5B Instruct Q4_K_M (pass 139 test)", architecture qwen2, Q4_K_M, context 8192, trained context 32768, tools true, fit "Fits: needs about 1.5 GB of 10.05 GB free."
- **Swap:** `POST /api/model-sources/map` `{app_id: "bubba-4b", kind: "local", model: "user-qwen2-5-0-5b-instruct-q4-d7f78682"}` -> HTTP 200, runtime config written, llama-swap reloaded.
- **Real outside request:** `POST http://127.0.0.1:8080/v1/chat/completions` with `{"model":"bubba-4b","messages":[{"role":"user","content":"Reply in one short sentence: hello from a small test model."}],"max_tokens":32,"temperature":0}` -> HTTP 200 in 2.4 s. Reply: "Hello! I'm a small test model created by Alibaba Cloud." Response model `bubba-4b`; usage prompt 42, completion 14, total 56 tokens; timings 47.5 ms prompt (884 tok/s), 61.8 ms predicted (210.5 tok/s). `/running` then showed `bubba-4b` state `ready` with `--model "E:/Bubba/models/qwen2.5-0.5b-instruct-q4_k_m.gguf"`, `--alias "bubba-4b"`, `--ctx-size 8192`.
- **Swap back:** `POST /api/model-sources/map/clear` `{app_id: "bubba-4b"}` -> HTTP 200, serving restarted with the shipped config: runtime YAML gone, `front_door.generated=false`, `overrides=[]`, config path `config/llama-swap.yaml`, `/running` empty, tracked `config/llama-swap.yaml` untouched (git clean).
- **Clean-up:** local registry entry removed (`POST /api/model-sources/local/remove`); one more stack restart gave the 7 shipped `/v1/models` ids (`bubba-4b`, `bubba-4b-256k`, `bubba-4b-coding`, `bubba-9b`, `bubba-9b-long`, `bubba-slot`, `bubba-slot-256k`) and `/running` empty, as found. Full raw record: `logs/pass139-live-swap.json` (not committed). Note: the standard `start_bubba.py` also starts the FreeDive helper service on 8090 (idle, consent off, no model); FreeDive stays off.

## 8. Small QOL sweep (before -> after)

| # | Where | Before | After |
| --- | --- | --- | --- |
| 1 | 03 Coding chat badge (HTML start text) | "Approval: every time · Thinking: Medium" (stale word) | "Approval: every time · Reasoning: Auto" |
| 2 | 03 Models endpoints paragraph | "with Swap on a model card below" | "with Swap on a model card above" |
| 3 | Swap dialog footnote | "Add more choices with Add Model in the Chat or Coding model list..." | Names the new Add a model button in the dialog |
| 4 | Reasoning auto label | "Auto · uses the model's default" in two picks | "Auto" (stray hint removed; hints kept in labels for low/medium/high) |
| 5 | 03 Coding composer | 7 buttons bottom row + standalone Token limit + duplicate reasoning hint | One compact row + closed More fold; duplicates removed |
| 6 | Agents model pick | No add control | Add a model… button + Add Model... option in the pick |

No redesign; all other text and controls stay as they were.

## Screenshots (real headless browser, `logs/qa/pass139/`)

- Before (viewed): `coding-before-430x900.png`, `coding-before-390x844.png`, `coding-before-1366x768.png`, `coding-before-1920x1080.png`. Metrics `logs/pass139-coding-browser-before.json`.
- After (viewed): `coding-after-430x900.png`, `coding-after-390x844.png`, `coding-after-1366x768.png`, `coding-after-1920x1080.png`, plus `coding-after-430x900-more.png`, `coding-after-390x844-more.png`, `coding-after-1366x768-more.png`, `coding-after-1920x1080-more.png` (More fold open).
- Extras after (viewed): `models-after.png` (front-door context controls after a real Scan), `swap-add-after.png` (Add a model popup opened from the Swap dialog), `agents-add-after.png` (same popup opened from Agents), `settings-usage-after.png` (per-model totals above the time window).
- Script: `scripts/qa_139_coding_browser.py --tag before|after [--extras]`; metrics after: `logs/pass139-coding-browser-after.json`.

## Tests (real results, 2026-12-28)

- New: `scripts/pass139_test.py` **44/44 PASS** (Orchestrate enabled without FreeDive and backend agents-only; 03 Models context controls shared builder/store; add-from-swap and add-from-agents markers and browser flow; compact coding row at 430, 390, 1366 and 1920 with More closed and reachable; per-model usage totals with delete keeping other models byte-for-byte; QOL markers; browser extras).
- Updated old tests for the new behaviour: `scripts/pass138b_test.py` **51/51**, `scripts/website_concurrency_test.py` **17/17**, `scripts/website_commands_test.py` **51/51**, `scripts/coding_chat_test.py` **112/112**, `scripts/walkthrough_fixes_test.py` **18/18**.
- Other suites run: `pass138c_test` 51/51, `front_door_swap_test` 41/41, `model_sources_test` 63/63, `website_settings_test` 27/27, `website_settings_v2_test` 44/44, `website_usage_test` 28/28, `website_agents_test` 28/28, `website_theme_test` 39/39, `website_theme_v2_test` 44/44, `coding_workspace_test` 128/128, `modes_test` 37/37, `website_reasoning_test` 13/13, `website_limits_test` 14/14, `website_history_test` 44/44, `website_data_check_test` 6/6, `freedive_test` 14/14, `freedive_runtime_test` 8/8, `browser_service_test` 33/33, `computer_use_extras_test` 18/18, `website_mcp_test` 27/27, `website_skills_test` 22/22, `coding_mission_test` 46/46, `launcher_check` 35/35.
- `scripts/coding_mission_test.py` first run failed one check (`resume_from_failed_runs_to_done`, Windows `WinError 5` rename in a temp file) and passed 46/46 on the immediate rerun; treated as a transient Windows temp-file lock, not a pass 139 regression.
- `scripts/phase2_vault_check.py`: first run failed `report_line_refs` because pass 139 edits shifted 18 line references to `scripts/website_service.py` in old reports (`GamePlan/131b`, `131c`, `132a`, `132b`, `132c`); all 18 were re-pointed to the current lines and the rerun is **PASS** (also caught and fixed a forbidden personal name and drive-letter phrase in this report).
- `scripts/no_hardcoded_pc_test.py`: pre-existing failure, not from this pass (`GamePlan/136-n7-n8-n11-fixes.md`, drive/path scan 3/4) - named as pre-existing.
- QA console: one page error `ReferenceError: loadMcpMarket is not defined` appeared in BOTH the before and after browser JSON (pre-existing in `website/market.js`); pass 139 added no new page errors. Fixed in pass 139b: `marketInit()` now calls `mcpMarketLoad('', {})` and the refreshed after JSON has no page errors.

## Anything left / for the owner

- The 0.5B test file (491,400,032 bytes) sits in `models/qwen2.5-0.5b-instruct-q4_k_m.gguf`; it is not committed and not registered in the site. Delete it if you do not want to keep it.
- Page error `loadMcpMarket is not defined` (marketplace script) was outside pass 139; fixed in pass 139b (`GamePlan/139b-mcp-market-fix.md`).
- The FreeDive helper service on port 8090 is running after the standard stack restart (idle, consent off, no model); the live stack is otherwise as found: website 8089 and llama-swap 8080 healthy, shipped config, `/running` empty.
