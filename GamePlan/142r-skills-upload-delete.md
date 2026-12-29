# Pass 142r-skills-upload-delete: skill file upload and two-click trashcan delete

Date: 2026-12-29. Branch `main`, start HEAD `255d997` (pass 142q). Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

Two owner-requested features are in the BubbaAI website (backend `scripts/website_service.py` plus the static site in `website/`):

1. **Upload button for skills.** Settings > Skills (the Current tab) now has an **Upload skill** button beside the **Current skills** list. It takes one Markdown file (`.md`, for example `SKILL.md`), checks it before any write (allowed type, file name without a folder path, 64 KB size limit, non-empty UTF-8 text, a sane skill name from the front matter or the file name, no reserved Windows device names, required description and instructions, the existing skill limits), saves an own skill under `website/data/skills/<id>/SKILL.md` (the same folder the app reads) and shows it in the list at once. An own skill with the same name is not replaced until the user confirms **Overwrite skill** in an ask dialog; built-in skills are never replaced. A bad file shows a plain-English error beside the list and changes nothing.
2. **Trashcan delete on each skill box and each MCP server box.** Every skill box and every MCP server box has a small trashcan button. The first click turns the button red and its hover text asks for a second click to confirm (for example `Click again to delete this skill "QA 142r Skill".`), and its `aria-pressed` becomes `true`. Clicking anywhere else, pressing Escape, or moving to another box resets it to normal with nothing deleted. The second click deletes only that one skill or that one tool server, after a backup of the owner data for that store is written first under `website/data/backups/pre-delete/<time>-<kind>-<id>/`. Other skills, other tool servers and all other data are unchanged. Built-in skill boxes have a disabled trashcan with a plain hover note (built-ins cannot be deleted; use Reset built-in).

No model was loaded and no GPU work ran.

## Backup

`python -B scripts/backup.py --label "pre-142r-skills-upload-delete"` printed `RESULT: PASS`. Backup `backups/slot1/2026-12-29`: 613 files / 31,035,909 bytes (started 2026-12-29 09:24:06, finished 09:24:09); backups total after = 254,916,408 bytes. The old same-day slot copy was rotated after the verified copy. The pre-pass copy `backups/slot1/2026-12-29/website/data` was used to restore owner data after the live walk.

## What changed

