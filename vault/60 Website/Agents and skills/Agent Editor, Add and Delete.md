# Agent Editor, Add and Delete

Status: written 2026-12-30 for vault batch 3. Level: User. Path: P2.
Folder: `60 Website\Agents and skills\`.

The **04 Agents** tab in the local website (`website/index.html`, `website/app.js`) shows a list of agents on the left and an editor on the right. This note explains the editor fields, how to add an agent, how to reset one and how delete works. Read [[Agent Hub]] first for what an agent is, and [[Agent Roles, Templates and Chat]] for roles and templates.

## The editor

An agent is stored under `website/data/agents/<id>/`. The folder holds `agents.md` (the instruction text) and `agents.json` (name, role, model pick, reasoning tier, options and jobs). The editor shows these fields:

| Field | What it does |
| --- | --- |
| Name and Role | Plain one-line text, at most 80 characters each. The Role list has 14 presets and also accepts typed text. |
| Job | A short description of the job. |
| Model pick | `Auto`, a local model, or an endpoint model (`endpoint:<endpoint id>:<model id>`). The **Add a model...** button opens the shared model popup. |
| Reasoning tier | `auto`, `low`, `medium`, `high`, `ultra` or `bubba`. The list shows the levels the picked model has. See [[Model Reasoning Levels]]. |
| Token limit | Optional pause limit for this agent. Empty means off. See [[Token Limits and Resume]]. |
| Max concurrent agents | Optional per-agent slot override. Saved under `perAgent` in `config/concurrency.json`. See [[Agent Concurrency and Resource Guard]]. |
| Text box | The `agents.md` Markdown text, up to 40,000 characters. |

**Save** calls `POST /api/agents/save`. **Reset to template** calls `POST /api/agents/reset`. Reset writes the role template back and returns the model pick and tier to the defaults in `config/agents.json`. An unknown model or tier gets a plain error in the page and nothing is saved. After a save or reset, the Chat and Coding agent pick lists refresh.

## Add an agent

Press **Add agent** in the 04 Agents list. The create screen (`#agents-create`) asks for:

- Name and Role (required);
- Job;
- Default model and Default reasoning;
- Memory, J-Space and Graph check boxes (all on by default);
- `agents.md` style instructions (optional).

With an empty text box the server builds the text from the name, role, job and options (`custom_text` in `scripts/agent_hub.py`). **Create agent** calls `POST /api/agents/add`. The new id is `custom_<slug>`; if that id is taken, the server adds `_2`, `_3` and so on. The new agent appears in the list and in both agent pickers at once. The create screen also lists the eight shipped code templates (Brain, Code, Reviewer, QA, Critic, User Tester, Security, Vulnerability Checker) from `agent_templates()` in `scripts/agent_hub.py`. A deleted preset can be recreated by picking its template.

## Delete an agent

Each agent row has a **Delete** control. One short confirm says that the memory store and saved chat files stay. **Delete** calls `POST /api/agents/delete` and removes only the agent folder under `website/data/agents/`.

Two guards protect the list:

1. **Last-agent guard:** the server refuses to delete the last agent with the sentence `The last agent cannot be deleted. Orchestrate and delegation need at least one agent, so the list cannot be empty. Add another agent first.` The page shows the same refusal before sending a request, so no error appears in the browser console. Orchestrate and delegation need at least one agent.
2. **Deleted preset marker:** a `.seeded` file in the agents folder records that seeding ran. A preset agent that you delete stays deleted after a restart.

## Worked example

Add, reset and delete one agent:

1. Press **Add agent**, set Name `Tone Checker`, Role `Docs Writer`, Job `Check that the reply uses short plain sentences`, keep Memory, J-Space and Graph on and press **Create agent**. The list shows `Tone Checker`.
2. Open `Tone Checker`, change the Model pick to `bubba-4b`, set Reasoning to `high`, edit one line of text and press **Save**. The "!" mark clears.
3. Press **Reset to template**. The text returns to the Docs Writer template, the model returns to `auto`, the tier returns to `medium` and the "!" mark returns.
4. Press **Delete**. Read the confirm and press Delete again. The folder `website/data/agents/custom_tone-checker/` is removed. If this was the only agent, the refusal sentence appears and nothing is deleted.

```text
Add agent ---> create screen ---> POST /api/agents/add ---> agents list + pickers
Edit row  ---> editor        ---> POST /api/agents/save  ---> agents.json + agents.md
Reset     ---> editor        ---> POST /api/agents/reset ---> template text + defaults
Delete    ---> confirm       ---> last-agent guard? --no--> POST /api/agents/delete
```

## API and files

| Route | Purpose |
| --- | --- |
| `GET /api/agents` | Agent list, model options, role presets, template list and badge state. |
| `POST /api/agents/save` | Save one agent's model pick, tier, role and text. |
| `POST /api/agents/reset` | Reset one agent to its template and defaults. |
| `POST /api/agents/add` | Create a new agent. |
| `POST /api/agents/delete` | Delete one agent, with the last-agent guard. |
| `POST /api/agents/chat` | Chat with one agent. |

Source: `scripts/agent_hub.py`, `scripts/website_service.py`, `website/app.js`, `config/agents.json`, `config/concurrency.json`.

## Links

- Parent hub: [[Agent Hub]]
- Siblings: [[Agent Roles, Templates and Chat]], [[Agent Concurrency and Resource Guard]], [[Skills Library, Upload and Trashcan]], [[Skills Marketplace and SkillsLLM]]
- Related: [[Trainer Website]], [[Models and Endpoints]], [[Model Reasoning Levels]], [[Token Limits and Resume]], [[Words - Website, Chat and Coding]], [[Index]]
