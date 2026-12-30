# FreeDive Orchestrator and Modes

Status: written 2026-12-30 for vault batch 3. Level: User and Builder. Path: P2 and P3.
Folder: `85 Computer Use\`.

The **orchestrator** is a small project manager inside the website. It splits one goal into ordered **steps**, gives each step to an **Agent Hub** agent, and returns one short row per step that says which agent ran, which model it used and what it did. It has two **modes**: with FreeDive on it can also run PC tool steps; with FreeDive off it still runs coding and agent steps and marks PC steps as needing FreeDive. Source: `scripts/freedive_orchestrator.py`, wired in `scripts/website_service.py`. Terms: [[Words - Website, Chat and Coding]].

Feature view: [[FreeDive Computer Use]]. Setup: [[FreeDive Architecture and Setup]]. Safety: [[Computer Use Safety, Consent and Emergency Stop]].

## The two modes

| Mode | When | What runs | Result label |
| --- | --- | --- | --- |
| `freedive` | FreeDive is on and consent is saved | Agent steps and PC tool steps | "FreeDive is on: Orchestrate delegates to agents and sub-agents and can also control the PC (screen, mouse, keyboard, apps)." |
| `agents_only` | FreeDive is off, not consented, or not installed | Agent steps and coding steps. A tool step is marked `needs_freedive`. | "FreeDive is off: Orchestrate works for coding and agent work. Turn on FreeDive for full control of the PC (screen, mouse, keyboard, apps)." |

`available()` checks two things: the bridge is enabled and the saved state has `consent` true. The response includes `available`, `freedive` and `agents_only: true` in both cases: the orchestrator itself always works, only the PC tool steps depend on FreeDive.

## How a goal becomes steps

```mermaid
flowchart TD
    A[Goal text] --> B[split_goal]
    B --> C[Lines and sentences become steps]
    C --> D{Line starts with tool:}
    D -->|yes| E[kind tool]
    D -->|no| F[kind agent plus pick_agent role match]
    E --> G[maxTurns cap from config/freedive.json]
    F --> G
    G --> H[Run each step in order]
    H --> I[One row per step: agent, model, did, status]
```

- `split_goal()` breaks the goal at newlines, list markers, semicolons and sentence ends.
- A line that starts with `tool:` becomes a **tool step**. Its first word after `tool:` names the tool.
- Every other line becomes an **agent step**. `pick_agent()` picks a custom agent by its own name or role words first, then matches built-in role keywords: `reviewer` for review words, `qa` for test words, `code` for build words, `security` and `vulnerability_checker` for safety words, `critic`, `user_tester` and `brain` as the fallback.
- `maxTurns` from `config/freedive.json` caps how many steps one task may take. In the shipped config that is 8.

## Worked example

Goal typed in Chat:

```text
Review the login handler for weak checks. Test the fix idea.
```

With the shipped path and no custom agent name match, step 1 is an agent step for `reviewer` (the word "review" matches) and step 2 is an agent step for `qa` (the word "test" matches). With FreeDive off, both still run as agent steps. If the goal instead had a line `tool: freedive_screenshot`, that step would come back like this while FreeDive is off:

```json
{
  "n": 3,
  "text": "tool: freedive_screenshot",
  "kind": "tool",
  "agent": "FreeDive tool",
  "model": "",
  "did": "FreeDive is off. This PC tool step needs FreeDive on.",
  "status": "needs_freedive"
}
```

The reply also has `ok`, `goal`, `steps`, `delegation_rows` (the same rows), `rows`, `stopped`, `step_count`, `freedive`, `mode` and `note`. When the request has a `chat_id`, the website also saves one assistant message with the delegation rows so they stay in the chat history. Its model line reads `FreeDive orchestrator` or `Orchestrator (agents only)`.

## Stop and safety

- **Stop now**, the **Esc twice** stop and the Emergency stop button all share the bridge stop event. The orchestrator calls `stop()` on each step boundary, marks the rest `stopped`, and calls the bridge release path. It never turns FreeDive off or clears consent.
- A step that throws an error becomes a row with `status: "error"` and the error text. One failed step does not hide the earlier rows.
- Approval modes, token rows and usage counting are the same as normal chat. A tool step goes through the same bridge approval rules as a direct tool call.
- The orchestrator is off unless the user presses **Orchestrate**. When FreeDive is off, the button's why line says so and offers **Turn on FreeDive…**.

Routes: `GET /api/freedive/orchestrator` returns the mode state; `POST /api/freedive/orchestrate` with a JSON body that has `goal` (or `message`) runs the goal. More details in [[Computer Use API, UI and Testing]].

## Links

- Hub: [[Computer Use Scope and Stop]]
- Siblings: [[FreeDive Architecture and Setup]], [[Computer Use Safety, Consent and Emergency Stop]], [[POSIX Do-Not-Touch Rules]], [[Computer Use API, UI and Testing]]
- Related: [[FreeDive Computer Use]], [[Agent Hub]], [[Chat Loop and Streaming]], [[Settings]], [[Words - Website, Chat and Coding]], [[Index]]
