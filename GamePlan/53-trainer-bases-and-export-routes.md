# 53 — Trainer bases on disk and the embed, rerank and 9B export routes

Date: 2026-12-24. Owner request (after commit `cdb45e9`): make the trainer parts real, not just pickable. Four jobs, in order: download the three small bases into their recorded `training\base\...` folders under `the project root`; wire the embedder and reranker conversion path in `scripts\export_trainer_target.py` as plan plus code that runs without torch; add the `--lora` route for the Ornith 9B sidecar to the export code and the picker text; write the docs. Build record before this pass: `GamePlan\52-trainer-sidecars-build.md` (extended at the top with a pass 53 pointer). Matching vault note: [[Trainer Sidecars Build]].

Pass 53 rules kept: no training run, no GPU test, no model load, no torch import, no pip install, no server started for a UI check; only the owner starts training, from the website. Every check was light. Pre-pass backup: `backups\slot3\2026-12-27` (log `logs\pass53-backup.txt`, RESULT: PASS, 214 files). A second backup was taken right before the commits (`backups\slot4\2026-12-26` (rotated out later; history), log `logs\pass53-backup2.txt`).

## 1. Base weights on disk now

One downloader, `scripts\fetch_trainer_bases.py` (new, Python standard library only: `urllib`, `hashlib`, `json`; it does not use `huggingface_hub` and never imports torch). It reads the target entries and their base folders and download sizes from `config\finetune.json`, asks the Hugging Face API for the repo revision and file list at that revision, and for every file:

- resumes an interrupted download from a `.part` file with an HTTP `Range` request;
- checks the final size against the API size;
- computes the SHA-256 of every file into `logs\trainer-bases-download.log` and compares it with the API hash for large (LFS) files;
- writes a manifest per base into `training\base\<folder>\manifest.json` and a copy into `logs\base-manifests\<folder>.json` with the name, source repo, revision, every file with size and SHA-256, the totals, and the match flags.

`--check-only` re-verifies a base against its manifest without using the network; `--targets` picks bases. If a repo or revision from the design did not exist, the script stops on that target, records why in the log and carries on with the others (none failed). All three repos and revisions from report 49 exist:

| Target | Folder on E: | Repo | Revision | Files | Bytes | Weight file (bytes, SHA-256) |
| --- | --- | --- | --- | --- | --- | --- |
| `embedder_06b` | `training\base\Qwen3-Embedding-0.6B` | `Qwen/Qwen3-Embedding-0.6B` | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` | 12 | 1,207,489,041 | `model.safetensors` 1,191,586,416 (`0437e45c94563b09e13cb7a64478fc406947a93cb34a7e05870fc8dcd48e23fd`) |
| `reranker_06b` | `training\base\Qwen3-Reranker-0.6B` | `Qwen/Qwen3-Reranker-0.6B` | `e61197ed45024b0ed8a2d74b80b4d909f1255473` | 14 | 1,207,488,344 | `model.safetensors` 1,191,588,280 (`27cd75a405b9c1b46b59abfd88aaa209e6fed2a1972cde9b70e7659537c5e65b`) |
| `drafter_08b` | `training\base\Qwen3.5-0.8B` | `Qwen/Qwen3.5-0.8B` | `2fc06364715b967f1860aea9cf38778875588b17` | 13 | 1,769,980,465 | `model.safetensors-00001-of-00001.safetensors` 1,746,942,600 (`04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696`) |

Tokenizer hashes are in the manifests and the log (for example embedder `tokenizer.json` 11,423,705 bytes, `def76fb086971c7867b829c23a26261e38d9d74e02139253b38aeb9df8b4b50a`). Total on disk for the three bases: about 4.18 GB; all sizes match and all large-file hashes match the Hugging Face API. No quantization, no conversion, no GPU. `--check-only` on all three returned `ok: true`, `failed: []`.

Picker re-check (`FinetuneService.options()`, light, file sizes only, temp data folder):

| Part | Base present | Status | Can start |
| --- | --- | --- | --- |
| `main_4b` | yes | ready | yes |
| `embedder_06b` | yes | ready | yes |
| `reranker_06b` | yes | ready | yes |
| `drafter_08b` | yes | ready | yes |
| `drafter_2b` | no | weights not downloaded yet | no |
| `sidecar_9b` | no | weights not downloaded yet | no |
| `mtp_4b`, `vision_4b` | yes (4B base) | trainer not built yet (advanced placeholder) | no |

So the three small targets now show weights present and the two remaining downloads still show "weights not downloaded yet".

## 2. Embedder and reranker conversion path

`scripts\export_trainer_target.py` now builds a real plan and run path for `embedding_gguf` and `reranking_gguf` (no torch for plan or check; torch is imported only inside the merge function when the owner actually runs the export):

Steps in the plan, with exact paths and commands:

1. **Merge** (`merge`): load the 1.2 GB base in bf16 on the CPU, merge the LoRA adapter, save safe tensors to `training\merged\<new name>`. Embedder uses the base model class; reranker uses the causal-LM class (its checkpoint has the normal Qwen3 weights and the yes/no score uses the output logits).
2. **Convert** (`command`, needs `training\llama.cpp\convert_hf_to_gguf.py`): `--outtype f16` to `training\gguf\<new name>-BF16.gguf`.
3. **Quantize** (`command`, needs `tools\llama.cpp\b13435\llama-quantize.exe`, present): to Q8_0 at `training\gguf\<new name>-Q8_0.gguf`.
4. **Verify** (`verify`): with `gguf_dump.py` if it is there; otherwise check metadata in the model info view. Embedder: pooling type and 1024 numbers per vector, then one memory search must return 1024 numbers. Reranker: classifier tensors and yes/no labels, then `/v1/rerank` with one known relevant and one irrelevant pair (near-zero scores mean the head is missing).
5. **Copy** (`copy`): `models\<new name>-Q8_0.gguf`, never overwriting an existing file (a name clash adds `-2`, `-3`, ...).
6. **Config** (`config`): the plan reads `config\memory.json` and names the exact edit. Embedder: set `models.embed.path` from the current file to the new file, restart the memory service (embed child on port 8085, `--embedding`, alias `bubba-embed`). Reranker: set `models.rerank.path`, restart the memory service (rerank child on port 8086, `--rerank`, alias `bubba-rerank`).
7. **Re-embed** (embedder only, `reembed`): back up `memory\memory.db` and record its SHA-256, re-embed every chunk in one transaction, check row count and 1024 numbers per vector, run the recall check (18/18 baseline). The reranker plan has no re-embed step.

Switch-back is in the plan: put the old path back in `config\memory.json` and restart the memory service; for the embedder also restore the database backup. The plan lists what is missing under `waiting`: `convert_hf_to_gguf.py` (with Qwen3 embedding/reranker support) is not in `training\llama.cpp` yet, and `gguf_dump.py` is optional. The export run refuses with `status: waiting` while the converter is missing; no tool is built, copied or installed by this pass. The picker and the export result show the same install and switch-back text from `config\finetune.json`.

## 3. Ornith 9B sidecar: LoRA GGUF adapter and sharded merge

`config\finetune.json` (`targets.sidecar_9b.export`) and `scripts\export_trainer_target.py` now describe both routes; the picker card shows the routes text:

- **Primary route `lora_gguf_adapter`**: `convert_lora_to_gguf.py --base <Ornith base> --outtype f16` produces `training\gguf\ornith-<tag>-lora.gguf`, a LoRA GGUF adapter of about 50 to 100 MB. `llama-server --lora` loads it beside the Ornith base GGUF. Install needs a `lora` key in `config\ornith.json` and `--lora` support in `scripts\phase3_slot_config.py` (not built yet), then `python -B scripts\phase3_slot_config.py` and a llama-swap restart. The site then loads `bubba-9b` (Mode B) and `bubba-9b-long` (Mode C) as base plus adapter. Switch-back: remove the `lora` key or restore the old `config\ornith.json` and regenerate. Note: Mode C is already tight (about 949 MiB free on the 12 GB card), so the adapter has to be evaluated before keeping it.
- **Fallback route `sharded_merge`**: merge one block group at a time in a script (`scripts\merge_lora_sharded.py`, not built) so RAM stays under 32 GB, save shards to disk, convert, quantize Q4_K_M, add a new Ornith entry. Never a normal bf16 merge on this PC (about 38.6 GB RAM needed).

No merge runs. The plan lists `convert_lora_to_gguf.py` (not in `training\llama.cpp`), the `--lora` generator/config option and the sharded merge script as waiting.

## 4. Tests and checks (light only)

- Pre-edit backup: `backups\slot3\2026-12-27`, PASS (log `logs\pass53-backup.txt`); pre-commit backup: `backups\slot4\2026-12-26` (rotated out later; history) (log `logs\pass53-backup2.txt`).
- `python -B -m py_compile` on the touched scripts: pass.
- `python -B scripts\fetch_trainer_bases.py --targets embedder_06b reranker_06b drafter_08b --check-only`: `ok: true`, `failed: []` (log `logs\pass53-check-only.txt`).
- Picker re-check above: three ready, two "weights not downloaded yet", two placeholders.
- `python -B scripts\finetune_bench_test.py`: **PASS 94/94** (was 88/88; 6 new checks): picker base status matches disk for every target; the three small targets are trainer-ready and their status follows disk; the 9B picker export text names the `convert_lora_to_gguf` route, the sharded merge and "never a normal bf16 merge"; export plans for `embedder_06b`, `reranker_06b` and `sidecar_9b` were built with `--plan-only` while a fake `torch` module on the path would abort any import, proving the plan path loads no torch. The embed plan check looks at the merge/command/config/reembed steps, the Q8_0 model file under `models`, the real current `models.embed.path` from `config\memory.json` and the converter waiting text; the rerank check looks at `models.rerank.path`, no re-embed step and the classifier-head verify text; the 9B check looks at both routes in order, `--lora` text, adapter filename and waiting list.
- `python -B scripts\phase2_vault_check.py`: **PASS** (46 notes, 297 public files, 1700 log refs, 0 hits; log `logs\pass53-vault-check.txt`). Three older reports (47, 48, 50) cited backup slots that the 5-slot rotation reused this pass; each got a one-line note saying the copy was rotated away and kept as history, so the cited-backup-path check passes.

No GPU was used. No model was loaded. No training run or export run was started. No server was started; the picker check called the real service class on a temp folder.

## What is on disk per part now, and what is still missing

| Part | On disk now | Still missing |
| --- | --- | --- |
| Main 4B | `training\base\Qwen3.5-4B` (9.32 GB, from pass 51) | first GPU smoke run; converter scripts in `training\llama.cpp` for chat export |
| Embedder 0.6B | `training\base\Qwen3-Embedding-0.6B` (1.21 GB, 12 files, manifest + hashes, check-only pass) | first GPU run; `convert_hf_to_gguf.py` with Qwen3 embedding support in `training\llama.cpp`; re-embed step at switch time |
| Reranker 0.6B | `training\base\Qwen3-Reranker-0.6B` (1.21 GB, 14 files, manifest + hashes, check-only pass) | first GPU run; `convert_hf_to_gguf.py` with Qwen3 reranker support in `training\llama.cpp` |
| Drafter 0.8B | `training\base\Qwen3.5-0.8B` (1.77 GB, 13 files, manifest + hashes, check-only pass) | first GPU run; converter scripts for chat export |
| Drafter 2B | nothing (not downloaded) | `Qwen3.5-2B` download (4.55 GB), then first GPU run |
| Ornith 9B sidecar | nothing (not downloaded); export plan with both routes wired | `Ornith-1.5-9B` download (19.31 GB), `convert_lora_to_gguf.py`, `--lora` in `scripts\phase3_slot_config.py` and `config\ornith.json`, sharded merge script, first GPU run |
| MTP head, Vision projector | 4B base present | trainers and export not built |

## Waits for the owner

- Every real training run (first GPU smoke per trainer, started from the website by the owner only).
- Any tool build or install: copying the llama.cpp converter scripts into `training\llama.cpp`, adding the `--lora` option to the config generator, and the `peft`/`transformers` merge for embed/rerank (already in `{python}`, used only at export time).
- The two larger downloads: drafter 2B (`Qwen3.5-2B`, 4.55 GB) and Ornith 9B (`Ornith-1.5-9B`, 19.31 GB); the downloader can fetch them with `python -B scripts\fetch_trainer_bases.py --targets drafter_2b sidecar_9b`.
- The embedder switch: backup and re-embed of `memory\memory.db`.

## Sources

- Before: `GamePlan\52-trainer-sidecars-build.md`; design `GamePlan\49-trainer-sidecars-design.md`.
- Logs: `logs\trainer-bases-download.log`, `logs\pass53-check-only.txt`, `logs\base-manifests\*.json`, `logs\pass53-bench-test.txt`, `logs\pass53-backup.txt`, `logs\pass53-backup2.txt`.
- Code: `scripts\fetch_trainer_bases.py`, `scripts\export_trainer_target.py`, `config\finetune.json`, `scripts\finetune_bench_test.py`.
