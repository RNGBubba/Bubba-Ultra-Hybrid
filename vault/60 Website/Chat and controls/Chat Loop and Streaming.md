# Chat Loop and Streaming

Part: Website. Folder: `60 Website\Chat and controls\`. Written for vault batch 1 (2026-12-29) from the live code in `scripts\website_service.py`, `website\app.js` and `config\website.json`. No model was loaded for this note.

This note explains what happens after you press **Send** in the **02 Chat** tab. It covers the chat loop (the model, the tools and the second model call), the saved chat record, and the streaming path that shows the reply as it grows. Read [[Chat Composer and Controls]] for the buttons, [[Prompts, Auto Rules and Tool Precedence]] for how the model and tools are picked, and [[Trainer Website]] for the whole site.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Chat loop | The repeat cycle where the model asks for a tool, the service runs the tool, sends the result back, and calls the model again until the model gives a final answer. |
| Tool | A named function the model may ask the caller to run, for example `memory_search`. The model writes a tool call; the caller runs it. |
| Client-side tool | A tool the caller runs. Here the website service is the caller, and the three local tool services do the work: memory on 8084, J-Space on 8087 and graph on 8088. |
| Tool round | One model call plus the tool calls it asked for. The limit here is 8 rounds (`max_tool_rounds`). |
| llama-swap | The local front door on port 8080. It accepts `POST /v1/chat/completions`, loads the model that fits the request, and gives the reply back. |
| NDJSON | Newline-delimited JSON: one small JSON object per line. The streaming answer uses it so the page can read one event at a time. |
| Delta event | One stream line of the form `{"type":"delta","text":"..."}`. Each delta holds the next piece of reply text. |
| Done event | The last stream line, `{"type":"done","result":{...}}`. The result has the same shape as a normal `POST /api/chat` answer. |
| Error event | A stream line `{"type":"error","ok":false,"error":"..."}` with a plain sentence for the page. |
| Mode | The speed and size rule set: A Quick, B Standard, C Deep, D Max. See [[Bubba Modes and Stop]]. |
| Auto | A model or mode choice that lets the server pick for the message. |
| Chat record | One JSONL file under `website\data\chat\<chat_id>.jsonl` that holds the messages and settings of one chat. |

## The plain path (no tools)

1. You type a message and press **Send**.
2. The browser sends `POST /api/chat` as JSON with the message text, the picked model, tool setting, reasoning setting, recent history and the chat id. New messages are also sent to `POST /api/chat/stream` when the page wants pieces as they arrive.
3. `scripts\website_service.py` checks the request: Host must be `127.0.0.1`, Origin must be the site's own page, Content-Type must be `application/json`, and the message must be at most `max_message_chars` (8000) characters.
4. The server picks the mode and model (see [[Prompts, Auto Rules and Tool Precedence]] and [[Bubba Modes and Stop]]) and cuts the old chat down to `max_history` (8 messages).
5. The server calls llama-swap on `http://127.0.0.1:8080/v1/chat/completions` with `max_tokens` 1024 and a 300-second `chat_timeout_s`. When the reply has no tool call, that is the answer.
6. The service saves a user record and an assistant record to the chat file, with the model name, route reason, rounds, round count, wall time and token usage.
7. The page draws the reply with its meta line, vote buttons and folded detail panels. A failed reply is shown in plain words and no assistant record is saved.

## The loop with tools

When the model asks for a tool, the reply carries a tool call instead of plain text. The service runs that call itself, sends the result back as a `role: "tool"` message, and calls the model again. This repeats until the model answers without a tool call or the round counter reaches 8. At 8 rounds the answer says the round limit was reached; the loop never runs forever.

The tool precedence is fixed in `config\website.json`: memory, then J-Space, then graph. Tools in that order are attached to the model call. The browser never calls ports 8084, 8087 or 8088; only the website service does, on the server side.

```mermaid
sequenceDiagram
    participant B as Browser (8089 page)
    participant W as Website service (8089)
    participant L as llama-swap (8080)
    participant M as Memory (8084)
    participant J as J-Space (8087)
    participant G as Graph (8088)
    B->>W: POST /api/chat (or /api/chat/stream)
    W->>L: POST /v1/chat/completions + tool list
    L-->>W: tool call (for example memory_search)
    W->>M: POST /tools/memory_search
    M-->>W: tool result
    W->>L: POST /v1/chat/completions + tool result
    L-->>W: final answer text
    W-->>B: done event with result (or NDJSON deltas first)
```

## Streaming

`POST /api/chat/stream` answers with `Content-Type: application/x-ndjson; charset=utf-8`. The server writes one JSON line per event and flushes it:

- `{"type":"delta","text":"..."}` while the model writes a piece of text.
- `{"type":"done","result":{...}}` at the end, with the same `result` object as `POST /api/chat`.
- `{"type":"error","ok":false,"error":"..."}` when the turn fails before it finishes.

The Stop button sends `POST /api/chat/stop`. The server marks the turn as stopped and cuts the model call, so a long reply ends at once and a stopped turn does not send queued messages automatically (see [[Message Queue]]).

## Worked example

Ask: "What did we save about cedar-42?" with Tools on Auto.

1. The Auto tool rule attaches memory and graph tools (the message has no J-Space key words).
2. The model calls `memory_search` with `{"query":"cedar-42"}`.
3. The website service validates the arguments and posts them to `http://127.0.0.1:8084/tools/memory_search`.
4. The fact comes back; the service sends it to llama-swap as a tool message.
5. The second model reply says what the fact is. The result carries `tool_calls`, `rounds`, `elapsed_s` and `reply_details.memory.items`.
6. The page shows the answer, a small mode line and a folded Memory panel listing the fact found in that same request. The chat file gets both messages.

If the memory service is down, the tool call fails and the reply says so in plain words; it does not pretend a tool returned items. See [[Chat Model Choice Votes Panels]] for the vote and panel records.

## Limits and honest notes

- The token limit of 1024 per model call is the config value; a reply may still be cut short, and the page says when the limit was reached.
- Thinking or reasoning mode adds tokens and time to each round. Reasoning is set by the Reasoning picker (`config\coding.json` tiers low, medium, high, ultra, bubba; the chat picker adds Auto).
- The website never loads a model itself. The GPU work and the memory cost belong to llama-swap and its child servers.

## Links

- Parent hub: [[Trainer Website]]
- Siblings: [[Chat Composer and Controls]], [[Prompts, Auto Rules and Tool Precedence]], [[Chat History, Projects and Pins]], [[Chat Attachments and Images]], [[Message Queue]], [[Edit Resend, Branches and Reply Versions]], [[Slash Commands]], [[Model Picker and Search]]
- Related: [[Chat Model Choice Votes Panels]], [[Bubba Modes and Stop]], [[Token Limits and Resume]], [[Memory Overview]], [[J-Space]], [[Graph and Graph RAG]], [[Server and Ports]], [[Index]]
