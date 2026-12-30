# Agent Concurrency and Resource Guard

Status: **built in pass 105b** (2026-12-27). This feature limits how many agents run at once and holds new local or Bubba agents in a queue when the PC is busy with GPU memory, GPU work or system RAM. The manager is `scripts/agent_concurrency.py`; settings live in `config/concurrency.json`.

Part: Website. Folder: `60 Website\Agents and skills\`.

## Settings (tab 11 Settings > Agents)

| Setting | Default | Meaning |
| --- | --- | --- |
| `defaults.local` | 2 | Most local-model agents that may run at once. |
| `defaults.endpoint` | **32** | Most chat-completions compatible endpoint agents that may run at once. This is high because that work is not on this PC. |
| `defaults.bubba` | 1 | Most Bubba-tier agents that may run at once. |
| `perAgent.<agent id>` | none | Override the concurrent limit for one agent id. The Agents editor has a Max concurrent agents field; empty removes the override. |
| `resources.vramPct` | 90 | Queue a new local or Bubba agent when GPU VRAM in use reaches this percent. |
| `resources.gpuUtilPct` | 90 | Queue when GPU utilisation reaches this percent. |
| `resources.systemRamPct` | 80 | Queue when system RAM use reaches this percent. |
| `queueWhenBusy` | true | When on, a threshold queues the new agent instead of starting it. When off, the new agent starts even above a threshold. |
| `pollS` | 0.05 | How often the queue monitor checks for free slots and resources. |

Every one of these values is a Settings row with plain help, a Save button, Reset this setting and a refusal reason for bad values (for example a threshold outside 1 to 100 or a slot count of 0).

## How the guard works

1. An agent call asks the manager for a slot. The manager looks at the agent id, its source (`local`, `endpoint` or `bubba`) and the max concurrent setting for that source and agent.
2. If the running count is already at the limit, the new agent goes into the queue with the reason `max concurrent agents reached`.
3. Otherwise, for `local` and `bubba` sources only, the manager probes GPU VRAM in use, GPU utilisation and system RAM. If any value is at or above its threshold and `queueWhenBusy` is on, the new agent goes into the queue with a plain reason such as `GPU VRAM in use is 95% (threshold 90%)`. Endpoint agents skip this probe because their work is remote.
4. A monitor thread moves queued agents to running when a slot is free and resources are below the thresholds. No queued agent is lost: each finished task keeps its result or error and wakes its waiting caller.
5. The existing shared model-load lock (the lock that stops two heavy model loads at once in `scripts/benchmark_service.py`) stays in place. A queued agent never holds that lock, so a queued agent can never deadlock a running one.
6. Stop can cancel one task by id or all tasks. A queued task is removed and its waiter is released with a plain stopped error; a running task is marked cancelled.

## What the user sees

- `GET /api/concurrency` returns `running`, `queued`, `waiting`, `waiting_text` (`Agents are waiting for resources.` when the queue is non-empty), the settings and the resource snapshot. Each row has task id, agent, source, model, state and reason.
- The compact **Agent run** panel sits in 02 Chat and 02 Coding (`#chat-agent-run`, `#cw-agent-run`). It polls every 1.5 s, lists running and queued agents with their model and state, offers Stop per row and Stop all, shows the waiting sentence, and stays hidden while nothing is running.
- `POST /api/concurrency/stop` with `{task_id}` stops one task; with `{all: true}` stops all.

## Checks

`scripts/website_concurrency_test.py` passed **16/16** checks (logs `logs\pass105b-website-concurrency-test.txt` and `.json`): source defaults include endpoint 32, local 2 and Bubba 1; per-agent override saves and bad values are refused; all threshold and queue rows are Settings rows and validate; a 95% VRAM probe queues a real agent call with the reason and waiting text and no model call, then starts it when resources are free with the result kept; max slots queue extra work and none is lost; Stop removes a queued agent cleanly; the shared model-load lock is still present; Agent run panel markers and show/hide logic are present; FreeDive orchestrator checks pass in the same suite; real website data is untouched.

## Links

- [[Trainer Website]]
- [[Agent Hub]]
- [[Token Limits and Resume]]
- [[FreeDive Computer Use]]
- [[Words List]]
- [[Index]]
