# 113 — User walkthrough of the BubbaAI website (read-only test)

- Repo: `E:\Bubba`, HEAD `449b1376bbfe894a432f90a06feb87f62de1b09c`
- Date: 2026-12-27, about 14:37 to 15:10 local time
- Site: `http://127.0.0.1:8089` (already running when the test started; all services up: 8080, 8084, 8087, 8088, 8089)
- Tools: Playwright (Node) driving Chromium 1255, headless. Light and dark theme. Desktop 1440x900 and 1366x768, tablet 768x1024, phone 390x844.
- Screenshots: `logs/113-walkthrough/` (names are given in each item). Raw logs: `logs/113-walkthrough/*.json`.
- No model was loaded and no training was started by this walkthrough. Every chat POST (`/api/chat`, `/api/coding/chat`, `/api/agents/chat`) was intercepted in the browser and returned a fake 503, because the real endpoint would have made llama-swap load a model. The service request log has no chat POST from this test.
- Note: another process on this PC ran test scripts at about 15:06-15:07 (logs `pass105-*`, `pass110b-*`, `pass111-*`) and that process loaded `bubba-4b` + `bubba-slot`. It was not this walkthrough. At the start and during the test the site showed 0 models loaded.
- Clean up: the test setting change (`config/website.json`), the do-not-touch entry (`config/computer-scope.json`), the scratch projects, the dry-run benchmark folder and the theme, skill, MCP server and endpoint test records were all removed or restored to HEAD. This report and `logs/113-walkthrough/` are the only files left from this test.
- Note: `git status` also shows other changes made by something else during this hour (`README.md`, `vault/Index.md`, `vault/Start Here.md`, `tools/llama.cpp/.../llama-connect.exe`, `THIRD-PARTY-NOTICES.md`, `vault/90 Reference/Licences in Plain Words.md`, two staged venv files). This walkthrough did not make them.

## Summary of what worked

- The site loaded and ran with no model loaded. All six views (Overview, Chat, Coding, Models, Agents, Settings) rendered, no console errors and no failed requests on normal navigation.
- Theme System/Light/Dark works, persists after reload, and the dark theme has no light patches on the pages I checked.
- Overview: telemetry (GPU, RAM, models loaded 0/7, Active mode Idle) updates; "Open chat" opens Chat; "See the two-hop path" opens the Graph section.
- Chat: `/` menu lists commands and skills, filters as you type, Escape closes it; `/help`, `/model bubba-9b`, `/rename` work; edit command save/delete works with clear errors; 2+ letter search works; Archived toggle works; FreeDive consent dialog opens and Escape closes it with the switch still OFF; Browser panel opens and hides; Computer Use panel opens, Emergency stop reports "Stopped by the user", Save log writes a file.
- Coding: New project (in `tmp/`), +File, +Folder, open, edit in CodeMirror, Save, Find in file, Rename (F2 button), delete file and folder with confirmation, name search, content search (plain and regex error), Show hidden, Refresh, Project memory dialog, collapse/expand sidebar, project picker, Open folder picker, all five side tabs, approval and reasoning pickers update the mode badge, mission Start with an empty goal shows "Type the mission goal first.".
- Models: Refresh, Copy URL, Copy key, bad endpoint input errors are clear, New endpoint clears the form, Unload is disabled because nothing is loaded.
- Agents: all 8 agents open; role preset fills the template; Save; Reset; Clear chat.
- Settings: Usage window; theme upload (bad file refused with a plain message, good file previews then saves, renames and deletes, top bar updates); do-not-touch add (clear refusal for empty value) and remove; settings search; out-of-range number refused ("Status cache s must be between 0 and 3600"); save valid value; export JSON (607 settings); import dry-run preview (0 to change / 607 same); skills new/save/delete and built-in protected; MCP new/test/save/delete; Folders page reload; Fine-tuner page opens with target card and folder browser; Benchmarks page opens, folds open, per-part Dry run saved `bm-…` with sample scores, comparison selects update.
- Keyboard: Shift+Tab from the brand reaches the skip link; Enter on it moves to the content; Tab order inside the views is logical; ArrowRight moves between top tabs and shows the tab; Escape closes the Kill website dialog, the FreeDive consent dialog and the New file prompt; Enter opens a settings section.
- No "coming soon", "TODO", "lorem", "FIXME" or stub text was found in `website/index.html` or `website/app.js`.

