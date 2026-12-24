# 56 — Real export commands with no build (llama.cpp b13435 scripts, gguf, quantizer)

Date: 2026-12-24. Owner request (after commit `ddb7fae`): make the export path real without compiling anything, so a trained part can become a chat model on this PC; only the owner runs training and exports. Four jobs: (1) put the llama.cpp conversion scripts that match the installed build (`tools\llama.cpp\b13435`) into `training\llama.cpp\`, with a manifest of versions, files and SHA-256; (2) find and install only the small missing Python packages into `E:\venvs\bubba` and prove the scripts start with `--help` without reading weights; (3) find the quantizer and other binaries already in the installed build and record their version strings; (4) rewire `scripts\export_finetune_model.py` and `scripts\export_trainer_target.py` so every target has a complete real command with real paths, and a `--plan-only` that prints it and imports no torch. Before: `GamePlan\55-all-bases-pillow-vision-data.md`. Matching vault note: [[Trainer Sidecars Build]].

Hard rules kept: no training run, no GPU test, no model load, no server started, no compile or build (no cmake, no MSVC), no torch import in checks. Only downloads and small pip installs were done. All files stayed on the project drive. Pre-edit backup: `logs\pass56-backup.txt`; pre-commit backup: `logs\pass56-predeploy-backup.txt` (see checks).

## 1. Conversion scripts downloaded (llama.cpp b13435)

Only the Python files needed for conversion were fetched from GitHub at the tag that matches the installed llama.cpp build: tag `b13435`, commit `0c93da0d76cbbb62489684e048407cfeff73bd31`. No clone, no build.

- Folder: `training\llama.cpp\` — `convert_hf_to_gguf.py`, `convert_lora_to_gguf.py`, and the `conversion\` package (140 `.py` files: `__init__.py`, `base.py`, `qwen.py`, `qwen3vl.py`, and all model converters; the package imports the per-model files lazily).
- Count: **142 files, 1,748,731 bytes**.
- Manifest: `logs\pass56-llamacpp-scripts.json` (tag, commit, source URL, file list with bytes and SHA-256 for each file). Download log: `logs\pass56-llamacpp-download.log`.
- Main files:

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `convert_hf_to_gguf.py` | 15,189 | `1e81ab68fa10ed304621b98ad4430cdbda6826f317e0482a8e34e2fc02eaf3b0` |
| `convert_lora_to_gguf.py` | 23,274 | `9d278b02b1a7a848372f893015c078d150b5c0590859310c1a133440e772ff95` |
| `conversion\__init__.py` | 21,649 | `0874ae44c93c92631eaa707f4a091367cda63f065c9b2aa0952364a84e7295e9` |
| `conversion\base.py` | 192,038 | `961073071a90a0468dbcab9c10136a8bf1d46b317a783cc51768a6aa5dcc8117` |
| `conversion\qwen.py` | 60,555 | `f3fb8bc394a04e61237099f729f953cf9416a1b175ea3c9ade5fe73df40dcedc` |
| `conversion\qwen3vl.py` | 18,715 | `4a8ae0c0b8f5fa89fd0fcdefdf82a1475de4a5e625a111e0a0cc815ed414ad60` |

The MTP head and vision projector use the same converter: `convert_hf_to_gguf.py` has `--mtp`, `--no-mtp` and `--mmproj` flags in this release, and `conversion\qwen.py` shows `Qwen3_5TextModel` (with the MTP mixin, `supports_mtp_export = True`) and `Qwen3Model` (reranker detection from the folder name `Qwen3-Reranker-...` or the README). `--mmproj` maps `Qwen3_5ForConditionalGeneration` to `conversion\qwen3vl.py`. No separate mmproj or MTP script is needed.

## 2. Python packages installed in `E:\venvs\bubba`

The scripts import `torch`, `transformers`, `numpy` and `gguf` at start; only `gguf` was missing. Installed with `--no-cache-dir` and `PIP_CACHE_DIR=E:\Bubba\training\cache\pip` (`logs\pass56-gguf-pip.txt`, report `logs\pass56-gguf-install.json`):

| Package | Version | SHA-256 of wheel |
| --- | --- | --- |
| `gguf` | **0.19.0** | `70bcd10edfe697fb2dad6e40af2234b9d8ece9a41a99761405121ebda1c3c1cd` |
| `requests` (dependency of gguf) | 2.34.2 | `2a0d60c172f83ac6ab31e4554906c0f3b3588d37b5cb939b1c061f4907e278e0` |
| `charset-normalizer` | 3.5.3 | `40b2ba91f0851aa864994b3c7022e4d96d09026717e6a72e44410d6fb3a74a13` |
| `urllib3` | 2.8.1 | `12e17a1ecf5a4b92c85b50e43c624b039033bf0ffadb98f77cd8e53fa57b0435` |
| `certifi` | 2026.11.20 | `7422df25243767b9877031a2248cb14d09ddac9beee846f4cef3d5c9191d488` |

Already in the training Python: torch 2.11.0+cu128, transformers 5.27.1, peft 0.22.0, numpy, safetensors 0.8.0, Pillow 13.0.0. Nothing else was installed. The `gguf` package also installs small tools into `E:\venvs\bubba\Scripts\`, including `gguf-dump.exe` (used for the GGUF metadata check in the export plan).

### Proof the scripts start (`--help`, no model read)

Run with the training Python and `HF_HUB_OFFLINE=1` (log `logs\pass56-convert-help.txt`):

| Script | Exit | Time | Lines | Top-level imports | Model loaded |
| --- | --- | --- | --- | --- | --- |
| `convert_hf_to_gguf.py --help` | 0 | 16 s | 107 | torch, transformers, conversion, gguf, numpy | no |
| `convert_lora_to_gguf.py --help` | 0 | 5 s | 43 | torch, transformers, conversion, gguf | no |

Both start cleanly; the slow part is the torch import (about 16 s on this CPU), not weight reading. Help text confirms `--outtype {f32,f16,bf16,q8_0,tq1_0,tq2_0,auto}`, `--mtp`, `--no-mtp`, `--mmproj`, `--outfile`; the LoRA converter takes the adapter folder as `lora_path` plus `--base`, `--outtype`, `--outfile`.

## 3. Binaries in the installed build (nothing built)

All in `tools\llama.cpp\b13435\`:

| Binary | Version string printed | Role in export |
| --- | --- | --- |
| `llama-quantize.exe` | `--version` prints the usage text (no version line); same release folder as `llama-server.exe` (build 13435, commit 0c93da0d7) | Q4_K_M (chat, 9B fallback), Q8_0 (embed/rerank, matcher/projector), Q4_0 (MTP head) |
| `llama-server.exe` | `version: 1.2.0-dev (build 13435, commit 0c93da0d7)` / `built with Clang 22.1.8 for Windows x86_64` | serves the exported file; `--lora` for the 9B adapter, `--spec-draft-model` for the MTP head, `--mmproj` for the projector |
| `llama-mtmd-cli.exe` | `version: 1.2.0-dev (build 13435, commit 0c93da0d7)` | image test tool for the projector |
| `llama-imatrix.exe` | `version: 1.2.0-dev (build 13435, commit 0c93da0d7)` | optional (not used by export) |
| `llama-gguf-split.exe` | `version: 1.2.0-dev (build 13435, commit 0c93da0d7)` | optional (sharded files) |
| `E:\venvs\bubba\Scripts\gguf-dump.exe` | pip `gguf` 0.19.0 (`usage: gguf-dump [-h] [--no-tensors] [--json] ... model`) | metadata verify step after quantize |

The export plan records the `llama-server.exe` and `llama-mtmd-cli.exe` version strings in its `tools` block.

## 4. Export code rewired

`scripts\export_trainer_target.py` (`--plan-only` prints the full plan and writes `export_plan.json`; imports no torch, loads no model):

- `tools` now lists `convert_hf_to_gguf.py` (with `conversion\`), `convert_lora_to_gguf.py`, `llama-quantize.exe`, `llama-server.exe` + version, `llama-mtmd-cli.exe` + version, `gguf-dump.exe` (found next to the training Python from `local_trainer_command`). All are present, so every plan now has `tools_ready: true` and `waiting: []`.
- Every command uses the real training Python path and real file paths. Each plan has `commands` (the exact convert/quantize/dump/serve commands as argv lists), `steps` with titles and details, `files_planned`, `install` and `switch_back`.
- `chat_gguf` (`main_4b`, `drafter_08b`, `drafter_2b`): wrapper command `export_finetune_model.py --base ... --adapter ... --name ... --quant Q4_K_M --converter-dir training\llama.cpp --quantize-exe tools\...\llama-quantize.exe --python <venv>`, plus the step commands: merge → `convert_hf_to_gguf.py <merged> --outtype bf16 --outfile <name>-BF16.gguf --no-mtp` → `llama-quantize.exe <bf16> <name>-Q4_K_M.gguf Q4_K_M` → copy into `models\` under a new name → add model entry and run `phase3_slot_config.py`.
- `embedding_gguf` / `reranking_gguf`: merge → `convert_hf_to_gguf.py <merged> --outtype f16 --outfile <name>-F16.gguf` → `llama-quantize.exe ... Q8_0` → `gguf-dump.exe <quant gguf>` verify → copy to `models\` → set `models.embed.path` (plus memory.db backup and re-embed) or `models.rerank.path` (no re-embed). For the reranker the merged folder is named `Qwen3-Reranker-<name>` and `merge_auto` copies the base `README.md`, so the converter adds RANK pooling and the yes/no labels.
- `lora_gguf` (`sidecar_9b`) is now implemented: `convert_lora_to_gguf.py <adapter_final> --base training\base\Ornith-1.5-9B --outtype f16 --outfile training\gguf\<name>-lora.gguf` → copy into `models\` → `python -B scripts\phase3_slot_config.py --ornith-lora models\<name>-lora.gguf` (sets the `lora` key, llama-server `--lora`); fallback route: `merge_lora_sharded.py` → `convert_hf_to_gguf.py` → `llama-quantize.exe ... Q4_K_M` → copy → new Ornith entry. A real LoRA export runner (`run_lora_export`) is wired like the other targets.
- `mtp_gguf`: patch 15 `mtp.*` tensors into a base copy → `convert_hf_to_gguf.py <copy> --mtp --outtype bf16 --outfile ...` → `llama-quantize.exe ... Q4_0` → copy `models\mtp-<name>-Q4_0.gguf` → set `drafting.mtp_head` in `config\drafter.json` and regenerate. `--spec-draft-model ...` flags are listed.
- `mmproj_gguf`: patch 6 `model.visual.merger.*` tensors → `convert_hf_to_gguf.py <copy> --mmproj --outtype f16 --outfile ...-mmproj-f16.gguf` → `llama-quantize.exe ... Q8_0` (falls back to the f16 projector if quantize refuses) → copy `models\mmproj-<name>-Q8_0.gguf` → add `--mmproj` to the entry. `llama-mtmd-cli.exe` is listed for the image test.

`scripts\export_finetune_model.py`: new `--plan-only` (prints merge/convert/quantize/copy commands with real paths and exits; imports no torch, reads no model). `--dry-run` no longer imports torch either (the torch import check moved after the dry-run exit). The docstring now names `training\llama.cpp` as the converter folder and `logs\pass56-llamacpp-scripts.json` as the manifest. The wrapper still works as before (`--converter-dir` default `training\llama.cpp`, `--quantize-exe` default `tools\llama.cpp\b13435\llama-quantize.exe`).

`config\finetune.json`: sidecar 9B export is `implemented: true` with the real routes; notes for MTP, vision, embedder, reranker and 9B no longer say "waiting".

## What to run at export time (per target)

Plans are printed with `python -B scripts\export_trainer_target.py --run-dir <run> --plan-only` and can be run from the site (Export) or by the owner. Paths below use `<name>` for the generated name (prefix + timestamp).

| Target | Export steps (exact commands are in the plan `commands`) | New file in `models\` | Then (owner) |
| --- | --- | --- | --- |
| `main_4b` | merge → `convert_hf_to_gguf.py <merged> --outtype bf16 --no-mtp` → `llama-quantize.exe ... Q4_K_M` → copy | `Bubba-4B-FT-<name>-Q4_K_M.gguf` | add entry in `phase3_slot_config.py` and ID in `config\website.json` `chat_models`; run `python -B scripts\phase3_slot_config.py`; restart llama-swap |
| `drafter_08b` | same as main 4B with base `Qwen3.5-0.8B` | `Qwen3.5-0.8B-FT-<name>-Q4_K_M.gguf` | add entry, regenerate, restart |
| `drafter_2b` | same as main 4B with base `Qwen3.5-2B` | `Qwen3.5-2B-FT-<name>-Q4_K_M.gguf` | add entry, regenerate, restart |
| `embedder_06b` | merge → `convert_hf_to_gguf.py ... --outtype f16` → `llama-quantize.exe ... Q8_0` → `gguf-dump.exe` verify → copy | `embed-<name>-Q8_0.gguf` | set `models.embed.path` in `config\memory.json`; restart memory service; **back up `memory\memory.db`**, re-embed, check 1024 numbers and recall |
| `reranker_06b` | merge (folder `Qwen3-Reranker-<name>`) → convert f16 → quantize Q8_0 → `gguf-dump.exe` verify (RANK pooling, yes/no labels) → copy | `rerank-<name>-Q8_0.gguf` | set `models.rerank.path` in `config\memory.json`; restart memory service; test one relevant/irrelevant pair (no re-embed) |
| `sidecar_9b` | `convert_lora_to_gguf.py <adapter_final> --base training\base\Ornith-1.5-9B --outtype f16 --outfile ...-lora.gguf` → copy; fallback: `merge_lora_sharded.py` → convert → `llama-quantize.exe ... Q4_K_M` → copy | `Ornith-1.5-9B-FT-<name>-lora.gguf` | `python -B scripts\phase3_slot_config.py --ornith-lora models\<file>`; restart llama-swap; check Mode B/C memory and Code benchmark |
| `mtp_4b` | patch 15 `mtp.*` tensors → `convert_hf_to_gguf.py <copy> --mtp --outtype bf16` → `llama-quantize.exe ... Q4_0` → copy | `mtp-Qwen3.5-4B-FT-<name>-Q4_0.gguf` | set `drafting.mtp_head` in `config\drafter.json`; run `python -B scripts\phase3_slot_config.py`; restart; check draft acceptance |
| `vision_4b` | patch 6 `merger.*` tensors → `convert_hf_to_gguf.py <copy> --mmproj --outtype f16` → `llama-quantize.exe ... Q8_0` (or keep f16) → copy | `mmproj-Qwen3.5-4B-FT-<name>-Q8_0.gguf` | add `--mmproj models\<file>` to the entry; regenerate; restart; ask one image question (or test with `llama-mtmd-cli.exe`) |

Nothing is built, downloaded or installed by the website at export time.

## 5. Checks

- Pre-edit backup: `logs\pass56-backup.txt` PASS (before any edit).
- Pre-commit backup: `logs\pass56-backup.txt` style run before commit (log `logs\pass56-predeploy-backup.txt`, RESULT PASS).
- `py_compile` on `scripts\export_trainer_target.py`, `scripts\export_finetune_model.py`, `scripts\finetune_bench_test.py`: pass.
- `scripts\convert_hf_to_gguf.py --help` and `convert_lora_to_gguf.py --help` with the training Python: exit 0, no model read (`logs\pass56-convert-help.txt`).
- `python -B scripts\finetune_bench_test.py`: **PASS 108/108** (was 105/105; 3 new checks and updated plans): every target export plan is implemented, `tools_ready`, `waiting: []`, has commands whose executable/script tokens all exist on disk, and carries the right flags per target (`--no-mtp` + bf16 + Q4_K_M for chat, f16 + Q8_0 + `gguf-dump.exe` for embed/rerank, `Qwen3-Reranker` merged folder for the reranker, `--mtp` + Q4_0 + `config\drafter.json` for MTP, `--mmproj` + f16 + Q8_0 for vision, `convert_lora_to_gguf.py` + `--ornith-lora` + `merge_lora_sharded.py` for 9B); `--plan-only` on both export scripts imports no torch (fake torch on PYTHONPATH); the scripts manifest lists 142 files and every one exists with a SHA-256.
- `python -B scripts\phase2_vault_check.py`: PASS (see `logs\pass56-vault-check.txt`).

No GPU was used. No model was loaded. No training run, export, merge, quantize or server was started. No build.

## What still waits for the owner

- Every real training run, started from the website by the owner only (first GPU smoke per trainer).
- Every real export run: first chat export (`main_4b`, then drafter 0.8B/2B), embedder and reranker (with the memory.json switch and memory.db backup/re-embed for the embedder), Ornith 9B LoRA adapter, MTP head, vision projector. The commands and tools are now in place, but none has been run.
- The embedder switch: backup and SHA-256 of `memory\memory.db`, re-embed in one transaction, row-count and 1024-number check, recall retest.
- Draft-acceptance check for a new MTP head; image-question check for a new projector; Code benchmark and Mode B/C memory checks for a new 9B adapter.

## Sources

- Before: `GamePlan\55-all-bases-pillow-vision-data.md`, `GamePlan\49-trainer-sidecars-design.md`.
- Logs: `logs\pass56-llamacpp-scripts.json`, `logs\pass56-llamacpp-download.log`, `logs\pass56-gguf-install.json`, `logs\pass56-gguf-pip.txt`, `logs\pass56-convert-help.txt`, `logs\pass56-bench-test.txt`, `logs\pass56-vault-check.txt`, `logs\pass56-backup.txt`, `logs\pass56-predeploy-backup.txt`.
- Code/config: `scripts\export_trainer_target.py`, `scripts\export_finetune_model.py`, `config\finetune.json`, `scripts\finetune_bench_test.py`.