1. **Upload validation in the skill store** (`scripts/skills_store.py:449` `upload_skill`). Every check runs before any write: request must carry a `.md` file name; the file name must not contain `/`, `\`, `:`, `..` or control characters; `data` must be base64 text within the 64 KB limit; the decoded bytes must be non-empty, must contain no null byte (binary) and must decode as UTF-8. The skill name comes from `name:` in the front matter, else a plain `# Heading`, else the file name (with `-`, `_` and spaces turned into spaces; a file called `SKILL.md` needs a `name:` line). The name is limited to 80 characters and must not hold a folder path, and its slug must pass `SKILL_ID_RE` (starts with a letter, max 48 characters). Reserved Windows device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1` to `COM9`, `LPT1` to `LPT9`; `scripts/skills_store.py:34` `_WINDOWS_RESERVED`) are refused with a plain sentence, both on upload and on a new editor save, so no operating-system path error can escape as a server error. The description is required and at most 240 characters; keywords are capped at 30; instructions are required and at most 12,000 characters; `enabled` follows the file. A `builtin: true` line in an uploaded file is ignored: uploaded skills are saved as own skills (`builtin: false`). A name clash with a built-in is refused; a name clash with an own skill raises `SkillExistsError` (`scripts/skills_store.py:39`) unless the request has `overwrite: true`. The save then uses the normal `save_skill` path with the rendered front matter.
2. **Upload route and service wrapper** (`scripts/website_service.py:3647` `upload_skill`, route `POST /api/skills/upload` at `scripts/website_service.py:9352`). A `SkillExistsError` answers HTTP 409 with `ok: false`, `exists: true`, `skill_id` and `existing_name`, so the page can ask before replacing. Bad files answer HTTP 400 with a plain sentence. The route is in the `/api` endpoint list. A good upload answers the full skill list (so the page updates at once), the saved skill, `uploaded: true`, `overwritten`, the skills folder and a plain note.
3. **Upload button and ask dialog** (`website/index.html:1784` `skills-upload`, `:1785` hidden `.md` file input, `:1783` `Current skills` heading, `:1787` upload note; `website/app.js:13706` `skillsUploadSend`, `:13699` `skillsUploadNote`, upload wiring in `initSkills`). The button opens the file input; the page first refuses a file over 64 KB by its size before reading it (plain too-big note), otherwise it reads the file and sends it as base64 to `/api/skills/upload` through the shared `fileToBase64` helper (`website/app.js:3352`) that the attachment upload also uses. On success the skill list, editor, "/" command menu and local skills list refresh at once. On HTTP 409 the page opens the existing confirm dialog with title `Replace skill <name>?` and button `Overwrite skill`; Cancel leaves everything unchanged and Overwrite uploads again with `overwrite: true`. Other errors show the server sentence in red beside the list.
4. **Two-click trashcan** (`website/app.js:13535` `trashNextState`, `:13597` `trashApply`, `:13620` `trashClick`, `:13551` `trashButton`, `:13567` `trashPaint`, `:13681` `initTrashDelete`; wired at `:15016`; list renderers `renderSkillsList` at `:13371` and `renderMcpList` at `:13803`). `trashNextState` is a pure state machine: a click on an unarmed trashcan arms that `kind` + `id` + label; a click on the same armed trashcan returns `delete`; a click on another trashcan arms the new one and clears the old one; `other` (click elsewhere) and `escape` clear the state; `leave` clears only when it names another box. All live paths go through `trashApply`: document clicks outside `.trash-btn` send `other`, the document Escape key sends `escape`, moving to another row sends `leave`, and clicking another trashcan or a row re-render resets through the same function. A capture-phase `pointerdown` listener (`website/app.js:13682`) resets when the pointer goes down on anything other than the armed trashcan, so even a disabled built-in trashcan resets an armed box (disabled buttons fire no click event). Switching the armed box from a skill to a server (or back) also clears the previous box's note. The button gets the `is-armed` class, title `Click again to delete this skill "<label>".` or `Click again to delete this tool server "<label>".`, and `aria-pressed="true"`; a note beside the list also asks for the second click.
5. **Delete actions and backup** (`website/app.js:13646` `trashDoDelete`; `scripts/website_service.py:3657` `_pre_delete_backup`, `:3688` `delete_skill`, `:3784` `delete_mcp_server`). The service checks the target exists and is valid first (built-ins and missing ids are refused before any backup), then copies the whole skills folder or the whole `mcp` folder plus a `manifest.json` (time, kind, id, what was copied, plain note) into `website/data/backups/pre-delete/<YYYYMMDD-HHMMSS>-skill-<id>/` or `...-mcp-<id>/`, logs the backup path, then runs the existing one-entry delete. The answer carries `backup`, and the note says `Deleted skill. A backup was saved first.` or `Deleted tool server. A backup was saved first.` The page shows the note and the backup path beside the list and refreshes the skill list, editor, "/" menu, local skills list, MCP list and MCP editor.
6. **Look and layout** (`website/styles.css:3081` pass block, `:3090` `.trash-btn.is-armed`). The armed trashcan uses `background: var(--danger)` with `--on-accent` text, so it is red in both themes. Rows become a flex wrapper (`skills-row-wrap`) with the row button and a 26 px trashcan beside it; the list header holds the `Current skills` label and the Upload skill button. Disabled built-in trashcans are dimmed. No new colours or fonts; all rules use the existing theme variables.
7. **Tests.** New `scripts/pass142r_test.py` (35 checks) covers the page and script markers, the upload validation cases (including reserved Windows device names), the overwrite ask, built-in refusal, the delete backups and isolation, and runs the pure `trashNextState` state machine in Node. New `scripts/qa_142r_browser.py` (52 checks) drives the live site with real mouse clicks, real key presses and a real click on Upload skill whose file input is checked by a spy before the chosen file is set through the browser debug protocol.
8. **Docs.** `README.md` stays 77 lines and `GamePlan/README.md` stays 80 lines with its own 142r row (two older grouped historical rows, the builds 47 to 96 rows, were merged to make room). [[Skills]] and [[MCP Tool Servers]] in the vault describe the upload and the trashcan in plain words. Lines shifted by the new `website_service.py` code were re-pointed in `131b-modes-and-stop.md`, `132a-theme-engine.md`, `132b-theme-editor.md`, `132c-theme-fixes.md`, `141e-marketplace-tabs.md`, `141g-skillsllm-marketplace.md`, `142f-qol-2.md`, `142o-safety-polish.md` and `vault/80 Work on the project/Logs/Phase 9 - Log.md`.

