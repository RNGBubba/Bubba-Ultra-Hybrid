# 52 — Trainer sidecars build: target picker, config, embed/rerank trainers, export plans

Pass 53 (2026-12-24) update: `scripts\fetch_trainer_bases.py` downloaded the embedder 0.6B, reranker 0.6B and drafter 0.8B bases into `training\base\...` (manifests and hashes in `logs\base-manifests` and `logs\trainer-bases-download.log`); the embed and rerank export path and the 9B `--lora` / sharded-merge routes are now wired in `scripts\export_trainer_target.py` and `config\finetune.json`; tests are at 94/94. The record is `GamePlan\53-trainer-bases-and-export-routes.md`. The tables below keep their pass 52 state; read report 53 for what is on disk now and what still waits.

Date: 2026-12-24. Owner request: start the build of the sidecar trainer system from report 49 / [[Trainer Sidecars Design]] (commit `27891a3`). Owner rule: only the owner starts a training run, from the website; nothing starts a run by itself. Code and docs only in this pass: no training run, no GPU test, no model load, no heavy Python, no install, no download. Pre-edit backup: `backups\slot2\2026-12-25` (rotated away later; kept as history only; verified copy of vault, scripts, config and website; log `logs/pass52-backup.txt`, 214 files / 5,031,089 bytes, 2026-12-24 16:01:28). Chat 3's files (`scripts\bubba_trainer.py`, `scripts\export_finetune_model.py`) were read and not edited; their commits `135f2a1`, `3ffa804`, `1c01ec5`, `3662b7d` stay whole. Design: `GamePlan\49-trainer-sidecars-design.md`. Matching vault note: [[Trainer Sidecars Build]].

## What was built, in the job order

### 1. Target picker in the 07 Fine-tuner tab

`website\index.html`, `website\app.js` and `website\styles.css` add a **Part to train** picker (`#ft-target`) at the top of the run form and a target card (`#ft-target-card`). The card is built from `GET /api/finetune/options` and shows, per target:

- base folder under `training/base/...` and whether the weights are present on disk (`present`, `weights incomplete`, `no safetensors files`, `config.json missing`, `folder missing`);
- download size in GB and the Hugging Face page;
- method for this PC (12 GB VRAM, 32 GB RAM) and a plain note on whether it runs here;
- dataset format and a one-line hint;
- context range for the target;
- export title, what export produces, how to install it, how to switch back, and whether the export is built or a placeholder.

Parts whose base weights are missing show as **"weights not downloaded yet"** in the picker, the card and the start note; the Start button is disabled and the service also refuses the start. The Ornith 9B sidecar is shown with `runs_on_pc: false` and a note that it needs the LoRA GGUF adapter route (`llama-server --lora`) or a sharded merge, never a normal bf16 merge on this PC. MTP head and vision projector are marked advanced placeholders; their Start button is disabled because their trainer is not built.

For the main 4B the existing `.gguf` base picker stays exactly as it worked. For other parts the base picker is hidden and the base folder comes from the config. The context list is rebuilt per target from its own range. Runs and the run detail now show a target badge; the detail has an **Export** block with **Export plan** and, for a completed run, **Export model files**.

### 2. Config, service and worker per-target support

`config\finetune.json` keeps every existing key and `local_trainer_command` unchanged (main 4B still uses it). New keys:

- `default_target: "main_4b"`;
- `targets`: one entry per part (`main_4b`, `embedder_06b`, `reranker_06b`, `drafter_08b`, `drafter_2b`, `sidecar_9b`, `mtp_4b`, `vision_4b`) with title, kind, base folder, expected base bytes, base URL, method and method note, `runs_on_pc` and note, context range, dataset format and hint, trainer name, default settings, and an `export` plan (type, title, tool, quant, implemented flag, files, install steps, switch-back steps, re-embed flag, note);
- `target_trainer_commands`: the full trainer command per target with the existing placeholders plus `{base}`, `{target}` and `{method}`. It covers `embedder_06b`, `reranker_06b`, `drafter_08b`, `drafter_2b` and `sidecar_9b`. Main 4B, MTP head and vision projector have no entry (main uses `local_trainer_command`; the last two are placeholders).

`scripts\finetune_service.py` changes (all backward compatible; a request without `target` is main 4B and takes the old code path):

