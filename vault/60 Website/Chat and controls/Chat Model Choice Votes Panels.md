# Chat Model Choice, Saved Chats, Votes and Reply Panels

Part: Website. Folder: `60 Website\Chat and controls\` (moved there in vault batch 1, 2026-12-29). Built in pass 97 (2026-12-27). No model was loaded and no training ran for this pass. **Current state (2026-12-29):** the 02 Chat tab has grown past this pass-97 record. Read this note as the pass-97 design of Auto, saved chats, votes and reply panels, then follow the links to the live notes: [[Chat Loop and Streaming]], [[Chat History, Projects and Pins]], [[Chat Attachments and Images]], [[Message Queue]], [[Edit Resend, Branches and Reply Versions]], [[Slash Commands]], [[Chat Composer and Controls]], [[Prompts, Auto Rules and Tool Precedence]] and [[Model Picker and Search]]. The parent hub is [[Trainer Website]].

This note explains four things the 02 Chat tab does now: it picks a model for you (Auto), it keeps your chats on disk, it takes Good and Bad votes on every reply, and it shows three folded detail panels under every reply. The main page note is [[Trainer Website]]; the server routes are listed in [[Server and Ports]].

## Words used in this note

| Word | Plain meaning |
| --- | --- |
| Auto | A model choice in the picker that lets the server pick one of three roles for this chat. The picker label is "Auto (picks for me)". |
| Role | A job name used by Auto: `general` (ordinary talk), `coding` (code help) and `long` (long text or a long chat). Each role maps to one model ID in `config\website.json`. |
| Context soft limit | A number of characters set in `config\website.json` (`auto.context_soft_limit`, 6000 now). When the message plus the history is longer than this number, Auto picks the `long` role. |
| Model pin (Auto pin) | The model Auto chose for a chat, saved with that chat so later Auto messages use the same model and the graphics card does not reload a different model for every message. |
| Route reason | One plain sentence that says why Auto picked a model, for example "Auto chose the coding model: the message has a stack trace." It is stored with the reply and shown in a small badge beside the reply meta line. |
| Pick again | A button in the chat side block that clears the model pin for the open chat. The next Auto message picks again from its own text. |
| Chat history | The saved record of a chat on disk. Each chat is one file under `website\data\chat\`, with one JSON object per line. |
| message_id | A short ID made for each reply (it starts with `m-`). The reply block uses it as its page id (`msg-<message_id>`) so a vote or a panel can point at that exact reply. User messages get a `u-` ID. |
| Vote | One Good or Bad mark on one assistant reply. The page sends it to the server at once. |
| Active vote | The one vote that counts for a reply now. Each reply has at most one active vote. |
| Replaced row | An older vote row for the same reply. It stays in the vote file as an audit record (a record kept for history) and gets `replaced: true` plus the ID of the newer vote that replaced it. |
| Audit row | Any old vote row kept in the file; nothing is deleted from the vote file. |
| Reason chip | A small button in the Bad vote box with a fixed reason: `wrong`, `ignored an instruction`, `too long`, `wrong tool`, `unsafe or refused` or `other`. |
| Panel | The folded box under a reply that lists what the tools returned for that reply: Memory, J-Space or Graph. |
| Disclosure button | A real page button that opens and closes a panel. It carries `aria-expanded` ("true" or "false" for screen readers) and `aria-controls` (the id of the panel it opens). The Enter and Space keys press a button, so both keys toggle the panel. |
| reply_details | The block in the reply JSON that holds the panel data: memory items, J-Space workspace and steps, graph notes and links. |
| Honest panels | The rule that a panel lists only what a tool in that same request actually returned. If no tool ran, the block is empty and no panel buttons show. |

## 1. Model choice with Auto

**The picker (pass-97 history).** The old `#chat-model` list had five fixed model IDs. At pass 97 it started with **Auto (picks for me)** (value `auto`), then the same five options with the same values (`bubba-4b`, `bubba-4b-256k`, `bubba-4b-coding`, `bubba-9b`, `bubba-9b-long`). A new chat starts on Auto. A specific model can still be picked; the page sends that model ID with every message of the chat and the chat remembers it: when the chat is reloaded, the picker goes back to the model ID from the last user message of that chat. The element id `#chat-model` is unchanged.

