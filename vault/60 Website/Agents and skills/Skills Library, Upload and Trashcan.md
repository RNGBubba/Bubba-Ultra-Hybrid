# Skills Library, Upload and Trashcan

Status: written 2026-12-30 for vault batch 3. Level: User and Builder. Path: P2 and P3.
Folder: `60 Website\Agents and skills\`.

A **skill** is a saved instruction pack the model loads when a task matches. Each skill is a Markdown file under `website/data/skills/` (or the folder in `config/website.json` `skills.dir`). A skill is a folder `website/data/skills/<id>/SKILL.md` or a single file `website/data/skills/<id>.md`. Read [[Skills]] for the hub overview, attachment rules and the marketplace.

## Skill file format

A skill file has a short front matter block at the top between two `---` lines, then Markdown instructions:

```text
---
name: Plain Reply
description: Reply with short plain sentences.
keywords: plain, short, simple
enabled: true
builtin: false
---
Write short sentences. Use common words. Put one idea in each sentence.
```

| Field | Rule |
| --- | --- |
| `name` | Up to 80 characters. |
| `description` | One line, up to 240 characters. |
| `keywords` | Up to 30 comma-separated words. |
| `enabled` | `true` or `false`. A disabled skill never attaches. |
| `builtin` | `true` for the six shipped starter skills. An uploaded skill is always custom. |

The six built-in skills are Memory Use, Coding, Agentic Workflow, Sub-agents, Reasoning and Tool Use. They can be edited, disabled and reset to the shipped text. Built-ins cannot be deleted.

## Attach a skill

A skill attaches in two ways:

- **By hand:** type `/` in 02 Chat or 02 Coding and pick an enabled skill with the Skills badge. Picked skills show as removable chips beside the composer. See [[Slash Commands]].
- **By message:** the server matches the message text against the skill name, description and keywords before a chat, coding, mission or agent reply.

`skills.max_attach` in `config/website.json` defaults to 3 attached skills per message; manual picks go first. The reply meta line shows the attached skills and how each attached, for example `skills: Coding (auto), Memory Use (manual)`. Usage rows from model calls carry `skills` and `skill_source`. See [[Token Usage Counter]].

## Upload a skill file

Settings > Skills > **Current skills** has an **Upload skill** button. It opens a file picker for one Markdown file (`.md`). The server checks the file before it writes anything (`upload_skill` in `scripts/skills_store.py`):

- the file type must be `.md`, and the file name must have no folder path, no `..` part and no control characters;
- the file must not be empty, must be UTF-8 text with no null bytes (a null byte marks a binary file) and can be at most 64 KB;
- the skill name comes from `name:` in the front matter, else from a plain `# Heading`, else from the file name. A file named `SKILL.md` needs a `name:` line;
- the name must start with a letter, have no folder path, must not be a reserved Windows device name such as `CON`, `NUL` or `COM1`, and must become a safe id (lowercase letters, digits, dash or underscore, at most 48 characters);
- the description is required; the keywords and instruction caps apply;
- a `builtin: true` line in an uploaded file is ignored: uploaded skills are always custom;
- a built-in name is refused outright with HTTP 400 (a bad-request reply) and the built-in stays unchanged;
- if an own skill with that name already exists, nothing is written until the user confirms **Overwrite skill** in the ask dialog. The server returns HTTP 409 (a reply that means the request clashes with a saved item) with `exists: true`; the overwrite request must carry the explicit confirmation value `OVERWRITE`.

A bad file gets a plain error beside the list and changes nothing. A good file is saved as `website/data/skills/<id>/SKILL.md`, appears in the Current skills list at once and is picked in the editor. Route: `POST /api/skills/upload`.

## Trashcan delete

Every skill box and every MCP server box has a small **trashcan button** (a bin icon on the right of the box). It uses a two-click delete:

1. The first click turns the button red and the hover text asks for a second click, for example `Click again to delete this skill "Plain Reply".` Nothing is deleted yet.
2. Clicking anywhere else, pressing Escape, or moving to another box resets the button to normal. The disabled trashcan on a built-in skill also resets it.
3. The second click on the same trashcan deletes only that one skill. Before the delete, the server writes a backup (a saved copy) under `website/data/backups/pre-delete/<time>-skill-<id>/` with a copy of every skill file and a `manifest.json`.

Built-in skills show a disabled trashcan with a plain hover note. Use **Reset built-in** to restore their shipped text. Routes: `GET /api/skills`, `POST /api/skills`, `POST /api/skills/upload`, `POST /api/skills/delete`, `POST /api/skills/reset`.

## Worked example

Upload a skill file called `plain-reply.md`:

```text
---
name: Plain Reply
description: Reply with short plain sentences.
keywords: plain, short, simple
enabled: true
---
Write short sentences. Use common words.
```

1. Press **Upload skill**, choose `plain-reply.md` and press Open.
2. The server checks the type, size, text and name, then saves `website/data/skills/plain-reply/SKILL.md`. The skill appears in the list.
3. Type `/` in 02 Chat, pick **Plain Reply** and send a message. The meta line shows `skills: Plain Reply (manual)`.
4. Press the trashcan beside **Plain Reply** twice. The skill is removed after its backup is written.

```text
.md file --> browser file picker --> POST /api/skills/upload
                                       | checks: type, size, UTF-8, name, caps
                                       | name clash? --yes--> 409 + Overwrite skill dialog
                                       v
                              website/data/skills/<id>/SKILL.md
                                       |
trashcan click 1 (red, asks again) ----+--> click 2 --> backup --> delete one skill
```

Source: `scripts/skills_store.py`, `scripts/website_service.py`, `website/app.js`, `config/website.json`, `website/data/skills/`.

## Links

- Parent hub: [[Skills]]
- Siblings: [[Skills Marketplace and SkillsLLM]], [[Agent Editor, Add and Delete]], [[MCP Setup, Tools and Safety]]
- Related: [[Slash Commands]], [[Settings]], [[Trainer Website]], [[Token Usage Counter]], [[Words - Website, Chat and Coding]], [[Index]]
