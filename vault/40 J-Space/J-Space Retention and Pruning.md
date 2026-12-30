# J-Space Retention and Pruning

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `40 J-Space\`.

**Pruning** means removing old workspace files so the folder does not grow without limit. J-Space is
a notebook the model fills on its own, so it needs a clear rule for which pages may go and which
must stay. That rule is **all or nothing**: if any planned file is still in use, nothing is removed.

## The settings

| Key in `config\jspace.json` | Default | Meaning |
| --- | ---: | --- |
| `max_workspaces` | 200 | The cap on workspace files. |
| `workspace_idle_seconds` | 300 | **Idle grace**: a workspace must be untouched for this many seconds before it may be pruned. `0` disables the grace time and is used only by the guard test. |

## When pruning runs

`jspace_open` always creates a fresh workspace. If the folder already holds `max_workspaces` files
(or is over the cap), the service plans every workspace it must remove, oldest first, enough to get
below the cap. The order is by the record `seq` counter and timestamp, not by the random part of
the id.

For each planned workspace the service checks that it has been idle for at least
`workspace_idle_seconds`. Then it moves each planned file into a `.trash` folder inside the data
folder. Moving the file first proves that it can be removed.

- If any planned workspace is still in use or cannot be moved, nothing is deleted. Files already
  moved are restored, and `jspace_open` refuses with **HTTP 409**.
- A planned file that vanished is treated as already gone. It does not cause a 409.
- If saving the new workspace fails, the moved files are restored.
- Moved files are deleted only after the new workspace saves cleanly.
- The reply lists the removed ids in `pruned_workspaces`, and says whether the requested label
  existed before the call and whether it was pruned.
- If a restore itself fails, the 409 (or the save error) names the stranded workspace ids left in
  the trash folder. It does not say "nothing was pruned".
- If an unlink fails after a clean save, the failure is logged and listed in `trash_left`. A
  missing or blocked trash folder is named plainly.

## The sequence counter and crash cases

Each record stores `seq`. The counter is saved in `.seq_counter` under the data folder, with a lock
file `.seq_counter.lock`, so a restart cannot reuse a value after the newest workspace was removed.
A file left in `.trash` by a hard process kill is not swept at startup. It is kept for manual
recovery: it may be the only copy of a workspace moved during a failed prune. That is a space leak
only, not data loss.

## Prune state machine

```
jspace_open arrives
      |
      v
count workspace files
      |
      +-- below max_workspaces --> create new workspace normally
      |
      v
plan oldest files to remove (enough to get below cap)
      |
      v
every planned file idle >= 300 s? -- no --> HTTP 409, nothing moved, nothing deleted
      |
     yes
      v
move each planned file into .trash (record moved ids)
      |
      +-- move fails --> restore moved files --> HTTP 409
      |
      v
save the new workspace atomically
      |
      +-- save fails --> restore moved files --> error reply
      |
      v
delete moved files from .trash
      |
      +-- unlink fails --> log it, list in trash_left
      |
      v
reply with new workspace id and pruned_workspaces
```

## Example: full folder prune trace

This is an illustrative trace, not a real log. A folder has 200 files and one new open arrives:

```
POST /tools/jspace_open {"task": "sum 2 + 3"}
plan: remove ws-20261201-090000-0a1b (idle 29 days), enough to get 3 below the cap? 1 file only
check: ws-20261201-090000-0a1b idle 2500000 s >= 300 s -> okay
move:  ws-20261201-090000-0a1b.json -> jspace\.trash\ws-20261201-090000-0a1b.json
save:  jspace\ws-20261230-101500-c3d4.json written
delete: jspace\.trash\ws-20261201-090000-0a1b.json removed
reply: {"ok": true, "workspace": "ws-20261230-101500-c3d4",
        "pruned_workspaces": ["ws-20261201-090000-0a1b"],
        "requested_label_existed": false, "requested_label_pruned": false}
```

If the oldest file was touched one second ago instead, the reply is HTTP 409 with
`pruned_workspaces: []` and the file stays in place.

## Evidence kept

The J-Space test sets and near-capacity guard runs are recorded in the Phase 6 and Phase 9 logs and
the [[J-Space]] note. The live folder on this PC held 148 files at the 2026-12-29 audit (147 JSON
workspaces and `.seq_counter`), which is below the 200 cap.

## Links

- [[J-Space]]
- [[J-Space Tools and Workspace Format]]
- [[Graph and Graph RAG]]
- [[Paths and Portability]]
- [[Memory Update Delete and Re-embed]]
- [[Index]]