**The picker today (2026-12-29).** The five shipped model IDs are still there, but the Model picker is now a searchable dropdown: type to filter by model name or value, use ArrowUp and ArrowDown, Enter to pick, Escape to close; the last row is **Add Model...**. The Mode row above it (Auto, Mode A to D, Off) picks a mode instead of a model; see [[Bubba Modes and Stop]]. The full control is described in [[Model Picker and Search]]; model mapping and the Swap dialog are in [[Add Model, Model Mapping and Swap]].

**The config block.** `config\website.json` has a new `auto` object:

- `roles.general` = `bubba-4b`
- `roles.coding` = `bubba-4b-coding`
- `roles.long` = `bubba-4b-256k`
- `context_soft_limit` = 6000 (characters)

`WebsiteService.__init__` reads this block, checks that each role is a non-empty string and that the soft limit is a positive whole number, and keeps the values on the service (`auto_roles`, `auto_context_soft_limit`).

**The rule.** `auto_role_rule` in `scripts\website_service.py` is a small pure function (it reads only its inputs and has no side effects). It returns a role and a short reason phrase. It checks in this order without any randomness:

1. The message has a code block (three backticks) -> `coding`, "the message has a code block".
2. The message has a stack trace (the words "Traceback (most recent call last)", a `File "...", line N` line, or a line that starts with `at name(`) -> `coding`, "the message has a stack trace".
3. The message has a file path (a name with a folder separator and an extension, or a name with a code or text extension such as `.py`, `.js`, `.json`, `.md`) -> `coding`, "the message has a file path".
4. The message has a coding word (`debug`, `refactor`, `compile`, `unit test`, `error`, `traceback`, or a close form such as `debugging` or `errors`) -> `coding`, "the message has a coding word: <word>".
5. The message plus the sent history is longer than `context_soft_limit` characters -> `long`, "the message and history are N characters, over the soft limit of M".
6. The history sent with the request reaches the history cap (`max_history`, 8 messages now) -> `long`, "the chat history is at the cap of 8 messages".
7. Otherwise -> `general`, "the message has no coding signs and stays under the long-context limit".

The reply sentence is built from the role and the reason phrase: "Auto chose the coding model: the message has a stack trace." The JSON also carries `route_model` (the model ID that answered), `route_reason` (that sentence), `route_role`, `route_pinned`, `auto_fallback`, `model_requested` and `auto_pin`.

**One pick per chat, then keep it.** `WebsiteService.auto_route` runs for a request whose `model` is `auto`. It first looks at the chat file for the last pin record after the last unpin record (`chat_pin`). When a pin exists and its model is still in `chat_models`, the server keeps that model and returns the sentence "Auto kept the coding model for this chat: it was chosen on an earlier message." When no pin exists, the rule picks a role; the chosen model is written to the chat file as a pin record. In this way the graphics card does not reload a different model on every message. The Pick again button calls `POST /api/chat/pick-again` with the chat ID; the server appends an unpin record and the next Auto message picks again.

**Fallbacks, said plainly.** Two fallbacks exist and both are written into `route_reason`:

- If the model ID for the picked role is not in the chat_models list, Auto uses the general model instead and says "Auto chose the general model instead: the coding model <id> is not in the chat_models list." If the general ID is also missing, it uses the first chat model and says that too.
- If the first model call of an Auto request fails with a load error (an HTTP 500 or higher answer from llama-swap on the first round, before any tool ran) and the model is not the general one, the server calls the general model once. The reply then says "Auto fell back to the general model: the coding model <id> failed to load (<short error>)." The pin record is updated to the general model so the rest of the chat stays there. A 401 key error and a missing front door are not load errors and keep their existing plain errors.

**Shown on the page.** The meta line under each reply always shows the model that answered (`res.model`, which equals `route_model`). After the meta text comes a small badge `.route-badge` with the route reason sentence; its border colour marks the `long` role. The chat side block shows a short note under the picker ("Auto is pinned to bubba-4b-coding for this chat. Pick again clears the pin.") and the Pick again button is visible only while a pin exists. The side status line during and after a request also names the model and the reason.

