# Pass 104: FreeDive build (optional computer-use helper)

Date: 2026-12-27. HEAD at start: 03679f0. Feature is optional and OFF by default. No model load, no GPU work, no real mouse, click, screen capture or FreeDive window was used in this pass. The real FreeDive runtime and its pinned wheels are not present in this repo or on this build PC, so the real helper could not run here; the fake-helper test proves the wrapper.

## 1. What was added

- **Vendored source:** `tools/freedive` (FreeDive v0.6.2 source copy: `src/`, `freedive/`, `protocol/`, `pyproject.toml`, `README.md`, `.env.example`; icon/logo files left out). No runtime or wheels exist yet; layout and install rules are in `tools/freedive/vendor/README.md` and `tools/freedive/vendor/requirements-freedive.txt`.
- **Config:** `config/freedive.json` (off by default, data paths under `data/freedive`, port candidates 8090 to 8092, browser candidates for Edge, Chromium and Brave with `browserPath` as the setting, deny list `private/computer-scope.json`, whole-screen consent required).
- **Private deny list:** `private/computer-scope.json` (private, gitignored, never copied into public files; loaded at run time by bridge, service and helper).
- **Bridge and service:** `scripts/freedive_service.py` (loopback HTTP on a guarded port, token `X-Bubba-Token` from `data/freedive/service-token.txt`, one helper session at a time, release-first stop), `scripts/freedive_helper.py` (JSON lines; uses FreeDive capture and `Executor`/`live_backend`; plain "FreeDive is off" when imports are missing), `scripts/freedive_bridge.py` (off-by-default toggle, consent, deny list, approval modes, pending list, `orchestrator_hook` reserved for a later pass).
- **Website wiring:** `scripts/website_service.py` starts the bridge, attaches `freedive` tools only while the toggle is on in 02 Chat and 03 Coding, keeps `ask`/`ask_once`/`auto` approval, mirrors pending actions into the project Change log, counts model tokens as before, and adds routes GET `/api/freedive/state`, GET `/api/freedive/shot?id=`, GET `/api/computer/scope`, POST `/api/freedive/toggle`, `/api/freedive/stop`, `/api/freedive/keep`, `/api/freedive/undo`. `scripts/coding_workspace.py` adds the `freedive` change row, Keep/Undo hooks and forced change ids. `scripts/service_guard.py` and `scripts/start_bubba.py` add the guarded freedive service on port 8090.
- **Site UI:** `website/index.html`, `website/app.js`, `website/styles.css` add the `FreeDive: OFF` / `FreeDive: ON` toggle in both composer rows, the every-time consent dialog with the 10-point "What you agree to" list and separate whole-screen consent line, the chat banner with `Stop now` in 02 Chat and 03 Coding, Esc twice stop key, screenshot picture in the reply, tool rows, pending Keep/Undo rows, and the scope list loaded with `textContent`. No inline script or handler; CSP unchanged; both themes use variables only.
- **Tests:** `scripts/freedive_test.py` with `scripts/freedive_fake_helper.py` (14 checks, logs `logs/pass104-freedive-test.txt` and `.json`).
- **Docs and vault:** `GamePlan/104-freedive-build.md` (this file), `GamePlan/104-manual-checklist.md`, `vault/60 Website/FreeDive Computer Use.md`, `vault/85 Computer Use/Computer Use Scope and Stop.md`, Index, Trainer Website, Coding Workspace, Words List rows.

## 2. Licence files

- `LICENSES/FreeDive-LICENSE.txt`: byte-for-byte copy of FreeDive's `LICENSE`, 46 lines, SHA-256 `4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb` (verified again by `freedive_test`).
- `NOTICE`: new section "FreeDive (optional computer-use helper)" before Tools, with the audit table, the two MIT blocks (FreeDive and Freefall), the NOASSERTION note and the not-covered list.
- `LICENSES/README.md`: new "Computer-use helper licence text" section and row, plus the speech-models/dependencies note; title now "Licence texts (tools, helper and models)".
- `MODEL-LICENCES.md`: appended "Not model licences: FreeDive speech models".
- `README.md`: honest lead lines, line about runtime internet use, LOCAL ONLY exception note, and the FreeDive credit line after the Licence line; file is 71 lines.

