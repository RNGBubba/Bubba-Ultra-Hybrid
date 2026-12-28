# Bubba Modes and Stop

Part: Website. Folder: `60 Website\`.
Pass 131b (2026-12-28) adds four Bubba Modes (A to D) to both the Chat and Coding pickers, automatic rule-based mode choice, a mid-reply model switch, and a working Chat Stop that ends the server-side turn.

## The four modes

The Mode picker is its own row above the Model picker in Chat and Coding. Each choice is named in plain words with a one-line description and the model it uses. The default is Auto, which picks a mode from the user's message and then keeps it for that chat. The mode rules live in `scripts\modes.py` and need no model call.

| Mode | Plain name | Model | Reasoning | Rounds | Extra |
| --- | --- | --- | --- | --- | --- |
| A | Quick | `bubba-4b` (Bubba 4B) | Low | 0 to 1 | none |
| B | Standard (default) | `bubba-9b` (Bubba 9B) | Low | 2 | none |
| C | Deep | `bubba-9b-long` (Bubba 9B long context, or the 9B coder) | Medium to High | 4 to 5 | one self check |
| D | Max | `bubba-9b-long` (the largest model that fits) | High | cap 6 | self check plus one retry, one sequential sub-agent |

## Automatic mode choice

`score_message` in `scripts\modes.py` adds integer hundredths from plain rules: code 0.30, reasoning 0.25, technical 0.25, length 0.10, simple -0.05, multi-step 0.03 and question mark 0.02. Below 0.15 is Mode A; 0.15 to 0.35 is Mode B; above 0.35 is Mode C. Mode D is picked only by hand. No model is called to choose a mode.

The chosen mode is sticky per chat: the server saves a `mode` record in the chat file the same way chat picks are saved. A mode the user picked by hand is never overridden by the automatic rule. If a mode's model is not available, the server falls back D, then C, then B, then A, and the reply says so in one short plain line such as: "Mode D needs a model that is not installed here, so Mode B (Standard) ran this reply."

Every reply shows a small line under it with the mode that ran, the model that answered and the reason in plain words, for example `Mode C · Deep · Bubba 9B long context (bubba-9b-long) — long code question`. Raw details stay inside a closed Details foldout.

## Mid-reply model switch

While a reply streams in Chat, the Model picker stays usable. Picking another model asks once, plainly, that the current reply stops and the new model carries on from the same prompt and the text so far.

- **Yes:** the server stops the current turn cleanly, unloads the old local model through llama-swap, loads the new model, then sends the same conversation with the partial reply as the assistant prefix. The transcript gets a join marker such as "Model switched from bubba-4b to bubba-9b; the reply carried on from the same prompt and the text so far." For an endpoint model there is no unload step.
- **No:** nothing changes; the picker goes back to the old model.
- **Load fails:** the old model is kept, the reply says so in plain words and offers **Retry loading \<model\>**; raw error text stays in a closed Details foldout.

## Chat Stop

A Stop button appears while a Chat reply streams, and Escape also stops. Both call `POST /api/chat/stop` with the active `turn_id`; the server cancels the upstream HTTP request through the shared `TurnControl`, so nothing keeps writing or billing after the click, and no half-finished tool step is kept. The partial text stays, is marked stopped with a plain line ("Stopped by you. The text so far is kept."), and the chat is usable at once.

## Routes and files

`GET /api/modes`, `POST /api/chat/stream` (NDJSON delta events plus one done or error event), `POST /api/chat/stop`, `POST /api/chat/switch-model` (HTTP 409 when the new model does not load) and `POST /api/coding/chat/stop`. Files: `scripts\modes.py`, `scripts\website_service.py` (`TurnControl`, `http_model_call`, `resolve_mode_choice`, `switch_chat_model`, stream, stop and switch routes), `website\index.html` (`chat-mode`, `cw-chat-mode`, `chat-stop`), `website\app.js`, `website\styles.css`. Proof: `scripts\modes_test.py` (26 checks, fake streaming llama-swap server, no model load).

## Related notes

- [[Models and Endpoints]]
- [[Model Reasoning Levels]]
- [[Chat Model Choice Votes Panels]]
- [[Coding Workspace]]
- [[Trainer Website]]
