# FreeDive Computer Use

Part: Website. Folder: `60 Website\Tools, browser and computer\`.

## What it is

FreeDive is an optional computer-use helper on the same PC. It is a separate MIT program, not part of BubbaAI; a user installs it, and the site only drives it. In this build our service starts a helper under the vendored FreeDive source at `tools/freedive`; the helper uses FreeDive's own capture and input code. A fresh install starts OFF. After the user consents, FreeDive and its consent are saved in `website\data\freedive\state.json` under the keys `on`, `consent`, `whole_screen_consent`, `model` and `turned_on_at`. They stay on across a start, a stop, a crash and a helper restart until the user turns FreeDive off at its switch. Only the user's own off action clears consent.

## Runtime

FreeDive's own runtime is vendored under `tools/freedive/vendor/`: embeddable Python 3.12.10, 35 pinned wheel files for Python 3.12 on Windows x86_64, and a ready `venv` built with no internet. `pythonExe` in `config/freedive.json` points at `vendor/venv/python.exe`. `/health` on the FreeDive service reports `runtime_ready: true` only when that runtime imports FreeDive's modules and the browser path setting resolves (`browserPath`, or the first existing `browserCandidates` browser). Rebuild offline with `tools/freedive/vendor/install-offline.cmd` (or `.sh`); it sets `--no-index --find-links wheels` and keeps its temp and cache inside the vendor folder. The helper has a harmless `selfcheck` op that imports the modules, lists the detected browser and checks the data paths; it takes no screenshot, moves no mouse and opens no window. Newer FreeDive pin note: `pyjwt` is pinned `2.15.1` like FreeDive's `pyproject.toml` (the first vendored copy had the non-existent `15.1.1`). Not vendored: optional shield OCR (`winrt-*`), local voice (`onnxruntime`, `onnx-asr`) and microphone (`sounddevice`) extras. The vendored set is 145,628,874 bytes; Python licence is `LICENSES/Python-3.12.10-LICENSE.txt`, wheel licences are listed in `NOTICE`.

## What the site shows

- **FreeDive toggle:** in the composer row of 02 Chat and 02 Coding. Off: `FreeDive: OFF` in grey, `aria-pressed="false"`. On: `FreeDive: ON` in the accent colour, `aria-pressed="true"`. Click it while OFF to open the consent box. Click it while ON to turn FreeDive off at once with no question; that clears consent. Beside the toggle a short line says `Stays on across restarts until you turn it off.`
- **Consent box:** shown every time before ON. Title `Turn on FreeDive?`. It says FreeDive can see the screen, move the mouse and type, that a vision provider or a signed-in assistant CLI may send screen pictures off this PC, that it is not local-only while it is on, and carries the stop key sentence and a `What you agree to` list of 10 lines. It also says `FreeDive stays on across restarts and crashes until you turn it off yourself. Closing a reminder does not turn it off.` The button `I agree — turn on FreeDive` stays disabled until the agree checkbox is ticked. The whole-screen line (`Whole-screen use (drive mode)`) is a second, separate checkbox; acting tools need it.
- **Friendly reminder banner:** while FreeDive is on, a small banner sits above the chat on 02 Chat and 03 Coding. Its wording lives in one constant, `FD_BANNER_TEXT` in `website/app.js`: `FreeDive is on. Bubba can control this PC: screen, mouse, keyboard and apps. Turn it off any time in the FreeDive switch.` It has a `Stop now` emergency button and a close button with `aria-label="Close FreeDive reminder"`. Closing only hides the reminder for that visit; it shows no toast and FreeDive stays on. The reminder shows again after a restart or the next time the user opens Chat or Coding. It is `role="status"` with `aria-live="polite"`, and at 390 wide it wraps in the page flow above the messages without covering the composer.
- **Stop key:** press Esc twice within one second. In Whole screen mode, moving the mouse or typing also stops FreeDive at once. If a window running as administrator has focus, Esc twice may not reach FreeDive: click Stop now, or click a normal window first.
- **Scope rule:** `Scope rule: FreeDive must not touch the places in your deny list for this PC. The list is shown when the page connects to the local server.` The deny list ships empty in `config/computer-scope.json` and is editable in Settings. The page loads it at run time from `GET /api/computer/scope` and shows it with `textContent`. Below it: `This site refuses any request that names these places. FreeDive itself has no folder lock, so this is a rule, not a guarantee.`
- **Stop now:** the site sends stop to the helper, which releases held keys and mouse buttons first, confirms the release, and only then ends the helper process. `Stop now` stops the request this site started; FreeDive's own window is separate.

## What FreeDive does

FreeDive has four modes: Dry run (plans only), In app (one chosen app's windows), Whole screen (the real mouse and keyboard anywhere in a normal window), and Guide (points only). Before sending or deleting it shows what it will do and waits for a short review pause (the raw docs give two numbers, 2 s and 4 s); touching the mouse or keyboard cancels it. Payments, cards, passwords and sign-in codes wait for an explicit Yes in the FreeDive window. Esc twice stops it, with the administrator-window caveat above. Moving the mouse or typing stops Whole screen mode only. FreeDive asks its own terms once; our site asks for consent every time.

## What leaves the PC

| Item | What leaves the PC | Notes |
| --- | --- | --- |
| Screen frames | Screen images, as JPEG frames (at most 1,280 pixels wide by default) | Sent to the AI service chosen in FreeDive; the privacy shield can fail |
| Request | Your task, notes and the last 15 minutes of FreeDive's conversation | Sent to the same service |
| Optional cloud voice | Voice audio when a cloud voice model is chosen | A local speech model keeps voice on the PC |
| Safety-check vendor | The action and the screen before clicks and typing, when its key is saved and no local model or Demo is picked | Check that vendor's terms |
| Update check | Opt-in only | No telemetry |

`local-only` applies to BubbaAI's own models and services, not to FreeDive while it is on. The site badge reads `LOCAL ONLY*` with that exception in its title and in the footer.

## Safety limits

The privacy shield boxes some numbers and balances but can miss data; password field values are never read, but plain-text passwords on screen are visible. Prompt injection from a web page, email or document can reach the model. Scheduled routines can run while FreeDive's own window is open. FreeDive itself has no folder lock: our bridge, service and helper refuse requests that name the private list, but that is a text filter, not a lock. FreeDive cannot control administrator windows. The installer is not code-signed, so Windows shows "Unknown publisher"; download only from the official release page and never turn off Defender.

## Orchestrator (pass 105b)

With the FreeDive toggle on and consent given, FreeDive can act as an orchestrator: `POST /api/freedive/orchestrate` takes a goal, splits it into steps and delegates each step to an Agent Hub agent or runs a FreeDive tool. The splitter and runners are injectable (`scripts/freedive_orchestrator.py`) so tests use a fake helper with no screen, no model and no input.

- Every delegated step returns a small row with the agent, the model, what it did, its status and tokens. The chat appends these as compact rows (`appendDelegationRows`).
- Approval modes, token rows, Stop now and Esc-twice stop stay the same. A running delegation shares the orchestrator stop event and calls the bridge stop, so it stops cleanly with the others.
- With the toggle off, `GET /api/freedive/orchestrator` reports unavailable and `POST /api/freedive/orchestrate` refuses with `FreeDive orchestrator is unavailable while FreeDive is off. Turn on the FreeDive toggle and give consent first.`
- Buttons `#chat-orchestrate` and `#cw-orchestrate` sit beside the composer and are enabled only while FreeDive is on.