## Upload checks in plain words

| Case | Result |
| --- | --- |
| `.txt` or other type | 400 `Only Markdown skill files (.md) can be uploaded, for example SKILL.md.` |
| Empty or whitespace file | 400 `The file is empty. Choose a Markdown skill file with instructions.` |
| Bigger than 64 KB | 400 `The file is too big...`; the page also refuses it by size before reading |
| Null byte or bad UTF-8 | 400 `The file looks like a binary file...` or `The file is not UTF-8 text...` |
| File name with `../`, `/`, `\` or `:` | 400 `The file name must not contain a folder path or special characters.` |
| Name with `/`, `\` or `..` | 400 `The skill name must be one line of at most 80 characters with no folder path.` |
| `SKILL.md` without a `name:` line | 400 `The file needs a skill name in its front matter (name: ...). A file named SKILL.md has no name of its own.` |
| Missing description or instructions | 400 plain sentence naming the missing part |
| Name starts with a digit, or too long | 400 plain sentence about the name |
| Reserved Windows device name (`CON`, `NUL`, `COM1`...) | 400 `The skill name is a reserved device name on Windows. Pick another name.` |
| More than 30 keywords / instructions over 12,000 | 400 plain sentence |
| Own skill already exists, no overwrite | HTTP 409 with `exists: true`, file unchanged, page asks Overwrite skill |
| Built-in name, even with overwrite | 400, built-in file unchanged |
| Bad file | Nothing under `website/data/skills` changes |

## Live browser walk (real stack, no model load)

The stack was stopped with `python -B scripts/stop_bubba.py` and started fresh with `python -B scripts/start_bubba.py --no-browser`. All six services answered after the start (8084, 8087, 8088 and 8089 gave 200; the gateway on 8080 gave its usual 302 redirect and the freedive port 8090 gave its usual 401 sign-in gate); no model was loaded.

`python -B scripts/qa_142r_browser.py` on `http://127.0.0.1:8089` passed **54/54 checks** (27 at 1366x768 and 27 at 390x844), result PASS:
- **Upload button:** visible beside the Current skills list with the text `Upload skill`, above the list, inside the same list column; one trashcan on every one of the 6 skill boxes; all 6 built-in trashcans disabled; no sideways scroll. Each upload starts with a real mouse click on the button, and a spy in the page confirmed the button called `click()` on the hidden `.md` file input exactly once each time (bad file, good file, duplicate ask and overwrite ask); the chosen file was then set on that input through the browser debug protocol (`button-click+input-set`).
- **Bad file:** a real `.txt` file chosen through the upload flow shows the plain error `Only Markdown skill files (.md) can be uploaded, for example SKILL.md.`; the list stays at 6 and the skills folder hash is unchanged.
- **Good file:** `qa-142r-skill.md` (`name: QA 142r Skill`) uploads; the list grows to 7 at once; the new row has a Custom tag and its own trashcan; the editor shows the name and description; `Your local and private skills` lists it; `website/data/skills/qa-142r-skill/SKILL.md` exists on disk.
- **Overwrite ask:** uploading the same skill name again opens the real confirm dialog `Replace skill QA 142r Skill?` with `Overwrite skill`; Cancel leaves the version-one file hash and description unchanged; Overwrite replaces only that skill (version two description, list still 7, all built-in hashes unchanged).
- **Skill trashcan:** first click turns the button red (`is-armed`, computed background is the danger colour, not transparent), title asks for a second click, `aria-pressed="true"`, count stays 7 and the file stays; click on a heading resets; clicking a disabled built-in trashcan resets the armed custom skill box too; Escape resets; moving the mouse to another skill box resets; clicking another skill box resets; a fresh first click only arms; the second click removes only that skill (count 6, file gone, local list refreshed) and writes one backup folder with `skills/qa-142r-skill/SKILL.md`, `skills/coding/SKILL.md` and `manifest.json` (`kind: skill`), with every built-in hash unchanged.
- **MCP boxes:** two tool servers (`QA 142r Server`, `QA 142r Other`) added through the form with real typing; the list shows two boxes, each with one trashcan, and `servers.json` holds both ids with command `python`. First click on a server trashcan turns it red and titles `Click again to delete this tool server "QA 142r Server".`; click elsewhere, Escape and moving to another box each reset with 2 servers still saved; the second click deletes only that one server (list 1, `servers.json` has only `qa-142r-other` unchanged, backup folder holds `mcp/servers.json` with both ids and `manifest.json` `kind: mcp`); the last server is deleted with the same two-click trashcan and `servers.json` ends empty.
- **Errors:** 0 page/script console errors (`window.__qaErrors`), 0 CDP exceptions. The browser log holds 6 error entries and the network log holds 6 responses with status 400 or 409, all from `/api/skills/upload`: 2 deliberate 400 bad-file uploads (one per viewport) and 4 deliberate 409 duplicate-upload asks (two per viewport). No 5xx answer.