- `list_targets()` in `options()`: base presence is checked by listing `training/base/<name>` and summing `.safetensors` sizes (no hashing, no load). `can_start` is false for missing weights and for placeholder trainers; a target with weights present but no trainer command is "ready for dry run only".
- `start_run` accepts `target`; for non-main it requires the base on disk ("weights not downloaded yet" error with size and URL), validates the dataset by format, stores `target`, `target_title`, `base_hf`, `method`, `dataset_format` and `export_plan` in `run.json`, writes `export_plan.json` in the run folder and asks for the per-target trainer command on the local engine.
- Dataset formats: `text` (same loader as before), `triples` (JSONL with `query`, `positive` and at least one `negative`/`negatives`; row counts stored in `dataset_plan.json`), `classification` (JSONL with `text` and one of the 7 router labels; the service writes a prompt+label text file `dataset_for_trainer.jsonl` in the run folder so the shared `bubba_trainer.py` can train it without changes). `image` is refused as a placeholder.
- `suggest` accepts `target`, uses the target context range and its default settings.
- `export_run` supports `plan_only` (writes the full export plan, no torch) and a real export only for a completed run with `adapter_final`; it runs `scripts\export_trainer_target.py`, writes `export_last.json` in the run folder and never starts training or a model load.
- `resume` accepts the per-target command stored in `run.json`.

`scripts\finetune_worker.py`: `run_local` passes `{target}`, `{base}` and `{method}` and uses `dataset.trainer_path` for classification runs; it logs the target on `session_start`. Pause/stop grace wait, checkpoint handling and the no-forced-step rule are unchanged.

`scripts\website_service.py`: new route `POST /api/finetune/runs/<run_id>/export` (body `{"plan_only": true|false, "name": "..."}`), listed in `/docs`.

### 3. Trainers

| Target | Trainer | Status |
| --- | --- | --- |
| `main_4b` | `scripts\bubba_trainer.py` (Chat 3) | unchanged; `local_trainer_command` as before |
| `embedder_06b` | `scripts\bubba_embed_trainer.py` (new) | built: LoRA rank 16 on 7 projections, bf16 base, last-token pooling + L2 normalize, InfoNCE loss (scale 20 = temperature 0.05) with in-batch positives and each query's hard negative; keeps 1024 output numbers; never touches `memory\memory.db`; `--check` validates base + triples without importing torch |
| `reranker_06b` | `scripts\bubba_rerank_trainer.py` (new) | built: LoRA rank 16 on `Qwen3-Reranker-0.6B`, Qwen3 yes/no chat prompt, score = yes logit minus no logit; loss `pointwise` (default, BCE) or `listwise` (cross-entropy over the group); `--check` validates without torch |
| `drafter_08b`, `drafter_2b` | `scripts\bubba_trainer.py` (shared) | built by config command (`--method qlora`, `--max-seq 2048`) plus the service's classification text file; no trainer code copied |
| `sidecar_9b` | `scripts\bubba_trainer.py` (shared) | command set (`--method qlora`, `--max-seq 1024`); base not on disk; export is a placeholder (LoRA GGUF adapter or sharded merge) |
| `mtp_4b`, `vision_4b` | placeholder entries | not built; Start is disabled |

`scripts\trainer_common.py` (new) holds the shared helpers for the new trainers: cache env on the project drive, atomic JSON, progress writer in the same shape as `bubba_trainer.py`, `control.json` check, triple dataset loader and validation, session lookup. It imports no torch. The new trainers use the same contract as the main trainer: `progress.json` each step, `step=N loss=X` lines, `.pt` checkpoints with adapter + optimizer + RNG + data position, `adapter_final` at completion, pause/stop saves and exits 0, `--resume` restores.

`scripts\trainer_data.py` (new): builds datasets from local data, read-only on live stores, stdlib only: `--kind memory` (query -> positive -> hard-negative triples from `memory\memory.db`; `--holdout-text` keeps test texts out), `--kind router` (classification rows from `logs\router-decisions.jsonl` and the 10 fixed prompts in `config\router-fixed-prompts.json`), `--kind format-classification` (prompt+label text rows). Tested on this PC: 5 memory triples from the live DB (read-only), 28 router rows, 1 formatted classification row.

### 4. Export path per target

`scripts\export_trainer_target.py` (new) reads `run.json` and the config export entry, writes `export_plan.json`, and with `--plan-only` exits without torch. What each target produces:

