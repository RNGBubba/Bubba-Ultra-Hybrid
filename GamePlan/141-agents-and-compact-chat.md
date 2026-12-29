# Pass 141: editable agents list, templates in create, compact normal chat

Date: 2026-12-28. Owner: the project root (one writer), main at `81db42772e3e35aace29426df5a8763279009be8`, local only, no remotes.

## Backup

`python -B scripts/backup.py --label "pre-141"` passed before any edit:

- Run slot: `slot1/2026-12-28`
- Files: 574 files, 29,617,043 bytes
- Backups total before: 253,369,530 bytes
- Backups total after: 253,493,429 bytes
- Slot after: `slot1/2026-12-28`
- Tree: vault 71 files, scripts 394, config 41, website 67
- Result: PASS

## What changed

### 1. Add and delete agents on the 04 Agents list

- `scripts/agent_hub.py`: the hub now scans `website/data/agents/<id>/` with `ids()` instead of a fixed eight-id tuple. Presets stay first in list order; added agents follow. A `.seeded` marker means the eight presets are seeded only on first run, so deleting a preset stays deleted after a restart. `create()` builds an id `custom_<slug>`, writes `agents.md` and `agents.json` (name, role, job, model, reasoning, memory, J-Space and graph options), and builds the text from the role, job and options when no text is given. `delete()` removes only the agent folder and refuses when one agent is left: "The last agent cannot be deleted. Orchestrate and delegation need at least one agent, so the list cannot be empty. Add another agent first." It never touches the memory store or chat files.
- `scripts/website_service.py`: new routes `POST /api/agents/add` and `POST /api/agents/delete`; `save_agent`, `reset_agent` and `agent_chat` accept any safe agent id in the list. Deleting also removes a per-agent concurrency override when one exists.
- `website/index.html`, `website/app.js`, `website/styles.css`: **Add agent** button, an inline create screen with name, role, job, default model, default reasoning, Memory / J-Space / Graph checkboxes, `agents.md` style instructions, Create and Cancel, a **Delete** control on each row, and one short `cwOpenConfirm` that says the memory store and saved chat files stay. The client warns before the last agent and when only one agent will stay.

### 2. Templates inside create an agent

- `agent_templates()` in `scripts/agent_hub.py` returns the eight code templates (Brain, Code, Reviewer, QA, Critic, User Tester, Security, Vulnerability Checker) with their text and default reasoning. `GET /api/agents` returns `templates` and `template_source`; the create screen shows the template buttons and the line "Templates live in the app code and are always available, even if you delete an agent." Picking one fills the form; Create adds it back in two clicks.

### 3. Orchestrate and delegation use the agents list

- `scripts/freedive_orchestrator.py`: `pick_agent`, `split_goal` and `FreediveOrchestrator.orchestrate` take the agents list from `agent_lister`. A custom agent is picked by its name or role words first; a step that names a missing agent falls back to an agent still in the list. The default is Brain when it exists, else the first agent.
- `scripts/website_service.py`: `_agent_choices()` feeds the orchestrator from `agents.list_agents()`; `_orchestrator_agent` checks the live list. Chat and Coding Agent pickers already render `state.agents`; add and delete call `fillAgentPickers()`. No second copy of the list exists.

### 4. Compact normal chat composer

- `website/index.html`: `#chat-form` has the same layout as pass 139 Coding: `#chat-main-row` holds only Mode, Model, Reasoning and Send. One closed `<details id="chat-more">` (summary **More**) holds Agent, Tools, Project, Approval, Token limit, mode hint, reasoning note, mode model/context, model fit, skills, model note, Pick again, FreeDive, Orchestrate with its help line, Edit commands, Browser, Computer Use and Stop. Hints appear once.
- `website/styles.css`: `#chat-form .chat-main-row` four-column grid with the same proportions as Coding, Send `min-width: 54px` (48px on phones), `.chat-messages` keeps a 160px minimum (140px on phones), and the chat textarea stays 48px or taller. All normal chat features and ids are unchanged.

## Proof and test counts

All checks are real runs on 2026-12-28; no model was loaded and no GPU work was done. Real headless browser QA ran with a temp website service and temp data; the console stayed clean (`console_errors: []`).

| Suite | Result |
| --- | --- |
| `scripts/pass141_test.py` (new) | 33/33 checks passed |
| `scripts/qa_141_browser.py` (new, real headless browser) | `ok: true`, console errors: none |
| `scripts/website_agents_test.py` | 28/28 checks passed |
| `scripts/pass139_test.py` | 44/44 checks passed |
| `scripts/pass139b_test.py` | 7/7 checks passed |
| `scripts/pass140_test.py` | 25/25 checks passed |
| `scripts/modes_test.py` | 37/37 checks passed |
| `scripts/website_settings_v2_test.py` | 48/48 checks passed |
| `scripts/coding_workspace_test.py` | 128/128 checks passed |
| `scripts/website_commands_test.py` | 51/51 checks passed (superseded chat-form marker updated to `#chat-main-row` + `#chat-more`) |
| `scripts/website_history_test.py` | 44/44 checks passed |
| `scripts/website_reasoning_test.py` | 13/13 checks passed |
| `scripts/website_limits_test.py` | 14/14 checks passed |
| `scripts/website_concurrency_test.py` | 17/17 checks passed |
| `scripts/website_skills_test.py` | 22/22 checks passed |
| `scripts/launcher_check.py` | 35/35 checks passed |

Real browser screenshots (headless Chromium, temp website service, `logs/qa/pass141/`, all viewed):

- `agents-create.png` - create screen with the eight code templates and the source line.
- `agents-added.png` - Field Helper added and selected, list at 9 agents.
- `agents-delete-confirm.png` - one short confirm that says the memory store and chat files stay.
- `agents-deleted.png` - Field Helper gone, list back at 8, note says the stores were kept.
- `agents-template-restored.png` - QA preset deleted, then restored from the template pick as `custom_qa`.
- `chat-141-430x900.png`, `chat-141-390x844.png`, `chat-141-1366x768.png`, `chat-141-1920x1080.png` - closed More fold, main row exactly Mode, Model, Reasoning, Send, Send visible and not clipped, message area 220 / 220 / 280 / 520 px.
- `chat-141-*-more.png` - open More fold with every control visible and the last one reachable at each width.

Reports: `logs/pass141-test.txt`, `logs/pass141-test.json`, `logs/pass141-browser.json`.

## Docs and vault

- `README.md`: six sections, 77 lines; pass 141 noted in the website bullet and Run bullet.
- `vault/60 Website/Agent Hub.md`: pass 141 section for add, delete, templates and orchestration.
- `vault/60 Website/Chat Model Choice Votes Panels.md`: pass 141 section for the compact composer.
- `vault/60 Website/Coding Workspace.md`: pass 141 note linking the shared compact layout.
- `vault/60 Website/Settings.md`: pass 141 note for agent management and storage.

## Needs from the owner

- Nothing blocks pass 141. On the next real start, confirm the create screen feels right on the real desktop and that you want a deleted preset restored as a new custom agent (not as the old preset id). If you want a restored preset to take the old id back, say so and that is a small follow-up.
