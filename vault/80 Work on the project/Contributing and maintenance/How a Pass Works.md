# How a Pass Works

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P4.
Folder: `80 Work on the project\Contributing and maintenance\`.

A **pass** is one work session where the project changes, tests or writes something. Every pass leaves three things behind: changed files, a dated report, and vault notes that match the new state. A **backup** is a saved copy made before a change. The HARD rule behind this loop is [[Vault Rules - HARD]], quoted from `VaultTeaching.md`.

## The loop

1. **Read first.** Open the vault notes that own the area you will change, plus the latest report in `GamePlan\` for that area. Check `git status` and `git rev-parse HEAD` so you know the start state.
2. **Back up.** Run `python -B scripts\backup.py --label "short label"`. It prints the slot it chose and ends with `RESULT: PASS`. The backup keeps a main copy plus five rotating slots, and the oldest slot is reused only after the new copy is verified.
3. **Make one focused change.** Change the smallest set of files that finishes the job. Keep code, config, website and docs in the same pass. Do not mix unrelated clean-ups into the change.
4. **Test without the GPU when you can.** Run the light suites that cover the change. A docs-only pass runs only the vault check and the doc checks; it never starts the stack, loads a model or touches the GPU. See [[Test Suites and How to Run Them]].
5. **Update the record.** Add a dated section to [[QoL and Release Log]] for a quality or release pass, or to [[Phase 9 - Log]] for a fix pass. Record what changed, what was tested, the real results and what failed. Keep the failure record rule: a failed run leaves its `.fail` JSON and is never edited into a pass.
6. **Update the vault.** Write or update the teaching note, the hub, [[Index]] and the reading paths. Add new terms to the right domain glossary. Record a choice in the Decisions folder when the pass makes one.
7. **Run the checks.** Run `scripts\phase2_vault_check.py`, `scripts\banned_names_scan_test.py`, `scripts\no_hardcoded_pc_test.py` and `scripts\doc_truth_checks.py`. For a release pass also run `scripts\notices_test.py`. All must pass before the commit.
8. **Report and commit.** Commit on `main` as MrBubba with a subject that names the pass. Do not push unless MrBubba asks. Report the changed files, the test counts and anything not checked.

## Commit and report style

- A work pass subject uses `Pass <number> <short name>`, for example `Pass 142t-readme-top-bar`.
- A vault batch uses `Vault batch <number>: <short summary>`.
- The commit message says why the change was made, not only what changed.
- A report in `GamePlan\` is named `NN-short-name.md` and ends with the files changed, the checks run and the limits. See [[Version and Pass Map]] for the naming map.

## Rules for planning and docs passes

From `GamePlan\README.md` and [[Vault Rules - HARD]]:

- Write in plain English. Short sentences. Explain a term a reader may not know.
- Never invent a number, a test result or code. Use "no estimate" when a source has none and mark estimates as estimates.
- Save a backup before editing a plan file, config file or vault note.
- Re-check every line reference in a report after later code edits.
- Keep `GamePlan\README.md` between 50 and 80 lines with six sections.
- Write only in the plan folder, the vault and the paths the plan names. Do not load models or use the GPU for planning work. No downloads, no training.

## Worked example: a filled checklist for a docs-only vault pass

| Step | Done | Note |
| --- | --- | --- |
| Read the owning notes and plan | yes | Read the plan, the rules note and the live folder tree |
| Backup before edits | yes | `python -B scripts\backup.py --label "pre-vault-example"` ended with `RESULT: PASS` |
| Focused change | yes | Rewrote one note and its hub links |
| Light tests only | yes | No model load, no stack start, no GPU work |
| Log and vault update | yes | Dated log section plus Index and reading path |
| Four checks run | yes | Vault check, banned names, no hard-coded paths, doc truth all pass |
| Commit as MrBubba, no push | yes | One commit on `main` |
| Limits stated | yes | Real GPU runs not done in this pass |

## Pass lifecycle

```
start state (git status, HEAD)
        |
        v
read vault + latest report --> backup (RESULT: PASS)
        |
        v
focused change --> light tests (temp ports, no model, no GPU when possible)
        |
        v
log section + vault notes + decision + Index + glossary
        |
        v
four checks (vault, banned names, hard-coded paths, doc truth)
        |
        v
commit on main as MrBubba (no push) --> report changed files, counts, limits
```

## What a pass must not do

- Do not push, deploy, upload or rewrite published history unless MrBubba asks.
- Do not edit a test or weaken an assertion to make a check pass. Fix the cause and rerun the same check.
- Do not delete old logs or failed runs. Dated history stays.
- Do not put a real first name, a machine name, a banned product name or a drive letter into a public file. Only `Mr Bubba` or `MrBubba` appears as the person.

## Links

- Glossary: [[Words - Training, Benchmarks, Safety and Release]]

- Hub: [[Vault Rules - HARD]]
- Related: [[Vault Maintenance and Style Guide]], [[Feature Change Walkthrough]], [[Vault Check and Doc Truth]], [[Test Suites and How to Run Them]], [[Release Process and Gate]], [[Version and Pass Map]], [[QoL and Release Log]], [[Decision - Paths and Setup]], [[Index]]
