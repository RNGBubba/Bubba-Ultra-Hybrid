# Prompts, Auto Rules and Tool Precedence

Part: Website. Folder: `60 Website\Chat and controls\`. Written for vault batch 1 (2026-12-29) from `config\website-prompts.json`, `config\website.json`, `scripts\website_service.py` and `scripts\modes.py`. No model was loaded for this note.

Three config files decide how the website talks to a model: the system prompt text, the Auto rule that picks a model role, and the tool precedence that decides which tools are attached and in what order. This note explains each one, shows where to change it, and warns what needs a restart. Read [[Chat Loop and Streaming]] for the turn itself and [[Model Picker and Search]] for the picker controls.

## Words used here

| Word | Plain meaning |
| --- | --- |
| System prompt | The hidden instruction text sent before the chat so the model knows its job and the answer style. |
| Auto role | The job name Auto picks for a message: `general` (everyday talk), `coding` (code help) or `long` (long text or a long chat). |
| Context soft limit | A character count in `config\website.json` (`auto.context_soft_limit`, 6000). When the message plus history is longer, Auto picks the `long` role. |
| History cap | The most old messages sent with a request (`max_history`, 8). |
| Tool precedence | The fixed order of tool services: memory, then J-Space, then graph. |
| Tool flags | Per-request true or false switches that say which tool services may be attached. |
| Keyword list | Words in `config\website-prompts.json` that turn a tool or system prompt on for a message. |
| Mode | The speed and size tier (A to D) chosen by the Mode rules or by hand. See [[Bubba Modes and Stop]]. |

## System prompts: `config\website-prompts.json`

The file holds plain text strings:

| Key | Used for |
| --- | --- |
| `plain_system` | Base prompt when no service prompt block is attached and the chat is not linked to a coding project. |
| `coding_system` | Base prompt when the chat is linked to a coding project (02 Coding, or a Chat linked to a project). |
| `system_prompts.memory` | Extra instruction block added when memory tools are attached. |
| `system_prompts.jspace` | Extra instruction block added when J-Space tools are attached. |
| `system_prompts.graph` | Extra instruction block added when graph tools are attached. |
| `auto_keywords.memory`, `auto_keywords.jspace`, `auto_keywords.graph` | Keyword lists required in the file and checked when the prompts load. The current Auto tool rule (`auto_pick`) does not read them: Auto always attaches memory and graph, and adds J-Space only when `AUTO_JSPACE_RE` matches. |

`load_prompts()` reads the file when the website service starts. Edit the file, then restart the website service so it reads the new text. The service validates the JSON on load; a broken JSON file stops the service with a plain error instead of silently using an empty prompt.

**How the system prompt is put together:** for a chat linked to a coding project, the base is `coding_system_prompt` (from `coding_system`), followed by the capped project context text when there is one, then the attached service blocks. For any other chat, if at least one service prompt block is attached, the system prompt is those blocks joined by blank lines and `plain_system` is not added; `plain_system` is used only when no service block is attached. An MCP note is appended when MCP tools are attached, and a browser note when browser tools are attached.

## Auto model roles: `config\website.json`

```json
"auto": {
  "roles": {"general": "bubba-4b", "coding": "bubba-4b-coding", "long": "bubba-4b-256k"},
  "context_soft_limit": 6000
}
```

When the Model picker is on Auto, `auto_role_rule` checks the message in a fixed order and returns a role with a short reason:

1. A code block (three backticks) -> `coding`.
2. A stack trace (`Traceback (most recent call last)`, a `File "...", line N` line, or `at name(`) -> `coding`.
3. A file path or a file name with a code or text extension -> `coding`.
4. A coding word (`debug`, `refactor`, `compile`, `unit test`, `error`, `traceback`, or a close form) -> `coding`.
5. The message plus sent history is longer than the soft limit -> `long`.
6. The sent history is at the cap of 8 messages -> `long`.
7. Otherwise -> `general`.

The pick is pinned to the chat: later Auto messages keep the same model until you press **Pick again** or choose another model. If the role's model fails to load on the first round, the server tries the general model once and writes that fallback into the reply's route sentence. Full details and the vote records are in [[Chat Model Choice Votes Panels]]; the separate Mode rules (A to D, with its own weights and fallback order) are in [[Bubba Modes and Stop]].

## Tool precedence and Auto tool flags

`config\website.json` holds `tool_precedence`: `["memory", "jspace", "graph"]`, and `TOOL_KEYS` in `scripts\website_service.py` is the same set. Every selected tool list is built in that order, so memory tool definitions come first, then J-Space, then graph. When two services could answer the same question, the router and prompts treat memory as the first choice, then J-Space, then graph. No tool name collides: the graph service uses `graph_get` and the memory service uses `graph_lookup`.

The Tools picker in the composer has these settings:

| Tools setting | What is attached |
| --- | --- |
| `auto` | `auto_pick` always attaches memory and graph tools, and adds J-Space when the text matches the remembered-steps pattern in `AUTO_JSPACE_RE` (phrases like "earlier steps", "last time", "the steps we saved"). |
| `all` | All three services: memory, J-Space and graph, in precedence order. |
| `none` | No tools. The model answers from the message and history only. |
| `memory`, `jspace`, `graph` | Only that one service. |

The tool list is attached to each model call in the loop. The model may ask for zero, one or several calls per round, up to 8 rounds total (see [[Chat Loop and Streaming]]). A tool that is not attached cannot be called: the website service only runs calls whose names are in the attached list.

```mermaid
flowchart TD
    A[User message] --> B{Tools picker}
    B -->|auto| C[Memory + graph tools<br/>J-Space when pattern matches]
    B -->|all| D[Memory, J-Space, graph]
    B -->|single service| E[That service only]
    B -->|none| F[No tools]
    C --> G[Order: memory > J-Space > graph]
    D --> G
    E --> G
    A --> H{Auto model rule}
    H -->|code block, stack trace, path, coding word| I[coding: bubba-4b-coding]
    H -->|over soft limit or history at cap| J[long: bubba-4b-256k]
    H -->|otherwise| K[general: bubba-4b]
```

## Worked example

You type: "Refactor this file. Earlier steps are in J-Space." and attach a code block.

1. The Auto model rule sees a code block first, so it picks the `coding` role (`bubba-4b-coding`) and the reply's route line says why.
2. Tools is on Auto. Memory and graph tools attach, and the phrase "Earlier steps" matches the J-Space pattern, so J-Space tools attach too, last in the order.
3. The chat is not linked to a coding project, so the system prompt is just the two attached service blocks (memory and J-Space) joined by blank lines; `plain_system` is not added in that case. The model answers and the meta line names the coding model that answered.
4. If you change `system_prompts.graph` in `config\website-prompts.json`, restart the website service for the change to take effect. Editing `auto_keywords` alone does not change which tools attach, because the current `auto_pick` rule does not read those lists.

## Practical rules

- One place per setting: prompts and keywords in `config\website-prompts.json`, roles, soft limit and precedence in `config\website.json`, Mode rules in `scripts\modes.py` (with values exposed under Settings > Modes).
- Invalid config fails loudly at start. The generator and the service reject a precedence list that does not hold memory, J-Space and graph once each.
- The model can only call attached tools. Changing the Tools picker changes what is attached for that request, not what other chats see.

## Links

- Parent hub: [[Trainer Website]]
- Siblings: [[Chat Loop and Streaming]], [[Model Picker and Search]], [[Chat Composer and Controls]], [[Chat History, Projects and Pins]], [[Slash Commands]]
- Hub: [[Chat Model Choice Votes Panels]]
- Related: [[Bubba Modes and Stop]], [[Settings]], [[Memory Overview]], [[J-Space]], [[Graph and Graph RAG]], [[Index]]
