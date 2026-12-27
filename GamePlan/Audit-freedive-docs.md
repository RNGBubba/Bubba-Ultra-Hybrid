# Audit of FreeDive docs, licence and safety

Date: 2026-12-27. Scope: `E:\freedive-main` (snapshot of FreeDive v0.6.2, tag `f9f348f`, no `.git` folder) and `E:\Bubba` at HEAD `9b477e3` (other passes are writing in `E:\Bubba` at the same time). This is the DOCS, LICENCE and SAFETY part of the FreeDive SWARM audit. The CODE part and the TESTS/RUN part belong to other chats.

Method: read-only. I read the docs, licences, notices, workflows and comments in `E:\freedive-main` that bear on docs, licence or safety, plus the code paths that decide what FreeDive captures, stores, sends and leaves behind. I read the GitHub repository page, LICENSE, releases page and REST API on 2026-12-27. I did not run FreeDive, did not install it, did not load a model, did not start its servers, did not run its tests and did not run `scripts/phase2_vault_check.py` (that script writes logs). The only file I wrote is this report; I created no temp files. The behaviour notes come from reading the docs and source, not from a live run.

Rank meaning: **Blocker** = close before FreeDive goes into the site or the package. **Major** = fix in our docs, wording or checks. **Minor** = small doc truth fix. **Note** = fact to record.

## Verdict

- **Licence: fits.** FreeDive is MIT for its own code, plus a second MIT block for parts from Freefall. MIT has no share-alike, no source-offer duty and no patent grant. The duty is to keep both copyright and permission notices in all copies or substantial portions. That fits BubbaAI's MIT release (public GitHub and Hugging Face, private local hosting). The conditions and the exact attribution block are in sections 1 and 10.
- **GitHub licence label: not "MIT".** The REST API reports `other` / `NOASSERTION` because `LICENSE` holds two MIT blocks. Our NOTICE must say this in plain words so readers and licence scanners do not misread it.
- **GitHub release: v0.6.2 is the latest.** Published 2026-12-23; Windows installer (14 MB, unsigned), Linux tarball, checksum files, source archives. No macOS asset.
- **Safety: usable but sharp.** FreeDive runs as a normal user, has no telemetry and a solid loopback design. But it can see the whole screen, sends screen frames and requests to the AI service chosen in FreeDive, can click, type, send and delete in Whole screen mode, and has no path lock. Its Windows install and run write to the user profile by default, which is the system drive on the owner's PC.
- **Blockers (4):** system-drive writes by default (B1); the protected-folder rule has no lock and cannot be written in public files (B2); the "local-only, nothing leaves the PC" claim becomes false when FreeDive is on (B3); the licence/attribution files are not in our package yet (B4).
- **Count:** 4 blockers, 9 majors, 9 minors, 8 notes (section 9). Do not switch FreeDive on in the site on the owner's PC until B1 and B2 are closed.

## 1. Licence and obligations

### 1.1 What the repo contains (quoted lines)

`E:\freedive-main\LICENSE` is 46 lines. It has two MIT blocks separated by a line of three hyphens (line 23).

- Lines 1-3: "MIT License" / "Copyright (c) 2026 FreeDive contributors".
- Lines 5-9: "Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:"
- Lines 12-13: "The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software."
- Lines 15-21: "THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE."
- Lines 25-28: "Portions of this software are derived from Freefall (https://github.com/walidboulanouar/freefall), used under the MIT License:" / "Copyright (c) 2026 Freefall contributors". Lines 30-46 repeat the same MIT permission, notice condition and warranty disclaimer for Freefall.

Other licence facts:

- GitHub repo (read 2026-12-27): `README.md` badge and the "Code" row of the comparison table say MIT, and the LICENSE blob is the text above. The REST API says `"license": {"key": "other", "name": "Other", "spdx_id": "NOASSERTION"}`.
- No `NOTICE`, no `CHANGELOG`, no `docs/` folder in the repo. The changelog is the GitHub releases list.
- Latest release: **v0.6.2** (tag `f9f348f`, published 2026-12-23), assets: `FreeDive-Setup.exe` (14 MB), `FreeDive-linux-x86_64.tar.gz` (4.2 MB), `.sha256` files, source zip and tar. Earlier releases go back to v0.3.0. No macOS asset. `pyproject.toml` line 7 is also `0.6.2`, so the snapshot matches the latest release.
- Release notes: "Windows may warn that the publisher is unknown (the installer is not signed yet): More info, then Run anyway." Installer SHA-256 on the release page: `5c3b803afe4fdbe9adee734b7a457497cbb1bdfef998858783a0565d8f96a1a5`.
- Repo age at audit: created 2026-12-16, 104 commits, 3 stars, last push 2026-12-23. It is a young project; pin the tag and hash of anything we reference or copy.
- GitHub description and topics carry competitor product names; the site footer lists AI vendors and app names. Do not copy them (m6).
- Third-party licences inside the repo that are **not** in `LICENSE`: `site/src/icons/LICENSE` (MIT, "Copyright (c) 2023 Phosphor Icons"); `site/public/flags/LICENSE` (MIT; its copyright line names a private person); `clients/windows/src/keys.rs` lines 4-8 and `clients/MONOREPO.md` lines 119-124 credit an MIT fork for the Windows key mapping; Python and Rust dependencies have their own licences; the four speech models are not in the repo (they are downloaded from Hugging Face at run time and their licences are not in the repo).

### 1.2 Obligations if we ship FreeDive inside our local website package

| Duty | Does MIT require it? | What we do |
| --- | --- | --- |
| Keep the copyright and permission notice | Yes, for all copies or substantial portions of the software (lines 12-13). | Copy `E:\freedive-main\LICENSE` byte-for-byte to `LICENSES/FreeDive-LICENSE.txt` (46 lines, SHA-256 `4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb`). It carries both notices. Add the table row in `LICENSES/README.md` and the section in `NOTICE` (section 5). Add one line in `README.md`. |
| Separate notice file | Not by name. The notice must travel with the copy. | `NOTICE` plus `LICENSES/FreeDive-LICENSE.txt` do this. |
| Source offer | No. That is a GPL duty, not an MIT duty. | None. |
| Share-alike | No. | Our own code stays MIT under our `LICENSE`; we can keep the site and bridge code MIT. |
| Patent grant | None. | None. |
| Trademark rights | None. Attribution is allowed; do not use FreeDive's name or logo as our brand and do not suggest endorsement. | Credit line only. |
| Modifications | Allowed; no duty to publish them. Keep the notices. | If we modify a copied FreeDive file, add a short "changed by BubbaAI" note. |
| Other notices if we copy more than `LICENSE` | Yes: icons (Phosphor Icons, MIT, "Copyright (c) 2023 Phosphor Icons"), flags (MIT; the copyright holder is a private person, so leave the flags out unless the owner approves that name), the Windows key-map port credit, dependency licences. | Cleanest: **do not copy FreeDive code, icons, flags or the installer into `E:\Bubba`.** Link to the official release, pin v0.6.2 and the SHA-256, and ship only our own bridge code and the 46-line licence copy. If any FreeDive file is ever copied, add its notice first. |
| Models and AI service terms | Not covered by FreeDive's MIT licence. | Speech models are downloaded by FreeDive from Hugging Face on the user's PC; their licences are not in the repo. The AI service terms are between the user and that service. Add the note to `MODEL-LICENCES.md` (section 5). |

**Does this fit BubbaAI's release?** Yes, if the notices ship. Our repo is MIT, and MIT code can be combined with MIT code and redistributed on GitHub and Hugging Face. Private local hosting on users' PCs is fine: MIT has no network-use condition. The only limits: (a) the notices must go with any copy we distribute, (b) the unsigned Windows installer and its uncollected dependency notices make it a bad idea to host the FreeDive binary in our repo, and (c) our local-only promise needs an exception when FreeDive is on (B3).

### 1.3 Short licence answer for our site

- FreeDive: MIT, Copyright (c) 2026 FreeDive contributors.
- Portions from Freefall: MIT, Copyright (c) 2026 Freefall contributors.
- GitHub shows "Other" (NOASSERTION) only because the file has two MIT blocks.
- No share-alike; no source offer; keep both notices.
- If we only call a separately installed FreeDive, MIT puts no duty on us for FreeDive's code, but we still publish the attribution block as a courtesy and to keep the record clear.