---

## Overview / top bar / global

### 1. Public text names other vendors and products (major)
- Did: read all visible text on every page, both themes, all tooltips and placeholders; grepped `website/`.
- Saw:
  - Benchmarks, card E: "Qwen3.5-4B (its base), Qwen3.5-9B, Qwen3.5-2B, Qwen3.5-0.8B, Ornith-1.5-9B and Qwen3-4B-2507" (`website/index.html:1275`, `website/app.js:4357-4358`, `4519-4520`).
  - Benchmarks, judge endpoint placeholder: "e.g. bubba-9b or gpt-5-mini" (`website/index.html:1483`).
  - Settings, Add a local server buttons: "Ollama · 11434", "LM Studio · 1234", "llama.cpp · 8080", "vLLM · 8000" (`website/index.html:1582-1585`).
  - Fine-tuner: target card "E:\Bubba\training\base\Qwen3.5-4B" and "8.68 GB listed for https://huggingface.co/Qwen/Qwen3.5-4B" (`website/app.js:2953`), model list "mmproj-Qwen3.5-4B…, Ornith-1.5-9B-Q4_K_M.gguf…, Qwen3-Embedding-0.6B…, qwen3-reranker…, Qwen3.5-0.8B…, Qwen3.5-2B…".
  - Models page cards: "Plain 4B beside Ornith" and group "ORNITH-LONG" (`website/app.js:8-13`); `MODEL_INFO` labels "(Ornith)" (`website/app.js:12-13`).
  - FreeDive consent text: "Download it only from the FreeDive GitHub release page" (`website/index.html:1629`).
  - Also "chat-completions compatible" / "compatible API" on the Models page (`website/index.html:736,741`).
- Expected: no public text names another AI vendor's models or another product (per the job's rule 4). Benchmark comparison and base-weight source can be described without vendor names on the page, or the rule needs an explicit exception for these two places.
- Severity: major.

### 2. Developer words in public footnotes (minor)
- Did: read every footnote and helper line.
- Saw: long technical footnotes visible to every user, for example Chat: "Slash commands are saved as markdown files under `website/data/commands` … Tool schemas come from each service's `/tools` endpoint" (`website/index.html:274`); Models: "State from `GET 127.0.0.1:8080/v1/models`, `/running` and `/health` … POST /api/… The key … lives in the gitignored file `config/serving-auth.json`" (`website/index.html:807`); Coding: "…content search uses `ripgrep` when it is on PATH… Project records and tab state live under `website/data/coding` and are never served as static files" (`website/index.html:714-721` region); Benchmarks and Fine-tuner footnotes are longer than most pages (Fine-tuner footnote text from `website/index.html:1103`).
- Expected: short plain-language notes; API/config details belong in docs, not the page footer.
- Severity: minor.

### 3. No "Data" tab (observation, not counted)
- The job listed "Data". The site has no Data tab or page. Data lives under Settings: Usage card, Folders page, Backups setting. Nothing broken; just noting it.

---

## Chat (01 Chat)

### 4. Unknown slash command and Enter does nothing (minor)
- Did: typed `/doesnotexist` and pressed Enter.
- Saw: menu shows "no commands match"; Enter leaves `/doesnotexist` in the box, sends nothing, no toast, no message, status stays "Ready. No conversation yet." (`logs/113-walkthrough/10-chat-slash-menu.png` shows the menu).
- Expected: a short message ("Unknown command. Type /help") or the text sent as a normal message.
- Where: `website/app.js:584-587` (`handleLeadingCommand` returns false for unknown command, then the open menu swallows Enter).
- Severity: minor.

