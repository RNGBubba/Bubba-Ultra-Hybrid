# Agent Hub

Status: **built in pass 105** (2026-12-27). The Agent Hub is tab **04 Agents** in the local website (tab 10 before pass 111) (`website/index.html`, `website/app.js`, `scripts/website_service.py`, `scripts/agent_hub.py`, `config/agents.json`). It gives chat, coding and missions a small table of specialist agents. Each agent has its own system text file (`agents/<id>/agents.md`), its own model pick and its own default reasoning tier.

Part: Website. Folder: `60 Website\Agents and skills\`.

## What an agent is

Think of an agent as a saved helper with a job description. An agent is not a new model. It is a prompt file plus a model pick and a reasoning tier. When you chat with an agent, the server sends that agent's file as the system text, uses the agent's model pick and uses the agent's reasoning tier for rounds and output budget. The chat is recorded under source `Agents` in the [[Token Usage Counter]].

The eight preset agents come from templates and are never empty on first run:

| Id | Name | Role | File |
| --- | --- | --- | --- |
| `brain` | Brain | Planner | `website\data\agents\brain\agents.md` |
| `code` | Code | Coder | `website\data\agents\code\agents.md` |
| `reviewer` | Reviewer | Code reviewer | `website\data\agents\reviewer\agents.md` |
| `qa` | QA | Quality checks | `website\data\agents\qa\agents.md` |
| `critic` | Critic | Critic | `website\data\agents\critic\agents.md` |
| `user_tester` | User Tester | User tester | `website\data\agents\user_tester\agents.md` |
| `security` | Security | Security reviewer | `website\data\agents\security\agents.md` |
| `vulnerability_checker` | Vulnerability Checker | Vulnerability checker | `website\data\agents\vulnerability_checker\agents.md` |

Each agent starts with model pick `Auto` and reasoning tier `medium`. The defaults live in `config/agents.json` (`default_reasoning`, `fallback_model`). A model pick can be Auto, a local model or an endpoint model (`endpoint:<endpoint id>:<model id>`), the same choices as the composer rows in 02 Chat and 02 Coding.

## Template text and the "!" badge

The server compares each agent's file with its template text. While the text still matches the template, the agent counts as "still on template text". The Agents tab shows a small **"!"** badge while any agent is on template text, and each agent row has its own small "!" mark. Saving edited text for one agent clears the mark for that agent only. When every agent has been edited, the tab badge hides. **Reset to template** writes the template text back and returns that agent's model pick and tier to the defaults; its "!" mark returns.

## The Agents tab

- **Left list:** the eight agents with name, role and model pick plus tier. The "!" mark shows template text.
- **Editor:** name, role, job description, **Model pick**, **Reasoning tier**, the `agents.md` text box with its relative path, **Save** and **Reset to template**. Validation refuses an unknown model or tier with a plain reason inline.
- **Chat:** one agent at a time, using its own model and reasoning tier. Clear empties the local message list.
- **Sub-agent pickers:** 02 Chat and 02 Coding each have an Agent pick list in the composer row (None by default). The picked agent is sent as `subagent` with the chat, coding chat and mission start. Missions pass it to every planning, work and check call.

## Fallback rule

Sub-agents for chat, coding and missions come from the Agent Hub. If the hub has no agents at all (its folder is missing or empty), or if the picked agent id is not found, the server falls back to the current model plus the built-in template and says which happened in the reply meta line:

- Hub empty: `The Agent Hub has no agents, so the current model and the built-in template were used.`
- Pick not found: `Agent Hub pick '<id>' was not found, so the current model and the built-in template were used.`
- Hub agent used: `used Agent Hub agent <name> with its own model and reasoning`

## API and store

| Route | What it does |
| --- | --- |
| `GET /api/agents` | List of agents, model options, template count, badge state and template ids. |
| `POST /api/agents/save` | Save one agent's model pick, tier and `agents.md` text. |
| `POST /api/agents/reset` | Reset one agent to its template text and default model and tier. |
| `POST /api/agents/chat` | Chat with one agent using its own model and reasoning tier. |

The store is `website\data\agents\<id>\agents.md` plus `website\data\agents\agents.json`. `website\data\` is never served; a direct request for an agent file returns 404. No API key is needed for an agent. Endpoint keys never go into the agent store.

## Checks

`scripts/website_agents_test.py` passed **22/22** checks in pass 105 and stays **22/22** in pass 105b (logs `logs\pass105b-website_agents_test.txt`; pass 105 logs `logs\pass105-website-agents-test.txt` and `.json`): eight agents with files, model and tier; badge clears per edit and fully when all are edited; Reset restores template and defaults; agent chat uses its own model and tier (`bubba-4b-coding`, high: thinking on, 1536 tokens); missing hub and missing pick fallback with the right meta line; sub-agent from the hub works in 02 Chat; page markers, CSP, no inline script and `data/agents` not served. QA screenshots in `logs\qa\`: `pass105-agents-1920x1080-light.png`, `pass105-agents-file-1920x1080-light.png`, `pass105-agents-cleared-1920x1080-light.png`, and the same names for 1366x768 and dark, all viewed.

## Pass 105b additions

- **Reasoning picker uses the agent's model:** the Reasoning list in the editor now comes from `GET /api/reasoning?model=<agent model>` and shows only the levels that model really has, plus Bubba only when its top level can be pushed further. Saving an agent with an unreal level for its model is refused with a plain reason. See [[Model Reasoning Levels]].
- **Token limit per agent:** the editor has a Token limit field, empty by default (off). A set number pauses that agent at the limit with the four choices in [[Token Limits and Resume]].
- **Max concurrent agents:** the editor has a Max concurrent agents field that saves a per-agent override in `config/concurrency.json`; empty removes it and uses the source default. Queued and running agents show in the Agent run panel and wait for resources as described in [[Agent Concurrency and Resource Guard]].
- **Orchestrator delegation:** when FreeDive runs as orchestrator, each step can go to an Agent Hub agent; the chat shows a small row with the agent, its model and what it did. See [[FreeDive Computer Use]].

## Links

- [[Trainer Website]]
- [[Token Usage Counter]]
- [[Model Reasoning Levels]]
- [[Token Limits and Resume]]
- [[Agent Concurrency and Resource Guard]]
- [[Coding Workspace]]
- [[Words List]]
- [[Index]]

## Pass 111 additions: roles and role templates

- **Role field:** the editor has a Role input with a preset list and free typing. Presets, in order: Brain, Code, Reviewer, QA, Critic, User Tester, Security, Vulnerability Checker, Researcher, Planner, Docs Writer, Data Analyst, Designer, Debugger.
- **Preset templates:** picking a preset fills `agents.md` with a template that describes only the role: Job, What to check, What not to do, How to report, When to hand back. No template names a product, this project, a person or a path, so any user can pick a role for an unrelated project.
- **Typed roles:** typing your own role keeps it; Save stores the role, and editing model, tier or text keeps the role-template text unless the text changes. The role shows in the list row, the panel heading (`Role: ...`) and the sub-agent pickers. Reset to template restores the default role and template.
- **General guidance:** every template, built-in or new, ends with **Working with memory, J-Space, the graph and extras**: when to look in memory, when a live check wins over a memory row, when to use J-Space and the graph, when to use skills, tools, browser and tool servers, when to call a sub-agent, and never copying secrets into a reply. Older agent files get this section once on the next start.
- **API:** `GET /api/agents` returns `role_presets` and `role_names`; `POST /api/agents/save` accepts `role`. Tests: `scripts/website_agents_test.py` 28/28 and `scripts/website_settings_v2_test.py` 48/48 PASS.

## Pass 139: Add a model in the Agent model pick

- `_agent_model_options()` in `scripts/website_service.py` now appends user local registry ids to the local model list for agents, so a GGUF added with Add a model can be picked for any agent.
- The Agents editor has an **Add a model…** button (`#agents-add-model`) beside the Model pick and an "Add Model..." option in `#agents-model`; both open the shared Model picker popup (`openModelAddPopup('agents')`). After saving, `modelAddPickForAgents` reloads `GET /api/agents` and selects the new local id or `endpoint:<id>:<model>`. Details: [[Models and Endpoints]].

