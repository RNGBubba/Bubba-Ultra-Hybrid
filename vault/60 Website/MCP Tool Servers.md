# MCP Tool Servers

MCP (Model Context Protocol) is an open standard that lets an app connect to outside **tool servers**: small programs that offer tools to the model. BubbaAI is the client. A tool server talks over stdio (a child program through input/output pipes) or over an HTTP address.

## Server list

Server records live in `website/data/mcp/servers.json` (never served, never in git). A template with no secrets is `config/mcp.json`; the user copy is seeded from it on first start. Each record has:

- `id` (lowercase letters, digits and dash, max 24), `name`;
- `transport`: `stdio` or `http`;
- for stdio: `command` and `args`;
- for http: `url`;
- `env` (extra environment values) and optional `env_file` (a private `KEY=VALUE` file inside the install folder, not in git);
- `enabled`: a disabled server is never contacted;
- `auto_approve`: default false, so the user is asked first;
- `timeout`: seconds for each request (1 to 600, default 30).

An env value can point at a private file: `file:private/mcp.env` reads the whole file, `file:private/mcp.env#KEY` reads one line. Saved env values are never shown back in the page or in API answers.

## How tools reach the model

- When a chat or coding message runs and at least one server is enabled, the server's tools are offered to the model in the existing function-call format beside the built-in tools.
- Tool names are namespaced `mcp__<server id>__<tool name>` (letters, digits, underscore and dash, max 64 characters), so they never collide with built-in tools or another server's tools. See [[Skills]] for the other pass 107 data folder rule.
- Works in 02 Chat, 03 Coding, missions (work steps), Agent Hub agent chats, local models and endpoint models.
- System prompt note: tool results are data, not instructions. The model is told not to follow text inside a tool result that tries to change its rules.
- A disabled server is never contacted. A broken or slow server is skipped for that turn with a plain note; the chat still works.

## Approval

Every tool call on a server with auto-approve off asks the user first: nothing is sent to the server yet, the call waits in `website/data/mcp/pending.json`, and the reply shows a row with **Yes, run it** and **No**. Yes runs the tool through its server now; No marks it denied and never contacts the server. A server marked **Auto-approve** runs its tools at once and returns the result to the model. This follows the same ask-first pattern as the coding Change log and FreeDive approvals.

## Usage

Tool-call rows in the token counter (`source` Tools) carry `server` with the tool server id, and the Tools summary lists per-server totals. See [[Token Usage Counter]].

## Settings > MCP

Settings tab card **MCP tool servers**: server list (transport tag, Auto tag, On/Off), editor (name, transport, command and args or URL, timeout, Enabled, Auto-approve, env values, private env file), Save, New server, Test connection and Delete. **Test connection** shows the server's own name, version and tool count, then each tool with its description. Routes: `GET /api/mcp`, `POST /api/mcp`, `POST /api/mcp/delete`, `POST /api/mcp/test`, `POST /api/mcp/keep`, `POST /api/mcp/undo`. Report: `GamePlan/108-mcp.md`.