| Target | Export type | What it produces | Built now? |
| --- | --- | --- | --- |
| `main_4b` | `chat_gguf` | `models\Bubba-4B-FT-<tag>-Q4_K_M.gguf` through `scripts\export_finetune_model.py` (merge, convert `--no-mtp`, quantize Q4_K_M, copy under a new name); the site loads it after a new entry in `phase3_slot_config.py` + `config\website.json` `chat_models` and a llama-swap restart | yes (needs the trained adapter and the converter scripts in `training\llama.cpp`) |
| `drafter_08b`, `drafter_2b` | `chat_gguf` | new Q4_K_M GGUF in `models\` through the same script; add to `config\drafter.json` models, regenerate `llama-swap.yaml`; the site loads it as the router slot model | yes (same converter requirement) |
| `sidecar_9b` | `lora_gguf` | LoRA GGUF adapter for `llama-server --lora`, or a new Ornith GGUF only after a sharded merge; never a normal bf16 merge on this PC | placeholder plan only (`--lora` option in the generator and adapter conversion not built) |
| `embedder_06b` | `embedding_gguf` | embedder GGUF (Q8_0) after merge + converter, new `config\memory.json` embed path, then a backed-up memory DB re-embed (the plan sets `needs_reembed`) | placeholder plan only (adapter is saved; converter path waits) |
| `reranker_06b` | `reranking_gguf` | reranker GGUF (Q8_0) with the `cls.output.weight` classifier head check, new `config\memory.json` rerank path; no re-embed | placeholder plan only |
| `mtp_4b`, `vision_4b` | `mtp_gguf`, `mmproj_gguf` | new MTP head or mmproj file | placeholder plan only (trainers not built) |

The export never runs by itself; the owner presses Export (or runs `scripts\export_trainer_target.py`) and no live model file is overwritten.

### 5. Tests and checks (light only)

- `python -B -m py_compile` on the new and touched scripts: pass.
- `python -B scripts/finetune_bench_test.py`: **PASS 88/88** (was 69/69; 19 new checks). New checks: target picker markup and endpoint present; all 8 parts listed with base status, method, `runs_on_pc` and export plan; `main_4b` base presence matches the disk; 9B sidecar shown as QLoRA-only with the `--lora` / "never a normal bf16 merge" note; missing-weight targets cannot start; placeholders cannot start; a temp config with a present fake base, a missing base, a triples target and a classification target: start refused for missing weights, wrong dataset shape, bad label, out-of-range context and local engine without a command; run record stores target, dataset counts and export plan; classification rows are formatted for the shared trainer; both tiny dry runs complete; embed/rerank `--check` runs return JSON with no torch; `POST /api/finetune/runs/<id>/export` with `plan_only` returns the main 4B plan (route `export_finetune_model`, Q4_K_M) and a real export without an adapter is refused. The dry-run proof still uses temp data only and leaves `website\data` untouched.
- `scripts\trainer_data.py` light runs (format-classification, memory read-only, router) and `--help` paths: pass.
- `python -B scripts/phase2_vault_check.py`: see the vault check result below (run before the docs commit).

No GPU was used. No model was loaded. No training run was started. No download or install was made. The site change was not viewed in a browser (no server started this pass); the check reads the HTML/JS text and exercises the real service on a temp loopback port inside the test.

## What waits for the owner's go

- **Base weights for the new targets** (download by the owner, into `training\base\...` on E: or F:): `Qwen3-Embedding-0.6B` 1.19 GB, `Qwen3-Reranker-0.6B` 1.19 GB, `Qwen3.5-0.8B` 1.75 GB, `Qwen3.5-2B` 4.55 GB, `Ornith-1.5-9B` 19.31 GB. Only `training\base\Qwen3.5-4B` is on disk now; the picker shows the rest as "weights not downloaded yet".
- **First real GPU step per trainer** (the owner starts every run from the website): main 4B 2-step smoke at 2,048 tokens (from report 51); embedder and reranker 2-step checks with a small real triples file; drafter 0.8B 2-step check with classification rows. None ran in this pass.
- **Export prerequisites**: the llama.cpp converter scripts in `training\llama.cpp` for chat targets; the Qwen3 embedding/reranker converter path for the 0.6B exports; the `--lora` option in `scripts\phase3_slot_config.py` and `config\ornith.json` (or a sharded merge) for the 9B sidecar.
- **Planned trainers not built**: MTP head (`bubba_mtp_trainer.py`) and vision projector (`bubba_vision_trainer.py`, image dataset builder).
- **Embedder switch**: backup + hash of `memory\memory.db`, re-embed in one transaction, row-count and 1024-dimension check, recall retest.

## Next piece

The embedder and reranker trainers are built but untested on the GPU. The next step is the owner's first real run: download `Qwen3-Embedding-0.6B` (1.19 GB), build triples with `scripts\trainer_data.py --kind memory`, start a short dry run to check the target flow, then start a local embedder run from the website and watch VRAM. After that: download the reranker and 0.8B bases, then build the 9B LoRA adapter route (`--lora` in the config generator) before the 19.31 GB Ornith download is worth it.

## Sources

- Design: `GamePlan\49-trainer-sidecars-design.md`; vault note [[Trainer Sidecars Design]].
- Chat 3 build: `GamePlan\51-own-trainer-build.md`; commits `135f2a1`, `3ffa804`, `1c01ec5`, `3662b7d`.
- Backup log: `logs\pass52-backup.txt`; test log: `logs\finetune-bench-test.txt`.
- Config: `config\finetune.json`; trainer commands and target entries.
