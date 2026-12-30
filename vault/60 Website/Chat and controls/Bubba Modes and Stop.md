# Bubba Modes and Stop

Part: Website. Folder: `60 Website\Chat and controls\` (moved there in vault batch 1, 2026-12-29). Parent hub: [[Trainer Website]]. The Mode row sits beside the searchable Model picker (see [[Model Picker and Search]]); the chat flow is in [[Chat Loop and Streaming]] and the mode fallback lines are in [[Prompts, Auto Rules and Tool Precedence]].
Pass 131b (2026-12-28) adds four Bubba Modes (A to D) to both the Chat and Coding pickers, automatic rule-based mode choice, a mid-reply model switch, and a working Chat Stop that ends the server-side turn. Pass 131c (2026-12-28) closes the audit findings on that work: Stop now reaches a tool while it runs, the switch order and saved history are corrected, the mode line names the model that really answered, Auto clears a hand pick, Mode D runs its self check and one sequential sub-agent, and every mode or mapping fallback has a plain line.

## The four modes

The Mode picker is its own row above the Model picker in Chat and Coding. Each choice is named in plain words with a one-line description and the model it uses. The default is Auto, which picks a mode from the user's message and then keeps it for that chat. The mode rules live in `scripts\modes.py` and need no model call.

| Mode | Plain name | Model | Reasoning | Rounds | Extra |
| --- | --- | --- | --- | --- | --- |
| A | Quick | `bubba-4b` (Bubba 4B) | Low | 0 to 1 | none |
| B | Standard (default) | `bubba-9b` (Bubba 9B) | Low | 2 | none |
| C | Deep | `bubba-9b-long` (Bubba 9B long context, or the 9B coder) | Medium to High | 4 to 5 | one self check |
| D | Max | `bubba-9b-long` (the largest model that fits) | High | cap 6 | self check with one retry on a failed or empty check answer, then one sequential sub-agent call |

A **self check** means the service sends the draft answer back to the model once with a short instruction to fix mistakes and return only the final answer. A **sub-agent call** means one extra model call that reads the same request and draft; it is always sequential (never a second parallel request), and the reply and `subagent` field record whether it ran. Coding chat uses the same self check, retry and sub-agent steps as Chat.

## Automatic mode choice

`score_message` in `scripts\modes.py` adds integer hundredths from plain rules: code 0.30, reasoning 0.25, technical 0.25, length 0.10, simple -0.05, multi-step 0.03 and question mark 0.02. Below 0.15 is Mode A; 0.15 to 0.35 is Mode B; above 0.35 is Mode C. Mode D is picked by hand or by a Mode D fallback. No model is called to choose a mode.

The chosen mode is sticky per chat: the server saves a `mode` record in the chat file the same way chat picks are saved. A mode the user picked by hand stays for that chat while the user keeps picking a mode; choosing **Auto** in the Mode picker clears the hand pick so the rules work again (the `manual` field becomes false). An automatic pick is still kept for the chat.

If a mode's model is not available, the server drops to the next lower mode in D > C > B > A order and the reply says so in one short plain line such as: "Mode D needs a model that is not installed here, so Mode B (Standard) ran this reply." Only when no lower mode has an available model does it try the higher modes in order. A mapping in Settings > Models that points to a removed local model counts as not available. If the chosen mode's model fails to load (HTTP 5xx) in the first round, the service switches to the next lower mode, records a plain line such as "Mode B needs a model that failed to load, so Mode A (Quick) ran this reply.", and retries once.

Every reply shows a small line under it with the mode that ran, the model that actually answered (`answered_model`) and the reason in plain words, for example `Mode C · Deep · Bubba 9B long context (bubba-9b-long) — long code question`. When a mapped target or fallback model answered, the line names that model, not the unused mode default. When the user hand-picked a model while a mode was selected, the line says `Model <name> (<id>) — you picked this model; mode rules were not used` and the mode info marks `applied: false`. Raw details stay inside a closed Details foldout.

## Mid-reply model switch

While a reply streams in Chat, the Model picker stays usable. Picking another model asks once, plainly, that the current reply stops and the new model carries on from the same prompt and the text so far.

The server runs the switch in this order: first it checks that the new model (and mode target) exists, so a stale pick returns "The new model was not found, so the old model was kept." and the running reply is never stopped; next it unloads the old local model through llama-swap `/api/models/unload` and counts only an HTTP 200 answer as success (a failed unload returns 409 with `unload_failed: true` and the running reply carries on); then it stops the old turn and waits for its end; then it loads the new model.

- **Yes:** the old turn is marked `handoff`, so the stopped old turn does not also save its partial text; the new continuation saves the single assistant record (partial prefix plus new text), so history never has two partial copies of the same reply. The transcript gets a join marker such as "Model switched from bubba-4b to bubba-9b; the reply carried on from the same prompt and the text so far." For an endpoint model there is no unload step.
- **No:** nothing changes; the picker goes back to the old model.
- **Load fails:** the old model is put back, the stopped partial is saved once, and the reply says so in plain words and offers **Retry loading \<model\>**; raw error text stays in a closed Details foldout.

## Chat Stop

A Stop button appears while a Chat reply streams, and Escape also stops. Both call `POST /api/chat/stop` with the active `turn_id`; "stopped" means the server turn ended and its answer is final.

Each turn has a `TurnControl` shared by the model request and every tool it starts. Its `cancel` flag is a **cancel token** (a thread-safe true/false signal). The same token is passed into every tool runner: model HTTP calls, coding file tools, FreeDive tools, browser tools, tool-server (MCP) calls and service HTTP calls. A tool checks the token before any side effect, long work is aborted in steps, and a file write checks it before each chunk and before the final swap into place, so a file tool that already started stops between chunks and leaves the old file untouched. A stopped tool returns `{"ok": false, "stopped": true, ...}`, its late result is dropped from the reply and change list, and no follow-up model call is made. The stop route waits up to 5 seconds for the turn to end and returns `ended: true` when it has ended; the page then aborts the stream read at once instead of waiting on a timer.

The partial text stays, is marked stopped with a plain line ("Stopped by you. The text so far is kept."), and the chat is usable at once. A chat tool call that has not started when Stop is pressed is never run.

## Routes and files

`GET /api/modes`, `POST /api/chat/stream` (NDJSON delta events plus one done or error event), `POST /api/chat/stop`, `POST /api/chat/switch-model` (HTTP 409 when the new model does not load or the old model cannot be unloaded) and `POST /api/coding/chat/stop`. Files: `scripts\modes.py`, `scripts\website_service.py` (`TurnControl`, `http_model_call`, `resolve_mode_choice`, `_finalize_mode_info`, `_mode_load_fallback`, `switch_chat_model`, stream, stop and switch routes), `scripts\coding_workspace.py` (cancel-aware file tools), `scripts\freedive_bridge.py`, `scripts\browser_service.py`, `website\index.html` (`chat-mode`, `cw-chat-mode`, `chat-stop`), `website\app.js`, `website\styles.css`. Proof: `scripts\modes_test.py` (37 checks), `scripts\stop_tool_cancel_test.py` (4 checks, fake tools only, no model load). Logs: `logs\pass131b-modes-test.txt`, `logs\pass131c-stop-tool-cancel-test.txt`.

## Related notes

- [[Models and Endpoints]]
- [[Model Reasoning Levels]]
- [[Chat Model Choice Votes Panels]]
- [[Coding Workspace]]
- [[Trainer Website]]

## Pass 134b note: Stop all services wording and socket proof

The red button and dialog are **Stop all services**, and pass 134b renames the last error and fallback strings to match (no old "Kill website" wording is left). Settings has a real **Restart all services** button that opens the same confirm dialog. The Stop-cancel test now proves the worker socket is really closed: the fake tool server sees end-of-file before it releases its held reply, which the old early-return code did not do. See [[Trainer Website]] and `GamePlan/134b-recheck-fixes.md`.

## Pass 138 part B: Off mode and editable mode model + context

- **Off:** both mode pickers (02 Chat `#chat-mode`, 03 Coding `#cw-chat-mode`) now have **Off** beside Auto and modes A to D. With Off, no mode rule picks a model, a reasoning level, rounds, a self-check or a sub-agent. The manual model pick and reasoning pick are sent as they are (Auto model still means Auto). The reply line starts with `Mode Off · <model>` and says the manual picks were used as they are.
- **Saving:** Off saves the same way as the other modes. `POST /api/chat/prefs` accepts `off`; chat and coding history store a `mode` record with `mode: "off"`; and `_read_defaults` / `_write_defaults` now include `mode` (default `auto`), so the saved mode survives a reload. An Off pin never acts as a sticky auto mode.
- **Mode rows A to D:** Settings > Models has a table with the model pick and context limit for each mode. Saved through `POST /api/model-modes/save` into `website/data/model-sources/mode-models.json` (owner-only). Defaults match the shipped config: A `bubba-4b` 8192, B `bubba-9b` 32768, C `bubba-9b-long` 262144, D `bubba-9b-long` 262144. The saved model is used by `modes.resolve_mode` (and by the fallback chain), the saved context becomes the turn window when that mode runs, and `GET /api/modes` returns the saved rows. The mode option labels in both pickers are refreshed from `GET /api/modes` on load.

