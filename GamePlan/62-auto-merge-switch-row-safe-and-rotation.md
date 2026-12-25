# 62 — Close the two open switch gaps and the two rotation WARNs

Date: 2026-12-25. Follow-up to `GamePlan\61-auto-merge-and-embedder-switch-audit.md` (commit `9cca50f`). Scope: `scripts\auto_merge.py`, `scripts\reembed_memory.py`, `config\finetune.json`, `scripts\finetune_bench_test.py` (new pass 62 section at the end), and the notes in [[Trainer Sidecars Build]] and [[Fine-tuner and Benchmarks]]. `scripts\recall_check.py`, `scripts\finetune_service.py` and the embedder switch route in `scripts\website_service.py` were read and need no change: the service already passes the full `config\finetune.json` to `auto_merge.switch_embedder`, and the route already returns the switch result (now with `kept_rows`, `db_restore` and `service_restore`). No `website\` file was edited.

Hard rules kept: no training run, no GPU test, no model load, no torch-heavy import, no install, no compile, no real server. All proofs used temp folders, temp SQLite databases and a fake service process. Pre-edit backup: `logs\pass62-backup.txt` PASS (slot5/2026-12-27, oldest slot rotated; `backups\main` untouched). Pre-commit backup: `logs\pass62-predeploy-backup.txt`.

## What the switch does now, step by step

1. Check the active embedder file (size, GGUF magic, header read).
2. Back up `memory.db` with SQLite backup (integrity check, SHA-256) and write `memory-manifest.json`: one entry per chunk with `id`, `sha256(text)` and vector size, read one row at a time so memory stays low.
3. Make the new snapshot visible in `backups/auto-merge/embedder_06b/db-<stamp>/`, then rotate the old `db-` snapshots (newest 5 stay).
4. Set `models.embed.path` to the active file (old `config\memory.json` copied into the snapshot).
5. Stop only the memory service (`memory_service_stop_command`) and wait until its port is closed. If the stop fails or the port stays open, roll back the path (DB untouched) and stop.
6. Re-embed every chunk with `scripts\reembed_memory.py` on a free port (backup gate compares chunk id set, every text hash and every vector size; no fixed 8085 port).
7. Start the memory service (`memory_service_start_command`) and wait until the memory port answers `/health` (default timeouts: stop 60 s, start 180 s). A slow start is fine; a timeout gives a clear error that names the port and the timeout.
8. Run the recall check (`scripts\recall_check.py`) against the restarted service, now on the new embedder.

On any failure after step 4 (stop failure, re-embed failure, count/dim mismatch, start failure, timeout, recall failure): restore the embed path, restore `memory.db` row-safely, and put the memory service back to its state before the switch (started again only if it was running before; left stopped if it was not). If the restore of the service fails, the error names it (`service_restore_error`) and the path and DB are still restored.

Both new commands sit next to `embedder_reembed_command` and `embedder_recall_command` in `config\finetune.json`:

- `memory_service_stop_command`: `E:/venvs/bubba/Scripts/python.exe -B E:/Bubba/scripts/auto_merge.py --memory-service-stop`
- `memory_service_start_command`: `E:/venvs/bubba/Scripts/python.exe -B E:/Bubba/scripts/auto_merge.py --memory-service-start`

The helpers act only on the verified memory service: stop posts `/admin/shutdown` to the recorded, verified PID (same checks as `scripts\stop_bubba.py`) and falls back to a verified `taskkill /T`; start launches `scripts\memory_service.py` detached with `config\memory.json`, writes the new PID into `logs\bubba-pids.json` so `Stop-Bubba.cmd` can still stop it, and never touches the site or llama-swap. `memory_service_port` (8084), `memory_service_stop_timeout_s` (60) and `memory_service_start_timeout_s` (180) are configurable.

## What happens to a row saved during the switch

- **Success path:** the row stays in `memory.db` with its vector. A row saved during the recall window is not touched and the switch finishes `ok: true`. Check: `ft62_switch_row_added_mid_switch_success`.
- **Rollback path:** the row is never dropped. The rollback opens the snapshot manifest and compares the live chunk rows with it:
  - No chunk row was added, changed or deleted since the backup: the verified backup copy replaces the live database (byte-identical to the backup, SHA-256 checked). Nothing new can be lost.
  - Any row was added, changed or deleted: one `BEGIN IMMEDIATE` transaction restores the old embedding and dim for every unchanged row from the verified backup database. Added rows keep their live row and vector; changed rows keep their live text and vector; deleted rows stay deleted. The added and changed rows are returned in `kept_rows` (id and text) and in the error text, for example: `re-embed failed: ...; kept 2 row(s) saved during the switch (not dropped): id=3 text='row saved during the switch'; id=2 text='second row changed'. Their vectors may use the new embedder; check or re-embed them with the old embedder.` The snapshot's `memory-switch.json` records `db_restore`, `db_restored`, `kept_rows` and `service_restore`.
  
  Check: `ft62_switch_rollback_keeps_added_and_changed_rows` (row 1 restored to the old vector, row 2 changed text kept with its vector, row 3 added row kept, both reported with text).
- **Why this option is the safest on SQLite with WAL:** it never deletes `memory.db-wal`, never replaces the file while another connection may have newer rows, and writes inside a single SQLite transaction, so SQLite itself keeps the WAL consistent and a crash rolls the transaction back. Automatic re-embedding of the later rows with the old embedder was rejected: the old embedder file may already be replaced on disk by the embedder auto-merge, so there may be no old model file left to embed with. Handing the row back with its text is provable and loses nothing.

## Rotation rule applied

Same rule as `scripts\backup.py`: one main backup is never deleted; 5 rotating snapshots stay; total backups stay under 400 GB (429,496,729,600 bytes).

- Applies to both snapshot families under the auto-merge folder: model snapshots (folders with `state.json`) and embedder `db-` snapshots (folders with `memory-switch.json`). Newest 5 per target and family stay.
- Before a new model swap or embedder backup, if the 400 GB cap would be passed, the oldest snapshots are rotated out until it fits; if it still does not fit, the snapshot is refused before any file changes. If total backups are still over the cap, the backup is refused.
- Every deletion is printed (`[rotate] deleted old snapshot ...`) and listed in the result (`pruned_deleted` / `rotated_out`).
- `backups\main` and any slot folder (`slot1` to `slot5`) are never candidates: only snapshot folders under the auto-merge snapshot root (per target) that hold a snapshot are considered.
- Dry run: `python -B scripts\auto_merge.py --rotate-dry-run` prints `[rotate dry-run] would delete ...` for every old snapshot and the JSON result, and deletes nothing.
- Check: `ft62_rotation_both_families_dry_run` (7 model snapshots through real swaps leave 5; 7 `db-` snapshots: dry run lists the oldest 2 and deletes nothing, the real run deletes exactly those 2; `backups\main` untouched).

## Backup gate

`scripts\reembed_memory.py` now reads per-row fingerprints from the backup (one row at a time: `id`, `sha256(text)`, vector size) and compares them with the live rows after the id-set check. A single changed word in one chunk gives `refused: backup chunk id 2 has different text (text hash changed); backup is not from this database`; a changed vector size gives `refused: backup chunk id 2 has a different vector size (backup 2, live 4); ...`. An identical backup passes the gate and reaches the embed step; the live database is not written. Check: `ft62_backup_gate_text_hash_and_vector_size`.

## FAKE service proof (no real service started)

Check `ft62_switch_service_stop_start_restart`: a fake memory service process on a free port answers `/health`; the switch stop command kills it (port closed while the re-embed runs), the start command launches a new process (new PID), and the recall check runs only after `/health` answers.

Check `ft62_switch_service_answers_late`: the start command starts a process that answers `/health` after about 1.5 s; the wait tolerates it and the switch succeeds.

Check `ft62_switch_service_start_timeout_rolls_back_all`: the start command exits without starting anything and the wait times out after 1 s with `memory service did not answer /health on port ... within 1s after start`; the switch rolls back the embed path, restores `memory.db` byte-identical to the backup, tries to restore the service (fails, recorded) and returns `rolled_back: true`, `stage: service_start`.

Check `ft62_config_memory_service_commands`: the real `config\finetune.json` has both commands, next to the re-embed commands, with paths that exist on this PC.

## Findings kept (bigger than this pass)

- **N1 (tab text out of date):** the embedder note and confirm dialog in `website\` (from pass 61 and the pass 63 note) still say to keep the memory service running and restart it after the export. Pass 62 makes the switch stop and restart the service itself, so the correct line is: "stop llama-swap and other GPU jobs; keep the site running; do not save new memories while the switch runs" — the memory service is stopped and started by the switch. Chat 2 should change that one line; no `website\` file was touched here.
- **N2:** `scripts\auto_merge.py --memory-service-stop` finds the service through `logs\bubba-pids.json` (the same record `Start-Bubba.cmd` writes). If `Start-Bubba.cmd` did not start it, the helper verifies the listener's command line contains `scripts\memory_service.py` before a forced stop; otherwise it refuses and the switch rolls back safely. Not tested against a real `memory_service.py` (no server was started).
- **N3:** a changed row (same id, new text saved mid-switch) keeps its live vector and is reported; it is not re-embedded (same reason as added rows). A deleted row stays deleted and is counted in `db_restore.missing`.
- **N4:** rotation picks the oldest by snapshot folder name (timestamp name), not by file time. A hand-renamed snapshot sorts by its name.
- **N5:** `scripts\memory_service.py` still reads `config\memory.json` only at start; the switch now handles that by stopping and starting it. The memory service's own child processes (embed/rerank llama-server) are stopped with the service tree by `taskkill /T` when graceful shutdown leaves the port open.
- **N6:** `scripts\reembed_memory.py` still writes `old-vectors.jsonl` and `new-vectors.jsonl` in the snapshot folder; the rollback now takes old vectors from the verified backup database, not from `old-vectors.jsonl`.

## Checks run

- `python -B -m py_compile scripts\auto_merge.py scripts\reembed_memory.py scripts\finetune_bench_test.py` — pass.
- `python -B scripts\finetune_bench_test.py` — **PASS 175/175** (8 new pass 62 checks; log `logs\pass62-bench-test.txt`). Two earlier runs of the same code failed only early dry-run timing checks (for example `ft_run_progress_live`, `ft_run_completes_to_target`) while other programs loaded the PC; the last run, alone, passed all 175.
- `python -B scripts\auto_merge.py --rotate-dry-run` — pass on the real project folders (0 snapshot candidates now; nothing deleted).
- `python -B scripts\phase2_vault_check.py` — PASS (log `logs\pass62-vault-check.txt`).
- No model load, GPU work, training run, real server, or `website\` edit.

## Commit

Commit as MrBubba (no push; this report is part of that commit): `scripts\auto_merge.py`, `scripts\reembed_memory.py`, `scripts\finetune_bench_test.py`, `config\finetune.json`, `GamePlan\62-auto-merge-switch-row-safe-and-rotation.md`, `GamePlan\README.md`, and the two vault notes. `logs\` files are not staged.

## Still waits for the owner

- Every real training run and auto-merge, the first real embedder auto-merge, and the live embedder switch on `memory\memory.db` (it now stops and starts the memory service by itself; stop llama-swap and other GPU jobs, keep the site running, and do not save new memories while it runs).
- A real run of the `--memory-service-stop` / `--memory-service-start` helpers against the real `memory_service.py` (not tested here; only a fake service process was used).
- The one-line tab text update in `website\` (finding N1) and a browser look at the tab.
- The pass 60 owner checks (2-step GPU smoke per trainer, draft acceptance, image question, reranker pair, 9B Mode B/C).