## 2. Safety and privacy review

| Area | What FreeDive does (docs and source) |
| --- | --- |
| Screen capture | The native client uses Windows.Graphics.Capture (monitor item, D3D11 readback, JPEG) on Windows (`clients/windows/README.md` lines 40-48); on Linux it uses the desktop portal/X11. Full screen grabs the monitor of the active window and follows the active window across monitors (`clients/core/src/session.rs` lines 264-269; `README.md` lines 426-427). "In app" mode (internal name "Private") captures only the chosen app's top-level windows, composites them on black and fails closed (`clients/windows/README.md` line 42; `clients/windows/src/win/capture.rs` lines 2-5 and 418-430). Password field values are never read (`clients/windows/README.md` line 43; `README.md` line 311). Frame width is capped at 1,280 px by default (`freedive/app/freedive_core.py` line 535). The controls of the window in front go to the model too (`screen_elements = True`, line 531). Everything else visible in the frame is sent, including plain-text passwords, messages and email. |
| Microphone and voice | The bar opens listening (`bar_voice = True`, `freedive_core.py` line 526) and records through the Windows microphone API (`winapi.py` lines 443-459). Speech-to-text is local by default (`voice_engine = "local"`, line 514; local models in `src/freedive/audio/local_speech.py` lines 170-177). Cloud transcription is optional and needs a key. Live mode keeps the microphone on: the default path cuts and transcribes each sentence on the PC and sends it as a request; a realtime key streams audio and screen continuously (`freedive_core.py` lines 105-113 and 520; `README.md` lines 338-344). |
| Clipboard | Pressing Ctrl+V in the bar inserts the clipboard text into the request field (`freedive/app/bar.py` line 256). The `copy` command writes a region of the screenshot to the clipboard and replaces what was there (`src/freedive/commands.py` lines 14-16 and 495-503). |
| Local storage | In the install folder's `data\` folder: logs, run JSONL (requests, typed text, model output), before/after JPEGs of the last 20 requests, settings, memory notes, chat memory and the built-in browser profile (`data\edge`). See `freedive/app/app_paths.py` lines 15-29, `app_window.py` lines 263 and 277, `README.md` lines 346-352. Speech models: `%USERPROFILE%\.freedive\models` by default, or the folder in `FREEDIVE_MODELS_DIR` (`local_speech.py` lines 170-177). Control channel file: `%USERPROFILE%\.freedive\control-<port>.json` (`src/freedive/server/__init__.py` lines 27-31), with no documented override. Saved API keys: Windows Credential Manager, entries `FreeDive/...` (`freedive/app/winapi.py` lines 49-90; `README.md` line 355). Linux: `~/.local/share/freedive`, `~/.freedive`, desktop keyring, a desktop entry and GNOME shortcuts. |
| Sends off the PC | To the AI model chosen in FreeDive: screen frames, the request, the last 15 minutes of conversation and notes (`README.md` lines 346-352). Voice only if cloud transcription or a realtime model is chosen. If a key for the safety-check vendor is saved and the chosen provider is not local/Demo, the action and the screen also go to that vendor before clicks and typing (`freedive_core.py` lines 621-627; `README.md` line 354). The signed-in command-line assistants use the user's own account and send there. **No telemetry or analytics code found.** Update check: default "ask"; when on, one GitHub API request a day and no download (`freedive_core.py` line 540; `freedive/app/app_features.py` lines 28-55). Install downloads Python, libraries and (if ticked) the speech model. |
| Local ports | Window server: `127.0.0.1`, fixed port, new random token each run, Host and Origin checks, CSP (`app_window.py` lines 62, 71-75 and 259). Brain WebSocket: `127.0.0.1`, random port, accepts only clients with no Origin header, so normal web pages cannot connect (`server/__init__.py` line 183). Control channel needs the token in the control file. Same-user local programs can still connect to loopback; that is normal for a local tool. |
| Admin and elevation | No administrator needed: the Inno installer is per-user (`PrivilegesRequired=lowest`, `freedive/packaging/windows/FreeDive.iss` line 40), default folder `%USERPROFILE%\FreeDive` (line 38), with Start menu shortcut and optional desktop icon (lines 82-83). No service, scheduled task or autostart found in the installer or app. Registry use is read-only (theme and browser path, `winapi.py` lines 337-367). FreeDive cannot drive windows that run as administrator, and Esc twice may not reach it while such a window has focus (`clients/windows/README.md` lines 54-58). |
| What stays installed | Shortcuts; the Windows "Apps" entry and uninstaller; `%USERPROFILE%\FreeDive` (app, `python`, `runtime`, `data`, built-in browser profile); `%USERPROFILE%\.freedive` (speech model, about 670 MB, and the control file); Credential Manager entries if keys were saved; Linux equivalents. The Windows uninstaller removes shortcuts, keys (unless `-KeepKeys`), app, bin, runtime, build, README, licence, `data` (unless `-KeepData`) and itself; it does **not** remove `%USERPROFILE%\.freedive` (`freedive/uninstall.ps1` lines 30-44). The Linux uninstaller keeps the speech model in `~/.freedive/models` by design (`freedive/uninstall.sh` line 8). |
| Antivirus and Defender | The Windows installer is unsigned: SignPath signing steps are conditional and skipped until the project is accepted (`.github/workflows/windows-installer.yml` lines 147-156). So SmartScreen can show "Unknown publisher". During install the setup runs PowerShell hidden with `-ExecutionPolicy Bypass` (`FreeDive.iss` lines 99-108 and 114) and downloads Python and libraries. At run time the app installs low-level keyboard and mouse hooks, injects input, captures the screen and reads Credential Manager. These are normal computer-use features and also common antivirus heuristics; expect possible SmartScreen, Defender or other AV warnings. I found no malicious behaviour in the docs or source I read. |

## 3. Real dangers in plain words

