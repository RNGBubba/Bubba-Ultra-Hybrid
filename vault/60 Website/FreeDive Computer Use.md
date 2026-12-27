# FreeDive Computer Use

Part: Website. Folder: `60 Website\`.

## What it is

FreeDive is an optional computer-use helper on the same PC. It is a separate MIT program, not part of BubbaAI; a user installs it, and the site only drives it. In this build our service starts a helper under the vendored FreeDive source at `tools/freedive`; the helper uses FreeDive's own capture and input code. The feature starts OFF every time the page opens.

## Runtime

FreeDive's own runtime is vendored under `tools/freedive/vendor/`: embeddable Python 3.12.10, 35 pinned wheel files for Python 3.12 on Windows x86_64, and a ready `venv` built with no internet. `pythonExe` in `config/freedive.json` points at `vendor/venv/python.exe`. `/health` on the FreeDive service reports `runtime_ready: true` only when that runtime imports FreeDive's modules and the browser path setting resolves (`browserPath`, or the first existing `browserCandidates` browser). Rebuild offline with `tools/freedive/vendor/install-offline.cmd` (or `.sh`); it sets `--no-index --find-links wheels` and keeps its temp and cache inside the vendor folder. The helper has a harmless `selfcheck` op that imports the modules, lists the detected browser and checks the data paths; it takes no screenshot, moves no mouse and opens no window. Newer FreeDive pin note: `pyjwt` is pinned `2.15.1` like FreeDive's `pyproject.toml` (the first vendored copy had the non-existent `15.1.1`). Not vendored: optional shield OCR (`winrt-*`), local voice (`onnxruntime`, `onnx-asr`) and microphone (`sounddevice`) extras. The vendored set is 145,628,874 bytes; Python licence is `LICENSES/Python-3.12.10-LICENSE.txt`, wheel licences are listed in `NOTICE`.

## What the site shows

- **FreeDive toggle:** in the composer row of 02 Chat and 03 Coding. Off: `FreeDive: OFF` in grey, `aria-pressed="false"`. On: `FreeDive: ON` in the accent colour, `aria-pressed="true"`. Click ON to stop at once with no question; click OFF to open the consent box.
- **Consent box:** shown every time before ON. Title `Turn on FreeDive?`. It says FreeDive can see the screen, move the mouse and type, that a vision provider or a signed-in assistant CLI may send screen pictures off this PC, that it is not local-only while it is on, and carries the stop key sentence and a `What you agree to` list of 10 lines. The button `I agree — turn on FreeDive` stays disabled until the agree checkbox is ticked. The whole-screen line (`Whole-screen use (drive mode)`) is a second, separate checkbox; acting tools need it.
- **Control banner:** while FreeDive is on, the chat shows `Computer is being controlled by FreeDive. Press Esc twice to stop.` with a `Stop now` button. No close button; `role="alert"` and `aria-live="assertive"`.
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

FreeDive's own `data\` folder holds its settings and history (20 requests), `.freedive\models` holds downloaded speech models, and Windows Credential Manager keeps a saved API key under `FreeDive/...` entries. In this build all home, cache, temp, model and screenshot files point under `data\freedive` (not the user profile folder). Uninstall removes the app; the speech model stays in the user folder unless it is deleted. Details: [[Computer Use Scope and Stop]].

## Licence

> Licence: FreeDive is MIT, Copyright (c) 2026 FreeDive contributors; portions from Freefall are MIT, Copyright (c) 2026 Freefall contributors. The full text is `LICENSES/FreeDive-LICENSE.txt`; the summary is in `NOTICE`. GitHub labels the licence as Other (NOASSERTION) because the file has two MIT blocks. Credit line: FreeDive (https://github.com/lucaslessapacheco/freedive), MIT.

## Files that implement it

- Licence: `LICENSES/FreeDive-LICENSE.txt` (46 lines, SHA-256 `4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb`), `NOTICE` section FreeDive, `LICENSES/README.md`, `MODEL-LICENCES.md`, `README.md`.
- Config and deny list: `config/freedive.json`; `config/computer-scope.json` (empty by default, editable in Settings or by hand).
- Service and helper: `scripts/freedive_service.py`, `scripts/freedive_helper.py`, `scripts/freedive_bridge.py`; vendored source at `tools/freedive` with `tools/freedive/vendor/README.md`.
- Site: `website/index.html`, `website/app.js`, `website/styles.css`; routes in `scripts/website_service.py` for state, shot, toggle, stop, keep, undo and scope; approval hook in `scripts/coding_workspace.py`.
- Runtime and offline install: `tools/freedive/vendor/python/` (embeddable Python 3.12.10), `tools/freedive/vendor/wheels/` (35 wheels), `tools/freedive/vendor/venv/` (working environment), `tools/freedive/vendor/install-offline.cmd` and `.sh`, `tools/freedive/vendor/README.md`.
- Tests and logs: `scripts/freedive_test.py`, `scripts/freedive_fake_helper.py`, `scripts/freedive_runtime_test.py`, logs under `logs/pass104-*` and `logs/pass104b-*`; orchestrator checks are in `scripts/website_concurrency_test.py` (logs `logs/pass105b-website-concurrency-test.txt`).

## Links

[[Trainer Website]] · [[Coding Workspace]] · [[Computer Use Scope and Stop]] · [[Words List]] · [[Index]] · [[Start Here]]
