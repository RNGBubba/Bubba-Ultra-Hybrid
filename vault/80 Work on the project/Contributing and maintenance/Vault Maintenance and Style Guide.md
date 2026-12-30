# Vault Maintenance and Style Guide

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `80 Work on the project\Contributing and maintenance\`.

This guide explains how to keep the Obsidian teaching vault in good order. The HARD rules are quoted in [[Vault Rules - HARD]]. This note turns them into a working procedure. A **WikiLink** is an Obsidian link written `[[Note name]]`. A **hub** is a short note that maps a folder and links to its child notes. A **split** keeps the old note as a hub and moves detail into new notes. Plain meanings are in [[Words List]] and the four domain glossaries.

## Folder rules

- The vault root holds only [[Start Here]] and [[Index]]. Every other note sits in one of the 11 numbered top folders by project part (`00` to `90`).
- The expansion plan `GamePlan\Audit-massive-vault-plan-2026-12-29.md` names the target tree with 20 sub-folders across the numbered folders. Create a sub-folder when a folder would hold more than about 12 notes.
- A note lives in the folder of the project part it teaches. History logs stay in `80 Work on the project\Logs\`, phase records stay in `Phases\`, choices stay in `Decisions\`.
- Move a note with `git mv` so its history follows it. WikiLinks use the basename, so a move between folders keeps links working. Check any `[[Note#Heading]]` link by hand.

## How a new note is made

1. Check the plan and the vault tree so the note is not written twice.
2. Pick the folder and the exact title from the plan. Do not rename an existing note basename.
3. Write the note in the house shape: `# Title`, a status line with date, level and reading path, a folder line, the lesson, then a `## Links` section.
4. Define every technical term at first use in plain words and link it to the right domain glossary.
5. Add at least one worked example, plus a small flow diagram where a process has steps.
6. Link to at least two notes that already exist, and link to the folder hub. Then add the back link from the hub, the note's row in [[Index]] and a place in at least one reading path.
7. Add any new term to the right domain glossary and link the term from the note.
8. Run `python -B scripts\backup.py --label "pre-<change>"` before edits if the change is large, then run the vault check and the doc checks after.

## Glossary entry points

Term lookup starts with the four domain glossaries, not the long table in the hub:

| Domain | Entry point |
| --- | --- |
| Models, engine, training targets and export | [[Words - Models and Engine]] |
| Website, chat, coding, API and data files | [[Words - Website, Chat and Coding]] |
| Memory, J-Space and graph | [[Words - Memory, J-Space and Graph]] |
| Training, benchmarks, safety and release | [[Words - Training, Benchmarks, Safety and Release]] |

[[Words List]] keeps the older master table and points to these four pages. Add a new term to the page that owns its domain, with a short plain meaning and a link to the lesson that uses it.

## Style rules

- Write for a reader with zero knowledge. Define every term the first time the note uses it.
- Use plain English in the ASD-STE100 style: short sentences, active voice, one idea per sentence.
- Do not use an em dash or an en dash as punctuation. Use a comma, a colon or a hyphen.
- Show a worked example. Show a small diagram for a flow, a state machine or a data path.
- No "like X" product comparisons. Never write a banned product name. The list is enforced by `scripts\banned_names_scan_test.py` and includes assistant, editor and search product names.
- Only `Mr Bubba` or `MrBubba` may appear as the person. No real first name, no machine name.
- No drive letters in teaching text. Write `<project folder>`, `<data folder>` or a port number. Path examples inside code use forward slashes and placeholders.
- No GPU-unlock work. Do not write steps, scripts or notes for unlocking, overclocking or bypassing GPU limits.
- Never invent a fact, a count, a route, a flag or a benchmark number. Code and config are the authority. If a note and the code disagree, fix the note and say so in the pass log.

## Summary notes and exact lines

Four notes carry lines the checks read: [[Start Here]], [[Index]], [[Decision - Paths and Setup]] and [[Phase 9 - Log]]. They must keep the current fix-pass wording (`fix passes 1 to 19` and `section 42`) and the Phase 9 reading-path item. Do not invent a newer pass count than the logs prove. When you move or rewrite one of these notes, keep the checked lines and run the vault check.

## Hubs, splits and history

- A hub keeps the old basename. It holds a short map and a link to every child. The children link back.
- A split must not lose content. Move terms to the right glossary and keep the older table as history.
- Keep dated pass sections in logs. Move later sections to [[QoL and Release Log]] and leave a pointer in the old log. Do not edit old historical sections to match today.
- Dated failures stay. Never delete a failed run or rewrite a `.fail` record into a pass.

## Checks and baseline

The vault check is `scripts\phase2_vault_check.py`. It checks links, control characters, log references, names, drive-letter rules, the drift floors, the README shape, the summary statements and line references. Doc truth is `scripts\doc_truth_checks.py`. Details are in [[Vault Check and Doc Truth]] and [[Test Suites and How to Run Them]].

An intended shrink in the vault uses the documented reset once:

```
python -B scripts/phase2_vault_check.py --reset-baseline "short reason"
```

That run skips the 10% drop check only, still enforces the floors, records the reset in the check JSON and appends one line to the reset log. A failed run never moves the baseline.

## Where a note belongs

```
Is it a raw log or dated pass record? --> 80 Work on the project\Logs\
Is it a choice with a reason?         --> 80 Work on the project\Decisions\
Is it a phase story?                  --> 80 Work on the project\Phases\
Is it a release or publishing step?   --> 80 Work on the project\Releases and publishing\
Is it about how we work on the repo?  --> 80 Work on the project\Contributing and maintenance\
Is it a word meaning?                 --> 90 Reference\Terms\ (right domain glossary)
Is it a rule, licence, privacy, or security model? --> 90 Reference\Rules and licences\
Is it a config, script, API, file or data reference? --> 90 Reference\Technical reference\
Is it a feature lesson?               --> the numbered folder and sub-folder of that part
```

## Links

- Hub: [[Vault Rules - HARD]]
- Related: [[Vault Check and Doc Truth]], [[How a Pass Works]], [[Feature Change Walkthrough]], [[Test Suites and How to Run Them]], [[Index]], [[Start Here]], [[Words List]], [[Words - Models and Engine]], [[Words - Website, Chat and Coding]], [[Words - Memory, J-Space and Graph]], [[Words - Training, Benchmarks, Safety and Release]]