## 2. Chat history saved on disk

**Where.** Every chat is one file: `website\data\chat\<chat_id>.jsonl`. The folder sits inside the data folder from `config\website.json` (`data_dir`), which the site never serves: the static file guard refuses any path whose first part is `data`, so `GET /data/chat/...` returns 404. One JSON object is written per line. A `chat_id` has the form `chat-YYYYMMDD-HHMMSS-xxxx`, made by the server when a request has no `chat_id`. The server refuses any other shape with HTTP 400, so a chat ID cannot point outside the chat folder.

**What is in the file.** There are three record types, all small JSON objects:

- `type: "message"`, `role: "user"`: `message_id` (`u-...`), `content`, `created`, `model_requested` (`auto` or a model ID), `tool_requested`, `thinking`.
- `type: "message"`, `role: "assistant"`: `message_id` (`m-...`), `reply`, `created`, the server's model (`model`), `route_reason`, `route_role`, `route_pinned`, `auto_fallback`, `tool_service`, `tool_note`, `auto_reason`, `tools_attached`, `tool_calls`, `rounds`, `round_count`, `tool_call_count`, `max_rounds_reached`, `elapsed_s`, `thinking`, `max_tokens`, `usage_total`, `session`, `started`, `finished`, `sampling` (temperature 0, seed 42) and `reply_details`.
- `type: "pin"` and `type: "unpin"`: what Auto chose for this chat and when the user pressed Pick again.

The user record is appended before the model call; the assistant record is appended after the reply is ready. Error replies (front door down, a 400, and so on) are shown in the page but do not get an assistant record, because no model reply exists.

**Routes.** Three new GET routes and one new POST route (all loopback only, with the existing Host, Origin and JSON guards, and all listed in `/docs`):

- `GET /api/chat/list`: `{ok, chats: [{chat_id, title, updated, created, message_count}]}`, newest first, up to 30 chats. The title is the first user message cut to 60 characters.
- `GET /api/chat/history?chat_id=<id>`: `{ok, chat_id, title, messages, auto_pin, votes}`. Each message is ready to draw: user messages carry `content`, assistant messages carry `content` (= `reply`), `message_id`, `model`, `route_reason`, `reply_details`, the tool calls, the timings and the active `vote`. `votes` maps a `message_id` to its active vote (value, reason, comment, vote ID).
- `POST /api/chat/pick-again`: `{chat_id}` -> appends an unpin record.
- `POST /api/chat` keeps its old body `{message, model, tool, thinking, history}` and adds an optional `chat_id`. The answer keeps every old field and adds `chat_id`, `user_message_id`, `message_id`, `model_requested`, `route_model`, `route_reason`, `route_role`, `route_pinned`, `auto_fallback`, `auto_pin`, `sampling` and `reply_details`. `model` in the answer is the model that answered.

**On page load.** `initChat` in `website\app.js` calls `GET /api/chat/list`; when chats exist it opens the newest one with `GET /api/chat/history` and draws every saved message. A refresh therefore keeps the conversation. The toolbar has a **New chat** button (`#chat-new`) and a **Recent chats** picker (`#chat-recent`); the old **Clear chat** button stays and now starts a new chat too (the old chat stays saved). The **Pick again** button (`#chat-pick-again`) is in the chat side block. `appendAssistantMessage` sets the page id `msg-<message_id>` and a `data-message-id` attribute on each reply block.

## 3. Good and Bad votes

**The buttons.** Under every assistant reply the page clones a small template (`#chat-reply-template` in `index.html`) and puts two real buttons there: **Good** (an up triangle and the word "Good", accessible name "Good reply") and **Bad** (a down triangle and "Bad", accessible name "Bad reply"). Each carries `aria-pressed`. A pressed button turns dark with a red underline bar; the pressed state is visible and is also spoken by screen readers. A **Clear vote** button appears beside them while a vote is set. Clicking Good on a Good reply, or Bad on a Bad reply, clears the vote; Good and Bad switch the vote. The buttons post at once; no text is required.

