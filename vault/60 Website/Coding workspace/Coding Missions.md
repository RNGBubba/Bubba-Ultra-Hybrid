# Coding Missions

Part: Website. Folder: `60 Website\Coding workspace\`. Written for vault batch 1 (2026-12-29; corrected after the Review pass against `scripts\coding_mission.py`, `scripts\website_service.py` and `config\coding.json`). No model was loaded for this note.

A **mission** is a long coding job in **02 Coding** that runs step by step without you sending every message. The mission engine plans the steps, works through them, and calls a check step before it calls the job done. This note explains the mission states, the files on disk, the budgets, the CHECK reply rule and the routes. Read [[Coding Chat and Change Log]] for single chat turns and [[Coding Tools, Paged Reads and API]] for the file tools a mission may use.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Mission | One long coding job for one project, with a goal, a plan, steps, events and a checkpoint. |
| Mission id | The id that names the mission files for one run. |
| Status | One of the fixed state names: `queued`, `planning`, `running`, `paused`, `waiting_user`, `verifying`, `done`, `failed`, `cancelled`. |
| Step | One planned unit of work: call the model, or run the final check step. |
| Check step | The last verification step. It is a read-only model call: the model is told not to change any files and must reply with the exact line `CHECK: PASS`. No shell or test command is run by the workspace for it. |
| Claimed done | The model's own sentence that the work is done, without the check line. |
| Verified done | A mission that reached `done` because the check reply held `CHECK: PASS`. Only this counts as done. |
| Checkpoint | A small file that records the mission's place so a pause or restart can resume safely. |
| Event log | An append-only JSONL file of what the mission did, step by step. |
| Pending change | A file change waiting in the Change log for Keep or Undo; a mission waits while any exist. |

## The status machine

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> planning: start
    planning --> running: plan saved
    running --> waiting_user: pending Change log changes need Keep or Undo
    waiting_user --> running: changes resolved
    running --> paused: pause requested (after the current step)
    planning --> paused: pause requested
    queued --> paused: pause requested
    paused --> running: resume from checkpoint
    failed --> paused: resume allowed
    running --> verifying: steps finished
    verifying --> done: reply holds CHECK: PASS
    verifying --> failed: check reply has no CHECK: PASS
    planning --> failed: plan refused
    running --> failed: call timeout or hard cap
    queued --> cancelled: stop requested
    planning --> cancelled: stop requested
    running --> cancelled: stop after the current step
    waiting_user --> cancelled: stop requested
    verifying --> cancelled: stop requested
    paused --> cancelled: stop requested
```

The engine moves through `queued`, `planning`, `running`, `verifying` and `done` by itself. Pause and stop are requests: they take effect at the end of the current step, never in the middle of a file write. A finished mission (`done`, `failed`, `cancelled`) cannot be paused or stopped; pressing those buttons gives a plain "Mission is already …" message. **Resume** works on a `paused` or `failed` mission and carries on from the last checkpoint.

`waiting_user` has one cause only: when a step leaves pending changes in the Change log that need **Keep** or **Undo**, the mission waits for you. The event says "Waiting for you: N change(s) in the Change log need Keep or Undo…". Resolve the changes and the mission goes back to `running`.

## Files on disk