## Pass 140: Bubba Modes as pointable model ids

- **Ids:** each set mode is a model id on the front door: `bubba-a`, `bubba-b`, `bubba-c` and `bubba-d`. The generated runtime config adds one entry per set mode with `--alias bubba-<letter>` and `--ctx-size <mode context>` (a shipped-model mode copies its model block; a mapped target mode copies the endpoint or local entry). The id follows the saved mode model and context, so changing them in the shared editor rewrites the runtime config.
- **Not listed:** a mode that is off, empty, missing or not available is not listed; `/api/llama-swap/status` returns `modes` (with `listed`, `model`, `context`, `reason`) and `mode_note`, and the serving section shows one line such as `Mode C (Deep) is off, so bubba-c is not listed.` A request to an unlisted id gets the normal llama-swap not-found answer.
- **One store and shared editors:** mode model and context live only in `website/data/model-sources/mode-models.json` through `POST /api/model-modes/save` (owner-only; saving also regenerates the front door). The same row builder (`renderModeModels` / `buildModeEditorRow`) is mounted in five places: Settings > Modes (`#page-modes`, `#mode-model-list`), 03 Models (`#models-modes-list`), the serving section (`#fd-modes-list`), the Chat mode row (`#chat-mode-edit-list`) and the Coding mode row (`#cw-mode-edit-list`). Each row shows the mode id, its plain mode name, model picker, context number box and a `Model <id> · <context> context` line; skipped modes are dimmed and marked `not listed`.
- **Proof:** `scripts/pass140_test.py` checks every mode id, off/missing skipping and the one-line note, one store, mode save regenerating the config, and a real llama-swap v284 `-validate` of the generated mode config. Browser check: `logs/pass140-browser.json` (mode ids and note in the serving section, mode rows on 03 Models).
## Pass 142w note: Stop keeps text in Chat, Coding and Agent Hub

