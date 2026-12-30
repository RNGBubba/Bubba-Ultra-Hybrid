# Pass 103a: composer and slash commands

Date: 2026-12-27. Repo: `the project root`. Status: done. Committed locally, nothing pushed. The live stack on ports 8080, 8084, 8087, 8088 and 8089 was not stopped, restarted or called. No model was loaded and no GPU work ran. Backup first: `logs\pass103a-backup.txt`, PASS, `backups\slot1\2026-12-27`, 296 files / 17,266,898 bytes, total backups 241,138,663 bytes (main backup kept, under the 400 GB cap). Temp QA and patch files lived under `tmp\` and in the local browser profile inside `tmp\qa103a\` and were removed after the run.

Sources read first: `GamePlan\102-audit-fixes.md`, `website\index.html`, `website\app.js`, `website\styles.css`, `scripts\website_service.py` (chat and coding chat routes), `scripts\coding_workspace.py` (the coding chat lives in `website_service.py` beside the workspace helpers), `config\website.json` and `config\coding.json`. `research\chat-ui-patterns-2026.md` does not exist in the repo, so the patterns in the job request were used.

## 1. What changed

| Item | Status | What was done |
| --- | --- | --- |
| Quick Prompts removed | DONE | Removed the Quick prompts panel from 02 Chat, its `.prompt-chip` buttons, styles, ids, script bindings, empty-state text and old `.chat-side` / `.chat-prompts` CSS. `website_commands_test.py` check `quick_prompts_gone` scans the page, styles and script for every old marker. |
| Slash commands in both chat tabs | DONE | Shared command core (`cmdMenuQuery`, `cmdFilter`, `cmdFillText`, `cmdLeading`, `cmdKeyResult`) and shared UI controller serve 02 Chat and 03 Coding. Typing `/` at the start opens a menu directly above the input, filters as typed, Up/Down move, Enter runs an action or fills a prompt, Tab completes, Esc closes, and `no commands match` shows when empty. A command never runs unless it is at the start of the message. |
| Command files and built-ins | DONE | One markdown file per command under `website\data\commands\` (`# /name`, `Hint:`, `Kind: action\|prompt`, blank line, instructions). Built-ins seeded when missing: `/new`, `/model`, `/plan`, `/review`, `/clear`, `/compact`, `/rename`, `/help`; actions do real work and prompt commands fill the box with instructions plus typed arguments. Built-ins cannot be deleted; a hand-dropped file is read. |
| Edit commands form | DONE | Small form beside the composer in both tabs: name, one-line hint, instructions, Save, Delete and a `Custom` badge on user-made commands. |
| One composer row | DONE | 02 Chat: Model, Reasoning, Project, Tools and Send beside the message box. 03 Coding: Model, Reasoning and Tools beside the message box, with approval and send controls in the chat footer (no Project picker). Model shows `Auto`, every local model and every endpoint model grouped by source (`Local models`, `Endpoint - name`) with plain names. |
| Reasoning tiers | DONE | Auto, Low, Medium, High, Ultra and Bubba with one-line hints. 02 Chat marks `Auto · no extra thinking (Default)`; 03 Coding marks `Medium · balanced, 4 rounds (Default)`. Low to Ultra apply the tier rounds and `maxTokens` on 02 Chat; invalid values return 400. Bubba falls back to Ultra with a plain note on any endpoint that is not our own loopback front door. |
| Project picker (02 Chat only) | DONE | Optional, default `None`. Picking a project links the chat to its folder, file tools, memory namespace `project:<id>`, `BUBBA.md`, Change log and approval mode. The link is saved in the chat record and `/api/chat/history` returns `project_id` so the chat reopens linked; `POST /api/chat/project` links, unlinks and re-links. |
| Tools All and new Auto | DONE | Tools gains `All` (memory + J-Space + graph; plus file tools in coding). `Auto` attaches memory and graph always, and J-Space when the message asks about earlier steps or says "last time"; coding also attaches file tools. The reply meta line shows `tools attached: ...`. No web tool was added. |
| chat-completions compatible endpoints | DONE | 04 Models has an Endpoint models form: name, base URL, optional API key, model id, Fetch model list (`GET /v1/models`), Save endpoint, New endpoint, Edit and Remove. Endpoint models appear in both Model pickers grouped by source and are called at `<base URL>/chat/completions` through the same chat-completions compatible client. Reasoning Low to Ultra apply; Bubba falls back to Ultra with the plain note unless the endpoint is our own front door on loopback port 8080. |
| API key handling | DONE | Key stored only in `website\data\endpoints\endpoints.json`; API responses show `has_key` and a hint (last four characters, for example `...9988`) and never the full key; the key is never written to the logs or request log; Edit with an empty key field keeps the saved key. |
| Existing behaviour kept | DONE | Auto model pick and pin, votes, Details panels, Change log with Keep/Undo, approval modes, missions, themes in both skins, saved history on disk, read-only mission planning and check calls, strict CSP `script-src 'self'`, no inline script or handler, `textContent` only, loopback only and `website\data` never served. |

