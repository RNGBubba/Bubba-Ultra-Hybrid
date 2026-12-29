# Slash Commands

Part: Website. Folder: `60 Website\Chat and controls\`. Written for vault batch 1 (2026-12-29) from `scripts\website_service.py` and `website\app.js`. No model was loaded for this note.

A slash command is a short word you type at the start of a message, such as `/plan`, that either inserts a ready-made instruction for the model or runs a page action like starting a new chat. This note lists the built-in commands, explains how to make your own, and shows where the files live. Read [[Chat Composer and Controls]] for the message box and [[Skills]] for the longer instruction packs.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Slash command | A command typed as `/name` at the start of the message box. |
| Built-in command | One of the eight commands shipped with the site. Its file is recreated if it goes missing. |
| Prompt command | A command whose file holds instruction text; the text is put into the message for the model. |
| Action command | A command the page carries out itself, such as starting a new chat or opening the model picker. |
| Hint | One short line that explains what the command does, shown in the command menu. |
| Command file | One Markdown file per command under `website\data\commands\<name>.md`. |

## The eight built-in commands

`BUILTIN_COMMANDS` in `scripts\website_service.py` defines these:

| Command | Kind | Hint | What happens |
| --- | --- | --- | --- |
| `/new` | action | Start a new chat | Starts a new chat; the old chat stays saved. |
| `/model` | action | Set the model for this chat | Opens the model picker for this chat. |
| `/plan` | prompt | Ask Bubba to plan a task first | Adds an instruction to plan in short numbered steps and wait for your go-ahead before changing anything. |
| `/review` | prompt | Ask Bubba to review the current work | Adds an instruction to list what is wrong, what is missing and what to check next. |
| `/clear` | action | Clear the chat messages (keep model, reasoning, tool and project picks) | Clears the messages in the open chat only; picks stay. |
| `/compact` | prompt | Summarise the chat so far | Adds an instruction to summarise the chat in short bullet points: facts, decisions and open tasks. |
| `/rename` | action | Rename this chat | Opens the rename box for this chat. |
| `/help` | action | List the slash commands | Shows the command list. |

Each built-in has a matching Markdown file in `website\data\commands\`. The server writes any missing built-in file on start, so the menu and the files agree.

## Using the menu

Type `/` at the start of the message box. A small command menu opens above the composer, listing the commands with their hints. Arrow keys move through the list, Enter picks a command, and Escape closes the menu. Pick a prompt command and its instruction text is placed in the box for you to read and add to before you press Send. Pick an action command and the page carries out the action at once. A `/word` that matches no command is sent as ordinary message text; the site never guesses.

Open the command editor from the menu to change or make a command. The form has three fields: **Name** (up to 32 characters, lowercase letters, digits, `_` and `-`, starting with a letter), **One-line hint** (up to 160 characters) and **Instructions** (up to 8000 characters). **Save** posts the command; **Delete** removes a custom command. Saving under a built-in name is allowed: the file is rewritten and a built-in action command keeps its action kind. Built-in commands cannot be deleted (the server answers "built-in commands cannot be deleted"); custom commands can be saved and deleted freely.

## Flow of one command

```mermaid
flowchart LR
    A[Type / at the start of the message] --> B[Command menu opens]
    B --> C{Pick a command}
    C -->|action command| D[Page runs the action:<br/>new chat, model picker, clear, rename, help]
    C -->|prompt command| E[Instruction text placed in the box]
    E --> F[You press Send]
    A --> G[/word matches no command/] --> H[Sent as ordinary message text]
    I[Edit commands form] -->|Save| J[POST /api/commands]
    J --> K[website/data/commands/name.md]
    K --> B
```

## Routes and files

| Route or file | Role |
| --- | --- |
| `GET /api/commands` | Lists the commands with name, hint, kind and instructions, and marks custom ones. |
| `POST /api/commands` | Saves one custom command after checking the name, hint length and instruction length. |
| `POST /api/commands/delete` | Deletes one custom command. |
| `website\data\commands\<name>.md` | One command file: a heading with the command name, a hint line, a kind line and the body. |

The command folder sits inside the data folder, which the site never serves. If you copy a command file to another PC's data folder, the command appears in its menu after a page refresh.

## Worked example

You want a repeatable prompt for release checks.

1. Type `/` in 02 Chat and pick **Edit commands**.
2. Set Name `release-check`, Hint `Check the release files` and Instructions `Read README.md and START.md, list any number that disagrees with the live files, and show the exact line.` Press **Save**.
3. The server writes `website\data\commands\release-check.md`. The menu now shows `/release-check`.
4. Type `/release-check` and press Enter. The hint and the instruction text are ready to send with your next message.

## Slash commands compared with skills

A slash command is a shortcut for one message or one page action. A skill is a reusable instruction pack that stays attached to a chat and changes how the model works across many messages; see [[Skills]]. A command can be written by hand in the site; a skill follows the skill folder format with `SKILL.md`.

## Links

- Parent hub: [[Trainer Website]]
- Siblings: [[Chat Composer and Controls]], [[Chat Loop and Streaming]], [[Chat History, Projects and Pins]], [[Prompts, Auto Rules and Tool Precedence]], [[Chat Attachments and Images]], [[Message Queue]], [[Edit Resend, Branches and Reply Versions]], [[Model Picker and Search]]
- Related: [[Skills]], [[Settings]], [[Coding Workspace]], [[Index]]
