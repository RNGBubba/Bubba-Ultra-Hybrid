# 57 — Auto-merge after a completed run, one active model per part, snapshots and rollback

Date: 2026-12-24. Owner request (after commit `a78e269`): the Fine-tuner should merge and swap a finished run by itself, so each part keeps one active model file, with the backup and rollback system. Before: `GamePlan\56-real-export-commands.md`. Matching vault notes: [[Trainer Sidecars Build]], [[Fine-tuner and Benchmarks]] (checklist: `vault\50 Checklists\Fine-tuner Checklist.md` if present).

Hard rules kept: no training run, no GPU test, no model load, no torch import, no install, no compile, no server started for a UI check. All tests used fake trainers/exporters and temp files. Only the owner starts runs. Pre-edit backup: `logs\pass57-backup.txt` (`backups\slot1\2026-12-27`, rotated the oldest slot; `backups\main` untouched). Pre-commit backup: `logs\pass57-predeploy-backup.txt`.

## 1. What happens to a model when a run finishes

1. The worker ends a real local run with state `completed`, an adapter folder (`adapter_final`) or head file (`mtp_head.safetensors`, `projector.safetensors`), and the target recorded in `run.json`.
2. The service sees the completed run (`_sync_state` → `_maybe_auto_export`). It starts the auto-export only when **all** of these are true: engine is not `dry_run`, the run has trained weights, and the auto-merge switch is on (checkbox in the tab or `auto_merge` in `config\finetune.json`, default `true`; a run keeps the value it started with). A **failed** or **stopped** run and a **dry run** never auto-export.
3. `scripts\auto_merge.py` (`auto_export`) runs the target's pass 56 export chain (`default_exporter`: `scripts\export_finetune_model.py` for chat, `scripts\export_trainer_target.py` for the other targets, using `training\llama.cpp` converters and `tools\llama.cpp\b13435\llama-quantize.exe`). The produced file is verified: size, `GGUF` magic and version, and a `gguf-dump --no-tensors` header read when `gguf-dump.exe` is next to the training Python. No model is loaded; a GPU load check is not done (it would need the GPU).
4. Before any swap, a snapshot is written to `backups\auto-merge\<target>\<snapshot-id>\` (snapshot history; old snapshots rotated out; main backup never deleted): the current active file under `previous\`, the old config file(s) under `config\`, and `state.json` with old/new sizes, SHA-256, the config key old/new values, the verify checks and the run id.
5. The new file is copied beside the active file under a temp name, its SHA-256 is checked, then the name is swapped in one `os.replace`. The old file is never edited in place. The config lines the site uses are updated atomically (only those keys).
6. `scripts\phase3_slot_config.py` is run to regenerate `llama-swap.yaml` when the config changed. The produced new-name file in `models\` is removed after the copy, so the part keeps **one** active file.
7. The run record gets `auto_export: {status: "done", snapshot_id, active_rel, verified, owner_action, ...}`. If the export or any step fails: the old file and config stay untouched, the temp copy is removed, and the run is marked `state: "export_failed"` with `export_error` (the tab shows **Trained, export failed** and the exact error). Nothing is half-swapped: a config update failure restores the old file from the snapshot.
8. The next run for that part trains from the merged model: the active path is the same file the site and the trainer already use (`models\Qwen3.5-4B-Q4_K_M.gguf` for the main model, etc.), so picking it again uses the merged weights. `backups\auto-merge\active.json` (history record; replaced over time; main backup never deleted) records the active file and snapshot per part.

## 2. Per target: what auto does and where it stops for the owner

| Target | Auto does | Where it stops for the owner |
| --- | --- | --- |
| `main_4b` | merge → convert `--no-mtp` → Q4_K_M → swap into `models\Qwen3.5-4B-Q4_K_M.gguf` | None to press; evaluate the model (the new file is used at the next load) |
| `drafter_08b` | merge → convert → Q4_K_M → swap into `models\Qwen3.5-0.8B-Q4_K_M.gguf` | Evaluate the slot model; roll back if worse |
| `drafter_2b` | merge → convert → Q4_K_M → swap into `models\Qwen3.5-2B-Q4_K_M.gguf` | Evaluate the slot model; roll back if worse |
| `embedder_06b` | merge → convert f16 → Q8_0 → swap into `models\Qwen3-Embedding-0.6B-Q8_0.gguf` and keep `models.embed.path` | **Switch memory embedder** button: backs up `memory\memory.db` (SQLite backup + SHA-256 + integrity check), sets the embed path, re-embeds every chunk, runs the recall check; a failed recall or re-embed restores the old DB and embed path |
| `reranker_06b` | merge (folder `Qwen3-Reranker-...`) → convert f16 → Q8_0 → `cls.output` verify → swap into `models\qwen3-reranker-0.6b-q8_0.gguf`, keep `models.rerank.path` | No re-embed; takes effect at the next memory server start; test one relevant/irrelevant pair |
| `mtp_4b` | patch 15 `mtp.*` tensors → convert `--mtp` → Q4_0 → swap into `models\mtp-Qwen3.5-4B-Q4_0.gguf`, set `drafting.mtp_head` | Draft-acceptance check before you keep the new head; roll back if worse |
| `vision_4b` | patch 6 `merger.*` tensors → convert `--mmproj` f16 → Q8_0 → swap into `models\mmproj-Qwen3.5-4B-Q8_0.gguf` | No live entry passes `--mmproj`; takes effect at the next server start; ask one image question |
| `sidecar_9b` | `convert_lora_to_gguf.py` on the adapter → swap into `models\Ornith-1.5-9B-lora.gguf`, set `lora` in `config\ornith.json` (`llama-server --lora`). **No merge on this PC** | Sharded merge stays a manual option; check Mode B/C memory and the Code benchmark; roll back if worse |

## 3. What the tab shows

- A checkbox **Auto-merge after a completed run** (default on) in the run form; changing it writes `auto_merge` in `config\finetune.json` (`POST /api/finetune/auto-merge`).
- A new card **Current merged models, snapshots and rollback** (`GET /api/finetune/models`): for every part the current active file and size, what auto does, where it stops for the owner, and the snapshot list. Each snapshot row shows the snapshot id, the run id, the previous file size and a **Rollback** button (`POST /api/finetune/rollback`) that copies the previous file back through a temp name and restores the recorded config keys; a rolled-back snapshot stays listed with its rollback time.
- Run cards and the run detail show the state **Trained, export failed** with the exact error, or **Merged and active** with the snapshot id and the owner step.
- For the embedder, a **Switch memory embedder** button (`POST /api/finetune/embedder/switch`) with the last attempt result. It refuses and changes nothing when the `memory.db` backup cannot be made.
- The manual **Export model files** button stays.

## 4. Snapshots, limits and rules

- Snapshot area: `backups\auto-merge\<target>\<snapshot-id>\` (snapshot history; old snapshots rotated out; main backup never deleted). It sits inside the existing `backups\` folder, so the 400 GB cap applies to it; every swap checks the cap before copying and stops if it would pass it.
- `backups\main` is never touched or deleted by auto-merge, rollback or pruning. Per target, the newest 5 snapshots are kept; older ones under `backups\auto-merge\<target>` are pruned (only that folder).
- Rollback also saves the current config lines to `rollback-config\` in the snapshot before restoring, so a rollback is not destructive.
- The embedder switch snapshot (`backups\auto-merge\embedder_06b\db-<stamp>\`) holds `memory.db` (SQLite backup API, integrity check, SHA-256) and `memory-switch.json` (old/new embed path, result, rollback stage). `memory.db` is restored from the backup on a failed re-embed or recall check; the `-wal`/`-shm` files are removed first.
- Re-embed and recall commands: the switch runs `embedder_reembed_command` and `embedder_recall_command` from `config\finetune.json` if set (last JSON line of stdout must be `{"ok": true, ...}`, with `rows` = chunk count and `dim` = 1024), or the injected functions in tests. With no command set, the switch backs up, then stops with a clear error and rolls back the path. The command for the live memory service still has to be chosen by the owner when the re-embed script for the memory service is wired in.

## 5. Checks

- Pre-edit backup PASS (`logs\pass57-backup.txt`), pre-commit backup PASS (`logs\pass57-predeploy-backup.txt`), main backup untouched.
- `py_compile` on `scripts\auto_merge.py`, `scripts\finetune_service.py`, `scripts\website_service.py`, `scripts\finetune_bench_test.py`: pass.
- `node --check website\app.js`: pass (syntax only; no server started, UI not viewed in a browser).
- `python -B scripts\finetune_bench_test.py`: **PASS 119/119** (was 108/108; 11 new checks): auto-merge switch default on and saved to the config; auto-merge off does not export; failed, stopped and dry runs never export; a completed run with the switch on swaps in one active file and writes the snapshot; rollback restores the old file and keeps the snapshot history; a failed export leaves the old model active and marks the run "trained, export failed" with the exact error; a bad GGUF header is rejected before any swap; the 9B LoRA adapter swap sets `config\ornith.json` `lora` and rollback clears it; the embedder switch backs up memory.db first, a failed recall check rolls back the path and database; the switch refuses with no backup and changes nothing; the tab markup, JS and service routes are present.
- `python -B scripts\phase2_vault_check.py`: PASS (`logs\pass57-vault-check.txt`).

## What still waits for the owner

- Every real training run, started by you only.
- Every real auto-merge/export run (first chat export, embedder/reranker, Ornith 9B LoRA adapter, MTP head, vision projector). Tests used fake trainers and fake exporters; the real conversion chain has not run yet.
- The embedder switch on the live `memory\memory.db`: set or confirm the re-embed and recall commands and press **Switch memory embedder**. The backup, rollback and gating are built and tested; the live re-embed/recall command is not run yet.
- Draft-acceptance check for a new MTP head; image-question check for a new projector; Code benchmark and Mode B/C memory checks for a new 9B adapter. Check the real tab in a browser (this pass did not start the site).

## Sources

- Before: `GamePlan\56-real-export-commands.md`, `GamePlan\55-all-bases-pillow-vision-data.md`.
- Code: `scripts\auto_merge.py`, `scripts\finetune_service.py`, `scripts\website_service.py`, `website\index.html`, `website\app.js`, `config\finetune.json`.
- Logs: `logs\pass57-backup.txt`, `logs\pass57-predeploy-backup.txt`, `logs\pass57-bench-test.txt`, `logs\pass57-vault-check.txt`.