### 5. Agent picker shows name twice (minor)
- Did: opened the Agent picker on the Chat composer.
- Saw: options read "Brain · Brain", "Code · Code", "Reviewer · Reviewer", "QA · QA", "Critic · Critic", "User Tester · User Tester", "Security · Security", "Vulnerability Checker · Vulnerability Checker" (same in Coding chat).
- Expected: "Brain" or "Brain · role" where role differs (e.g. "Brain · planner").
- Where: `website/app.js:9053` builds `a.name + ' · ' + a.role`, and the shipped role equals the name.
- Severity: minor.

### 6. Internal helper models appear in the Model picker (minor)
- Did: opened the Model picker on Chat.
- Saw: "Drafter slot · 0.8B" and "Slot router · 0.8B" beside the five Bubba chat models.
- Expected: only chat-capable models in the chat picker, or a clear helper label/section.
- Where: `website/app.js:6-13` (`MODEL_INFO`), picker filled from the model list.
- Severity: minor.

### 7. One-letter history search shows the wrong note (polish)
- Did: typed "h" in "Search all chats".
- Saw: note says "No saved chats yet." (there were no saved chats at that point), not the 2+ letter hint from the placeholder "Search all chats (2+ letters)".
- Expected: "Type at least 2 letters." whenever the query is shorter than 2.
- Where: `website/app.js:2402-2413`.
- Severity: polish.

### 8. Two "New chat" buttons in the same panel (polish)
- Did: looked at the Chat toolbar and the history panel.
- Saw: "New chat" (left history panel) and "NEW CHAT" (toolbar) side by side, both start a new chat.
- Expected: one button.
- Where: `website/index.html:148` and `website/index.html:172`.
- Severity: polish.

### 9. Empty computer log is still written to disk (polish)
- Did: opened Computer Use with 0 actions and clicked "Save log".
- Saw: toast "Action log saved to a text file: E:\Bubba\website\data\freedive\action-logs\action-log-all.txt".
- Expected: refuse or say "No actions to save" when the log is empty; do not show a full local path in a toast.
- Where: `website/index.html:271`, handler in `website/app.js` (`chat-computer-log-save`).
- Severity: polish.

---

## Coding (02 Coding)

### 10. Coding chat composer is clipped and its labels overlap at desktop and phone widths (major)
- Did: opened Coding at 1440x900, 1366x768 and 390x844, light and dark.
- Saw: in the right column (Chat side tab) the composer controls overlap: model/reasoning/agent/tools labels run together as "REASONINGAGENT", "TOOLS", "OPEN IMIT" (TOKEN LIMIT broken vertically), selects show only "Au", "M", "N", "A", the helper hint "balanced depth" is cut to 31 px of 69 px, and the token-limit box is pushed under the buttons. Measured: `#cw-chat-reasoning-hint` clientWidth 31 / scrollWidth 69 at 1366 and 1440; at 1440 the chat column is 380 px wide. Same breakage at phone width.
  Screenshots: `02-coding-light-viewport.png`, `02-coding-light-desktop.png`, `03-coding-dark-desktop.png`, `91-phone-coding-light.png`, `94-phone-coding-dark.png`, `97-1366-coding.png`.
- Expected: labels and selects readable without overlap at all widths; if the column is too narrow, stack the controls or wrap them.
- Where: `website/styles.css:1241-1278` (`.cw-chat-form .composer-controls { flex-wrap: nowrap }`, `.cw-chat-form .composer-pick { flex: 1 1 0 }`, `.composer-hint` ellipsis), `website/styles.css:2686` (`.cw-chat-actions`), `website/index.html:501-540` (composer markup).
- Severity: major.

### 11. New project accepts a protected folder, then every file action is blocked (major)
- Did: New project, name `walk-scratch`, parent `C:\Users\<user>\AppData\Local\Temp\bubba-walk-parent`.
- Saw: dialog closes, toast "Project created: walk-scratch", `BUBBA.md` is created on disk, project opens. Then the tree shows "This folder is empty…" and the note prints a long refusal: "Blocked by Do-Not-Touch rule DEF-APPDATA: C:\Users\<user>\AppData\Local\Temp\bubba-walk-parent\walk-scratch is protected. Hidden per-user application data. It holds app settings, browser profiles, local databases, and user configuration. The action was not started. Resolved path: C:\Users\<user>\AppData\Local\Temp\bubba-walk-parent\walk-scratch." The "+ File" prompt accepts `hello.txt` and shows the same refusal in tiny dialog text; the tree never loads.
  Screenshot: `31-coding-project-created.png`.
