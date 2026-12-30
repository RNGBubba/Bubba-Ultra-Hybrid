# Settings

Part: Website. Folder: `60 Website\Settings and appearance\`. Site-wide hub: [[Trainer Website]]. The page has seven sections: Services, Modes, Models, Graph, Folders, Fine-tuner and Benchmarks.

Settings is tab **05 Settings** (pass 111, 2026-12-27; wording fix pass 142u) and the one place to change every local setting. The top bar has **Home** plus five numbered tabs (01 Chat, 02 Coding, 03 Models, 04 Agents, 05 Settings); Overview stays as the landing page.

## What lives here

- **Usage card:** RAM, disk free and backups beside the time window dropdown and the two usage tables.
- **Appearance and themes:** built-in System, Light, Dark, Sepia, Midnight and High Contrast themes plus user themes from packs; pass 132a adds the typed schema v2 engine and routes, and pass 132b adds the editor (schema-driven controls, Light/Dark switch, copy from other mode, contrast panel, undo/redo, per-role reset, browser font and image uploads, live preview with Save and Revert, per-page overrides, zip and folder pack import/export, and list controls). See [[Themes]].
- **Config sections:** 13 collapsible sections (General, Models, Endpoints, Chat, Coding, Agents, Tools, Memory, Missions, Benchmarks, Fine-Tune, Backups, Advanced). Every non-underscore value in `config/*.json` is one row with a plain help line, config key, file, control, Save and **Reset to default** (the live page counts its own rows; the count is not fixed in this note because it grows with each config key).
- **Do-not-touch list card:** shows the built-in default rules for the operating system the app runs on, read-only: Windows rules on Windows, shared plus Linux rules on Linux, and shared plus macOS rules on macOS. Each row shows rule ID, category, plain reason, sample targets, and on Linux and macOS the mode (for example `BLOCK-ALL` or `WARN`) and risk level. A line at the top (`#scope-active`) says which list is active. The owner can add their own full path, folder name pattern, window title text, process name or path, folder name or drive, and remove owner entries only; on Linux and macOS owner paths accept POSIX or `~/` paths. No control can edit or disable a default rule. See [[Do-Not-Touch List]].
- **Skills card** and **MCP tool servers card.**
- **Models page (pass 131a, swap pass 138):** Settings > Models has the front-door mapping table per app model id (shipped, local GGUF llama-swap id, or endpoint + model id), plus the saved local models and endpoints with Remove buttons. The Swap button on each Models card opens the same map; a swap writes one generated runtime config (gitignored) that the real llama-swap front door on 8080 loads, and serving reloads or restarts only when the generated text or a used endpoint key really changed. The Add Model row at the bottom of both Model pickers opens a pop-up with a More settings link to this page. See [[Models and Endpoints]].
- **Local server presets** and loopback scan.
- **Moved pages (current order, 2026-12-29):** Services, Modes, Models, Graph, Folders, Fine-tuner and Benchmarks open as page sections inside Settings. Old links (`#folders`, `#finetune`, `#benchmarks`, `#services`, `#graph`) open the matching section inside Settings. For the live Models and serving controls, see [[Model Picker and Search]], [[Models Tab and Fleet Control]], [[Serving Front Door and API Key]], [[Context Limits and GGUF Scan]], [[Add Model, Model Mapping and Swap]] and [[Remote Endpoints and Local Model Servers]].

## Controls and validation

| Setting kind | Control |
| --- | --- |
| True or false | Switch |
| Whole number or number | Number box with the safe `min` and `max` range |
| Fixed list of choices | Select box |
| List | Rows with Add item and Remove |
| Object | JSON text box |
| Text | Text box or multi-line box |

Saving writes the same file the code already reads (`config/<file>.json`); a bad value is refused with an exact inline sentence, for example `host must be 127.0.0.1, because the site stays on this PC only` or `Max tokens must be between 1 and 131072`. **Reset to default** writes the snapshot default from `website/data/settings/defaults.json` back for that one row. Export and import still use one JSON file with a dry-run preview first and never include API keys.

## Routes

`GET /api/settings`, `GET /api/settings/export`, `POST /api/settings/save`, `POST /api/settings/reset`, `POST /api/settings/import`, `POST /api/settings/scan`, `POST /api/settings/presets/add`.

## Pass 133: restart hints, no dead controls, confirmation

Pass 133 makes each Settings save and reset carry a plain restart hint from the server (`restart_note`), and the page shows it under the notice line. A **restart hint** is one short sentence that says which service reads that config file only at start (for example, the memory service). The settings page also asks once before **Reset to default** puts a value back. FreeDive rows that did nothing are gone: `enabledDefault` and `orchestratorHook` were removed from `config/freedive.json`; `maxTurns` is now read by the FreeDive orchestrator as the step cap for one task. See [[FreeDive Computer Use]] and [[Chat Model Choice Votes Panels]].

## Related notes

- [[Trainer Website]]
- [[Themes]]
- [[Agent Hub]]
- [[Token Usage Counter]]
- [[Models and Endpoints]]
- [[Words List]]

## Pass 137: look pass Settings fixes

Pass 137 fixed Settings > Config > Benchmarks Tests: list items that are objects show as `id - title` labels (for example `long_read_4k - Long-read check (4k)`) with the full JSON kept for save, instead of `[object Object]`; the note says structured items cannot be edited here, Remove deletes one when you Save, and values are edited in `config/benchmark-tests.json`. At 390 the Usage group heading now wraps the label and moves the whole count to its own line instead of splitting `0 tokens - 0` from `rows`. Screenshots: `logs/qa/final/settings-*.png`; report: `GamePlan/137-look-pass.md`.

## Pass 138 part B: context limits, mode models and the Advanced fold

Settings > Models now has **Context limit per model** (`#model-context-list`) and **Bubba Modes: model and context** (`#mode-model-list`) under the mapping table. Each model row shows its key, a number box, Scan, Save limit and Use default buttons, the scanned maximum with its source, and a plain warning when the value is above the maximum. The two plain lines under the heading state the rule: a limit sets only the raw input and output window; memory, the graph, J-Space and the multi-pass work stay on. Details and routes are in [[Models and Endpoints]] and [[Bubba Modes and Stop]]. In Settings > Appearance the theme editor now keeps its upload and style role fields inside an **Advanced** fold that starts closed and remembers the open or closed state; see [[Themes]].

## Pass 139: Usage per-model totals and shared context controls

- Settings > Usage now shows **Total tokens per model** (`#usage-model-totals`) above the Time window selector, one row per model with bar, number and a delete button that removes only that model's records; see [[Token Usage Counter]].
- Settings > Models and 03 Models use the same `buildContextControl` builder and the same `context-limits.json` store; see [[Models and Endpoints]].

## Pass 140: Settings > Modes and serving fold

- Settings has a new **Modes** page (`#page-modes`, `data-page-section="Modes"`) with the **Bubba Modes: model and context** editor (`#mode-model-list`, `#mode-model-note`). The editor was moved out of Settings > Models, which now keeps a one-line pointer to Settings > Modes. The same editor rows also appear on 03 Models, in the serving section and in the Chat and Coding mode rows, all on one store (`website/data/model-sources/mode-models.json`); see [[Bubba Modes and Stop]].
- The serving section's advanced block (slot rows, runtime config view, port, API key, extras) is behind one closed small fold (`#fd-advanced`, "Advanced serving settings") whose open/closed state is saved under `website/data/serving-prefs.json` via `GET/POST /api/serving/prefs`; Start/Stop, served ids and the one-line state stay visible. Details: [[Models and Endpoints]].

## Pass 141: agent list and templates

- Agent management lives on 04 Agents: the list is now editable (Add agent, Delete with one short confirm, last agent refused) and the create screen offers the eight code templates as starting picks. The template list lives in the app code and is always available, so a deleted template can be restored from it. Details: [[Agent Hub]].
- 01 Chat now uses the same compact composer layout as 03 Coding (Mode, Model, Reasoning and Send in the main row; the rest behind one closed More fold). Details: [[Chat Model Choice Votes Panels]]. Report: `GamePlan/141-agents-and-compact-chat.md`.

## Pass 142b: appearance and themes walk

Settings > Appearance and its Theme list were walked in a real browser on a fresh stack at 1366x768 and 390x844. Fixed: a per-page override preview leaked to other pages after Save; System mode was written as `light` on the page; deleting the active user theme left the old head CSS until reload; Reset everything to System lost its notice; and wrong theme files (SVG image, fake PNG, fake zip pack, non-WOFF2 font) now show their plain sentence before any request so the console stays at 0 errors. All six built-in themes and imported themes applied on every tab, survived F5 and a real stop and start, and a broken theme fell back to the System look. The palette and behaviour controls named in the 142b brief (painted background mesh/linear/radial/none, transparency, blur, fade, interface size, notification sounds, silence while focused, auto-archive days, include agents.md, separate Apply, separate Themes page) are not present in this app. Details: [[Themes]] and `GamePlan/142b-appearance-themes.md`.

## Pass 142a: live walk notes

Row 5 opened all 13 dynamic sections (611 settings in 13 sections). Unfinished or unclear items recorded for the owner: the same page names appear twice (dynamic Models, Benchmarks and Fine-Tune rows and static pages 03 Models and Settings > Benchmarks/Fine-tuner); the Folders footnote names a manual config script and `.cmd` restart while a Restart all services button exists; Fine-tuner target picker shows "Vision projector (optional, advanced) — Pillow is not installed in the training Python"; the Usage day tab ("1 Day") sits beside all-record totals; section eyebrow numbers skip (05, 07, 08, 09). No code changes for this row.

## Vault batch 3 links

- [[Settings Pages and Forms]]
- [[Settings Import, Export and Presets]]
- [[Appearance, Theme Schema and Editor]]
- [[Index]]