Pass 142w makes Coding chat stream from the model and gives Agent Hub the same streaming path, so Stop in all three tabs keeps the text received so far instead of saving an empty stopped reply. A mid-stream reset or timeout keeps the partial text too, marks `stream_lost: true` and says "The connection ended early. The text so far is kept." instead of reporting the stack as down. Stop with no text yet says plain "Stopped." (`scripts\website_service.py`, `http_model_call`; proof: `scripts\pass142w_test.py`).

Pass 142w also makes Escape close the Add Model popup first and return focus to its opener; a second Escape stops a busy Chat or Coding reply. Agent-run polling pauses while the page is hidden, stops after the site closes, shows load errors in plain text and keeps its Stop buttons when the data is unchanged. The Home link is the `overview` tab in the tablist keyboard order (arrow keys, Home/End, Enter/Space). A coding `search_files` call stops during a search when Stop is pressed. A stream that closes without `[DONE]` or `finish_reason` is saved stopped with a plain notice; Coding chat sends `enable_thinking` from the chosen Reasoning tier. A failed model reply now saves an assistant error record (with error, stopped and error_record fields) after the user message so the failure is visible in history. Live browser walk `scripts\qa_142w_browser.py` 13/13 (site load, Home tab focus, popup trap/Escape/focus, Escape popup then Chat stop, H5 reload picker, H6 Models input across the poll and save/clear dirty path, M8 Settings page, M12 agent-run poll, H7 seeded run detail, M7 real slow search stopped mid-flight with cancel set, no page errors).