- Expected: New project checks the do-not-touch rules before it writes anything and refuses inside the dialog with "This folder is protected; pick another parent". A user who picks Temp (a normal scratch place) gets a dead project and has to remove it.
- Where: `website/app.js:6884` (`cwCreateProject` calls `projects/create` then opens the project; the tree call `cwReloadTree` fails later), server route `/api/coding/projects/create` (`scripts/website_service.py:6540`), tree route `/api/coding/tree`.
- Severity: major.

### 12. Browser/Computer buttons are hidden when the Computer tab is open (minor)
- Did: clicked Browser in the Coding composer. The right column switched to the Computer tab and showed the Browser panel. Clicked Hide. Then tried Computer Use.
- Saw: after Browser switched to the Computer tab, the composer (with the Browser and Computer Use buttons) is not visible; the Computer tab's empty text says "Press Browser or Computer Use in the composer to open a panel here." but that composer is in the Chat tab. Computer Use could only be clicked after clicking the Chat tab again.
  Screenshot: `46-coding-browser-panel.png`, `45-coding-computer-tab.png`.
- Expected: either keep the composer visible in all side tabs, or put Browser / Computer Use buttons inside the Computer tab, or word the empty state to say "in the Chat tab".
- Where: `website/index.html:632` (empty-state text) and `website/app.js` side-tab switch after `cw-browser-btn`.
- Severity: minor.

---

## Models (03 Models)

### 13. API key shown in full on the page (minor)
- Did: opened Models.
- Saw: "YOUR API KEY" field shows the full key in plain text (`sk-ce057014b74…`) in a read-only text input, with "Copy key" and "New key", while the switch says "Key is OFF".
  Screenshot: `02-models-light-viewport.png`.
- Expected: masked value with a "Show" toggle (the key text is only needed for copy).
- Where: `website/index.html:769` (`<input id="key-field" type="text" readonly>`).
- Severity: minor.

### 14. "Unload llama-swap models" is disabled with no reason (minor)
- Did: opened Models with 0 models loaded.
- Saw: button is greyed out; no `title` tooltip and no text explains that it is disabled because nothing is loaded.
- Expected: title "No models are loaded" or keep it enabled with a message.
- Where: `website/index.html:730`, `website/app.js:6106,6127`.
- Severity: minor.

### 15. Raw Python/WinError text is shown to the user (minor)
- Did: typed a dead endpoint URL and clicked "Fetch model list"; clicked "Ollama · 11434" in Settings; tested a dead MCP URL; imported a non-JSON file.
- Saw:
  - Models: "endpoint did not answer at http://127.0.0.1:9/v1 (URLError: <urlopen error [WinError 10061] No connection could be made because the target machine actively refused it>)".
  - Settings preset: note first shows "Adding local server..." and later the same raw URLError text.
  - MCP test: "Tool server 'Walkthrough MCP' could not be reached at http://127.0.0.1:9/mcp: [WinError 10061] No connection could be made…".
  - Settings import: "import text is not valid JSON: Expecting value: line 1 column 1 (char 0)".
- Expected: plain messages ("The server did not answer. Is it running?"), technical detail only in a details/log.
- Where: server error strings surfaced through `website/app.js:863-890` (endpoint fetch), `10346-10360` (preset add), `10044-10055` (MCP test), `10291-10305` (import).
- Severity: minor (the preset "stuck on Adding…" for ~2 s is part of this).

---

## Agents (04 Agents)

### 16. "Template text" wording and the "!" badge are unclear (minor)
- Did: opened Agents with the shipped data.
- Saw: tab badge "!" with tooltip "Some agents still use their template text"; page says "8 agents ready · 8 still on template text"; every agent shows a "Template text" tag and a "!" badge; the editor lists `agents.md`. A new user has no idea what "template text" means or what to do about the "!".
  Screenshot: `02-agents-light-viewport.png`.