## What is stored and left behind

BubbaAI's own FreeDive state is `website\data\freedive\state.json` with `on`, `consent`, `whole_screen_consent`, `model` and `turned_on_at`. It is written on consent, kept across stops and crashes, and cleared only when the user turns FreeDive off at its switch. A fresh install with no file starts off, and a saved `on` without `consent` stays off. FreeDive's own `data\` folder holds its settings and history (20 requests), `.freedive\models` holds downloaded speech models, and Windows Credential Manager keeps a saved API key under `FreeDive/...` entries. Old names from before the neutral rename still work: FreeDive reads the new provider id, key env name and credential entry first, then falls back to the old name, so saved keys and old config files keep working. In this build all home, cache, temp, model and screenshot files point under `data\freedive` (not the user profile folder). Uninstall removes the app; the speech model stays in the user folder unless it is deleted. Details: [[Computer Use Scope and Stop]].

## Computer-use extras (pass 110)

- **Emergency stop:** press Esc twice within one second or click the big Emergency stop button in the Computer Use panel. It stops every running computer action at once and tells the model the stop came from the user; later tool calls get `The user stopped computer use ... the stop came from the user. Do not continue acting.`
- **Do-not-touch list:** the user's own settings file `config/computer-scope.json` holds `drives`, `folders`, `paths`, `pathPatterns`, `windows`, `processes` and `windowsBoth`. It ships empty and is editable in Settings. The bridge reads the current window name before every action and refuses a blocked window or a text match with `blocked by the deny list...`; the shipped list is empty and the owner's own folders are never named in a public file. Pass 110b adds the built-in default list that is always on beside it (see below and [[Do-Not-Touch List]]).
- **Computer Use panel:** the Computer Use button beside the input in 02 Chat and 02 Coding opens a panel with the Emergency stop button, the on/off status, the current window name, the read-only switch, the computer action count, the Carry on button when the step limit is reached, and the per-chat action log newest first with Save log to a text file under `data/freedive/action-logs/`. Light and dark follow the theme variables.
- **Action log:** every action records time, action, what was clicked or typed, the window name, whether it was allowed and how it was approved (allowed, kept_by_user, denied_by_user, refused, read_only, pending, step_limit). It is kept per chat in memory and saved to a text file on request.
- **Screenshots:** kept per chat while the chat is open. `maxShotsPerChat` (default 20) keeps only the newest shots for that chat; `minShotIntervalS` (default 2) is the least time between two shots. Deleting a chat removes that chat's screenshots; service stop or website shutdown removes every screenshot and the shot index. Screenshots never go into the vault, git or the release.
- **Steps and limits:** `maxActionsInARow` (default 10) is the most computer actions in a row before BubbaAI must ask the user to carry on; the panel shows Carry on, which calls `POST /api/computer/continue`. `readOnlyMode` (default off) lets BubbaAI look and read the screen but refuses click, type, key and open with `read-only mode is on ...`.
- **Usage:** every computer action is counted in the usage counter under source Tools with kind `computer_use`; the Usage card and the panel show the Computer actions count.
- **Routes:** `GET /api/computer/state`, `POST /api/computer/readonly`, `POST /api/computer/continue`, `POST /api/computer/log/save`, `POST /api/computer/emergency-stop`.

## Licence

> Licence: FreeDive is MIT, Copyright (c) 2026 FreeDive contributors; portions from Freefall are MIT, Copyright (c) 2026 Freefall contributors. The full text is `LICENSES/FreeDive-LICENSE.txt`; the summary is in `NOTICE`. GitHub labels the licence as Other (NOASSERTION) because the file has two MIT blocks. Credit line: FreeDive (https://github.com/lucaslessapacheco/freedive), MIT.

## Files that implement it

- Licence: `LICENSES/FreeDive-LICENSE.txt` (46 lines, SHA-256 `4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb`), `NOTICE` section FreeDive, `LICENSES/README.md`, `MODEL-LICENCES.md`, `README.md`.
- Config and deny list: `config/freedive.json`; `config/computer-scope.json` (empty by default, editable in Settings or by hand).
- Service and helper: `scripts/freedive_service.py`, `scripts/freedive_helper.py`, `scripts/freedive_bridge.py`; vendored source at `tools/freedive` with `tools/freedive/vendor/README.md`.
- Site: `website/index.html`, `website/app.js`, `website/styles.css`; routes in `scripts/website_service.py` for state, shot, toggle, stop, keep, undo and scope; approval hook in `scripts/coding_workspace.py`.
- Runtime and offline install: `tools/freedive/vendor/python/` (embeddable Python 3.12.10), `tools/freedive/vendor/wheels/` (35 wheels), `tools/freedive/vendor/venv/` (working environment), `tools/freedive/vendor/install-offline.cmd` and `.sh`, `tools/freedive/vendor/README.md`.
- Tests and logs: `scripts/freedive_test.py`, `scripts/freedive_fake_helper.py`, `scripts/freedive_runtime_test.py`, `scripts/computer_use_extras_test.py` (pass 110, 18/18 checks, logs `logs/pass110-computer-use-extras-test.txt` and `.json`), logs under `logs/pass104-*`, `logs/pass104b-*` and `logs/pass110-*`; orchestrator checks are in `scripts/website_concurrency_test.py` (logs `logs/pass105b-website-concurrency-test.txt`).

## Links

## Pass 142c: saved consent and the friendly reminder

By owner decision, FreeDive and its consent now stay on across restarts, stops, crashes and FreeDive helper restarts once the user has consented. Only the user's own off action at the toggle (or Stop now, Esc twice or the emergency stop) clears consent. The model's `freedive_stop` tool releases held input but does not turn FreeDive off or clear consent. A start restores `on` and `consent` only when the saved file has both true; a fresh install with no file starts off.

The old alert banner is now a small friendly reminder above the chat on 02 Chat and 03 Coding, with the single wording constant `FD_BANNER_TEXT` in `website/app.js` and a close button labelled `Close FreeDive reminder`. Closing hides it for that visit only and shows no toast; it returns after a restart or the next time Chat or Coding is opened. Pass 142c also added the sentence `FreeDive stays on across restarts and crashes until you turn it off yourself.` to the consent dialog and `Stays on across restarts until you turn it off.` beside both toggles. Live browser walk at 1366x768 and 390x844: 39/39 checks with 0 console errors plus a 390-wide Coding extra check; `freedive_test` 20/20 with the new persistence and release-only checks. Details and screenshots: `GamePlan/142c-freedive-consent-banner.md` and `logs/qa/user-test-2026-12-28/c-freedive/`.

## Pass 133: honest settings

`enabledDefault` and `orchestratorHook` were no-op keys: nothing read them, so they were removed from `config/freedive.json` and from the Settings rows. `maxTurns` (most steps one FreeDive task may take) is now read by `scripts/freedive_orchestrator.py`, which cuts a task's step list to that number. At pass 133 FreeDive still never started on across a restart and the toggle needed consent each time; pass 142c changed that by owner decision (see below). See [[Settings]].

## Pass 134c: old names still work

FreeDive's internal names were changed to neutral words in pass 134b. In pass 134c a compatibility read was added so nothing a user saved before stops working. FreeDive checks the new name first and then the old name for a saved provider id, a saved key in Windows Credential Manager, an old key environment variable and an old config value. The saved key is stored under the new entry name when it is read. The desktop helper and config file names now live in one place, `tools/freedive/src/freedive/_neutral.py`, so no tracked file spells a product name. See [[Start Here]] and [[Words List]].

[[Trainer Website]] · [[Coding Workspace]] · [[Computer Use Scope and Stop]] · [[Words List]] · [[Index]] · [[Start Here]]

## Pass 138 part B: Orchestrate purpose and reason line

The Orchestrate buttons on 02 Chat (`#chat-orchestrate`) and 03 Coding (`#cw-orchestrate`) now say what they do in their title and label help: "orchestrates the task to agents and sub-agents, using everything possible for that task". The buttons stay disabled while FreeDive is off. Beside each one a short line (`#chat-orchestrate-why`, `#cw-orchestrate-why`) says "FreeDive is off, and FreeDive turns off on every server restart." and has a **Turn on FreeDive...** button that opens the existing consent dialog (`fdOpenConsent`). FreeDive is still turned on only after the user accepts that dialog, through `POST /api/freedive/toggle` with `on` and `consent`.

