# Skills

Skills are saved instruction packs the model loads when a task matches. They live as Markdown files under `website/data/skills/` (or the folder in `config/website.json` `skills.dir`), one folder per skill with a `SKILL.md` file, or a single `<id>.md` file.

## Format

- Front matter: `name`, `description` (one line), `keywords` (comma list), `enabled` (true/false), `builtin` (true/false).
- Body: Markdown instructions loaded into the system prompt when the skill attaches.

## Built-in starter skills

Six built-ins ship and seed on first run: Memory Use, Coding, Agentic Workflow, Sub-agents, Reasoning and Tool Use. They can be edited, disabled and reset to the shipped text; built-ins cannot be deleted. Users can add, edit, disable and delete their own skills.

## How a skill attaches

- **By hand:** type `/` in 02 Chat or 02 Coding. The command menu lists enabled skills with a Skills badge. Pick one to attach it to the next message; picked skills show as removable chips near the composer. Calling `/api/chat`, `/api/coding/chat`, `/api/agents/chat` or `POST /api/coding/mission/start` with `skills: ["id"]` attaches it directly.
- **By message:** the server matches the user message against skill names, descriptions and keywords before a chat or coding reply.
- Disabled skills never attach. The total attached to one message is capped by `skills.max_attach` in `config/website.json` (default 3); manual picks go first.
- The same path is used for 02 Chat, 02 Coding, missions, Agent Hub agent chats, local models and chat-completions compatible endpoints.

## Meta line and usage

- Reply meta line shows the attached skills with how each attached, for example `skills: Coding (auto), Memory Use (manual)`.
- Skill text is part of the system prompt, so prompt tokens include it. Usage rows from model calls carry `skills` (names) and `skill_source` (`manual`, `auto` or `manual+auto`).

## Manage in Settings

Settings > Skills lists every skill with a Built-in or Custom tag and On/Off state. The editor changes name, one-line description, keywords, Enabled and Markdown instructions. Buttons: Save, New skill, Reset built-in (built-ins only) and Delete (own only). Routes: `GET /api/skills`, `POST /api/skills`, `POST /api/skills/delete`, `POST /api/skills/reset`. Report: `GamePlan/107-skills.md`.
