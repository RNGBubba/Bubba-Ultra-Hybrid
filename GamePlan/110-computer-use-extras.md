# Pass 110 — Computer Use extras around the embedded FreeDive feature

Date: 2026-12-27. Start HEAD: `e5daf68` (pass 109, built-in browser). FreeDive's own source was not changed. Light checks only: no GPU, no stack start, no real model call, no real mouse, keyboard or screen control. Tests ran in temp folders under `tmp/` and removed them at the end. Real `website/data` was not changed. Commit is local only as `MrBubba <mrbubba@localhost>`, nothing pushed.

## 1. What was built

1. **Emergency stop:** Esc twice within one second (existing stop key) and a big **Emergency stop** button in the new Computer Use panel. Both call the user-stop path: held keys and mouse buttons are released and confirmed first, the helper, the orchestrator and the toggle stop, and the reason is stored as the user. Later tool calls return `The user stopped computer use with the emergency stop; the stop came from the user. Do not continue acting.` The banner, panel and consent text state this in plain words.
2. **Do-not-touch list:** the user's own settings file `config/computer-scope.json` now accepts `windows` (window titles) beside `drives`, `folders` and `paths`. It ships empty and is editable in Settings. The service asks the helper for the focused window title through the new `/window` route (`{"op":"window","window":"..."}`; no picture and no input). The bridge checks the current window title and the action text before every action, including screenshot reads: a blocked window returns `blocked by the deny list: the current window is on your do-not-touch list.` and a matched folder or path returns `blocked by the deny list: the request names a protected place.` No helper action runs. The shipped list is empty; no owner folder is named in any public file.
3. **Action log per chat:** every action is logged with time, action, what was clicked or typed, the window title, whether it was allowed and how it was approved (`allowed`, `kept_by_user`, `denied_by_user`, `refused`, `read_only`, `pending`, `step_limit`, `user_emergency_stop`, `stop`). The Computer Use panel shows the rows newest first for that chat and **Save log** writes a text file under `data/freedive/action-logs/`.
4. **Screenshot handling:** per-chat screenshot index under `data/freedive/shots/index.json`. `maxShotsPerChat` (default 20) keeps only the newest shots for that chat and deletes older files first. `minShotIntervalS` (default 2) refuses a screenshot too soon with a plain wait message. Deleting a chat removes that chat's screenshots; service shutdown or website stop removes every screenshot and the index. Screenshots never go into the vault, git or the release.
5. **Steps and limits:** `maxActionsInARow` (default 10) is the most computer actions in a row before BubbaAI must ask the user to carry on. The action is refused with `need_continue: true` and a plain ask; the panel shows **Carry on**, which calls `POST /api/computer/continue`. `readOnlyMode` (default off) lets BubbaAI look and read the screen (screenshots work) but refuses click, type, key and open with `read-only mode is on: BubbaAI may look and read the screen but cannot click or type.` The panel has a matching read-only switch that saves the setting.
6. **Computer Use panel:** a **Computer Use** button beside the input in 02 Chat and 03 Coding opens a side panel `#chat-computer-panel` / `#cw-computer-panel` with the **Emergency stop** button, on/off status, current window name, read-only switch, computer action count, Carry on button, note line and the action log with Save log. Colours come from theme variables only, so light and dark both follow the site theme. No inline script or handler; CSP unchanged.
7. **Usage and counts:** every computer action writes one usage row under source Tools with `kind: "computer_use"` and model `freedive_<action>`. The token counter summary adds `computer_actions`, and the Usage card lists Computer actions beside RAM, disk free and backups. The panel also shows the count.
8. **Tests:** new `scripts/computer_use_extras_test.py` (18 checks) uses the existing fake helper `scripts/freedive_fake_helper.py` and the real service, bridge and website handler in temp folders. No real screen, mouse or keyboard input is used.
9. **Docs:** this report, `GamePlan/README.md` row, root `README.md` line (75 lines), vault notes `FreeDive Computer Use`, `Computer Use Scope and Stop`, `Trainer Website` and `Words List` updated.

## 2. Files changed

- New: `scripts/computer_use_extras_test.py`, `GamePlan/110-computer-use-extras.md`.
- Edited: `scripts/freedive_bridge.py`, `scripts/freedive_service.py`, `scripts/freedive_helper.py`, `scripts/freedive_fake_helper.py`, `scripts/website_service.py`, `scripts/website_settings.py`, `scripts/token_counter.py`, `config/freedive.json`, `config/computer-scope.json`, `website/index.html`, `website/app.js`, `website/styles.css`, `README.md`, `GamePlan/README.md`, `vault/60 Website/FreeDive Computer Use.md`, `vault/85 Computer Use/Computer Use Scope and Stop.md`, `vault/60 Website/Trainer Website.md`, `vault/90 Reference/Terms/Words List.md`.

## 3. Settings added

| File | Key | Default | Meaning |
| --- | --- | --- | --- |
| `config/freedive.json` | `readOnlyMode` | `false` | Look and read only; never click or type. |
| `config/freedive.json` | `maxActionsInARow` | `10` | Most actions in a row before asking the user to carry on. |
| `config/freedive.json` | `maxShotsPerChat` | `20` | Most screenshots kept per chat. |
| `config/freedive.json` | `minShotIntervalS` | `2` | Least time in seconds between two screenshots in one chat. |
| `config/computer-scope.json` | `windows` | `[]` | Blocked window titles for the do-not-touch list. |