## Pass 139: Orchestrate works with or without FreeDive

- The Orchestrate buttons (`#chat-orchestrate`, `#cw-orchestrate`) are enabled with FreeDive off. The title says what Orchestrate is in simple words: "the project manager that directs the other agents", then both states: "Without FreeDive: coding and agent work. With FreeDive: full control of the PC (screen, mouse, keyboard, apps)."
- With FreeDive off, `scripts/freedive_orchestrator.py` still splits the goal and delegates every agent step through the Agent Hub runner; a PC tool step is marked `needs_freedive` with "FreeDive is off. This PC tool step needs FreeDive on." instead of running. The reply has `freedive: false`, `mode: "agents_only"` and a plain note; the chat record says "Orchestrator (agents only)".
- The old part B block that stopped the button ("FreeDive is off, and FreeDive turns off on every server restart.") is gone. Beside each Orchestrate button a short note stays: "With FreeDive on, Orchestrate also gets full control of the PC (screen, mouse, keyboard, apps)." with **Turn on FreeDive…** (`#chat-freedive-on`, `#cw-freedive-on`), hidden while FreeDive is on.
- FreeDive still turns on only through its consent dialog (`fdOpenConsent` and `POST /api/freedive/toggle` with `on` and `consent`).
- Tests: `scripts/pass139_test.py` (44/44, fake runners, no model load) and `scripts/website_concurrency_test.py` (17/17; agents-only with FreeDive off, PC tool step needs FreeDive).