**The Bad box.** A Bad click saves the Bad vote at once and opens a small optional box under the buttons with six reason chips (`wrong`, `ignored an instruction`, `too long`, `wrong tool`, `unsafe or refused`, `other`), one optional text line (max 1000 characters), **Save** and **Skip**. Chips toggle; Save posts the Bad vote again with the picked reason and the text; Skip closes the box and keeps the Bad vote as it is. Nothing in the box blocks the vote or the chat.

**The route.** `POST /api/chat/vote` takes `{chat_id, message_id, value: "good"|"bad"|"clear", reason, comment}`. A bad value, an unknown reason or a comment over 1000 characters gets HTTP 400. On a Good or a clear vote the reason and comment are stored empty. The server stores one row per vote in `website\data\votes\votes.jsonl`.

**One active vote per reply.** Under a lock the server reads the whole vote file, finds the rows for the same `chat_id` and `message_id` that are not replaced and hold a Good or Bad value, and marks each one `replaced: true`, `replaced_by: <new vote id>` and a fresh `updated` time. Then it appends the new row and writes the file back. Old rows are never deleted: they stay as audit rows. A clear vote is appended as `value: "clear"`, `active: false`, and deactivates the earlier Good or Bad row, so the reply has no active vote afterwards.

**The fields in a vote row.** `vote_id` (starts with `vote-`), `created`, `updated`, `user` (always `owner`, the single local user), `value`, `reason`, `comment`, `tab` (`chat`), `chat_id`, `message_id`, `prompt_snapshot` (the user message before the reply), `response_snapshot` (the reply text), `prompt_hash` and `response_hash` (SHA-256 hex of those snapshots), `model_id` (the model that answered), `route_reason`, `sampling` (`{temperature: 0, seed: 42}`), `tokens` (total tokens of the reply), `elapsed` (seconds of the reply), `export_state` (`none`), `replaces` (the vote ID this row replaced, or null), `replaced`, `replaced_by` and `active`. The snapshots are read from the saved chat file. If a reply is not found, the vote is still saved with empty snapshots and hashes.

**Summary.** `GET /api/chat/votes/summary?tab=chat` returns `{ok, tab: "chat", good, bad, total}` and counts only active rows for that tab. The chat toolbar shows the same counts (`#chat-vote-summary`: "Votes: X Good · Y Bad · Z total") and the page refreshes them after every vote and after each reply. Votes are training data for later only: nothing trains from them in this pass and the fine-tuner is not touched. A single click is a label, not a preference pair; later training needs cleaner exports and checks (see [[Trainer Website]] for the fine-tuner side).

**Restoring votes.** When a chat is loaded, every reply gets its active vote drawn from `GET /api/chat/history` (`votes` map, and `vote` on each assistant message): the button is pressed and the reason and comment text show in its state line. The Bad box stays closed until a new Bad click.

## 4. Memory, J-Space and Graph panels under each reply

**What the server returns.** `POST /api/chat` builds `reply_details` from the tool results of that same request only. `collect_reply_details` in `scripts\website_service.py` reads each successful tool result (`ok: true`) and adds what it shows; a failed tool call adds nothing. The empty block has this shape:

- `memory`: `{items: [{id, text, score, why}], actions: {correct, remove}}`. `memory_search` rows become items with the fact ID, a short text, the best score found (rerank score, then score, relevance score or vector score, else null) and a "why" line such as 'Found by memory_search for "query" (rank 1)'. `memory_get` adds "Read by memory_get"; `memory_save` adds "Saved by memory_save"; `memory_update` adds "Updated by memory_update". `actions.correct` and `actions.remove` are true only when the memory tools `memory_update` and `memory_delete` were attached to this request, so Correct and Remove appear only when those existing memory tools can do the job.
- `jspace`: `{workspaces: [{id, task, step_count?}], steps: [{workspace, n, text, source}], count}`. `jspace_open` adds the workspace ID and task; `jspace_write_step` adds the written step with `source: "written"`; `jspace_read` adds the read steps with `source: "read"` (a step both written and read in the same request is listed once with source `written+read`); `jspace_list` adds workspaces. The count is the number of steps, or the number of workspaces when no step is listed.
- `graph`: `{notes: [{id, title, relation}], links: [{source_id, source, target_id, target, relation}], count}`. `graph_search` and `graph_get` add each returned note with "matched note" (seed) or "linked note, N hop(s) away", and each edge on the returned paths with the titles of its two ends (for example "Orchid Room -[keeps]-> Hidden store"). `graph_add_note` adds "note added", `graph_add_link` adds a link, `graph_update_note` adds "note updated". The count is notes plus links.