Settings total is 605 rows in 13 sections at this pass (computed from a temp copy of `config/`).

## 4. Routes added

- `GET /api/computer/state?chat_id=&tab=` — on/off, read-only, window, needs_continue, steps, action log, action count, shot count, computer actions, emergency text.
- `POST /api/computer/readonly` — `{"read_only": true|false}`, saves `readOnlyMode` in `config/freedive.json`.
- `POST /api/computer/continue` — `{"chat_id": "..."}`, clears the step limit for that chat.
- `POST /api/computer/log/save` — `{"chat_id": "..."}`, writes a text file under `data/freedive/action-logs/`.
- `POST /api/computer/emergency-stop` — user stop, returns `stopped_by_user: true`.
- Service route `GET /window` (token required) returns the focused window title from the helper.

## 5. Checks (real results from this pass)

| Suite | Result |
| --- | --- |
| `scripts/computer_use_extras_test.py` (new) | 18/18 PASS, 1.79 s |
| `scripts/freedive_test.py` | 14/14 PASS |
| `scripts/no_hardcoded_pc_test.py` | 4/4 PASS |
| `scripts/website_settings_test.py` | 27/27 PASS |
| `scripts/website_usage_test.py` | 28/28 PASS |
| `scripts/website_theme_test.py` | 35/35 PASS |
| `scripts/website_commands_test.py` | 46/46 PASS |
| `scripts/website_concurrency_test.py` | 16/16 PASS |
| `scripts/freedive_runtime_test.py` | 8/8 PASS, 12.08 s |
| `scripts/coding_chat_test.py` / `coding_workspace_test.py` / `coding_mission_test.py` | 112/112, 119/119, 46/46 PASS |
| `scripts/website_agents_test.py` / `website_history_test.py` / `website_reasoning_test.py` / `website_limits_test.py` | 22/22, 44/44, 13/13, 14/14 PASS |
| `scripts/website_mcp_test.py` / `website_skills_test.py` / `website_data_check_test.py` | 27/27, 22/22, 6/6 PASS |
| `scripts/phase8_logic_check.py` / `phase9_service_guard_test.py` / `phase9_config_validate_test.py` | PASS |
| `scripts/launcher_check.py` | 27/27 PASS |
| `scripts/phase2_vault_check.py` | PASS (log refs 1817, 0 missing, 0 forbidden name, 0 drive-rule, 0 control-character hits) |
| `py_compile` changed scripts | PASS |
| `node --check website/app.js` | PASS |

The new suite proves: emergency stop releases held input and reports the user stop to a later model call; a blocked window title refuses a screenshot and a blocked folder refuses an open with no helper action; read-only refuses click and type while a screenshot still runs; the action log has time, action, detail, window, allowed and approval rows newest first and saves to text; five screenshots with `maxShotsPerChat=3` leave only the newest three files, the interval setting refuses a rapid shot, chat delete removes only that chat's shots, and shutdown clears all shots and the index; the step limit asks to carry on and Carry on allows more actions; computer actions count in the usage counter with kind `computer_use`; the panel and settings endpoints, the new settings rows, the windows list save and refusal, the usage count, panel page markers and unchanged CSP pass.

Not run: no model load, no GPU work, no stack start, no real FreeDive helper call on the real desktop, no real mouse or screenshot. The real helper `window` op is a plain Windows focused-window title read and was not run against a real desktop in this pass. Full `finetune_bench_test.py` and `phase8_smoke.py` stay deferred while the stack is up.

## 6. What the owner must try by hand

1. Restart the website service so it loads the new routes and UI: run `Stop-Bubba.cmd`, then `Start-Bubba.cmd` (or restart only the website child).
2. Open 02 Chat and 03 Coding; press **Computer Use** beside the input. Check the panel in light and dark: Emergency stop button, status, window name, read-only switch, computer action count, action log and Save log.
3. Turn FreeDive on with consent. Ask for a screenshot and one safe click; check the panel shows the real window title, the action rows newest first with allowed/approval, and Save log writes a text file under `data/freedive/action-logs/`.
4. Turn the read-only switch on; ask for a click (refused with the read-only message) and a screenshot (works). Turn it off again.
5. Set `maxActionsInARow` low in Settings (for example 2), start a few actions in one chat and check the third asks to carry on and the panel shows Carry on; press Carry on and check actions continue.
6. Add a safe window title or folder name to `config/computer-scope.json` (or Settings > Advanced) on a test window; focus it and ask for an action; check it is refused before any helper action. Remove the entry after the test. Keep the shipped list empty; never copy your own folder names into a public file.
7. Take several screenshots in one chat, check old ones are deleted at `maxShotsPerChat`, delete the test chat and check its screenshots are gone, then stop the stack and check `data/freedive/shots` is empty of `.jpg` files and `index.json`.
8. Press Esc twice or the Emergency stop button while a step is held; check the message says the stop came from the user and the next model call is refused with the user-stop text.
9. Open Settings > Usage and check the Computer actions count beside the other usage numbers.
10. Nothing was pushed. Commit is local only.
