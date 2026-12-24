# 58 — Real re-embed and recall check commands for the embedder switch

Date: 2026-12-24. Owner request after `ea8c868`: close the one gap named in pass 57. `embedder_reembed_command` and `embedder_recall_command` were empty, so **Switch memory embedder** backed up `memory.db` and stopped. Before: `GamePlan\57-auto-merge-snapshots-rollback.md`. Matching vault notes: [[Fine-tuner and Benchmarks]], [[Trainer Sidecars Build]].

Hard rules kept: no training run, no GPU test, no model load, no torch import, no install, no compile, no server started. Only the owner runs the real switch. Tests used `--check`, `--plan-only`, fake data, a tiny local fake HTTP endpoint in the test process and temp folders. Pre-edit backup: `logs\pass58-backup.txt` (`backups\slot3\2026-12-27`, oldest slot rotated; `backups\main` untouched). Pre-commit backup: `logs\pass58-predeploy-backup.txt`.

## 1. `scripts\reembed_memory.py`

Stdlib only. Reads the schema `scripts\memory_service.py` creates: table `chunks`, columns `id`, `text`, `embedding` (JSON list), `dim`, and `facts` for counts.

- **Backup gate**: a real run needs `--backup`. The script refuses (exit 1, nothing written) when the backup is missing, empty, does not open as SQLite, fails `PRAGMA integrity_check`, lacks `chunks`/`facts`, or has a different chunk count from the live database.
- **Re-embed**: embeds every chunk text in batches (`--batch-size`, default 8; `--port 8085` default). It starts `tools\llama.cpp\b13435\llama-server.exe` with the active `models\embed.path` from `config\memory.json` and the config flags, or uses `--embed-url` for an already running embedder. It stops the child it started before exit. Each vector must have exactly 1024 finite numbers.
- **Keeps old and new vectors**: writes `old-vectors.jsonl` (chunk id, dim, old vector) and `new-vectors.jsonl` (chunk id, 1024-number new vector) into the snapshot folder beside `memory.db`. The backup database keeps the old store.
- **One transaction**: only after every row succeeds and every vector is checked, one `BEGIN IMMEDIATE` runs `UPDATE chunks SET embedding=?, dim=? WHERE id=?` for every row and commits. A failed row or a bad vector stops before the transaction, so the database is unchanged.
- **Output**: progress lines, then a final JSON line: `{"ok": true, "rows": N, "rows_before": N, "rows_after": N, "dim": 1024, "vector_size": 1024, ...}`. On error: `{"ok": false, "error": "..."}` and exit 1. Row count before and after and the vector size are printed.
- **`--plan-only`**: counts rows, prints the plan (rows, dims, model, backup state, batch size, schema) and touches nothing: no writes, no model, no HTTP.
- **`--check`**: prints a small JSON check; imports only stdlib.

## 2. `scripts\recall_check.py`

Stdlib only. Runs the recall retest the project already uses against the live memory service HTTP API, the same way `scripts\phase5_memory_tests.py` and `scripts\phase9_memory.py` do: `POST {url}/tools/memory_search {"query", "k": 3, "session": "recall-check"}`, 6 questions x 3 runs = 18 checks.

- **Questions and scoring reused unchanged**: `RECALL_QUERIES` is copied unchanged from `scripts\phase5_memory_tests.py` (the same list is in `phase6_recall.py` and `phase9_memory.py`). A run is a top-1 hit when the expected text is in the first result text; a top-3 hit when it is in any of the first 3 result texts.
- **Baseline**: recorded 18/18 top-1 and 18/18 top-3 (`logs\phase9-mem-recall.json`). Default `--top1-baseline 18 --top3-baseline 18`. It prints top-1 and top-3 counts; exit 0 only when both are at or above the baseline, non-zero below it.
- **`--set 120`** (option): adds the 120-fact set. `build_distractors` is copied unchanged from `scripts\phase9_memory.py` (112 facts in 8 families x 14 variants; with the 8 live facts this is 120). The check saves those 112 facts through `/tools/memory_save` for the run and deletes only the fact ids it made through `/tools/memory_delete` afterwards, even on failure.
- **`--plan-only`**: prints the plan (set, questions, runs, baseline, API, scoring, exit rule) and makes no HTTP call. **`--check`**: small JSON check, stdlib only.
- **Output**: progress lines, then a final JSON line: `{"ok": bool, "top1": N, "top3": N, "total": 18, "top1_score": "N/18", "top3_score": "N/18", ...}`. On error: `{"ok": false, "error": "..."}` and exit 1.

## 3. Config lines now set (`config\finetune.json`)