## Pass 142a: live user test rows 1-11

- Live walk, row 11: the Orchestrate hover text now reads: "Orchestrate: the project manager that directs the other agents. Without FreeDive: files, code, commands and agents. With FreeDive: full control of the PC (screen, mouse, keyboard, apps)." The old text said only "coding and agent work" for the FreeDive-off side. Updated on both `#chat-orchestrate` and `#cw-orchestrate` and in `fdApplyState`.
- FreeDive consent is still off by default and the consent dialog opens from the FreeDive toggle before anything turns on. In the row 11 walk the dialog opened at 1366 and 390 wide (title "Turn on FreeDive?", both consent boxes unchecked, "I agree — turn on FreeDive" disabled), Cancel left state off with no banner, and after a full stack restart the state was still on false, consent false, whole-screen consent false, service online on port 8090, hook "reserved for a later pass", with the toggle "FreeDive: OFF". The raw state payload carried a template sentence in its banner field while off; pass 142c removed that stale field so the reminder wording lives only in `FD_BANNER_TEXT`. Screenshots and evidence: `logs/qa/user-test-2026-12-28/a-pages-model/row11-*` and `GamePlan/142a-user-test.md`.

## Pass 142o: safety polish

- `delete_chat_shots` skips any shot id that is not `[A-Za-z0-9_-]+`, so a traversal id in the shot index deletes nothing outside the shots folder; the `maxShotsPerChat` prune loop has the same guard.
- A website config that omits `data_dir` now uses a temporary folder under `tmp/` instead of the real `website/data/freedive`; the shipped config still names `website/data`.
- A non-shipped config with no local `computer-scope.json` copy gets an empty temp scope file as `denyListFile`, so it never reads the real `config/computer-scope.json`; a non-shipped bridge config with no data paths stays in its own `data_dir`.
- Proof: `scripts/pass142o_safety_polish_test.py` 9/9 with temp configs and temp data folders; real `config/freedive.json`, `config/computer-scope.json`, `data/freedive` and `website/data/freedive/state.json` unchanged, six ports 200 same PID no restart. Details: `GamePlan/142o-safety-polish.md` and [[Phase 9 - Log]] section 55.

## Vault batch 3 links

- [[FreeDive Architecture and Setup]]
- [[FreeDive Orchestrator and Modes]]
- [[Computer Use Safety, Consent and Emergency Stop]]
- [[Computer Use API, UI and Testing]]
- [[Index]]