When no tool ran, all three lists are empty, `count` is 0, both actions are false, and the page shows no panel buttons for that reply.

**The buttons.** Each reply block gets three real disclosure buttons inside the cloned template: **Memory**, **J-Space** and **Graph**. Each starts hidden and closed: `aria-expanded="false"`, `aria-controls` pointing at its panel id, and the panel itself has the `hidden` attribute. `wireReplyFoot` in `app.js` shows a button only when its panel has items and puts the count in the label and the accessible name: "Memory 2" with "Memory, 2 items", "J-Space 3", "Graph 5". A visible arrow character turns a quarter turn when the panel opens. Enter and Space press a button, so both keys toggle; a click does the same. The panels open inline under the reply and push the tool-call block down.

**Order inside a reply.** Bubble, then the reply foot (vote buttons, optional Bad box, panel buttons, open panels), then the existing `.msg-tools` block (the closed `<details>` per tool call, unchanged), then the existing meta line (model, tool, seconds, rounds, tokens, thinking) with the route badge.

**Memory Correct and Remove.** When `memory.actions` allows it, each memory item gets **Correct** and **Remove** buttons. Correct opens a one-line input with the item text and **Save correction** / **Cancel**; Remove asks nothing further and marks the item "(removed from memory)". Both call the new route `POST /api/chat/memory/edit` with `{action: "update"|"delete", fact_id, text}`. The server sends that call to the memory service's existing tools `/tools/memory_update` and `/tools/memory_delete`, so the change goes through the same path a model tool call uses (re-embedding on update, delete with chunks and links on delete). No new memory capability was added.

**No extra panel for other tools.** The design notes mention reasoning and sources in other chat pages; this chat has no streaming and no separate reasoning panel in pass 97, so no such panel exists here. The three panels are Memory, J-Space and Graph only.

## 5. Page safety and kept ids

The page keeps its CSP rules: script only from the site, no inline script and no inline event handlers. The reply parts come from the `<template id="chat-reply-template">` element; the script clones it and attaches every listener with `addEventListener`. The template markup is static: the three panel buttons carry `aria-expanded="false"` and `aria-controls="reply-panel-memory"`, `reply-panel-jspace`, `reply-panel-graph`, and the three panels carry `hidden`; when cloned, the script gives each clone its own ids (`reply-panel-memory-<message_id>` and so on) so two replies never share an id.

All old ids stay: `chat`, `chat-model`, `chat-tool`, `chat-thinking`, `chat-status`, `chat-clear`, `chat-messages`, `chat-empty`, `chat-form`, `chat-input`, `chat-send`, and every other tab id. New ids: `chat-new`, `chat-recent`, `chat-pick-again`, `chat-model-note`, `chat-vote-summary`, `chat-reply-template` (plus `typing-msg` and `msg-<message_id>` made while running). The 8-tab order is unchanged. Chat still works with Tool service = No tools and with any pinned model ID.

## 6. Tests and evidence

The pass 97 checks sit at the end of `scripts\finetune_bench_test.py` (section 13) and run against a real `WebsiteService` on a temp port with small fake llama-swap, memory, J-Space and graph stubs, so no model is loaded. They cover: the Auto rule for every trigger (code block, file path, stack trace, coding word, size over the soft limit, history at the cap), the config block, the first pick and the kept pin over HTTP, Pick again, the missing-role fallback, the load-error fallback with its plain sentence, the pinned-model and no-tools path, the three panel blocks, the empty block without tools, memory Correct and Remove through the memory tools, saved chat files and the list and history routes, one active vote with the replaced row kept, vote row fields and hashes, clear and validation, vote restore and summary, the page markup (Auto option first, old ids, new ids, panels collapsed with `aria-expanded="false"`, no inline handlers), the script and style hooks, the new endpoints in `/docs`, data never served, and bad chat IDs or model IDs refused. Counts and logs are in `GamePlan\97-chat-modes-votes-panels.md` and `logs\pass97-bench-pass97-only.txt`.