```json
"embedder_reembed_command": [
  "E:/venvs/bubba/Scripts/python.exe", "-B", "E:/Bubba/scripts/reembed_memory.py",
  "--db", "{db}", "--backup", "{backup}", "--model", "{model}", "--batch-size", "8"
],
"embedder_recall_command": [
  "E:/venvs/bubba/Scripts/python.exe", "-B", "E:/Bubba/scripts/recall_check.py",
  "--url", "http://127.0.0.1:8084", "--set", "18", "--top1-baseline", "18", "--top3-baseline", "18"
]
```

Same venv Python style as `local_trainer_command`. `scripts\auto_merge.py` (`format_command`) expands `{db}`, `{backup}`, `{model}`, `{snapshot}` before running each command: the switch passes the live `memory\memory.db` path and the backup path in the snapshot folder to the re-embed command. A non-zero exit is a failure and rolls back the old `memory.db` and embed path, which pass 57 already did.

## 4. Switch order shown in the tab and docs

The tab (footnote and embedder note in `website\index.html` and `website\app.js`) now says: **back up memory.db, swap the embed path, re-embed every chunk, run the recall check; any failure rolls the embedder, the path and the database back.** A short **Before you press this** line says: stop llama-swap, the site and any other GPU job; the backup lands in the snapshot folder `backups\auto-merge\embedder_06b\db-<stamp>\memory.db` (old snapshots rotate out; `backups\main` is never deleted). The same order is in the vault notes and the confirm dialog.

## 5. Checks

- Pre-edit backup PASS (`logs\pass58-backup.txt`), pre-commit backup PASS (`logs\pass58-predeploy-backup.txt`).
- `py_compile` on `scripts\reembed_memory.py`, `scripts\recall_check.py`, `scripts\auto_merge.py`, `scripts\finetune_bench_test.py`: pass. `node --check website\app.js`: pass.
- Script self-checks on the live files (read-only): `reembed_memory.py --check` and `--plan-only --db memory\memory.db` report 8 chunk rows, 8 facts, dims `[1024]`, vector size 1024, batch 8, writes none. `recall_check.py --check` and `--plan-only` report 6 questions x 3 runs = 18, baseline 18/18, 112 distractors for the 120 set. No live data changed.
- `python -B scripts\finetune_bench_test.py`: **PASS 147/147** with 7 new pass 58 checks: both commands are set in `config\finetune.json` with the venv Python and both scripts exist and pass `--check`; re-embed refuses with no backup argument and with a missing backup file and leaves the database unchanged; `--plan-only` counts rows and touches no file; a failed row (fake embedding HTTP 500) leaves `memory.db` byte-identical; a successful run updates all rows in one transaction to 1024-number vectors, writes `old-vectors.jsonl` and `new-vectors.jsonl`, and leaves the backup file unchanged; the switch runs the configured commands with the real `{db}` and `{backup}` paths (plan-only commands in a temp root); recall check returns 18/18 top-1 and top-3 at baseline (exit 0), returns 15/18 top-1 and 18/18 top-3 below baseline (exit non-zero with the error), and `--plan-only --set 120` reports 112 distractors with zero HTTP calls.
- `python -B scripts\phase2_vault_check.py`: PASS (`logs\pass58-vault-check.txt`).

## What still waits for the owner

- The real switch run on the live `memory\memory.db`: stop llama-swap, the site and other GPU jobs, then press **Switch memory embedder**. The real path starts `llama-server.exe` with the new `Qwen3-Embedding-0.6B-Q8_0.gguf`, re-embeds the live chunks through a real GPU embedder, and calls the live memory service on port 8084 for the recall check. This pass did not load a model, start a server or touch live memory data.
- Make sure the memory service is running with the new embed path for the recall step (the switch changes `config\memory.json` first; the memory service starts its embed child on demand from that config).
- Every real training run and every real auto-merge/export run.
- A look at the real tab in a browser (no server was started in this pass).

## Sources

- Before: `GamePlan\57-auto-merge-snapshots-rollback.md`, `GamePlan\56-real-export-commands.md`.
- Code: `scripts\reembed_memory.py`, `scripts\recall_check.py`, `scripts\auto_merge.py`, `config\finetune.json`, `website\index.html`, `website\app.js`.
- Reused questions and scoring: `scripts\phase5_memory_tests.py` (`RECALL_QUERIES`), `scripts\phase9_memory.py` (`build_distractors`), schema from `scripts\memory_service.py`.
- Logs: `logs\pass58-backup.txt`, `logs\pass58-predeploy-backup.txt`, `logs\pass58-bench-test.txt`, `logs\pass58-vault-check.txt`.
