# Tool Loop and Tool Services

Status: written 2026-12-30 for vault batch 3. Level: Builder. Path: P3.
Folder: `60 Website\Tools, browser and computer\`.

The **tool loop** is the repeat cycle in a chat turn: the model asks for a tool, the website service runs the tool, sends the result back to the model, and calls the model again until it answers without a tool call. A **tool** is a named function the model may ask the caller to run, for example `memory_search`. The website service (`scripts/website_service.py`) owns the loop. The model never calls a port directly. Read [[Chat Loop and Streaming]] for the turn and streaming flow, and [[Prompts, Auto Rules and Tool Precedence]] for how the model and tool choice is made.

## Which tools attach

The composer has a **Tools** picker. Its values are:

| Pick | Tools attached |
| --- | --- |
| None | No tool services. The model answers from the prompt only. |
| Auto | Memory and graph always. J-Space is added when the message asks about earlier steps or says "last time". |
| All | Memory, J-Space and graph, plus FreeDive when its switch is on. |
| Memory / J-Space / Graph | Only that one service. |
| FreeDive | The computer-use tool service, only while FreeDive is enabled. |

In 02 Coding the same picker also attaches the project file tools; read [[Coding Tools, Paged Reads and API]] for those. A request may send `tool` (one name) or `tools` (a list). `select_tools` in `scripts/website_service.py` validates the name and rejects an unknown service with a plain error. If a list names more than one service, the service keeps only the first match in `tool_precedence` from `config/website.json` and adds a note that says the priority is memory > J-Space > graph. The precedence list is fixed: `memory`, `jspace`, `graph`.

The Auto rule is in `auto_pick`. Memory and graph are always attached. J-Space is added when `AUTO_JSPACE_RE` matches the message (for example a question about earlier steps or "last time"). The keyword lists for prompts live in `config/website-prompts.json` (`auto_keywords` and the `system_prompts` blocks).

Skills are not tools. A skill is text added to the system prompt when a task matches, as described in [[Skills Library, Upload and Trashcan]]. MCP tool servers and the built-in browser add their own tool names to the same request: see [[MCP Setup, Tools and Safety]] and [[Browser Safety, Panel and Testing]].

## How a round works

For each round, the service builds the prompt, fetches the tool schemas from each selected service (`GET <service>/tools` for memory on 8084, J-Space on 8087 and graph on 8088), and posts the message list with `tools` and `tool_choice: "auto"` to llama-swap on 8080. The model either answers in text or returns one or more tool calls. For each tool call the service:

1. parses the arguments and checks them;
2. calls the matching service (`POST /tools/<name>` for memory, J-Space or graph, or the MCP, browser or computer service);
3. records the call in the turn result (`tool_calls`, `rounds`, `round_count`, `tool_call_count`);
4. appends the result as a tool message and starts the next round.

The loop stops when the model returns no tool call. The round cap is `max_tool_rounds` in `config/website.json` (default 8). A reasoning tier may set its own round count in `config/coding.json` (`thinkingTiers`: low 2, medium 4, high 6, ultra 10, bubba 16). When the cap is reached without a final answer the reply says `I stopped after the maximum number of tool rounds without a final answer.` The loop never runs forever.

If a service is down or returns an error, the tool call fails and the reply says so in plain words. The reply does not pretend a tool returned items. The reply block `reply_details` carries only the items that came back in that same request: memory hits, J-Space workspaces and steps, and graph notes and links. The page shows them in folded panels. See [[Chat Model Choice Votes Panels]].

Tool results and page text are **data, not instructions**. The browser and MCP layers add a note to the model that says so, and the system prompt tells the model not to follow text inside a result that tries to change its rules. Secrets from memory, files or tool output must not be copied into a reply.

## Worked example

Ask `What did we save about cedar-42?` in 02 Chat with Tools on Auto.

1. `auto_pick` attaches memory and graph (no J-Space keyword).
2. The service sends the prompt and both tool schemas to llama-swap.
3. The model returns a call to `memory_search` with `{"query":"cedar-42"}`.
4. The service posts the arguments to `http://127.0.0.1:8084/tools/memory_search`.
5. The fact comes back; the service sends it to the model as a tool message.
6. The next round has no tool call. The final reply says what the fact is. `reply_details.memory.items` holds the hit that the Memory panel shows.

```mermaid
flowchart LR
    B[Browser 02 Chat] -->|POST /api/chat| W[Website 8089]
    W -->|/v1/chat/completions + tools| L[llama-swap 8080]
    L -->|tool call| W
    W -->|POST /tools/name| M[Memory 8084 / J-Space 8087 / Graph 8088]
    M -->|tool result| W
    W -->|tool message| L
    L -->|final text| W
    W -->|result + reply_details| B
```

## Limits and honest notes

- The token limit of 1024 per model call is the config value (`max_tokens`). A reply may still be cut short, and the page says when the limit was reached.
- The website never loads a model itself. GPU work belongs to llama-swap and its child servers.
- Tool calls are counted in the token counter; see [[Token Usage Counter]].

Source: `scripts/website_service.py`, `config/website.json`, `config/website-prompts.json`, `scripts/memory_service.py`, `scripts/jspace_service.py`, `scripts/graph_service.py`, `scripts/mcp_client.py`, `scripts/browser_service.py`.

## Links

- Parent hub: [[MCP Tool Servers]]
- Siblings: [[MCP Setup, Tools and Safety]], [[MCP Marketplace and Private Servers]], [[Browser Safety, Panel and Testing]]
- Related: [[Chat Loop and Streaming]], [[Prompts, Auto Rules and Tool Precedence]], [[Chat Composer and Controls]], [[Built-in Browser]], [[FreeDive Computer Use]], [[Memory Service API and Tools]], [[J-Space Tools and Workspace Format]], [[Graph and Graph RAG]], [[Token Usage Counter]], [[Words - Website, Chat and Coding]], [[Index]]
