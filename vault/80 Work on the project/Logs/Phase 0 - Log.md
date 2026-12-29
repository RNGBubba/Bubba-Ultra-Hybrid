# Phase 0 - Log

Plain words: [[Words List]].

Date: 2026-12-18. Phase: 0 (workspace and vault start). Status: done.

This note records the work, the tests and the results. Per [[Vault Rules - HARD]], real results are written down, not guesses.

> Update 2026-12-18 (vault organization pass): the plan was revised to draft 4. The old restore phase is removed and the phases are renumbered 0–10 (current Phase 1 = build engine, download models, start server). The build is neutral: folders come from `config/paths.json` and may be on any local folder or drive; the owner runs his copy on the project drive. This note keeps the Phase 0 record as written; see [[Vault Organization Log - 2026-12-18]] and [[Fresh Project - Stack]].

## Owner decision (2026-12-18)

Quote from mrbubba: "dont worry about anything in the old one, We are making a completely new".

What this means:
- The rebuild is completely new. The old project is not used.
- Phase 1 (restore and review old parts from the old archive) is dropped.
- The old project archive is not part of this build and is not used.
- No old inventory. No vault merge from old notes.
- No old project folder exists. Nothing was extracted.

## What I did

1. Confirmed `<project folder>\GamePlan\` exists. It has 8 Markdown files (README, 00, 01, 02, three audits, one research note) plus an `.obsidian` folder. I did not edit it.
2. Checked `<project folder>\GamePlan\README.md` line count: **67 lines**. The plan requires 50–70 lines. Pass.
3. Wrote `backups\README.md` in the backups folder from `config/paths.json` (the project backup tool).
4. Created the new vault `<project folder>\vault\` with these notes: [[Start Here]], [[Index]], [[Vault Rules - HARD]], [[Fresh Project - Stack]], [[Phase 0 - Log]].
5. The plan folder was read only and not edited; research baseline folders were not changed.

## What was skipped (owner decision)

| Step from the old plan | Status | Reason |
| --- | --- | --- |
| Phase 1: baseline of research reports and old vault | Skipped | Phase 1 dropped by owner; the rebuild is new. |
| Record old archive size and hash; copy it to backups | Skipped | New build only; the old archive is not used. No copy made. |
| Test the archive, list contents, extract to an old-project folder | Skipped | Owner said the old project is not used. |
| Old-part inventory (memory, J-Space, graph, website, engine, vault, server) | Skipped | No extraction and no old files read. |
| Back up current vault; merge old vault into the vault folder | Skipped | No old notes without extracting; Phase 1 dropped. |

## Tests and results

| Test | Result | Proof |
| --- | --- | --- |
| GamePlan folder exists | Pass | `<project folder>\GamePlan\` has 8 Markdown files |
| GamePlan README is 50–70 lines | Pass | `wc -l` = 67 |
| Backups folder exists with the backup rule | Pass | `<project folder>\backups\README.md` |
| Vault has start note, index note, HARD rule note and fresh project note | Pass | Files in `<project folder>\vault\` |
| WikiLinks point to existing notes | Pass | Link check run on 2026-12-18 (see below) |
| Owner-name rule: no other personal name for the owner in new notes | Pass | Text search found 0 matches on 2026-12-18 |
| No old-project folder is created | Pass (skipped by rule) | Folder does not exist |
| Old project is not used | Pass | No old file was read or copied in this pass |
| Files stay in the project folders | Pass | All new files are under the root from `config/paths.json` |

Link check (2026-12-18): 25 WikiLinks across the 5 vault notes. All 25 point to existing notes. 0 missing.

## Leftover from earlier stopped turns

Before the owner sent the new decision, one command was stopped. It had made empty folders and two empty files. They are left in place and not deleted:
- `<project folder>\backups\main\` (empty)
- `<project folder>\backups\slot1\` (empty)
- `<project folder>\backups\slot2\` (empty)
- `<project folder>\backups\slot3\` (empty)
- `<project folder>\backups\slot4\` (empty)
- `<project folder>\backups\slot5\` (empty)
- `<project folder>\vault\` (was an empty folder)
- `<project folder>\tmp\rar-list-err.txt` (0 bytes)
- `<project folder>\tmp\rar-list-slt.txt` (0 bytes)
- No old-project folder was created.

`<project folder>\tmp\` is not part of the backup or vault. The owner can say if it should be removed.

## What was not tested

Phase 0 needs no GPU, no model and no download. No model was loaded, no GPU was used and nothing was downloaded.

## Next step (at the time of Phase 0)

Phase 2 was not started at the time of this log. Before it started, two things needed a decision:
1. (Resolved in draft 4, 2026-12-18.) The old plan's Phase 2 said "old server and engine restored". The owner decided to build new and not use the old project. The plan was later revised to draft 4 and now says "Build engine, download models, start server" in Phase 1.
2. Check free disk space before any download (Phase 2 step).

**Update 2026-12-18:** Phases 1 and 2 are now done. Phase 2 loaded Bubba 4B on CUDA, ran the functional tests and bug pre-flight, and wrote the first benchmark rows. See [[Phase 1 - Log]] and [[Phase 2 - Log]].

See [[Fresh Project - Stack]] for the stack and [[Index]] for all notes.