1. **It can see what is on the screen.** While a request runs, FreeDive sends the monitor of the front window (or one app's windows in In app mode) to the AI. Password fields are skipped, but not plain-text passwords, messages, email, bank pages or tokens in a terminal.
2. **What it sees leaves the PC.** Screen frames, the request, the last 15 minutes of the FreeDive conversation and notes go to the AI service chosen in FreeDive. If a key for the safety-check vendor is saved, the action and screen go there too. The terms and log rules of that service apply.
3. **It can send, delete and pay by mistake.** In Whole screen mode it uses the real mouse and keyboard anywhere in normal windows. Before sending or deleting it pauses 2 seconds; touching the mouse or keyboard cancels. Payments, cards, passwords and sign-in codes wait for an explicit Yes. On Linux Wayland desktops with no input-idle support every question waits in the window instead (`README.md` lines 117-118).
4. **Screen text can trick the AI (prompt injection).** A web page, email or document can contain text that tells the model to do something else. No FreeDive doc mentions this. The 2-second pause, the Yes prompts and the safety rules are the only barriers.
5. **The privacy shield is a helper, not a guarantee.** It boxes over CPF and CNPJ numbers, card numbers that pass the Luhn check, security codes and balances next to balance words (`src/freedive/shield.py` lines 1-14 and 28-36). A frame it cannot read goes out uncovered. It does not cover names, addresses, email, tokens or health data. It needs the Windows OCR extra, or Tesseract on Linux; without them it is off. The site must not say "private data is covered" as if it were complete.
6. **The stop key can fail.** Esc twice works in every mode, but Windows does not pass keys to a normal process's hooks while a window running as administrator has focus. Moving the mouse or typing stops FreeDive only in Whole screen mode, and only where input idle time is reported. Never run FreeDive as administrator.
7. **FreeDive can act while our site toggle is OFF.** Its own window can run requests, and a scheduled routine runs at its set time in the mode it was saved with while FreeDive is open (`README.md` line 251; `app_features.py` lines 149-151). The site banner cannot show that.
8. **It writes to the system drive by default.** The documented Windows install goes to `%USERPROFILE%\FreeDive`, the speech model to `%USERPROFILE%\.freedive\models`, the control file to `%USERPROFILE%\.freedive`, and saved keys to Credential Manager. On the owner's PC this hits the drive rule.
9. **It has no folder lock.** FreeDive can open and save anywhere a normal user can. The rule about protected places is our site rule; FreeDive itself cannot enforce it.
10. **The installer is unsigned.** Do not teach users to click through SmartScreen or to turn off Defender. Get the installer only from the official release page and check its SHA-256.
11. **Uninstall leaves things behind.** The speech model (about 670 MB) and `%USERPROFILE%\.freedive` stay. A default uninstall deletes `data` (history images, notes, typed text) unless `-KeepData` is used.
12. **It is an 11-day-old project.** Docs move fast and already overstate the review pause and plan support (M1, M2). Treat upstream docs as claims, not facts.

## 4. What the site must say and ask (exact wording)

Rules for the page: the toggle starts OFF on every page load; there is no saved ON state; the banner appears only while the site has FreeDive ON; the toggle is reachable from the 02 Chat tab (top bar is best, so it stays visible on all nine tabs); colour is never the only signal; all text below is UTF-8 and contains no drive letters or private folder names.

### 4.1 On/off toggle

| State | Exact label | Look | Accessibility |
| --- | --- | --- | --- |
| OFF (default) | `FreeDive: OFF` | Grey: neutral surface, muted text, grey dot. Never hidden. | `aria-pressed="false"`; accessible name "FreeDive computer control is off. Turn on." |
| ON | `FreeDive: ON` | Highlighted: accent background (`--vermilion` in light, the dark accent in dark theme) with `--on-accent` text and a lit dot; contrast at least 4.5:1. | `aria-pressed="true"`; accessible name "FreeDive computer control is on. Turn off." |
| Starting | `FreeDive: starting…` | Grey, disabled. | `aria-busy="true"`. |
| Stopping | `FreeDive: stopping…` | Grey, disabled. | `aria-busy="true"`. |
| Not available | `FreeDive: not connected` | Grey, with a plain hint: "Install FreeDive on this PC, or open it, then try again." | Not pressable. |

- Click OFF → ON: open the consent box (4.2). Only the agree button turns FreeDive on. Cancel leaves it OFF.
- Click ON → OFF: stop at once, with no question. Send Stop to FreeDive; keep FreeDive installed.
- If the site loses contact while ON: do not turn the toggle grey. Show `FreeDive: state unknown` and keep the unknown-state banner (4.3) until FreeDive confirms OFF.
- The toggle must never start FreeDive at page load.

### 4.2 Short warning and agreement (shown every time before ON)

Title: **Turn on FreeDive?**

> FreeDive is a computer-use helper. While it is on, it can see your screen, hear your microphone, move the mouse and type on this PC. It sends what it sees and your requests to the AI service you chose in FreeDive. It is not local-only while it is on. It can click, type, send or delete things. Before sending or deleting it pauses for 2 seconds; touch the mouse or keyboard to cancel. The privacy shield hides some numbers and balances, but it can miss data. It never reads password fields. Content on the screen can try to trick the AI. Press Esc twice within one second to stop, or click Stop. Stop key may not work while a window running as administrator has focus. FreeDive must never touch your system drive or the private folders listed for this PC; this site blocks requests that ask for them, but it is a rule, not a lock.
>
> Do you agree?

Buttons: `Cancel` (initial focus) and `I agree — turn on FreeDive`.

An expandable block under it, **What you agree to**, with these exact lines:

1. When FreeDive is on, this site can ask FreeDive to work on this PC. FreeDive uses the AI service set in FreeDive, not in BubbaAI. Your requests, the last 15 minutes of FreeDive's conversation, your notes and screen images go to that service. If a key for the safety-check service is saved in FreeDive and you did not pick a local model or Demo, the action and the screen go there too before clicks and typing. A cloud voice model sends your voice. Check that service's terms and privacy policy.
2. FreeDive captures the screen of the active window's monitor, or one app's windows in In app mode. Password field values are never read. Everything else on screen is visible, including messages, email, documents and passwords shown as plain text.
3. The privacy shield covers CPF and CNPJ numbers, card numbers that pass a checksum, security codes and balances next to balance words. It can fail to read a frame and then send it uncovered. It does not cover names, addresses, email, tokens or health data.
4. Whole screen mode uses your real keyboard and mouse and can act in any normal window. In app mode acts only in the chosen app's windows and never opens other apps or links. Dry run only plans. Guide only points.
5. Before sending or deleting, FreeDive shows what it will do and waits 2 seconds; touch the mouse or keyboard to cancel. Payments, cards, passwords and sign-in codes wait for an explicit Yes in the FreeDive window.
6. Stop key: press Esc twice within one second. In Whole screen mode, moving the mouse or typing also stops FreeDive at once. If a window running as administrator has focus, Esc twice may not reach FreeDive: click Stop now, or click a normal window first. Never run FreeDive as administrator.
7. FreeDive stays installed when you turn it off here. Its own window can still run requests and scheduled routines while it is open. Close FreeDive on the PC to make sure nothing runs. The Stop now button stops the request this site started and asks FreeDive to stop.
8. Scope rule: FreeDive must never touch the system drive or the private folders listed for this PC. This site refuses requests that name them. FreeDive itself has no folder lock, so this is a rule, not a guarantee.
9. The installer is not code-signed. Download it only from the FreeDive GitHub release page and check the SHA-256 shown there. Do not disable Microsoft Defender.
10. FreeDive can be removed from Windows' installed apps list. Its speech model stays in your user folder unless you delete it.

### 4.3 Always-visible control banner

While the site has FreeDive ON, show this on every tab; sticky under the header (or fixed at the bottom), accent background, high-contrast text, no close button, `role="alert"`, `aria-live="assertive"` when it appears:

> **Computer is being controlled by FreeDive.** Press Esc twice to stop. [Stop now]

- The button text is `Stop now`; its accessible name is "Stop FreeDive now".
- The banner covers control started from this site only; FreeDive's own window is separate (say so in the vault note and the details block).
- If contact with FreeDive is lost while ON, keep the banner in a warning style and change the text to: **Computer control state is unknown.** Press Esc twice to stop. [Stop now] [Check again]. Remove the banner only when FreeDive confirms OFF.

### 4.4 Stop key (reuse this exact sentence everywhere)

> Stop key: press Esc twice within one second. In Whole screen mode, moving the mouse or typing also stops FreeDive at once. If a window running as administrator has focus, Esc twice may not reach FreeDive: click Stop now, or click a normal window first.

### 4.5 Scope rule and how to show it without breaking the vault check

The private machine rules (`private/machine-rules.md`) say public files must not carry the private drive rule. `scripts/phase2_vault_check.py` (lines 77-95 and 271-287) rejects drive-letter rule wording in every public file: root files, `scripts`, `GamePlan`, `vault`, `config`, `website` and `LICENSES`. So the literal drive and folder names must not go into `website/index.html`, `website/app.js`, the vault note, `NOTICE` or this report.

Do this instead:

1. Keep the exact list of protected places in a private file (the existing `private/machine-rules.md`, or a small `private/computer-scope.json` beside it that lists the same places).
2. Add a local server route (for example `GET /api/computer/scope`) that reads that private file and returns the list as JSON. If the file is missing (public clone), it returns only the generic line.
3. The page shows the static line first:

   > Scope rule: FreeDive must never touch the system drive or the private folders listed for this PC. The list is shown when the page connects to the local server.

   When the route answers, replace the second sentence with the list from the private file, written with `textContent` (never `innerHTML`):

   > Scope rule: FreeDive must never touch these places on this PC: the system drive; and these folders on the second drive: {names from the private list}.

4. Below it, always show:

   > This site refuses any request that names these places. FreeDive itself has no folder lock, so this is a rule, not a guarantee.

5. The bridge (the server code that talks to FreeDive) screens every request before sending it: if the text names a protected drive or folder from the same private list, it refuses with a plain message and does not call FreeDive. This is a text filter, not a lock. Say so.
6. Default the helper to In app or Dry run. Whole screen mode needs a separate, explicit choice by the user.
7. If the owner wants the literal list hard-coded in `website/index.html`, the public wording about drives and the vault check must be changed first. That is the owner's call; this report does not recommend it.

## 5. Public text rules and exact wording per file

### 5.1 May and may not say

**May say:** "FreeDive" and "computer-use helper"; "optional, off by default"; "turns on only after you agree"; "needs a separate install"; "uses the AI service chosen in FreeDive"; "screen images and requests go to that service while it is on"; "never reads password fields"; "privacy shield is a helper, not a guarantee"; "2-second review before send or delete"; "Esc twice to stop, with the administrator-window caveat"; "MIT licence, Copyright (c) 2026 FreeDive contributors and Freefall contributors"; "not affiliated with FreeDive's authors"; "no telemetry from FreeDive"; the 46-line licence copy in `LICENSES/`.

**May not say (public files and site text):**

- Any product name from our banned list: the two other computer-use products named in FreeDive's README and site, the "…-style" phrases (README lines 17, 173, 189, 301 and 380-393), the AI vendors, models and command-line assistants FreeDive lists (README lines 37, 135, 197, 320-334, 383-384; site lines 576-586), the app and vendor names in FreeDive's site footer (line 767), or any "like X" comparison. Say "the AI service you choose in FreeDive" instead.
- Any mention of the owner's private GPU unlock work, or words such as unlock, vBIOS, mining or licence bypass.
- Any person's name other than MrBubba / Mr Bubba. Do not name the copyright holder of FreeDive's flag icons; do not copy the flags or the icons.
- The private drive rule's literal letters or folder names in any public file; use the static "system drive" line plus the runtime list from section 4.5.
- "Local-only" or "nothing leaves the PC" as a blanket claim for FreeDive. No promise that a paid AI plan is allowed. No "4 seconds". No "stops everything even in administrator windows". No "covers all private data". No "cannot touch your files". No "safe for banking". No "More info, then Run anyway"; do not tell users to bypass SmartScreen or turn off Defender.
- Do not copy FreeDive's "FreeDive compared" table or its FAQ wording.

### 5.2 `README.md` (70 lines now; keep about 70)

Three small edits; the file becomes 71 lines.

1. Replace lines 3-4 with these two lines (same count):

   > BubbaAI is a local AI assistant that runs on one Windows PC. Every BubbaAI model and service stays on `127.0.0.1` (this PC only); nothing goes to the internet.
   > Exception: the optional FreeDive computer-use helper. When its switch is on, it sends screen images and requests to the AI service chosen in FreeDive (see [NOTICE](NOTICE)).

2. Replace line 17 with:

   > - No internet connection is needed at run time for BubbaAI's own models and services; all of them stay on `127.0.0.1`.

3. Add one line directly after line 68 (the `Licence:` line):

   > FreeDive (optional computer-use helper, https://github.com/lucaslessapacheco/freedive): MIT Licence, Copyright (c) 2026 FreeDive contributors; portions from Freefall, Copyright (c) 2026 Freefall contributors; full text in [LICENSES/FreeDive-LICENSE.txt](LICENSES/FreeDive-LICENSE.txt) and [NOTICE](NOTICE).

No other README change is needed for the licence. (If a feature sentence is wanted later, put it inside line 9's bullet, not a new line, to stay near 70.)

### 5.3 `NOTICE` — new section, paste before `## Tools (included in this repo)`

```text
## FreeDive (optional computer-use helper)

FreeDive is not part of BubbaAI's own code. It is a separate program, downloaded from its own GitHub release or installed by the user. BubbaAI drives it only when the user turns the switch on and agrees to the warning.

| Item | Upstream | Licence | Copyright / notice | Licence text in this repo |
| --- | --- | --- | --- | --- |
| FreeDive | https://github.com/lucaslessapacheco/freedive (v0.6.2, tag f9f348f) | MIT | Copyright (c) 2026 FreeDive contributors | `LICENSES/FreeDive-LICENSE.txt` (lines 1-21) |
| Freefall (parts of FreeDive) | https://github.com/walidboulanouar/freefall | MIT | Copyright (c) 2026 Freefall contributors | `LICENSES/FreeDive-LICENSE.txt` (lines 25-46) |

The licence text in `LICENSES/FreeDive-LICENSE.txt` is a byte-for-byte copy of FreeDive's `LICENSE` (46 lines, SHA-256 `4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb`). GitHub's licence API reports "Other" (NOASSERTION) for this file because it has two MIT blocks; both parts are MIT.

Not covered by this notice and not copied into this project: FreeDive's icon set, its flag icons, its speech models (downloaded from Hugging Face by FreeDive on the user's PC), its Python and Rust dependencies, and its Windows key-map port credit. If any of them is added later, add its notice first. See `MODEL-LICENCES.md`.
```

### 5.4 `LICENSES/FreeDive-LICENSE.txt` and `LICENSES/README.md`

- Copy `E:\freedive-main\LICENSE` to `LICENSES/FreeDive-LICENSE.txt` without changes (46 lines, SHA-256 above). Do not retype it.
- In `LICENSES/README.md`, add a new heading after the tools table and this row:

```text
## Computer-use helper licence text

| File here | Source | Tool and version | What it is | SHA-256 |
| --- | --- | --- | --- | --- |
| `FreeDive-LICENSE.txt` | copied from `E:\freedive-main\LICENSE` (FreeDive v0.6.2, tag f9f348f, https://github.com/lucaslessapacheco/freedive/blob/v0.6.2/LICENSE) | FreeDive v0.6.2 (optional computer-use helper) | MIT License, Copyright (c) 2026 FreeDive contributors; second part: Freefall, MIT, Copyright (c) 2026 Freefall contributors (46 lines) | `4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb` |
```

- In the last section (`## Missing or replaced separate licence files`), add:

> - **FreeDive speech models and dependencies:** not in this repo and not copied here. FreeDive downloads its speech models from Hugging Face on the user's PC; its Python and Rust dependencies keep their own licences. If the FreeDive installer or those models are ever bundled here, collect their notices and licences first.

The heading line `# Licence texts (tools and models)` can become `# Licence texts (tools, helper and models)` if desired.

### 5.5 `MODEL-LICENCES.md` — add at the end

```text
## Not model licences: FreeDive speech models

FreeDive is a separate optional computer-use helper (MIT; see `NOTICE` and `LICENSES/FreeDive-LICENSE.txt`). Its speech-to-text models are not shipped in FreeDive's repository and are not shipped here: FreeDive downloads them from Hugging Face on the user's PC. Their licences are not in FreeDive's repository and were not checked for this project. If this project ever ships those model files, check their licences and add them here first.
```

This is the only change needed in `MODEL-LICENCES.md`; the six Bubba models and their licences are not affected.

### 5.6 Vault note — new file `vault/60 Website/FreeDive Computer Use.md`

Write it when the feature lands, in the same style as `[[Coding Workspace]]` (short sentences, plain words, `Part: Website. Folder: \`60 Website\\\`.` at the top). Required content:

1. **What it is:** optional computer-use helper on the same PC; separate MIT program; not part of BubbaAI; installed by the user; the site only drives it.
2. **What the site shows:** the toggle states from 4.1; the consent box from 4.2; the always-visible banner from 4.3; the Stop button; the scope rule from 4.5 and the private list it loads at run time.
3. **What FreeDive does:** Dry run, In app, Whole screen and Guide; the 2-second review pause and what cancels it; the explicit Yes prompts; Esc twice and the administrator-window caveat; moving the mouse or typing stops Whole screen only; the "asks terms once" difference from our every-time consent.
4. **What leaves the PC:** the table facts from section 2 (frames, request, 15 minutes, notes; optional cloud voice; safety-check vendor when its key is saved; update check opt-in; no telemetry) and that "local-only" applies to BubbaAI's own services, not to FreeDive when it is on.
5. **Safety limits:** shield scope and fail-open; prompt injection; scheduled routines while FreeDive is open; no folder lock; no control of administrator windows; unsigned installer and antivirus.
6. **What is stored and left behind:** `data\` contents, history 20 requests, `.freedive\models` and the control file, Credential Manager, Linux paths, and exactly what uninstall removes and keeps.
7. **Licence paragraph (paste):**

   > Licence: FreeDive is MIT, Copyright (c) 2026 FreeDive contributors; portions from Freefall are MIT, Copyright (c) 2026 Freefall contributors. The full text is `LICENSES/FreeDive-LICENSE.txt`; the summary is in `NOTICE`. GitHub labels the licence as Other (NOASSERTION) because the file has two MIT blocks. Credit line: FreeDive (https://github.com/lucaslessapacheco/freedive), MIT.

8. **Files that implement it:** fill in the real file paths and line counts after the landing pass (toggle, consent, banner, scope route, bridge, tests, logs).
9. **Links:** `[[Trainer Website]]`, `[[Coding Workspace]]`, `[[Words List]]`, `[[Index]]`, `[[Start Here]]`.

Then:

- Add `  - [[FreeDive Computer Use]]` under the `60 Website\` list in `vault/Index.md` (after line 62, `[[Coding Workspace]]`).
- Add one sentence to `vault/60 Website/Trainer Website.md`: "The **02 Chat** tab can turn on the optional computer-use helper: see [[FreeDive Computer Use]]."
- Add the same sentence to `vault/60 Website/Coding Workspace.md` (link the new note there too, so it is not an orphan).
- After writing, run `python -B scripts/phase2_vault_check.py` (not during this audit; it writes logs) and record the result in the pass report.

### 5.7 `vault/90 Reference/Words List.md` — new rows

Append to the main table (the file has CRLF line endings; match the existing `| Word | Plain meaning |` rows):

| Word | Plain meaning |
| --- | --- |
| Computer-use helper | A program that can look at the screen and use the mouse and keyboard for you. |
| FreeDive | The optional computer-use helper that the 02 Chat tab can turn on and off. It is a separate program with an MIT licence. |
| FreeDive toggle | The button that turns FreeDive on or off. It reads `FreeDive: OFF` in grey, `FreeDive: ON` highlighted, and it starts OFF every time the page opens. |
| Consent dialog | The question box that lists what FreeDive can do. The toggle turns on only after the user clicks "I agree — turn on FreeDive". |
| Control banner | The bar that stays on every tab while FreeDive is on: "Computer is being controlled by FreeDive." It has no close button and carries the Stop now button. |
| Stop key | Esc pressed twice within one second. It stops FreeDive. In Whole screen mode, moving the mouse or typing also stops it. It may not reach FreeDive while a window running as administrator has focus. |
| Whole screen mode | FreeDive uses the real mouse and keyboard on any normal window. It can click, type, send or delete. |
| In app mode | FreeDive works only in one chosen app's windows and never opens other apps or links. It sends only that app's windows, on a black background. |
| Dry run | FreeDive plans and shows the steps but does not click or type. This is the default mode. |
| Review pause | The 2-second wait before FreeDive sends or deletes; touching the mouse or keyboard cancels it. |
| Privacy shield | FreeDive's helper that boxes over CPF and CNPJ numbers, card numbers, security codes and balances before a screen image goes to the AI. It can fail, so it is not a guarantee. |
| Screen capture | A JPEG picture of the screen, or of one app's windows, that FreeDive sends to the AI as a frame. The width is at most 1,280 pixels by default. |
| Prompt injection | Text on a web page, email or document that tries to give the AI new orders. FreeDive reads the screen, so this text can reach the model. |
| Local speech model | The voice-to-text model on the PC (about 670 MB). FreeDive downloads it once into the user folder and checks its SHA-256. |
| Windows Credential Manager | The Windows key store where FreeDive keeps a saved API key under entries named `FreeDive/...`. Windows keeps it in the user profile. |
| Administrator window | A window that runs with administrator rights. FreeDive, which runs as a normal user, cannot drive it, and Esc twice may not reach FreeDive while it has focus. |
| Unsigned installer | An installer with no code-signing certificate. SmartScreen shows "Unknown publisher" for it. Download it only from the official release page and never turn off Defender to run it. |
| Scheduled routine | A saved FreeDive request that runs by itself at a set time while the FreeDive window is open, in the mode it was saved with. |
| Scope rule (FreeDive) | The site rule that FreeDive must never touch the system drive or the private folders listed for this PC. The bridge refuses requests that name them; FreeDive itself has no folder lock. |

Drop any row the final UI does not use; every word the vault note uses must have a row.

### 5.8 `GamePlan` report and `GamePlan/README.md`

- Write the pass report as `GamePlan/103-freedive-integration.md` (103 is the next free number at audit time; confirm with Chat 10 before writing). Use "file line N" refs, never colon-format refs.
- The report must hold: what was added (files, routes, UI pieces, tests); the exact licence files added and their SHA-256; the exact consent, toggle, banner, stop-key and scope wording that shipped; the list of public files checked for banned names, the private drive rule and drive-letter phrases; test results with real pass counts and log paths; failures and what was not tested; the vault check result and its log path; and the licence line from 5.2.
- Add one row to the loop table in `GamePlan/README.md` (currently 80 lines, the maximum in the shape check; merge two older rows first so the file stays at or under 80 lines). Row to add:

```text
| freedive computer use 103 | 2026-12-27 | `103-freedive-integration.md`: optional FreeDive helper in the 02 Chat tab; toggle OFF by default, every-time consent box, always-visible control banner, Stop now, bridge that refuses protected paths; `LICENSES/FreeDive-LICENSE.txt`, NOTICE, README line, vault note [[FreeDive Computer Use]], Words List rows; <test totals>; vault check <PASS/FAIL>. |
```

- The report must not repeat the private drive rule or any banned product name; point to `private/machine-rules.md` and the section 4.5 design instead.

## 6. Docs vs repo mismatches (task 6)

| Docs claim | Where | What the repo has | Rank |
| --- | --- | --- | --- |
| Before sending or deleting it waits **4 seconds** | `README.md` line 190; `site/public/index.html` lines 546, 645, 646, 672 | `REVIEW_SECONDS = 2` (`freedive/app/freedive_core.py` line 394) and the window shows that value (`freedive/app/freedive_app.pyw` lines 558-563). `README.md` line 302 and `tools/bench/README.md` say 2 s. | Major (M1) |
| It runs on the AI plan you already pay for, no key | `README.md` lines 37-38, 135-136, 324-325; site lines 576-578; `freedive_core.py` line 980 | The assistant sign-in provider exists and the app offers it (`freedive_core.py` line 980), but `src/freedive/accounts.py` lines 15-17 say the vendor's terms do not let other apps route plan requests, so a signed-in assistant leads to an API key; `README.md` line 332 says to check your plan's terms. | Major (M2) |
| Esc twice stops everything, in every mode | `README.md` lines 297 and 309 | `clients/windows/README.md` lines 54-58: an elevated window with focus blocks the hooks, so Esc twice may not reach FreeDive. | Major (M3) |
| ID numbers, cards and balances are covered before the screen goes to the AI | `README.md` lines 132-134, 350, 580 (site) | `src/freedive/shield.py` lines 1-14: only CPF/CNPJ, Luhn-valid card numbers, CVV and balances; a frame the recognizer fails on goes as it is; shield off when the OCR extra or Tesseract is missing. | Major (M4) |
| Nothing about prompt injection | no doc | A screen-reading agent that acts on what it sees; untrusted screen text can steer it. Only the review pause, Yes prompts and gate rules stand between the text and an action. | Major (M5) |
| Uninstall removes the shortcuts, the keys and the install folder | `README.md` lines 395-403 | `freedive/uninstall.ps1` leaves `%USERPROFILE%\.freedive` (speech model about 670 MB + control file); default also deletes `data` unless `-KeepData`. Linux uninstall keeps the model by design (`uninstall.sh` line 8). | Major (M6) |
| Installer warning: "More info, then Run anyway" | `README.md` lines 47-48; site line 716; release notes | Unsigned installer; SignPath signing is skipped until the project is accepted (`windows-installer.yml` lines 147-156); setup runs PowerShell with `-ExecutionPolicy Bypass` (`FreeDive.iss` lines 99-108, 114). | Major (M7) |
| Project is for macOS, with an experimental Windows CLI; CI runs `make ci` on every pull request with Swift and security jobs; security notes are macOS CLI-era; "FreeDive does not run on Mac yet" | `pyproject.toml` line 8 and 14; `CONTRIBUTING.md` lines 23, 25-38, 90; `SECURITY.md` lines 7-24; `README.md` lines 392-393; site line 571 | `pyproject.toml` version 0.6.2; Windows 10/11 and Linux apps ship (release v0.6.2, assets Windows and Linux only); the repo still holds the macOS Swift app (`app/`), macOS build scripts and macOS pins (`pyproject.toml` lines 64-70); the four workflows run linux, linux-package, windows-installer and bench-pages jobs, not the `make ci` targets (lint, schema, security, Swift); `SECURITY.md` still mentions bundle-ID app exclusion and Terminal permissions that do not exist on Windows. | Major (M8) |
| README does not say schedules can start actions | `README.md` line 251 | A routine saved with a time runs while FreeDive is open, in its saved mode (`app_features.py` lines 149-151), also when our site toggle is OFF. | Major (M9) |
| Windows client: full-screen capture uses the primary monitor and stays on it for the session; "Not run yet: … multi-monitor … and a real model" | `clients/windows/README.md` lines 72-76 and 111-112 | The session re-picks the display from the active window (`session.rs` lines 264-269); main README lines 361-364 and 426-427 claim two monitors and a real model; `benchmarks/windows-tasks-2026-12-17.md` line 4 says real model and real clicks. | Minor (m1) |
| "Nothing goes outside {app} but the shortcuts and the Windows Apps entry" | `freedive/packaging/windows/FreeDive.iss` lines 8-10 | Speech models go to `%USERPROFILE%\.freedive\models` (`local_speech.py` lines 170-177); control file to `%USERPROFILE%\.freedive` (`server/__init__.py` lines 27-31); keys to Credential Manager (`winapi.py` lines 49-90). | Minor (m2) |
| References a README "Pointer lane" section; a script rewrites the update key | `.env.example` line 14; `src/freedive/update.py` line 43 | No "Pointer lane" section in `README.md`; `scripts/export_public.py` does not exist in the repo. | Minor (m3) |
| Internals file table; "every Windows 11 PC has" the browser | `freedive/README.md` lines 8-20; `README.md` line 420 | The internals table lists the Windows API file only, not the Linux ones; the app supports Windows 10 and 11, so "Windows 11" is too narrow. | Minor (m4) |
| "with a local model, nothing leaves" and complete shield coverage | `site/public/index.html` line 580 | `README.md` lines 357-359 say a fully on-PC mode is not validated and "this page makes no such promise"; `shield.py` lines 1-14 say the shield can fail open. | Minor (m5) |
| Competitor names in docs, code comments and GitHub metadata | `README.md` lines 17, 173, 189, 301, 380-393; `freedive_core.py` line 394; site lines 571-586, 767; GitHub description/topics | These are upstream marketing or comparison text. Our public text may not copy any of them. | Minor (m6) |
| Model prompt says "on the user's Mac" | two provider files under `src/freedive/providers/` (lines 58 and 121) | The shipped app is Windows/Linux; the model is told "Mac" on Windows too. | Minor (m7) |
| "`freedive-windows` refuses `--mode drive` today" | `clients/windows/README.md` line 60 | True for the headless exe, but the app passes `--drive-consent --ask-confirm` for Whole screen (`freedive_core.py` lines 383-387), so the feature works through the app. Docs should say so. | Minor (m8) |
| Uninstall section names only shortcuts, keys and install folder | `README.md` lines 395-403 | Default uninstall deletes `data` (history images, memory notes, typed text) unless `-KeepData` (`uninstall.ps1` line 42); model and `.freedive` stay. Users are not told. | Minor (m9) |

Matches confirmed (no mismatch): version 0.6.2 in `pyproject.toml` equals the latest release; "14 MB installer" matches the release asset; "no administrator" matches `PrivilegesRequired=lowest`; "no telemetry" matches the code; first-run order (signed-in assistant, then second assistant, then saved key, then Demo) matches `default_provider` (`freedive_core.py` lines 1007-1021); "In app never opens other apps or links" matches `README.md` line 310; password field values are never read matches `clients/windows/README.md` line 43; "whole screen asks for terms once" matches `drive_terms` (`freedive_core.py` line 513).

## 7. Findings

### Blocker

**B1. FreeDive as documented writes to the system drive on the owner's PC.**
- **Where:** `freedive/packaging/windows/FreeDive.iss` lines 38 and 82-83; `freedive/install.ps1` (default destination); `src/freedive/audio/local_speech.py` lines 170-177; `src/freedive/server/__init__.py` lines 27-31; `freedive/app/winapi.py` lines 49-90; `freedive/app/app_paths.py` lines 15-29.
- **What is wrong:** The documented Windows install puts FreeDive in `%USERPROFILE%\FreeDive`, the speech models in `%USERPROFILE%\.freedive\models`, the control file in `%USERPROFILE%\.freedive\control-<port>.json` (no documented override), the browser profile under the install folder's `data\edge`, and saved keys in Windows Credential Manager (Windows stores it in the user profile). On the owner's PC that is the system drive, which the private machine rule says never to write on. The site cannot honestly show "FreeDive never touches the system drive" while running it this way.
- **Fix:** on the owner's PC only: (a) install to a folder on the second drive (`install.ps1 -Dest` or the installer folder page, which is not disabled), (b) set `FREEDIVE_MODELS_DIR` to a folder on the second drive before first run, (c) save no API keys and use no command-line assistant sign-in on this PC (a local model or Demo only), (d) get the owner's decision for the one file FreeDive always writes to the user profile (the control JSON) or run it with a redirected user profile. Do not switch FreeDive on in the site on the owner's PC until the owner accepts one of these. Record the decision in the vault note and the pass report.

**B2. The protected-folder rule has no lock in FreeDive, and its literal wording must not be in public files.**
- **Where:** `clients/windows/README.md` lines 40-48 (Whole screen injects input into any normal window); `src/freedive/commands.py` (open and file verbs; only mode verbs are limited); `src/freedive/safety/gate.py` lines 120-128 (deny rules cover dangerous shell text, not arbitrary paths); `private/machine-rules.md`; `scripts/phase2_vault_check.py` lines 77-95, 109 and 271-287.
- **What is wrong:** FreeDive has no drive or folder allowlist and no sandbox; its In app mode limits clicks and typing to one app's windows but not OS file dialogs. So "it never touches X" is a promise FreeDive cannot keep by itself. Also the public-file scan includes `website/`, root files, `GamePlan/`, `vault/`, `config/`, `scripts/` and `LICENSES/`; a literal drive-letter rule in the site fails the check and breaks the private rule.
- **Fix:** follow section 4.5: private list → local API route → runtime text in the page; bridge screens every request and refuses protected names; default to In app or Dry run; wording says "rule, not a lock". Test the fallback page without the private file and with it.

**B3. The public "local-only; nothing goes to the internet" promise becomes false when FreeDive is on.**
- **Where:** `E:\Bubba\README.md` lines 3-4 and 17; `E:\Bubba\NOTICE` and `START.md` messaging; FreeDive `README.md` lines 346-359; `freedive_core.py` lines 621-627.
- **What is wrong:** BubbaAI says every model and service stays on `127.0.0.1` and nothing goes to the internet. When FreeDive is on, screen frames, requests, the last 15 minutes of conversation, notes (and voice if cloud voice is chosen) go to the AI service chosen in FreeDive; when a safety-check vendor key is saved, the action and screen go there too. With a local model in FreeDive nothing leaves except the opt-in update check, but the site cannot assume a local model.
- **Fix:** apply the README edits from section 5.2; use the section 4.2 warning; write the data-flow table into the vault note. Do not describe FreeDive as local-only anywhere.

**B4. Our package has no FreeDive licence notice or attribution yet.**
- **Where:** `E:\Bubba\NOTICE`, `LICENSES/`, `LICENSES/README.md`, `MODEL-LICENCES.md`, `README.md` line 68; FreeDive `LICENSE` lines 1-46; GitHub API licence `other` / `NOASSERTION`.
- **What is wrong:** MIT requires the copyright and permission notice in all copies or substantial portions (lines 12-13). We are about to mention, drive and possibly copy or link FreeDive in a public MIT release, and no notice exists yet. GitHub mislabels the licence as "Other", so readers may think it is not MIT. Copying more than `LICENSE` (icons, flags, installer, code) would need extra notices that are not in one place in the repo.
- **Fix:** do section 5.3-5.5 and 5.2: copy the 46-line `LICENSE` to `LICENSES/FreeDive-LICENSE.txt`, add the `LICENSES/README.md` row, the `NOTICE` section, the `MODEL-LICENCES.md` note and the `README.md` line. Prefer linking to the official release over bundling the installer; never copy the icons or flags.

### Major

**M1. The docs say the safety pause is 4 seconds; the code and app use 2.**
- **Where:** `README.md` line 190; `site/public/index.html` lines 546, 645, 646, 672; `README.md` line 302; `freedive_core.py` line 394; `freedive_app.pyw` lines 558-563.
- **What is wrong:** The app waits `REVIEW_SECONDS = 2` and shows that countdown; three docs places claim 4 seconds, and the site's demo text also says "Sending in 4 s". Copying 4 s would overstate the real safety window by 100%. The pause also depends on input watching: on Wayland desktops with no input-idle report, every question waits in the window instead (`README.md` lines 117-118).
- **Fix:** every public page, the consent box, banner details, vault note and report says **2 seconds**. Never repeat "4 seconds".

**M2. "Runs on the AI plan you already pay for, no key" is risky and contradicted inside the repo.**
- **Where:** `README.md` lines 37-38, 135-136, 324-325, 332; site lines 576-578; `src/freedive/accounts.py` lines 15-17; the assistant command-line provider file under `src/freedive/providers/` (line 23).
- **What is wrong:** FreeDive says one of the two paid plans can be used with no key, but `accounts.py` says that vendor's terms do not allow other apps to route plan requests, leading to an API key instead; the assistant provider's own docstring says the terms question is between the user and the vendor. Our site must not promise plan use, and must not name the vendors at all in public text.
- **Fix:** public wording: "FreeDive uses the AI service you set up in FreeDive. Check that the service's terms allow this use." Never say "uses your plan" or "no API key needed".

**M3. The stop key has an administrator-window caveat that the main docs leave out.**
- **Where:** `README.md` lines 297, 309 ("Esc twice stops everything, in every mode"); `clients/windows/README.md` lines 54-58; `clients/windows/src/keys.rs` line 330 (UIPI cut-off).
- **What is wrong:** Windows does not pass input meant for an elevated window to a non-elevated process's hooks, so Esc twice may not reach FreeDive while an administrator window has focus. The main README promises "stops everything, in every mode" without the caveat. Moving the mouse or typing stops only Whole screen and only where idle detection works.
- **Fix:** use the exact stop sentence from 4.4 in the banner, consent box, vault note and report. Never run FreeDive as administrator. Give the site a visible `Stop now` button as a second way, and say it needs the site to still be reachable.

**M4. The privacy shield's limits are understated in the docs and site.**
- **Where:** `src/freedive/shield.py` lines 1-14, 28-36; `README.md` lines 132-134, 350; site line 580.
- **What is wrong:** The shield boxes only CPF/CNPJ numbers, Luhn-valid card numbers, CVV and balances next to balance words. A frame the recognizer fails on goes out as it is; if the OCR extra (Windows) or Tesseract (Linux) is missing, the shield is off and the app says so. Names, addresses, email, tokens, health data and plain-text passwords are not covered. The site says "ID numbers, cards and balances covered before the screen leaves your PC" as if it were complete.
- **Fix:** use the section 4.2 wording ("hides some numbers and balances, but it can miss data"). Do not copy "covered" claims without the limits.

**M5. Prompt injection is not mentioned in any FreeDive doc.**
- **Where:** no doc; behaviour from `README.md` lines 300-313 and the client capture/action design.
- **What is wrong:** FreeDive reads screen text and then plans and runs actions. A web page, email or document can carry text that tells the model to do something the user did not ask. The 2-second pause, the explicit Yes prompts and the safety gate are the only barriers, and the user sees a summary, not the reasoning.
- **Fix:** keep the sentence "Content on the screen can try to trick the AI." in the consent box; add a vault-note bullet; tell users to stay in In app or Dry run for untrusted pages and never leave Whole screen running unattended.

**M6. Uninstall leaves the speech model and profile files, and the docs omit it.**
- **Where:** `README.md` lines 395-403; `freedive/uninstall.ps1` lines 30-44; `freedive/uninstall.sh` line 8; `src/freedive/audio/local_speech.py` lines 170-177; `src/freedive/server/__init__.py` lines 27-31.
- **What is wrong:** The Windows uninstaller removes the app, data (unless `-KeepData`), shortcuts, keys (unless `-KeepKeys`) and itself, but leaves `%USERPROFILE%\.freedive` (about 670 MB of speech models and the control JSON). The Linux uninstaller keeps models by design. The README's uninstall section names only shortcuts, keys and the install folder, and does not say that `data` (history images, notes, typed text) is deleted by default.
- **Fix:** add the cleanup facts to our vault note and report; put one plain line in the consent details (already line 10 in 4.2); if we publish a setup guide, list both folders and `FREEDIVE_MODELS_DIR`. Do not promise "uninstall removes everything".

**M7. Unsigned installer, antivirus heuristics and the "More info, then Run anyway" instruction.**
- **Where:** `README.md` lines 47-48; site line 716; release v0.6.2 notes; `.github/workflows/windows-installer.yml` lines 147-156; `FreeDive.iss` lines 99-108, 114; `clients/windows/src/hooks.rs` lines 2-7; `clients/windows/src/keys.rs` lines 1-13; `winapi.py` lines 49-90.
- **What is wrong:** The installer is unsigned until the project is accepted for free signing. The setup script runs hidden PowerShell with `-ExecutionPolicy Bypass` and downloads Python and libraries. The app then installs low-level keyboard and mouse hooks, injects input, captures the screen and reads Credential Manager. SmartScreen ("Unknown publisher") and antivirus warnings are likely. The upstream docs tell users "More info, then Run anyway", which trains people to click through warnings.
- **Fix:** our public text: "The installer is not code-signed. Download it only from the FreeDive GitHub release page and check the SHA-256 shown there. Do not disable Microsoft Defender." Do not bundle the exe in our repo; if a user's AV blocks it, tell them to stop and report it, not to add an exclusion.

**M8. Stale macOS-era docs promise things the repo and CI do not do (task 6).**
- **Where:** `pyproject.toml` lines 8 and 14; `CONTRIBUTING.md` lines 23, 25-38, 90; `SECURITY.md` lines 7-24; `README.md` lines 392-393; site line 571; repo still holds `app/`, macOS scripts and pins (`pyproject.toml` lines 64-70); `.github/workflows/` has only linux, linux-package, windows-installer and bench-pages.
- **What is wrong:** The package description says macOS with an experimental Windows CLI; CONTRIBUTING says nothing merges unless `make ci` passes with Swift and security jobs in CI on every pull request; no workflow runs those targets. `SECURITY.md` describes macOS bundle-ID app exclusion, Terminal permissions, environment-variable keys and an option to turn confirmations off that the app does not expose. README and site say FreeDive does not run on a Mac while the macOS app and build scripts remain in the repo (no Mac release asset exists). Readers and our vault must not repeat these claims.
- **Fix:** describe FreeDive in our docs as a Windows 10/11 app with a Linux beta, as released in v0.6.2; cite only the test evidence in the release docs; do not repeat `make ci`, Swift or macOS claims. (Upstream fix is not ours to make.)

**M9. Scheduled routines can start actions while our toggle is OFF.**
- **Where:** `README.md` line 251; `freedive/app/app_features.py` lines 149-151; `freedive/app/freedive_core.py` lines 539-540 (schedules stored in settings).
- **What is wrong:** A routine saved with a time runs while FreeDive's window is open, in the mode it was saved with. That mode can be Whole screen. The site's toggle, banner and Stop button know nothing about it. A user who clicks OFF and sees the banner disappear may believe nothing can touch the PC, while a timed Whole screen routine still fires.
- **Fix:** the consent details (line 7) and vault note say this. Make OFF send Stop and say "This stops what this site started. FreeDive's own window can still run requests and timed routines." Recommend that users close FreeDive or set no Whole screen routines. The vault note must define "OFF" this way.

### Minor

**m1. Windows client README contradicts the main README and its own benchmark on monitors and real runs.**
- **Where:** `clients/windows/README.md` lines 72-76 (primary monitor only; stays on that monitor), lines 111-112 ("Not run yet: … multi-monitor … and a real model"), lines 92-103 ("What has run on real Windows"); main `README.md` lines 361-364, 426-427; `clients/core/src/session.rs` lines 264-269; `benchmarks/windows-tasks-2026-12-17.md` line 4.
- **Fix:** do not repeat "primary monitor only". Our vault note says full screen follows the active window's monitor on Windows (session re-picks display each frame); note the README contradicts itself.

**m2. The installer header comment says nothing goes outside the app folder.**
- **Where:** `FreeDive.iss` lines 8-10; `local_speech.py` lines 170-177; `server/__init__.py` lines 27-31; `winapi.py` lines 49-90.
- **Fix:** record the real write locations from section 2; do not quote the comment.

**m3. Two dangling references.**
- **Where:** `.env.example` line 14 ("Pointer lane" section not in `README.md`); `src/freedive/update.py` line 43 (`scripts/export_public.py` not in the repo).
- **Fix:** do not rely on either; note in the mismatch table.

**m4. Small internals and Windows-version slips.**
- **Where:** `freedive/README.md` lines 8-20 (no Linux files); `README.md` line 420 ("every Windows 11 PC has" the browser; app supports Windows 10 too).
- **Fix:** none needed for our docs; the vault note lists Linux files from the repo, not the table.

**m5. The upstream site overclaims "nothing leaves" and shield coverage.**
- **Where:** `site/public/index.html` line 580; `README.md` lines 357-359; `shield.py` lines 1-14.
- **Fix:** never copy the site comparison table. Use the section 4.2 wording.

**m6. Competitor and vendor names are spread through FreeDive's docs, code comments and GitHub metadata.**
- **Where:** `README.md` lines 17, 173, 189, 301, 380-393; `site/public/index.html` lines 571-586, 767; `freedive_core.py` line 394; GitHub repo description and topics.
- **Fix:** no such name goes into our public text. Use "FreeDive", "the AI service you choose", "the other computer-use products" only in internal notes if needed.

**m7. Two model prompts still say "Mac".**
- **Where:** two provider files under `src/freedive/providers/` (lines 58 and 121).
- **Fix:** none for our docs; note upstream so the vault note does not say the prompts are tuned for Windows.

**m8. The headless drive refusal note is true but misleading.**
- **Where:** `clients/windows/README.md` line 60; `freedive_core.py` lines 383-387.
- **Fix:** our vault note says Whole screen works through the FreeDive window (the app passes `--drive-consent --ask-confirm`), while the standalone client binary refuses drive mode without consent.

**m9. Default uninstall deletes user data without warning in the README.**
- **Where:** `README.md` lines 395-403; `freedive/uninstall.ps1` lines 42-44.
- **Fix:** if our docs describe uninstall, say: "By default the uninstaller deletes the install folder's `data` (settings, history images, notes, logs) unless `-KeepData` is passed; the speech model folder stays." Users who want to keep their history must use `-KeepData` or copy `data` first.

### Note

**n1. The local loopback design is sound.** Window server: `127.0.0.1`, per-run token, Host and Origin check, CSP (`app_window.py` lines 62, 71-75, 259). Brain WebSocket: loopback, random port, no-Origin clients only (`server/__init__.py` line 183), so normal web pages cannot connect. Control channel needs the token in the user-only control file. Same-user local programs remain trusted.

**n2. No telemetry.** No analytics or telemetry sending found. Logs, runs and history stay in `data`. The update check is "ask" by default and, when on, makes one GitHub API request a day and downloads nothing (`freedive_core.py` line 540; `app_features.py` lines 28-55).

**n3. No admin, no service, no autostart.** Installer is per-user; no scheduled task, service or start-up entry found. Registry reads are theme and browser path only (`winapi.py` lines 337-367). The price is no control of elevated windows.

**n4. Capture minimisation is real.** Frame width default 1,280 px (`freedive_core.py` line 535); In app mode sends only the target app's windows on black and fails closed (`capture.rs` lines 2-5, 418-430); password field values are never read (`clients/windows/README.md` line 43; `README.md` line 311). These claims are verified in source.

**n5. Speech models are pinned and checked.** FreeDive lists four local models with pinned Hugging Face revisions, file sizes and SHA-256 values (`local_speech.py` lines 65-160), downloaded once into the models folder (`lines 170-177`; `install.ps1` line 85). Their licences are not in the FreeDive repo (B4, section 5.5).

**n6. Pin the version.** Use v0.6.2 (tag `f9f348f`, published 2026-12-23). Installer SHA-256 from the release page: `5c3b803afe4fdbe9adee734b7a457497cbb1bdfef998858783a0565d8f96a1a5`. `LICENSE` SHA-256: `4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb`. The repo is 11 days old at audit time; do not track its main branch.

**n7. GitHub licence label.** The REST API shows licence `other` / `NOASSERTION`; the README says MIT. Cause: two MIT blocks in one file (lines 1-21 and 25-46). State this in `NOTICE` (section 5.3) so scanners and readers see the truth.

**n8. Two consents, two behaviours.** FreeDive's own Whole screen terms are accepted once and saved (`drive_terms`, `freedive_core.py` line 513; `README.md` line 294). Our site asks every time before turning it on (section 4.2). The vault note should say the site's consent does not replace FreeDive's own terms prompt.

## 8. Checked and correct

- Licence: `LICENSE` is 46 lines, two MIT blocks, no share-alike, no source offer; README badge MIT; release v0.6.2 exists with Windows, Linux, checksums and source archives; `pyproject.toml` version matches.
- Release notes warn about the unsigned installer and name the SHA-256; the installer runs as a normal user (`PrivilegesRequired=lowest`); the app needs no admin.
- No telemetry code; update check default "ask", GitHub only, no download; local servers on `127.0.0.1` with token/Origin/Host checks and CSP; brain WebSocket rejects browser origins.
- Password field values are never read; In app captures only target windows on black and fails closed; screen width capped at 1,280 px by default.
- 2-second review pause in code and in `README.md` line 302; explicit Yes prompts for payments, cards, passwords, sign-in codes and unnamed clicks; Esc twice hook with held-key release; takeover in Whole screen mode; modifier guard refuses typing while Shift, Ctrl, Alt or Win is held (`clients/windows/README.md` lines 40-48).
- Shield covers the listed number types locally, with no network call; it is on by default (`freedive_core.py` line 536) and says when the recognizer is missing.
- No admin, service, scheduled task or autostart. Disk space and speed claims were not checked; they belong to the TESTS/RUN part.
- "In app never opens other apps or links", "whole screen asks terms once", "no administrator", "no telemetry", "14 MB installer", first-run order: match code and release.
- GitHub repo is public, created 2026-12-16, 104 commits, 3 stars, latest release v0.6.2; no newer release or newer doc than v0.6.2 at audit time.
- This report avoids the owner's first name, banned product names, drive-letter rule wording and private folder names.

## 9. Count by rank

| Rank | Count |
| --- | --- |
| Blocker | 4 |
| Major | 9 |
| Minor | 9 |
| Note | 8 |
| **Total** | **30** |

## 10. Attribution block to paste

For `NOTICE` (section 5.3 adds the table and notes around it):

```text
FreeDive (https://github.com/lucaslessapacheco/freedive) — MIT License. Copyright (c) 2026 FreeDive contributors.
Portions derived from Freefall (https://github.com/walidboulanouar/freefall) — MIT License. Copyright (c) 2026 Freefall contributors.
Full licence text for both parts: LICENSES/FreeDive-LICENSE.txt (46 lines, byte-for-byte copy; SHA-256 4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb).
GitHub's licence API shows "Other" (NOASSERTION) for this file because it has two MIT blocks; both parts are MIT.
FreeDive's icon set, flag icons, speech models and bundled dependencies are not copied into this project. If any is added later, add its notice first.
```

Short form for `README.md` (one line, after line 68):

```text
FreeDive (optional computer-use helper, https://github.com/lucaslessapacheco/freedive): MIT Licence, Copyright (c) 2026 FreeDive contributors; portions from Freefall, Copyright (c) 2026 Freefall contributors; full text in [LICENSES/FreeDive-LICENSE.txt](LICENSES/FreeDive-LICENSE.txt) and [NOTICE](NOTICE).
```