Each project gets its own mission folder under `website\data\coding\missions\<project id>\`:

| File | Purpose |
| --- | --- |
| `<mission id>.json` | The mission record: project, goal, status, plan, step counter, budget timer, last answer. |
| `<mission id>.events.jsonl` | The event log: one JSON object per line for every status change and step. |
| `<mission id>.checkpoint.json` | The checkpoint: the last safe place to resume from. |

The files sit inside the data folder, which the site never serves. If the website service stops while a mission is active (`queued`, `planning`, `running`, `waiting_user` or `verifying`), the next start moves the mission to `paused` with a plain note that nothing is running in the background and that **Resume** carries on from the last checkpoint.

## The CHECK reply rule

A mission is not done just because the model says so. When the plan's steps end, the mission enters `verifying` and calls `_run_check_step` in `scripts\coding_mission.py`. That step sends the model a final read-only request:

- `read_only: True` and `acceptance: "auto"`, with a check prompt that tells the model: "This is a check step for a long coding mission. Do not change any files." The prompt lists the completed step titles and the check step text.
- The model's reply is read by `parse_check_reply`. Only a reply that contains the exact line `CHECK: PASS` (the constant `CHECK_PASS`) counts as passing.
- If the line is missing, `_run_check_step` fails the mission at once: status `failed`, with the plain reason "the check reply had no CHECK: PASS line: …". There is no automatic retry inside verifying; you may press **Resume** on the failed mission, or start a new one.
- If the check call hits the time budget, the mission fails with the budget reason.

This is an honest limit of the design: the check is a **read-only model reply**, not an independent test run. The coding workspace runs no shell commands at all (see [[Coding Tools, Paged Reads and API]]), so a mission cannot run `pytest` or any other program by itself. The prompt asks the model to base its verdict on the work it did; a model can be wrong. The record keeps **claimed done** (what the model wrote) and **verified done** (the check reply held the line) apart, and the page shows the verified state as the mission's state.

## Budgets and guards

All values come from `config\coding.json`:

| Setting | Value | Meaning |
| --- | --- | --- |
| `missionSoftCapSteps` | 30 | At this step count the mission pauses so you can decide whether to continue. |
| `missionExtraSteps` | 15 | Steps added when you resume past the soft cap. |
| `missionHardCapSteps` | 60 | The absolute step limit; the mission fails or stops there. |
| `missionCallTimeoutS` | 600 | One model call may take at most 10 minutes. |
| `missionMaxSeconds` | 14400 | One mission may run at most 4 hours of clock time. |
| `missionPollS` | 0.25 | How often the page checks the mission state. |

File changes follow the coding approval mode: `start()` defaults to `defaultAcceptanceMode` from `config\coding.json` (`ask`), so changes wait in the Change log unless another mode is passed (see [[Coding Chat and Change Log]]). One mission runs per project, and the stack allows one mission at a time on this PC through the shared service lock. The goal text is capped (8000 characters) and the plan is capped (40 steps). A mission cannot start a second copy of itself; a second start is refused with a plain message.

## Routes and page controls

| Route | What it does |
| --- | --- |
| `GET /api/coding/mission/state` | Returns the current mission and its last events. |
| `POST /api/coding/mission/start` | Starts a mission for a project with a goal. |
| `POST /api/coding/mission/pause` | Requests a pause; it takes effect at the end of the current step. |
| `POST /api/coding/mission/resume` | Continues a paused or failed mission (and grants extra steps after the soft cap). |
| `POST /api/coding/mission/stop` | Requests a stop/cancel; it takes effect at the end of the current step. |
| `POST /api/coding/mission/clear` | Deletes every finished mission's record, event log and checkpoint files for the project and clears the panel. |

The mission panel in 02 Coding shows the status, the plan, the step counter, the clock, the last events and the buttons allowed in the current state. A mission's file writes go through the same change log as normal coding chat, so you can inspect, keep or undo them; see [[Coding Chat and Change Log]].

## Worked example

1. You set the goal "Fix the failing `test_add` in `toy-app` and prove the check passes."
2. Start: status `queued` -> `planning`. The plan lists three work steps and a check step whose text asks the model to confirm the failing test now passes and to end with `CHECK: PASS` on success.
3. Step 1 and step 2 run in `running`. If an edit needs approval, the change waits in the Change log, the mission status becomes `waiting_user` with the note "Waiting for you: 1 change(s)…", and it continues after you press **Keep** or **Undo**.
4. The work steps finish and the check step runs. The model gets the read-only check prompt and replies with its verdict and the exact line `CHECK: PASS`. The mission enters `verifying` then `done`. If the reply lacks that line, the mission becomes `failed` at once with the reason shown in the event log; you can press **Resume** after fixing the work. The mission never calls itself done without the line.

## Links

- Parent hub: [[Coding Workspace]]
- Siblings: [[Coding Projects and File Tree]], [[Coding Chat and Change Log]], [[Coding Tools, Paged Reads and API]]
- Related: [[Trainer Website]], [[Chat Loop and Streaming]], [[Token Limits and Resume]], [[Agent Concurrency and Resource Guard]], [[Server and Ports]], [[Index]]