Screenshots: 10 files in `logs/qa/pass142r/` (uploaded, armed, after delete for skills and MCP at both viewports). After the final walk, two fresh PNGs were viewed by eye (`142r-1366x768-skill-trash-armed.png`, `142r-1366x768-mcp-after-delete.png`): the armed trashcan is red, the note asks for the second click, and the MCP after-delete note shows `Deleted tool server. A backup was saved first.` with the backup path. Earlier in the pass the MCP armed shot and a 390x844 uploaded shot were also viewed: the layout had no sideways scroll. Full walk data: `logs/142r-browser.json`.

Owner data: after the walk, `website/data` was replaced from `backups/slot1/2026-12-29/website/data`; `diff -rq website/data backups/slot1/2026-12-29/website/data` reported no difference. The live API then showed 6 built-in skills and 0 tool servers. No test skill remains and no pre-delete backup from the walk remains.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/pass142r_test.py` (new) | PASS 35/35 (exit 0) |
| `scripts/website_settings_v2_test.py` | PASS 48/48 (exit 0) |
| `scripts/website_theme_test.py` | PASS 39/39 (exit 0) |
| `scripts/website_theme_v2_test.py` | PASS 44/44 (exit 0) |
| `scripts/pass142e_test.py` | PASS 24/24 (exit 0) |
| `scripts/pass142f_test.py` | PASS 19/19 (exit 0) |
| `scripts/pass142g_test.py` | PASS 31/31 (exit 0) |
| `scripts/pass142h_test.py` | PASS 30/30 (exit 0) |
| `scripts/website_attachments_test.py` | PASS 27/27 (exit 0) |
| `scripts/pass142o_safety_polish_test.py` | PASS 9/9 (exit 0) |
| `scripts/pass142q_test.py` | PASS 7/7 (exit 0) |
| `scripts/banned_names_scan_test.py` | PASS 1/1 (exit 0) |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 (exit 0) |
| `scripts/notices_test.py` | PASS 16/16 (exit 0) |
| `scripts/phase2_vault_check.py` | PASS (exit 0; 0 unresolved wikilinks, 0 missing log refs, 0 line-ref misses) |
| `scripts/launcher_check.py` | PASS 35/35 (exit 0) |
| `scripts/website_skills_test.py` (extra) | PASS 22/22 (exit 0) |
| `scripts/website_mcp_test.py` (extra) | PASS 27/27 (exit 0) |
| `scripts/walkthrough_fixes_test.py` (extra) | PASS 18/18 (exit 0) |
| `scripts/pass138c_test.py` (extra) | PASS 57/57 (exit 0) |

## Other checks

- `node --check website/app.js`: exit 0.
- `python -B -m py_compile` on `scripts/skills_store.py`, `scripts/website_service.py`, `scripts/pass142r_test.py`, `scripts/qa_142r_browser.py`: exit 0.
- All six stack services answered on the fresh start; the website serves static files from disk, so no restart was needed after the browser walk.
- Owner data under `website/data` is byte-identical to the pre-pass backup `backups/slot1/2026-12-29/website/data` after the walk.
- Line refs in older reports and the vault Phase 9 Log that pointed into `scripts/website_service.py` were re-pointed for the lines added by this pass.
- `phase2_vault_check.py` details: 67 vault notes, 634 public files scanned, 1880 log refs checked with 0 missing, 2083 report line refs checked with 0 misses, 6424 past-end refs checked with 0 misses, 191 backup paths checked with 0 missing, 63 docs checked for test counts with 0 issues, readme shape 80 lines / 6 sections / order OK, 0 forbidden personal-name hits, 0 drive-letter hits, 0 control-character hits.

## Review and Doc Auditor

- Review sub-agent (run before Doc Auditor): SPEC 7/10, DESIGN 6/10, CORRECTNESS 7/10, QUALITY 6/10. It found two real upload edge holes: reserved Windows device names (`CON`, `NUL`...) passed checks and returned HTTP 500, and the page read and base64-encoded an oversized file before the server refused it. It also found that the live reset paths bypassed `trashNextState`, a stale note when switching kinds by keyboard, and duplicated base64 code. All were fixed: reserved names now answer 400 with a plain sentence (and a new headless check covers it, giving 35/35), the page refuses a file over 64 KB by size before reading it and shares one `fileToBase64` helper, and all reset paths now go through `trashApply` -> `trashNextState` and clear the old note.
- Doc Auditor (run after the Review fixes): SPEC 8/10, DESIGN 5/10, CORRECTNESS 7/10, QUALITY 6/10. It found wording issues and one real edge: after arming a custom skill trashcan, clicking a disabled built-in trashcan might not reset because disabled buttons fire no click event. The edge was probed and confirmed: the reset now also listens for capture-phase `pointerdown` at `website/app.js:13682`, and the live browser walk has a new check for it (54/54 now). Docs fixed: the vault `HTTP 409` wording now says it is only for an existing own skill while a built-in clash answers 400; `UTF-8`, `HTTP 409`, `HTTP 400` and `file picker` now have plain glosses where they first appear; the mid-ask limit is marked as reasoned from the server flow, not walked; the fresh final-run screenshots were viewed again. Left unfixed on purpose: the new UI code stays in `website/app.js` (design score 5/10, follow-up refactor), the 64 KB limit is written in both the page script and the skill store, and a few upload error sentences repeat in the store.

## Limits and what was not tested

- No model was loaded, no GPU work ran and no chat message reached a model.
- The browser walk used a headless browser over the loopback debug port with real mouse clicks and real key presses. The `Upload skill` button was clicked with a real mouse click and a spy confirmed it called `click()` on the hidden file input, but the native operating-system file picker dialog itself was not shown or operated in the headless run (no file-chooser event arrived): the chosen `.md` file was set on the hidden `<input type="file">` through the browser debug protocol, which fired the real change handler and the real upload request. A person choosing a file by hand in the desktop file dialog was not exercised. The new browser-side 64 KB size pre-check is covered by the script contract check and the server-side limit is tested at 65 KB, but a real oversized file was not picked in the live browser walk.
- The hover tooltip itself is not drawn in the screenshots. The hover text was read from the button `title` attribute in the live page, and the note beside the list that asks for the second click was seen in the screenshot. A real mouse hover over the red button to see the browser tooltip was not captured.
- Built-in skill trashcans are disabled by design and were checked as disabled, not first-clicked; deleting a built-in is refused by the server and covered by the headless test only.
- The MCP servers added during the walk used placeholder commands (`python` with `fake_one.py` / `fake_two.py`) and were never connected or tested; `Test connection` was not clicked.
- The walk covered 1366x768 and 390x844, not 1920x1080 or 1101-1365 widths.
- Reserved device-name uploads (`CON.md`, `nul.md`, `COM1.md`, `plain-aux.md`) were checked by the in-process headless test only, not in the live browser walk.
- The upload size limit is tested at 65 KB (refused) and normal files (accepted); a file of exactly 64 KB cannot pass the 12,000-character instructions limit anyway and was not tested as a valid skill.
- An overwrite confirm asks in the page; closing the page mid-ask leaves the existing skill unchanged. This is reasoned from the server flow (no write happens before the confirm request) and was not exercised in the browser walk.
- The pre-delete backup keeps every skill file or every tool server record, not chat history, usage, themes or other data folders; those other folders are not touched by the delete.
- The new UI logic stays in `website/app.js` beside the existing skills and MCP code instead of a new `skills.js` file; the review and the Doc Auditor both noted this as a design trade-off, not a bug. Splitting the skills and MCP code out is left for a follow-up refactor.
- The 64 KB upload limit is written twice (the page script and the skill store) and a few upload error sentences repeat in the store; the Doc Auditor noted these as quality follow-ups, not bugs.
- The 390x844 screenshots and the 1366x768 MCP armed screenshot viewed during the pass came from an earlier QA run before the disabled-trashcan check was added; only the fresh final-run skill-armed and MCP-after-delete PNGs were viewed again after the last walk.
- The "switching kinds clears the old note" path is covered by the `trashApply` code and the live walk only arms one box per action; switching from a skill trashcan directly to a server trashcan in one click was not separately walked in the live browser.
- No push was done.