- Expected: plain wording such as "Not customized yet" with a short hint ("Edit this text and press Save to make it yours").
- Where: `website/index.html:35,826,828`, `website/app.js:9070,9289-9292`.
- Severity: minor.

### 17. "Reset to template" overwrites the agent without asking (minor)
- Did: clicked "Reset to template" on Brain.
- Saw: immediate reset, toast "Agent reset to template.", note "Reset brain to its template." No confirmation, no undo.
- Expected: a confirm dialog like the file delete dialog, or keep the previous text as undo.
- Where: `website/app.js:9215-9231`.
- Severity: minor.

### 18. Agent chat errors are terse (polish)
- Did: sent a message with `/api/agents/chat` intercepted (fake 503).
- Saw: the reply bubble shows the error text and the meta line is just "error"; no toast; Assistant "Clear" restores the empty state.
  Screenshot: `62-agents-chat-error.png`.
- Expected: a readable meta line ("not sent") and the same kind of error toast used in Chat and Coding.
- Where: `website/app.js:9270-9284`.
- Severity: polish.

---

## Settings (05 Settings) — Usage, Appearance, Do-not-touch, sections, pages

### 19. "Reset to default" fails after saving a whole number into a float setting (major)
- Did: opened Settings → General, row "Status cache (seconds)" (`service.status_cache_s`, shipped default `2.0`), typed `3`, pressed Save ("Saved service.status_cache_s in config/website.json."), then pressed "Reset to default".
- Saw: note stays "Saved …", the input stays `3`, and the row shows the error "saved default is not valid: Status cache s must be a whole number" (same text from the API: `{"ok": false, "error": "saved default is not valid: Status cache s must be a whole number"}`). The setting is only restored by hand.
- Expected: Reset puts `2.0` back and says "Reset service.status_cache_s to the shipped default."
- Where: `scripts/website_settings.py:626-628` (validation compares the value type to the current file value; after saving `3` the original is an int, the default `2.0` is a float), `scripts/website_settings.py:1071` (`_apply_reset`), `config/website.json:16` (`"status_cache_s": 2.0`). Same pattern can hit any float setting where the user saves a whole number.
- Severity: major.

### 20. The "Add a local server" presets are vendor names and the click adds nothing without a local app (minor + part of item 1)
- Did: clicked "Ollama · 11434", then "Custom entry".
- Saw: note went "Adding local server..." and then the raw URLError from item 15; no endpoint was saved (good); "Custom entry" only focuses the name box and notes "Type a name, base URL and model id for a custom local server." The four preset buttons carry other products' names (`website/index.html:1582-1585`, `scripts/website_service.py` `PRESETS`).
  Screenshot: `77-settings-add-local-server.png`.
- Expected: if the product rule in item 1 stands, these should be generic ("Local server on port 11434") or moved to docs.
- Severity: minor.

### 21. Settings pages are very long and wordy (polish)
- Did: scrolled Settings, Fine-tuner and Benchmarks top to bottom.
- Saw: Do-not-touch built-in list alone is several screens; Fine-tuner footnote is ~1,800 characters; Benchmarks footnotes are similar. The information is correct, but a first-time user has to scroll past a lot of rule text to reach the controls.
- Expected: keep the current wording behind collapsible "Details" so the controls come first.
- Where: `website/index.html:888-934` (themes/do-not-touch cards precede the settings list), `website/index.html:1103`, `1507`.
- Severity: polish.

---

## Fine-tuner (Settings page) and Benchmarks (Settings page)

