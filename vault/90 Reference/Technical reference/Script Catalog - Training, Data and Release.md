# Script Catalog - Training, Data and Release

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P4.
Folder: `90 Reference\Technical reference\`.

This catalog lists the training, data, download, release and check scripts. A **trainer** is a script that adjusts model weights with a dataset. A **base** is the starting model file in the safetensors format before training. An **adapter** is the small trained file that sits on top of a base. The full lessons are in [[Trainer Engines and Training Data Pipeline]], [[Fine-tune Export, Quantize and Publish]] and [[Release Process and Gate]]. Website scripts are in [[Script Catalog - Website and Features]]; server scripts are in [[Script Catalog - Model, Server and Services]].

## Training engines and helpers

| Script | Job | Related note |
| --- | --- | --- |
| `scripts\bubba_trainer.py` | Main trainer: LoRA or QLoRA fine-tuning of a local safetensors base. | [[Own Trainer Design]] |
| `scripts\bubba_embed_trainer.py` | Embedder trainer: LoRA contrastive fine-tune of the embed model. | [[Trainer Sidecars Build]] |
| `scripts\bubba_rerank_trainer.py` | Reranker trainer: LoRA fine-tune of the rerank model. | [[Trainer Sidecars Build]] |
| `scripts\bubba_mtp_trainer.py` | MTP head trainer for Bubba 4B. | [[Trainer Sidecars Build]] |
| `scripts\bubba_vision_trainer.py` | Vision projector trainer for Bubba 4B. | [[Trainer Sidecars Build]] |
| `scripts\trainer_common.py` | Shared helpers for the sidecar trainers. | [[Trainer Engines and Training Data Pipeline]] |
| `scripts\trainer_data.py` | Builds datasets from local data and holds the data guard and leak check. | [[Fine-tune Data Guard and Leak Check]] |
| `scripts\finetune_service.py` | Fine-tuner service: target list, datasets, starts, control and export plans. | [[Fine-tuner UI Guide]] |
| `scripts\finetune_worker.py` | Fine-tune run worker: runs the trainer command, writes progress and checkpoints. | [[Fine-tune Job Lifecycle]] |

## Data fetch, export and merge

| Script | Job | Related note |
| --- | --- | --- |
| `scripts\fetch_trainer_bases.py` | Fetches the recorded safetensors bases into `training\base\` with manifests and hashes. | [[Trainer Engines and Training Data Pipeline]] |
| `scripts\fetch_public_benchmarks.py` | Fetches official public benchmark data into `benchmarks\data\`. | [[Fine-tune Data Guard and Leak Check]] |
| `scripts\export_trainer_target.py` | Export plan and export path for a finished run, by target. | [[Fine-tune Export, Quantize and Publish]] |
| `scripts\export_finetune_model.py` | Turns a finished adapter into a GGUF model for the website. | [[Fine-tune Export, Quantize and Publish]] |
| `scripts\merge_lora_sharded.py` | Sharded LoRA merge fallback for the 9B base. | [[Fine-tune Export, Quantize and Publish]] |
| `scripts\auto_merge.py` | Auto-merge, snapshots and rollback for the Fine-tuner. | [[Fine-tune Auto-merge, Rollback and Snapshots]] |

## Download, release and public-set checks

| Script or root file | Job | Related note |
| --- | --- | --- |
| `download-bubba.cmd`, `download-bubba.sh` (root) | Fetch the 8 model files with a free-space check, resume of partial files and SHA-256 check. | [[Get the Models With One Script]] |
| `scripts\test_download_scripts.py` | No-network test harness for the two download scripts. | [[Get the Models With One Script]] |
| `scripts\phase1-engine-check.sh`, `scripts\phase1-load-checks.sh` | Phase 1 engine and load check shell helpers. | [[Phase 1 - Build and Server]] |
| `scripts\run_test_battery.py` | Release-gate test battery runner and real test-count writer. | [[Release Process and Gate]] |
| `scripts\history_name_check.py` | Whole-history scan of git objects, paths, refs and pickaxe results for owner names. Prints counts only. | [[Clean Clone, Git LFS and History Hygiene]] |
| `scripts\banned_names_scan_test.py` | Scans tracked text, paths and names for banned product names, the machine name and the private owner first name. | [[Clean Clone, Git LFS and History Hygiene]] |
| `scripts\no_hardcoded_pc_test.py` | Checks that shipped files hold no hard-coded owner drive paths and that a fake-root install blocks nothing. | [[Clean Clone, Git LFS and History Hygiene]] |
| `scripts\notices_test.py` | Checks that every licence notice has its licence text on disk. | [[Licences in Plain Words]] |
| `scripts\website_data_check.py` | Read-only check of the website data folder. | [[Public Data and Privacy]] |
| `scripts\vault_local_only.py` | Lists the local-only log references that are expected to be absent in a clean clone. | [[Clean Clone, Git LFS and History Hygiene]] |
| `scripts\doc_truth_checks.py` | Checks test counts in docs, the ports table, report line references and backup paths. | [[Release Process and Gate]] |

## Example row

Read a row in this catalog like this one:

| Script | Job | Related note |
| --- | --- | --- |
| `scripts\export_finetune_model.py` | Turns a finished adapter into a GGUF model for the website. It reads the run export plan and calls the conversion and quantize steps. | [[Fine-tune Export, Quantize and Publish]] |

For exact options, open the script docstring first. Export plans can be written without loading a model: the plan-only path imports no torch. The vault pass never runs a trainer, an export or a GPU step.

## How a training run moves through the scripts

```
training base + dataset
    |
    v
finetune_service.py (guard, run record, lock)
    |
    v
finetune_worker.py --> bubba_*_trainer.py (real run, training Python)
    |
    v
adapter / checkpoint in the run folder
    |
    v
export_trainer_target.py / export_finetune_model.py / merge_lora_sharded.py
    |
    v
GGUF file in models, or auto_merge.py swaps the active file
```

## Links

- Glossary: [[Words - Training, Benchmarks, Safety and Release]]

- Hub: [[API and Route Reference]]
- Siblings: [[Script Catalog - Model, Server and Services]], [[Script Catalog - Website and Features]], [[Script Catalog - Tests, QA and Proofs]], [[Config Reference]]
- Related: [[Fine-tuning Datasets]], [[Trainer Sidecars Design]], [[Release Notes, HF Upload and Public Set]], [[Clean Clone, Git LFS and History Hygiene]], [[Index]]