## Links

- [[Trainer Website]]
- [[Server and Ports]]
- [[Memory Overview]]
- [[J-Space]]
- [[Graph and Graph RAG]]
- [[Benchmarks]]
- [[Words List]]
- [[Index]]

## Pass 103a: composer row, tools, reasoning and endpoints

- **One composer row on 02 Chat:** Model, Reasoning, Project and Tools sit beside the message box with Send. Model shows `Auto` plus every local model and every endpoint model grouped by source; Reasoning offers Auto, Low, Medium, High, Ultra and Bubba with one-line hints and marks Default; Project defaults to `None` and links the chat to a coding project (saved on the chat, reopened linked); Tools offers `Auto`, `All`, Memory, J-Space, Graph and No tools.
- **Auto and All changed:** `Auto` now attaches every service the message could need (memory and graph always; J-Space when the message asks about earlier steps or says "last time") and lets the model choose which to call; `All` attaches memory, J-Space and graph together. The old keyword pick of one service is gone. The reply meta line shows `tools attached: ...`. There is no web tool.
- **Reasoning tiers on 02 Chat:** the reasoning select sends `reasoning` (auto, low, medium, high, ultra, bubba) to `/api/chat`; Low to Ultra apply the same round and output budgets as coding, and the reply meta line shows the tier. Auto keeps the old plain chat behaviour. On an endpoint model, Bubba falls back to Ultra with a plain note unless the endpoint is our own loopback front door on port 8080.
- **Endpoint models:** chat-completions compatible endpoints added on 04 Models appear in the Model picker marked by source and are called through the same chat-completions compatible client; the API key stays local and masked (last four characters) and is never logged. Project-linked chats get the project folder, file tools, memory namespace `project:<id>`, `BUBBA.md`, Change log and approval mode.
- **Quick Prompts gone:** the Quick Prompts panel and `.prompt-chip` code are removed; the slash command menu (`/` at the start of the input) and the shared `Edit commands` form replace them. Checks at pass 103a: `scripts\website_commands_test.py` 46/46 PASS (current count below), `scripts\coding_chat_test.py` 112/112 PASS (108/108 at pass 103a), `scripts\website_theme_test.py` 38/38 PASS (35/35 at pass 103a); 20 QA screenshots viewed. See `GamePlan\103a-composer-and-commands.md` and [[Trainer Website]].
- **Pass 122:** pass 118 changed an unknown slash command so Enter sends it as a plain chat message; pass 119 saw 45/46 because the Node check still expected Enter to do nothing; pass 122 fixed that check and added a plain-chat route check (47 checks at that time). See `GamePlan\122-website-commands-test.md`.
- **Current count (pass 123):** `scripts\website_commands_test.py` 51/51 PASS. `/clear` now clears the chat messages only and keeps the model, reasoning, tool and project picks (the `/clear` help text is "Clear the chat messages (keep model, reasoning, tool and project picks)"). Leading-text commands match in any case, so `/PLAN my task` works like `/plan`. Unknown commands in any case still send as a plain message. See `GamePlan\123-command-fixes.md`.

## Pass 103b: history list, search and per-chat picks

Pass 103b (2026-12-27) added a real history panel on the left of 02 Chat (`#chat-hist`). It lists every saved chat newest first, grouped Pinned, Today, Yesterday, Previous 7 days and Older, with the title, a small time and the active mark. **New chat** sits at the top, **Archived** swaps to archived chats, and **Show older** loads pages of 50 (server `GET /api/chat/list?limit=50&offset=...`). Each row has a "..." menu: Rename (inline, Enter saves, Esc cancels), Pin/Unpin, Archive/Restore and Delete. Archive keeps every message and memory row; Delete first asks the server what will be erased and requires the word `DELETE` typed, then erases the chat file, its votes, change-log rows for that chat, mission records and calls memory `/tools/memory_delete_session` for its namespaces; a chat with a running turn cannot be deleted. **Search all chats** (two or more letters) runs a plain case-insensitive keyword search over every saved message in both tabs, including archived chats and coding projects, marks the matched words in `<mark>`, and opens the chat at that message (`message_id`, `is-jump`). The Model, Reasoning, Tool service and linked Project choices are saved per chat as `prefs` records and restored on reopen; the last picks are saved as the new-chat defaults (`website/data/chat/defaults.json`), so a brand new chat starts on Auto/Default/None until the user changes a pick. Ctrl+K focuses search and Ctrl+N starts a new chat. The existing `GET /api/chat/history?chat_id=` response now also carries `prefs`, `pinned`, `archived` and `defaults_picks`; new routes are `GET /api/chat/prefs`, `GET /api/chat/search`, `GET /api/chat/delete-info`, `POST /api/chat/action`, `POST /api/chat/prefs` and `POST /api/chat/delete` (all loopback only, listed in `/docs`). See [[Trainer Website]] and `GamePlan/103b-history-and-search.md`.