No new defects beyond items 1, 15 and 21. What was checked:
- Fine-tuner: page opens, summary shows GPU/RAM/8 base model files/0 datasets, target card for Main model shows Qwen base weights (item 1), dataset select and engine select populate ("Dry run", "Local trainer"), checkpoint folder Browse opens the picker. "Start run" was **not** pressed (job rule: no training).
- Benchmarks: summary "GPU ready · 8 tests listed · 5 full-system choices · N run(s) on disk"; fold cards open; chart shows the "No benchmark has a Bubba run yet" note; Score table and notes fold opens; per-part Dry run saved a sample run and added it to the compare picker (then removed); "Runs through = Model only" shows the model select; diagnostic suite list shows S1–S8 with item counts; Optional judge pass checkbox shows the judge fields.
- Public benchmark controls: Stop and Pause were disabled with correct tooltips ("No public benchmark run is going now"); clicking disabled Pause did nothing (expected). **Resume was enabled** for the saved run `pb-20261226-190411-4ea8ad`. Resume and "Run public benchmark" were **not** clicked because they load models. A diagnostic suite run was **not** started for the same reason. So Stop/Pause/Resume on a running suite were not exercised end to end; that needs a model or a fake backend.

---

## Responsive and keyboard

### 22. First Tab after load skips the header and the skip link (minor)
- Did: loaded the site fresh and pressed Tab once.
- Saw: focus is already on `SECTION#overview.tab-panel` (it has `tabindex="0"`), so the first Tab goes to the "Open chat" button. Shift+Tab from the brand reaches the "Skip to content" link, and Enter on the skip link moves to content.
- Expected: on first load, focus starts at the top of the page (skip link, brand, tabs, theme).
- Where: `website/index.html:57` (`<section id="overview" … tabindex="0">`), tab focus code in `website/app.js:1019-1050` region.
- Severity: minor.

### 23. Phone top bar takes about a quarter of the screen (polish)
- Did: opened the site at 390x844.
- Saw: brand, status row, theme buttons and the five tabs wrap into four rows (~230 px) before any page content. No horizontal overflow on any tab (scrollWidth = 390 on all six views); tabs and theme buttons stay usable.
  Screenshot: `90-phone-overview-light.png`, `91-phone-*-light.png`.
- Expected: a compact single-row header with a menu, or smaller wrapping.
- Severity: polish.

### 24. Phone Chat model select cuts its label (polish)
- Did: looked at the Chat composer at 390x844.
- Saw: the Reasoning select shows "Auto · uses the model's def" cut at 150 px.
  Screenshot: `91-phone-chat-light.png`.
- Expected: full label or a shorter mobile label ("Auto").
- Where: `website/styles.css:1244` (`max-width: 150px`), `website/styles.css:1247` (`#chat-reasoning` max-width 300px).
- Severity: polish.

---

## Counts per severity

| Severity | Count | Items |
|---|---|---|
| blocker | 0 | — |
| major | 4 | 1, 10, 11, 19 |
| minor | 11 | 2, 4, 5, 6, 12, 13, 14, 15, 16, 17, 22 |
| polish | 7 | 7, 8, 9, 18, 21, 23, 24 |
| total | 22 | — |

## Windows and console notes

- No console errors or failed requests during normal navigation in either theme.
- The only 4xx/5xx responses came from deliberate bad input (400 endpoint validation, 400 settings reset, 502 dead endpoint) and from my simulated 503 chat responses (intercepted in the browser, never reached the server).
- `logs/phase8-website-service.log` shows two harmless "GET error … ConnectionAbortedError/WinError 10053" lines while pages were closing.

## What to fix first

1. **Item 10** — Coding composer clipping/overlap. It is visible on every desktop size and on the phone and makes the main Coding controls unreadable.
2. **Item 19** — "Reset to default" broken for float settings after a whole-number save (`service.status_cache_s`). One-line fix in the type check, plus a test.
3. **Item 11** — New project must check the do-not-touch rules before it creates a folder; otherwise a user gets a dead project with a wall of rule text.
4. **Item 1** — remove other vendors' names from public text (or get an explicit written exception for Benchmarks card E and Fine-tuner base weights). Start with `Qwen3.5-*`, `Ornith`, `gpt-5-mini`, `Ollama`/`LM Studio`/`vLLM`/`Hugging Face`.
5. **Item 15** — hide raw WinError/URLError/JSON parser text behind plain messages.
6. **Items 5, 6, 16** — small wording fixes in the pickers and the Agents "template text" label.