README licence line shipped:
> FreeDive (optional computer-use helper, https://github.com/lucaslessapacheco/freedive): MIT Licence, Copyright (c) 2026 FreeDive contributors; portions from Freefall, Copyright (c) 2026 Freefall contributors; full text in [LICENSES/FreeDive-LICENSE.txt](LICENSES/FreeDive-LICENSE.txt) and [NOTICE](NOTICE).

## 3. Wording that shipped (site)

- Toggle OFF: `FreeDive: OFF`, grey, `aria-pressed="false"`, name "FreeDive computer control is off. Turn on." Toggle ON: `FreeDive: ON`, accent, `aria-pressed="true"`, name "FreeDive computer control is on. Turn off."
- Consent title: `Turn on FreeDive?`. Warning paragraph starts `FreeDive is a computer-use helper. While it is on, it can see your screen, move the mouse and type on this PC.` and says a vision provider or signed-in assistant CLI may send screen pictures off this PC, that it is not local-only while on, and gives the stop key sentence. Button `I agree — turn on FreeDive` stays disabled until the agree checkbox is ticked. Separate line: `Whole-screen use (drive mode): let FreeDive move the real mouse and type on the whole screen. I agree to this too.`
- Stop key: `Stop key: press Esc twice within one second. In Whole screen mode, moving the mouse or typing also stops FreeDive at once. If a window running as administrator has focus, Esc twice may not reach FreeDive: click Stop now, or click a normal window first.`
- Banner: `Computer is being controlled by FreeDive. Press Esc twice to stop.` with button `Stop now` (name "Stop FreeDive now"), no close button, `role="alert"` and `aria-live="assertive"`.
- Scope: `Scope rule: FreeDive must never touch the system drive or the private folders listed for this PC. The list is shown when the page connects to the local server.` The list is loaded at run time from the private file and shown with `textContent`; the audit's note follows: `This site refuses any request that names these places. FreeDive itself has no folder lock, so this is a rule, not a guarantee.`
- Honest local wording: badge `LOCAL ONLY*` with title exception; footer `Local only* · 127.0.0.1:8089`; hero says "No cloud for BubbaAI's own models ... Exception: the optional FreeDive computer-use helper; while its switch is on, it sends screen images and requests to the AI service chosen in FreeDive."; README and vault note say the same. No blanket "nothing leaves the PC" claim remains for FreeDive.

## 4. Blockers from the tests audit fixed here

1. **Browser path:** `browserPath` setting plus `browserCandidates` detection for Edge, Chromium and Brave in `config/freedive.json`; no hard Edge-only requirement in our wrapper.
2. **Core vendored, never downloaded at install:** source sits in `tools/freedive`; docs state the vendored runtime and pinned wheels ship with us inside `tools/freedive/vendor`; no install-time download path exists in our config or code.
3. **Our stop owns the release-first kill:** helper releases held keys and buttons and confirms before the service terminates it; bridge reports `stopped`, `confirmed` and `released`; raw app hard kill is not used.

## 5. Checks (real numbers)

- `coding_chat_test`: 112/112 PASS (`logs/pass100b-coding-chat-test.txt` / `.json`).
- `coding_workspace_test`: 119/119 PASS.
- `coding_mission_test`: 46/46 PASS.
- `website_theme_test`: 35/35 PASS.
- `website_commands_test`: 46/46 PASS.
- `website_history_test`: 44/44 PASS.
- `freedive_test`: 14/14 PASS in about 1.4 s (`logs/pass104-freedive-test.txt` / `.json`).
- `phase8_logic_check`: PASS.
- `phase9_service_guard_test`: 190/190 PASS (`logs/phase9-service-guard-test.txt` / `.json`).
- `phase2_vault_check`: PASS (final run; 0 missing log refs, 0 forbidden name hits, 0 drive-rule hits, 0 control-character hits).
- `launcher_check`: 26/27; the one false is `live_website_data_untouched` because the live stack is up (known false, unchanged).
- `py_compile` all scripts: exit 0.
- `node --check website/app.js` and `website/theme-boot.js`: exit 0.

## 6. Fake vs real

Proven with the fake helper (`scripts/freedive_fake_helper.py`, no screen, no real input): all eight embedded checks plus extra checks in `freedive_test` (14 total) listed in the test docstring and log: toggle off blocks every call and starts nothing; consent required; offline clear error; screenshot id/url/bytes; exact click and type values; ask/ask_once/auto approval; deny list in bridge, service and helper; stop releases held keys and confirms; real helper without runtime fails plainly; nothing writes outside the configured data/freedive folder or under the real user profile; licence/config/port/one-session/site wording checks.

Not proven here (needs the owner's hands, real runtime and real mouse): `GamePlan/104-manual-checklist.md` (14 steps). No real FreeDive window was launched, no real screen capture or input was sent.

## 7. Browser QA

Temp copy of the website at `tmp/qa104/site` (removed after QA) served by a temp WebsiteService with temp data, headless Brave on Windows. 20 screenshots in `logs/qa/pass104-*.png` at 1920x1080 and 1366x768 in light and dark: toggle off (grey), consent box, toggle on with the banner and Stop now, tool rows with pending Keep/Undo and screenshot picture, and the 03 Coding tab with banner and toggle. Result JSON: `logs/qa/pass104-qa-result.json`; 0 horizontal overflow, 0 wrong states. Findings fixed during QA: the 02 Chat banner id mismatch in `fdApplyState`, toggle uppercase text removed, and lazy image loading removed. All 20 screenshots were viewed; the QA screenshot picture is a tiny generated JPEG, not a real screen.

## 8. Real profile search

`find /c/Users -iname "*freedive*" -maxdepth 5` returned no matches. `freedive_test` also checks the real profile FreeDive paths before and after a fake-HOME helper call and found no change.

## 9. Public file checks

`phase2_vault_check`: forbidden personal name hits 0, drive-letter restriction hits 0, control character hits 0. Public site/config/docs carry no private folder names and no system-drive path rules; the private list stays in `private/computer-scope.json`. Log refs in older reports that pointed to shifted lines of `scripts/service_guard.py` and `scripts/coding_workspace.py` were updated to the new real lines, and the guard test's vault-floor check now uses `live_notes + 1` so adding vault notes does not make the failure case pass.

## 10. Open items

- Install the vendored runtime Python and pinned wheels into `tools/freedive/vendor` so `runtime_ready` becomes true; until then every FreeDive tool returns the plain "FreeDive is off: the vendored runtime is not installed ..." error.
- Run the 14-step manual checklist on the real PC.
- Orchestrator hook is reserved only: FreeDive cannot yet take a goal, split it and delegate to agents. That is a later pass.
- The raw FreeDive app's own modes, review pause and shield are documented in the vault note from the audits; our wrapper helper uses capture and input directly and does not launch the app window in this pass.