## 2. Files changed

- `scripts\website_service.py`: command and endpoint storage, routes `GET/POST /api/commands`, `POST /api/commands/delete`, `GET/POST /api/endpoints`, `POST /api/endpoints/delete`, `POST /api/endpoints/models`, `POST /api/chat/project`, `POST /api/chat/rename`; `auto_pick` and `select_tools` return the new Auto keys and `all`; chat and coding chat accept endpoint model references, `reasoning`, project links and memory namespace; reply fields `tools_attached`, `reasoning`, `reasoning_note`, `model_source`, `endpoint_name`, `project_id`, `changes`.
- `website\index.html`: Quick Prompts removed; shared command menu and Edit commands form in both tabs; 02 Chat composer row with Project; 03 Coding composer row without Project; Endpoint models form on 04 Models; default placeholders fixed.
- `website\styles.css`: Quick Prompts and dead chat-side styles removed; composer row, command menu, edit form, endpoint list/form styles added using existing theme variables; coding composer controls fit one row; single-column chat layout on 02 Chat.
- `website\app.js`: command core, menu and edit UI for both tabs, action handlers (`/new`, `/model`, `/clear`, `/rename`, `/help`), leading-command guard (never runs mid-message), dynamic Model pickers, reasoning hints, project link load/save, reply meta line, endpoint form logic, key never shown back, removed quick-prompt code.
- `scripts\coding_chat_test.py`: static markers updated for the new options/forms and the Auto attachment expectation (`memory+graph` beside the file tools).
- `scripts\website_commands_test.py` (new): 46 checks covering the command core in Node, command files and reload, Tools All and new Auto, reasoning tiers on 02 Chat, project link, endpoints, fake chat-completions compatible calls, key masking/logging and Quick Prompts gone.
- `scripts\phase8_logic_check.py`: old single-service Auto assertions replaced with Auto memory + graph, J-Space on earlier steps or "last time", and `all`.
- Docs: this report, `GamePlan\README.md` (still 80 lines, one new row), `vault\60 Website\Trainer Website.md`, `vault\60 Website\Coding Workspace.md`, `vault\60 Website\Chat Model Choice Votes Panels.md`, `vault\90 Reference\Terms\Words List.md`, `config\website.json` and `config\coding.json` comments.

## 3. Checks (real numbers, pass 103a)