## Pass 141: editable agents list, templates in create, orchestration uses the list

- **Add agent:** the 04 Agents list has an **Add agent** button (`#agents-add`). It opens the create screen (`#agents-create`) with Name, Role, Job, Default model, Default reasoning, Memory / J-Space / Graph checkboxes, `agents.md` style instructions, **Create agent** and **Cancel**. With empty text the server builds the text from the role, job and selected options. Added agents get an id `custom_<slug>` and appear in the list and in both Agent pickers at once.
- **Delete agent:** each row has a **Delete** control. One short confirm says the memory store and saved chat files stay. Deleting removes only the agent folder. The last agent is refused, so the list can never be empty, and the confirm warns before the last agent is gone. A `.seeded` marker keeps deleted presets deleted after a restart.
- **Templates in create:** the create screen lists the eight code templates (Brain, Code, Reviewer, QA, Critic, User Tester, Security, Vulnerability Checker) from `agent_templates()` and says the template list is the source in the app code. Picking one fills the form, so a deleted template comes back in two clicks.
- **Orchestrate and delegation:** `scripts/freedive_orchestrator.py` takes the agents list through `agent_lister`; added agents are selectable, deleted ones disappear, and a deleted pick falls back to an agent still in the list. No second copy of the list exists.
- **API:** `POST /api/agents/add` and `POST /api/agents/delete`; `GET /api/agents` returns `templates` and `template_source`. Tests: `scripts/pass141_test.py` (33/33) and `scripts/qa_141_browser.py` (real headless browser, `ok: true`, console clean). Report: `GamePlan/141-agents-and-compact-chat.md`; screenshots in `logs/qa/pass141/`.

## Pass 142a: last-agent guard and picker refresh

Live walk row 4 fixed two small faults: deleting the last remaining agent now gets the same refusal sentence from the page before any request (the server refusal stays), so no 400 error appears in the console browser log, and the Chat/Coding agent pickers refresh after an agent is saved or reset. Re-walk: 8 templates created, Reviewer edited to role Docs Reviewer, delete confirm text verified, last-agent refusal text and toast verified, pickers list only "Reviewer · Docs Reviewer", Orchestrate ran one step through the edited agent. Details: `GamePlan/142a-user-test.md`.

## Vault batch 3 links

- [[Agent Roles, Templates and Chat]]
- [[Agent Editor, Add and Delete]]
- [[Index]]
