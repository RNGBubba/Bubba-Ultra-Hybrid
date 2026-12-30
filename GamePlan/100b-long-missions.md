# Pass 100b: long missions in the Coding tab

Date: 2026-12-27. Status: done. Commit locally, nothing pushed. The live stack on ports 8080, 8084, 8087, 8088 and 8089 was not stopped, restarted or touched. No model was loaded, no GPU test ran, and the full benchmark and offline smoke scripts stay deferred. No files were written outside the project folders; all test and QA files lived under `tmp\` and were removed after the run.

## What the owner asked for

1. **Job store:** one record per mission under `website\data\coding\missions\<project id>\` plus one append-only event log per mission. Fields: id, project id, goal, plan (steps with state), current step, status (`queued`, `planning`, `running`, `paused`, `waiting_user`, `verifying`, `done`, `failed`, `cancelled`), created and updated times, model, thinking tier, approval mode, cost counters (rounds used, wall time, actions applied) and a resume prompt. One mission at a time per project, and one mission at a time on the machine through the shared GPU/service lock, so a second mission waits as queued.
2. **Worker:** a server-side thread runs each mission step by step through the same coding chat loop and the same file tools (`WebsiteService.coding_chat` and `CodingWorkspace.run_file_tool`); no tool logic is copied. Every step appends to the event log, and a checkpoint file is written after a passing step check, and in ask mode when the mission waits at `waiting_user`, with the plan, progress and last good state. A failed check never overwrites the last good state.
3. **Pause, stop, resume, restart:** pause lands at the end of the current step, never mid-write. Stop cancels and keeps completed work. Resume continues from the last checkpoint. On service start, any active mission becomes `paused` with a plain note in its log.
4. **Budgets and honesty:** soft cap 30 steps, then up to 15 more with a note (the mission stops at 45 steps with a budget line when the extra steps are used); hard cap 60 steps checked first; 10 minutes per model call; 4 hours per mission checked before every step and model round. A mission is marked done only when a check step passes, never because the model says it is done; the log shows "claimed done" and "verified done" as two separate lines.
5. **Approval and thinking:** the mission uses the chat approval mode from pass 100a. In ask mode every file action lands in the Change log as pending and the mission moves to `waiting_user` until each change is kept or rejected, then carries on. In ask_once it asks once per kind in the mission chat. In auto it runs. The thinking tier sets rounds and tokens per step; Bubba keeps its review pass.
6. **Page:** the Mission panel sits in the Coding tab chat column with a goal box, **Start**, a live step list with state, rounds and wall time, **Pause**, **Stop**, **Resume** and **Clear finished**. It polls `GET /api/coding/mission/state` every 2 seconds and never starts work itself. New routes: `POST /api/coding/mission/start`, `GET /api/coding/mission/state`, `POST /api/coding/mission/pause|stop|resume|clear`. A page reload shows the true state.
7. **Checks:** new `scripts\coding_mission_test.py`; `scripts\coding_chat_test.py` and `scripts\coding_workspace_test.py` stay green with their new counts.
8. **Docs:** this report, the Missions section in the Coding Workspace vault note, new Words List rows and `GamePlan\README.md` still 80 lines. Headless Chromium screenshots at 1920x1080 and 1366x768 of a mission mid-run with a pending change were taken and viewed.

## Backup

`python -B scripts/backup.py --label pass100b` passed first: `logs\pass100b-backup.txt`, slot1, 289 files copied, backup size 16,799,164 bytes, total backup size 240,670,382 bytes against the 429,496,729,600-byte cap. Nothing was written outside the project folders.

## Job store and files

- New module `scripts\coding_mission.py` (`CodingMissionService`). Files per mission under `website\data\coding\missions\<project id>\`: `<mission id>.json` (record), `<mission id>.events.jsonl` (append-only event log, one JSON object per line with time, type and plain text) and `<mission id>.checkpoint.json` (plan, current step, steps used, counters, pending changes, resume prompt, last good state). The missions folder is never served; `/data/...` stays 404.
- `_recover_on_start` on service start scans all mission records: any mission in `queued`, `planning`, `running`, `waiting_user` or `verifying` becomes `paused`, its flags are cleared, and its log gets one plain restart line. Finished missions stay as they are.
- One active mission per project: `start` refuses a second active mission for the same project with a plain sentence (status family `queued`, `planning`, `running`, `paused`, `waiting_user`, `verifying`). Finished missions stay until **Clear finished** removes their record, log and checkpoint files.
- Shared machine lock: `BenchmarkService.acquire_service_lock` and `release_service_lock` use the existing `_active_gpu` set and the fine-tune busy check. A mission worker holds the lock for its whole run (from planning to done, stop or pause); while the lock is busy the second mission stays `queued` and retries. A coding mission also makes benchmark runs and fine-tune start and export see the GPU as busy (fine-tune start and export take the same lock and answer 409 with a plain sentence when it is busy).
- `clear` removes only finished missions (`done`, `failed`, `cancelled`) and leaves active ones.

## Worker and steps

- The worker thread (`_worker`) waits for the machine lock as `queued`, then plans (`planning`): one read-only coding chat call asks for a JSON list of 3 to 8 step titles (only the five read tools are offered and any other tool call is refused); the last step is always the check step. A bad reply falls back to one work step plus "Check the goal is complete".
- Work steps run through `WebsiteService.coding_chat` with `acceptance`, `thinking`, `model`, the mission chat id and the step prompt, which carries the goal and the resume prompt. The coding chat loop and file tools are shared; nothing is copied.
- Each work step then runs a read-only check call (same loop; only the five read tools `list_files`, `read_file`, `file_info`, `search_in_file`, `search_files` are offered, the server refuses any other tool call with a plain sentence, and read-only calls attach no memory or graph tools, so no file can change). The check passes only when the reply has the line `CHECK: PASS`.
- The final check step is its own step (`kind: "check"`), runs when the status is `verifying`, and is the only path to `done`. A passing check writes the checkpoint and advances the step; a failed check marks the step failed and the mission `failed` (resumable) and keeps the last good state in the checkpoint.
- Honesty lines: when a work reply matches done words (`done`, `complete`, `completed`, `finished`, `all set`), the log appends a `claimed_done` event with the text `claimed done: ...`; only a passing check step appends `verified_done` with the text `verified done: ...` followed by the `done` event that says done was set by the passing check, not by a model claim.
- Cost counters: `rounds_used` adds each reply's model rounds plus one when the self check or review pass ran; `wall_time_s` adds real step time (planning, model calls, checks); `actions_applied` adds applied changes and kept pending changes. `resume_prompt` is rebuilt after every passing step and before waiting for the user.
- Timeouts: `coding_chat` takes `timeout_override`; the mission passes `min(missionCallTimeoutS, time left in the mission budget)`, so each model call is capped at 10 minutes by default and the 4-hour wall-time budget stops the mission with a budget line.

## Pause, stop, resume, restart

- Pause and stop only set flags in the record (with a log line saying they land at the end of the current step, never mid-write). The worker checks the flags at each step boundary and while waiting for user changes; it never interrupts a file write or a running model call.
- Pause sets `paused` and exits the worker thread (releasing the machine lock); the checkpoint stays. Stop sets `cancelled`, keeps completed steps, checkpoints and kept files, and exits. Stop and pause on a mission without a live thread (for example one paused by a restart) apply at once.
- Resume accepts `paused` or `failed`, loads the checkpoint (plan, current step, steps used, counters, pending changes, resume prompt, last good state), sets `queued`, logs `Resumed from the last checkpoint at step N`, and starts a new worker thread. If no checkpoint exists it continues from the record's plan.
- A mission paused or restarted while in `waiting_user` keeps the waiting step; on resume the worker re-enters the pending-change wait instead of re-running the model, and carries on once every change is kept or undone.

## Approval and thinking

- Ask mode: the work step records pending changes (`applied: false`). The mission stores their change ids, sets `waiting_user`, writes a progress checkpoint, and logs a plain waiting line. It polls the change log until every pending change is kept or undone, logs `Change review finished: N kept, M rejected`, adds kept changes to `actions_applied` and carries on to the step check. A rejected change changes no file and the check test still decides whether the step passes.
- Ask_once: the coding chat's approval rule runs against the mission chat id (`mission-<mission id>`), so the first action of each kind asks and the mission waits only when a change is still not applied; later actions of that kind apply and the mission carries on without waiting.
- Auto: all actions apply and no waiting happens.
- Thinking: the record stores the tier from `config\coding.json`; every work and check call passes it to `coding_chat`, so rounds, max tokens and history follow that tier, and Bubba still runs its review pass (it falls back to Ultra on a non-stack endpoint and says so on the reply meta line, unchanged from pass 100a). The planning call uses the Low tier read-only so planning stays cheap.

## Budgets

All numbers live in `config\coding.json` and are read in `scripts\coding_workspace.py`: `missionSoftCapSteps` 30, `missionExtraSteps` 15, `missionHardCapSteps` 60, `missionCallTimeoutS` 600 (10 minutes per model call), `missionMaxSeconds` 14400 (4 hours per mission), `missionPollS` 0.25. At 30 steps the log gets one soft-cap note that 15 more steps are allowed; the mission stops at 45 steps with a budget line when the extra steps are used, and at 60 steps with `failed` and a hard-cap line (the hard cap is a ceiling; the plan cap is 40 steps). The 4-hour wall-time budget is checked before every step and every model round.

## Routes

- `GET /api/coding/mission/state?id=<project id>` returns the newest mission record with its plan, counters, pending change ids, last 60 events, finished mission count and the queue note.
- `POST /api/coding/mission/start` takes `project_id`, `goal` (max 8000 chars), `model` (`auto` or a chat model id), `acceptance` (`ask`, `ask_once`, `auto`) and `thinking` (`low`, `medium`, `high`, `ultra`, `bubba`); bad values are refused with HTTP 400 and the allowed list in plain words.
- `POST /api/coding/mission/pause|stop|resume|clear` take `project_id` and optional `mission_id` (newest mission when omitted); clear takes only `project_id`.
- The routes are listed in `/docs`, keep the same loopback Host/Origin/JSON guards, and are in `scripts\website_service.py` only (no new tool logic).

## Page

- In the Coding tab, inside the chat column above the messages: the **Mission** panel with a status badge (`No mission`, `Queued`, `Planning`, `Running`, `Paused`, `Waiting for you`, `Verifying`, `Done`, `Failed`, `Cancelled`), the goal box, **Start**, **Pause**, **Stop**, **Resume**, **Clear finished**, a meta line (step, rounds, wall time, actions, approval mode, thinking tier), the live step list (each step: number, title, state, rounds and wall time in seconds with 2 decimals) and a last-log-line note. The panel uses `textContent` only, no inline handlers, no innerHTML of model text.
- Start sends the chat column's Model, Approval and Thinking values with the goal. The panel never starts work by itself; it polls `GET /api/coding/mission/state` every 2000 ms while the Coding tab is visible and reloads the Change log and tree when the pending change set or status changes, so a page reload shows the true state and a waiting mission shows its pending change in the Change log with Keep / Undo.

## Checks run

- `scripts\coding_mission_test.py`: **33/33 PASS** (`logs\pass100b-coding-mission-test.txt` and `.json`). Uses a temp site port, temp data folder and a fake model server on another temp port (no real model, no GPU). Checks: config budgets, page and script markers, CSP and no inline handlers/scripts, docs routes, missions folder not served; start to done with a stub model (3 steps, files written, counters, resume prompt); claimed done and verified done as two separate log lines; checkpoint written after a passing step with plan, progress and last good state; event log append-only; done only after verified (model claims done, check fails, mission failed, no verified line, no checkpoint); pause at the step boundary (status stays running until the step ends, next step not started, 1 step used) and resume from the checkpoint (step 1 not repeated, step 2 continues, done); stop cancels and keeps completed work; clear finished removes the record and a stop on a missing mission is refused; one mission per project refused with 400; second project mission waits as `queued` on the machine lock and runs after the first stops; ask mode waits on one pending change with the file not on disk and carries on after Keep (resolved line, verified done, file written); thinking tier sets step rounds and tokens; Bubba keeps its review pass in mission steps; hard cap stops at 3 steps with the soft-cap note; soft cap allows more steps with a note; time budget stops the mission; service start turns a running mission into paused with a plain note.
- `scripts\coding_chat_test.py`: **103/103 PASS** (`logs\pass100b-coding-chat-test.txt` and `.json`); the 100 pass 100a checks plus 3 new mission panel, mission script and mission docs route checks.
- `scripts\coding_workspace_test.py`: **119/119 PASS** (`logs\pass100b-coding-workspace-test.txt` and `.json`); the 118 pass 100a checks plus 1 mission config and read-only tool list check (the 40 MB read/write, real 25,000-file tree, 5,000 matches, paged reads, binary and free-space refusals still pass).
- `py_compile` on `scripts\coding_mission.py`, `scripts\coding_workspace.py`, `scripts\website_service.py`, `scripts\benchmark_service.py`, `scripts\coding_mission_test.py`: exit 0. `node --check website\app.js`: exit 0. `config\coding.json` parses.
- Logs: `logs\pass100b-backup.txt`, `logs\pass100b-coding-mission-test.txt/.json`, `logs\pass100b-coding-chat-test.txt/.json`, `logs\pass100b-coding-workspace-test.txt/.json`.
- Deferred, as asked: full `scripts\finetune_bench_test.py`, `scripts\phase8_smoke.py`, and real model calls through a mission or the coding chat.

## Browser QA

Headless Chromium (`chrome-headless-shell` build 1255) on a temporary site copy with a temporary data folder and a fake model server on a temporary port (the live stack was not called). The page opened the Coding tab, created a project, set approval mode `ask` and thinking `Low`, typed the goal `Write hello.txt and check it` and pressed **Start**. The fake model planned two steps, called `write_file` on `hello.txt` and the mission moved to `waiting_user` with one pending change. The driver then switched the left pane to the Change log and set the page title to `QA-OK status=waiting_user pending=1 steps=2 goal=Write hello.txt and check it`. Screenshots `logs\qa\pass100b-1920x1080.png` and `logs\qa\pass100b-1366x768.png` were taken and viewed.

Both show the Mission panel (`Waiting for you`), the goal box, Start/Pause/Stop/Resume/Clear finished with honest disabled states, the meta line (`Step 1 of 2 · rounds 3 · wall … s · actions 0 · approval ask · thinking low`), two steps with states, rounds and wall time, the note `Waiting for you: 1 change(s) in the Change log need Keep or Undo before step 2 can carry on.`, and the Change log pane with `hello.txt`, `write_file`, `pending approval`, `+1 -0`, Keep and Undo. Both layouts fit with no overflow or overlap. Fault found in the first screenshots and fixed: the step wall time printed a raw long float; the public step now rounds to 2 decimals and the page formats with `toFixed(2)`. The waiting log line was also made plain (`Waiting for you: ...` with type `waiting_user`). Not clicked in the browser: Pause, Stop, Resume, Clear finished, Keep/Undo from the mission page (all covered by the API tests).

## Files changed

- New `scripts\coding_mission.py` (job store, worker, pause/stop/resume/clear, restart recovery, budgets, check logic, plan parsing).
- New `scripts\coding_mission_test.py` (33 checks).
- `scripts\coding_workspace.py`: mission budget defaults and constants, `READ_ONLY_FILE_TOOLS`.
- `scripts\benchmark_service.py`: `acquire_service_lock` and `release_service_lock` (shared GPU/service lock).
- `scripts\website_service.py`: mission service wiring, `coding_chat` `timeout_override` and `read_only` file tool filter, six mission routes, `/docs` entries, mission shutdown.
- `config\coding.json`: six mission budget keys and comment note.
- `website\index.html`, `website\styles.css`, `website\app.js`: Mission panel, styles, poll and controls.
- `scripts\coding_chat_test.py`: 3 new checks and pass 100b log names. `scripts\coding_workspace_test.py`: 1 new check and pass 100b log names.
- `vault\60 Website\Coding Workspace.md` (Missions section and updated files/tests), `vault\90 Reference\Terms\Words List.md` (new mission words), `GamePlan\README.md` (last loop-log row updated, still 80 lines), this report.
- QA screenshots `logs\qa\pass100b-1920x1080.png` and `logs\qa\pass100b-1366x768.png`.

## What the owner must do

- Restart the website service (port 8089) when convenient so the live site picks up the new page, API and mission store. Until then the live site keeps the pass 100a page.
- Try a mission by hand in the Coding tab: pick approval `ask`, type a small goal, press Start, keep or undo the pending change in the Change log and check that the mission carries on; then try Pause, Resume, Stop and Clear finished, and reload the page mid-run to see the true state.
- When convenient, stop the stack and run the two deferred scripts (`scripts\finetune_bench_test.py` and `scripts\phase8_smoke.py`).