## Pass 131b: Modes and streaming Chat

Pass 131b adds a Mode row above the Model row on both Chat and Coding (Auto plus Modes A to D), automatic rule-based mode choice sticky per chat, a mid-reply model switch in Chat, streaming replies through `POST /api/chat/stream`, and a Chat Stop button plus Escape that stop the server-side turn. The reply foot now also carries the mode and model line with its plain-word reason; the "no streaming" note above applied to pass 97 only. See [[Bubba Modes and Stop]].

## Pass 133: Chat approval picker, change footer, clearer labels

Pass 133 adds an **Approval** picker to the Chat composer (`#chat-acceptance`: ask every time, ask once per action type, or auto) next to Project and Agent, saved with the chat picks like the other pickers. When a linked-project chat reply leaves file changes waiting, the reply shows a footer with each change path, **Keep** and **Undo** buttons, and an **Open Coding > Changes** link; Keep applies a pending change, Undo rejects it or puts the old text back. The reasoning picker shows a visible note if its level list fails to load (before, the reason was only in the tooltip), and the empty state says Auto picks a local model and Chat is text-only. **Clear chat** is now **New chat** and says the old chat stays in History. **Agent Hub** chats use one stable id per agent (`agent-<id>`), keep their own history across a page refresh, load that history when the agent is opened, stay out of Chat history and search, get a **Stop** button (`#agents-chat-stop`, calls `/api/chat/stop`), delete saved data after a confirm, and never overwrite Chat defaults; an agent's `agents.md` text now goes into the model system prompt for Agent Hub chat and for sub-agent picks. The tab badge is hidden and the neutral label is **Template** (header count **N on template** or **All edited**). See [[Agent Hub]].

## Pass 141: compact normal chat composer

Pass 141 gives 01 Chat the same compact layout pass 139 gave 03 Coding. `#chat-main-row` holds only **Mode**, **Model**, **Reasoning** and **Send**. One closed `<details id="chat-more">` (summary **More**) holds Agent, Tools, Project, Approval, Token limit, the mode hint, the reasoning note, the mode model/context fold, the model fit note, the skills line, the model note, Pick again, FreeDive, Orchestrate and its help line, Edit commands, Browser, Computer Use and Stop. Duplicate hints are gone, `.chat-messages` keeps a usable minimum height (160px, 140px on phones), and Send is never clipped. All normal chat features and ids are unchanged. Real headless browser shots at 430, 390, 1366 and 1920 wide are in `logs/qa/pass141/` (`chat-141-*.png` and `chat-141-*-more.png`); metrics are in `logs/pass141-browser.json`. Tests: `scripts/pass141_test.py` (33/33) and `scripts/qa_141_browser.py` (`ok: true`, console clean). Report: `GamePlan/141-agents-and-compact-chat.md`.

## Pass 142a: live walk rows 1 and 6

01 Chat verified on a fresh stack: empty state, message send and streaming, Stop, Escape (status line keeps "Stopped by you. The text so far is kept."; a finalize path used to overwrite it with a Done line), and the compact composer (main row Mode, Model, Reasoning, Send; other controls hidden in the closed More fold at 1366 and 430 wide; Send visible at both). Mode A to D, manual model, Off and Auto checked on Chat and Coding with badge and reason lines. Details: `GamePlan/142a-user-test.md`.