| Check | Result | Log |
| --- | --- | --- |
| `scripts\coding_chat_test.py` | 108/108 PASS | `logs\pass103a-coding_chat_test.txt` |
| `scripts\coding_workspace_test.py` | 119/119 PASS | `logs\pass103a-coding_workspace_test.txt` |
| `scripts\coding_mission_test.py` | 46/46 PASS | `logs\pass103a-coding_mission_test.txt` |
| `scripts\website_theme_test.py` | 35/35 PASS; contrast minimum 4.84 light / 5.03 dark | `logs\pass103a-website_theme_test.txt` |
| `scripts\website_commands_test.py` | 46/46 PASS (22 command-core Node checks + 24 Python checks) | `logs\pass103a-website-commands-test.txt`, `logs\pass103a-website-commands-test.json` |
| `scripts\phase8_logic_check.py` | PASS | `logs\pass103a-phase8_logic_check.txt` |
| `scripts\phase9_service_guard_test.py` | PASS, 190/190 checks true, 0 false | `logs\pass103a-phase9_service_guard_test.txt`, `logs\phase9-service-guard-test.json` |
| `scripts\phase2_vault_check.py` | PASS, 14/14 checks; 49 notes; 1804 log refs checked, 0 missing; 385 public files; 0 bad names, 0 drive-letter hits, 0 control hits | `logs\pass103a-phase2_vault_check.txt`, `logs\phase2-vault-check.json` |
| `scripts\launcher_check.py` | 26/27, only known false `live_website_data_untouched` | `logs\pass103a-launcher_check.txt` |
| `py_compile` (changed scripts) | PASS, exit 0 | `logs\pass103a-py_compile.txt` |
| `node --check website\app.js` | PASS, exit 0 | `logs\pass103a-node-check.txt` |

Deferred as told: `scripts\finetune_bench_test.py` and `scripts\phase8_smoke.py`; no model load, no GPU work, no fine-tune run.

## 4. Browser QA

- Temp site copy under `tmp\qa103a\site`, temp data under `tmp\qa103a\data`, temp project `demo` with one pending change in its Change log, one saved endpoint `Studio API` (model `qwen-32b`, fake key), fake model/memory/graph/J-Space/chat-completions compatible servers on temp ports outside 8080-8089. The live stack was never called.
- 20 headless Chromium screenshots in `logs\qa\` with `pass103a-` names, at 1920x1080 and 1366x768 in Light and Dark: `chat-menu` (composer row and `/pl` menu filtered to Plan), `chat-custom` (Edit commands form with a saved `tidy` command, `Custom` badge, and `/tid` menu with Custom), `coding-pending` (Change log pending `notes.txt` change and joined coding composer row), `coding-menu` (`/re` menu filtered to Rename and Review), `models-endpoint` (Endpoint models list and form). Result record: `logs\qa\pass103a-qa-result.json`.
- Automated shot record: 20/20 shots ready, 0 console errors shown on page, 0 horizontal overflow (`scrollWidth` equals `clientWidth` on every shot), theme correct (light/dark) on every shot.
- Viewed by eye: 20 images (light and dark, both sizes, all five scenarios). Faults found and fixed during QA: the Tools select text was cut, the coding composer wrapped onto two rows, the coding model name was cut, and the new endpoint key field said "Leave empty to keep the saved key" instead of "Optional API key". After the fixes the coding composer fits one row with Model, Reasoning and Tools fully readable, the Tools select reads `Auto · what it needs`, and the key field shows `Optional API key`.
- QA script fault fixed during the run: the first headless command-line screenshot pass had random page-load aborts and a theme reload race; QA moved to a small Chrome DevTools client (`tmp\qa103a_cdp.js`) that sets the theme before page script, waits for the page ready flag and gives one retry. Final run: 20/20 shots, 0 errors.

## 5. Still open and why

- No known code fault. Full browser end-to-end chat calls against real local models were not run (live stack in use); the fake model and fake endpoint calls in `website_commands_test.py` cover the server paths and the QA page covered the UI with fake data.
- `research\chat-ui-patterns-2026.md` was not present, so its patterns were taken from the job request text.

## 6. What the owner must do

- Nothing for the code. The live stack was not touched; restart it when convenient to pick up the pass 103a server changes (commands, endpoints, composer fields, project links).
- New commands can be typed into the Edit commands form or dropped as markdown files under `website\data\commands\`. Endpoints are added on 04 Models; the API key is typed once and then never shown back in full.
- Full bench and the offline smoke test stay for a quiet-machine run as before.
