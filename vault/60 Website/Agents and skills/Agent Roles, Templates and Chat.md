# Agent Roles, Templates and Chat

Status: written 2026-12-30 for vault batch 3. Level: User and Builder. Path: P2 and P3.
Folder: `60 Website\Agents and skills\`.

An **agent** is a saved helper with a role, a text file of instructions, a model pick and a reasoning tier. An agent is not a new model. When you chat with an agent, the website sends the agent's text as the system prompt (the standing instruction text given to the model), uses the agent's model pick and uses the agent's reasoning tier. The Agent Hub (tab **04 Agents**) is the home for agents. Read [[Agent Hub]] for the list of the eight preset agents and the API overview.

## Role presets and templates

Each agent has a **role** (a short job name). The role list has 14 presets, in this order: Brain, Code, Reviewer, QA, Critic, User Tester, Security, Vulnerability Checker, Researcher, Planner, Docs Writer, Data Analyst, Designer and Debugger.

When you pick a preset role, the agent editor fills `agents.md` with a **role template**: a short Markdown text built from the role. Every template uses the same five sections:

| Section | What it holds |
| --- | --- |
| Job | One sentence that says what the role does. |
| What to check | Three checks the agent should ask itself. |
| What not to do | Two limits that keep the role focused. |
| How to report | The shape and length of the reply. |
| When to hand back | The point where the agent stops and returns the task. |

Every template also ends with a short guidance section called **Working with memory, J-Space, the graph and extras**. It tells the agent when to look in memory, when a live check wins over a memory row, when to use J-Space and the graph, when to use skills, tools, browser and tool servers, when to call a sub-agent, and never to copy secrets into a reply. Templates describe only the role. They do not name a product, this project, a person or a path.

You can also type your own role name. The editor keeps that text. Saving a model change, a tier change or the text keeps the role template until you edit the text itself.

## Template text and the "!" badge

The server compares each agent's `agents.md` file with its role template. While the text still matches, the agent counts as "still on template text". The Agents tab shows a small **"!"** badge while any agent is on template text, and each row shows its own "!" mark. Saving edited text clears the mark for that agent only. **Reset to template** writes the template back and returns the model pick and reasoning tier to the defaults in `config/agents.json` (`default_reasoning` is `medium` and `fallback_model` is `auto`).

## How an agent chat runs

`POST /api/agents/chat` takes an `agent_id` and a message. The service (`scripts/website_service.py`, `agent_chat`) copies the agent's model pick and reasoning tier into the request and passes the agent id as `subagent`. The chat loop then adds the agent's `agents.md` text to the system prompt. The agent chat uses the same chat loop and tool loop as 02 Chat, so skills and tools work in it. Usage rows carry source `Agents` and the agent name. See [[Token Usage Counter]].

In 02 Chat and 02 Coding, the Agent pick list in the composer sends a `subagent` id with the chat and coding chat. Missions pass it to every planning, work and check step. See [[Coding Workspace]] and [[Chat Composer and Controls]].

If the Agent Hub has no agents, or the picked id is missing, the server falls back to the current model and the built-in template and says so in the reply meta line:

- `The Agent Hub has no agents, so the current model and the built-in template were used.`
- `Agent Hub pick '<id>' was not found, so the current model and the built-in template were used.`

## Worked example

Create a reviewer agent from a template in the 04 Agents tab:

1. Press **Add agent**. Type the name `Docs Reviewer`, pick the role `Reviewer` and pick the Reviewer template.
2. Pick the model `auto` and the reasoning tier `high`. Press **Create agent**. The server saves `website/data/agents/custom_docs-reviewer/agents.md` and `agents.json`.
3. Open the new agent, read the template text and change one check line. Press **Save**. The "!" mark for that agent clears.
4. In 02 Chat, pick `Docs Reviewer` in the Agent pick list, paste a short text and send it. The reply uses the agent's model pick and reasoning tier, and the meta line names the agent.

```text
04 Agents list
   |  Add agent / pick row
   v
Agent editor  -->  Save  -->  website/data/agents/<id>/agents.md
   |                                + agents.json (name, role, model, reasoning)
   v
02 Chat / 02 Coding / mission  -->  POST /api/agents/chat  -->  chat loop with the agent text
```

## Links

- Parent hub: [[Agent Hub]]
- Siblings: [[Agent Editor, Add and Delete]], [[Agent Concurrency and Resource Guard]], [[Skills Library, Upload and Trashcan]], [[Skills Marketplace and SkillsLLM]]
- Related: [[Trainer Website]], [[Chat Loop and Streaming]], [[Prompts, Auto Rules and Tool Precedence]], [[Model Reasoning Levels]], [[Token Usage Counter]], [[Words - Website, Chat and Coding]], [[Words - Models and Engine]], [[Index]]
