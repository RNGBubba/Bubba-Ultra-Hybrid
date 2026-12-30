# Backups and Restore

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `20 Server and engine\`.

A **backup** is a saved copy of the project files taken before a risky change. The backup
tool is `scripts/backup.py`. It copies four folders (`vault`, `scripts`, `config`, `website`)
plus `backups/README.md` into a dated folder inside the `backups` folder from
`config/paths.json`. A **slot** is one top-level folder inside `backups`: `main` plus
`slot1` to `slot5`. A **tree hash** is a SHA-256 fingerprint of every file path and its bytes,
used to prove a copy matches the live folders. Plain meanings are in [[Words - Models and Engine]].

## The backup rule

The rule is written in the script and in `backups/README.md`:

- `main` is the first backup and is **never deleted**.
- There are five rotating slots: `slot1` to `slot5`.
- A new backup uses a free slot first. When all five hold a backup, the oldest slot is
  cleared and reused.
- The total size of the `backups` folder, with `main`, slots, config history and the README,
  must stay under 400 GB. The script stops before the cap is passed.

## What happens on each run

1. Check that `main` holds a dated backup. If it is missing, fail and change nothing.
2. Pick a slot: the first free slot, or the oldest used slot.
3. Check that the target dated folder does not already exist, unless the same slot rotates
   the same date.
4. Measure the four source folders and the README. Refuse if the new total would pass the
   400 GB cap or if free disk is less than the copy size plus 512 MiB.
5. Copy into a staging folder under `tmp/` and compare the file count and tree hash of every
   folder with the live folder. If a copy fails, the old slots stay untouched.
6. Only after the copy is verified, clear the old slot (if rotating) and move the verified
   copy into place. If the final move fails, the old slot folders are restored.
7. Write a plain text record to the logs folder, and add one line to `backups/README.md`.

## What is backed up and what is not

| In the backup | Not in the backup |
| --- | --- |
| `vault/` | `models/` (large GGUF files) |
| `scripts/` | `tools/` (the engine and helper programs) |
| `config/` | `memory/memory.db` and `graph/graph.db` |
| `website/` | `jspace/` workspace files |
| `backups/README.md` | `training/`, `tmp/`, `GamePlan/` and the logs folder |

The backup is for code, config and docs. Large data has its own recovery path: re-download
the models with the download script, and treat the databases as live data. Use the optional
flag `--record-db-hashes` to print the size and SHA-256 of the live memory and graph
databases into the backup record, so you can prove later that a restore did not touch them.

## Create and inspect a backup

Run from the project folder:

```
python -B scripts/backup.py --label "before config edit"
```

The tool prints the slot it chose, the live and copy counts for each folder, the tree hash
prefix, the backup size and `RESULT: PASS`. Flags:

| Flag | What it does |
| --- | --- |
| `--label TEXT` | Short reason written into the record and the README. |
| `--date YYYY-MM-DD` | Folder date; default is today. A bad date fails with a clear message. |
| `--log PATH` | Write the record to another file. |
| `--record-db-hashes` | Add live memory and graph database hashes to the record. |

A FAIL log goes to the logs folder even when the run fails, so a bad run keeps its evidence.

## Restore a slot

`scripts/backup.py` has **no restore command**. A restore is a manual copy. Do it with the
stack stopped and after taking a fresh backup of the current state:

1. Run `Stop-Bubba.cmd` and check that the stack ports are closed. See
   [[Launchers and Start Stop Flow]].
2. Run `python -B scripts/backup.py --label "before restore"` so the current files have a
   copy too.
3. Pick the slot and date, for example `backups/slot1/<YYYY-MM-DD>/`.
4. Copy the folder you want back from `<slot>/<YYYY-MM-DD>/` into `<project folder>/`, for
   example copy `backups/slot1/<YYYY-MM-DD>/vault` over `<project folder>/vault`. Copy whole
   folders so deleted files return as well.
5. Compare the file count with the record from the backup log. Then start the stack with
   `Start-BubbaAI.cmd` and check the site.
6. If the restore was wrong, copy the "before restore" slot back the same way.

The restore test recorded in `backups/README.md` copied one README file back from
`slot1` and compared its SHA-256 with the original. It passed.

## Before risky work

The backup gate is simple: run a labelled backup before a change that can hurt, such as
editing configs, moving vault notes, changing the website or cleaning up the repo. A vault
change uses the same call with a short label such as "pre-vault-batch-3". See
[[Vault Maintenance and Style Guide]] and [[Paths and Portability]].

## Flow

```
python -B scripts/backup.py --label "..."
        |
        v
check main exists, pick free or oldest slot, check 400 GB cap and free disk
        |
        v
copy vault + scripts + config + website + README to tmp staging
        |
        v
compare file count + tree hash with live folders -- fail? old slots kept
        |
        v
clear old slot (rotation only) --> move verified copy into backups/<slot>/<date>/
        |
        v
write record log + add line to backups/README.md --> RESULT: PASS
```

## Links

- Hub: [[Server and Ports]]
- Siblings: [[Router and Mode Selection]], [[Service Guard and Request Safety]], [[Config Generator and Validation]], [[Front Door, Runtime Config and Endpoint Bridge]]
- Related: [[Launchers and Start Stop Flow]], [[Paths and Portability]], [[First Start Walkthrough]], [[Release Process and Gate]], [[Clean Clone, Git LFS and History Hygiene]], [[Vault Maintenance and Style Guide]], [[Words - Models and Engine]]
- [[Index]]
