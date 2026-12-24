# 55 — Last two bases on disk, Pillow installed, vision data path, all eight parts startable

Date: 2026-12-24. Owner request (after commit `1beb731`): every one of the eight parts can be started from the site. Four jobs: (1) download `Qwen3.5-2B` (drafter 2B) and `Ornith-1.5-9B` (sidecar 9B) with `scripts\fetch_trainer_bases.py` into their recorded `training\base\...` folders, resume-safe, sizes and SHA-256 verified, manifest per base, stop on one if a repo or revision does not resolve; then `--check-only` on all bases and a picker re-check; (2) install Pillow into `E:\venvs\bubba` (one small pip install, `--no-cache-dir`, cache under `training\cache`, record version and wheel hash); (3) add `--kind vision` to `scripts\trainer_data.py` (folder of images plus captions file, every image opened with Pillow) and a tiny 2-image sample set under `training\data\vision-sample\`; (4) picker and docs so all targets without a real blocker can start, with exact reasons for any refusal. Before: `GamePlan\54-mtp-vision-lora-and-sharded-merge.md`. Matching vault note: [[Trainer Sidecars Build]].

Hard rules kept: no training run, no GPU test, no model load, no torch import in checks, no server started, no build or compile. Downloads and the Pillow install were allowed and are the only new things on disk. Pre-commit backup: `backups\slot1\2026-12-26` (rotated away later; history only; log `logs\pass55-backup.txt`). `training\` and `logs\` stay out of git.

## 1. Bases on disk now

Both repos and revisions resolved on Hugging Face; nothing was skipped. Downloaded one after the other with `python -B scripts\fetch_trainer_bases.py --targets drafter_2b sidecar_9b` (log `logs\trainer-bases-download.log`), resume by `.part` + Range, per-file size check, SHA-256 log, manifest in the base folder and in `logs\base-manifests\`.

| Part | Folder on E: | Repo | Revision | Files | Total bytes | Weight file (bytes, SHA-256) |
| --- | --- | --- | --- | --- | --- | --- |
| `drafter_2b` | `training\base\Qwen3.5-2B` | `Qwen/Qwen3.5-2B` | `15852e8c16360a2fea060d615a32b45270f8a8fc` | 13 | 4,571,274,023 | `model.safetensors-00001-of-00001.safetensors` 4,548,221,488 (`aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1`) |
| `sidecar_9b` | `training\base\Ornith-1.5-9B` | `ornith-ai/Ornith-1.5-9B` | `489cb97981b8654bcfcf30ce1f94ed1b62e07b53` | 18 | 19,331,002,593 | `model-00001-of-00004.safetensors` 4,911,674,496 (`7cf17ccbef5108b40d3b5f6418d4ef1a1c2f2a9c96791be893f4d510cfa966e4`); `-00002` 4,954,211,152 (`d78128c42a7de727b3becbe25d78b3374729abc0635bbb822f66f675107df3c2`); `-00003` 4,988,356,912 (`5503caeb27904e56c5f8e4d62a37282da79ed41d6dc2da0ae57b135460c8cdf2`); `-00004` 4,452,061,304 (`d3faa4ac32ae58dca23480832953edf26f0016b65ac7e0702feeb59a6c73eb2b`) |

Both manifests report `all_sizes_match: true` and `all_lfs_hashes_match: true`. `--check-only` on the five manifest bases (embedder, reranker, drafter 0.8B, drafter 2B, Ornith 9B): `ok: true`, `failed: []`, all sizes and large-file hashes match (log `logs\pass55-check-only.txt`).

All bases on disk now: main 4B (9.32 GB, pass 51; MTP head and vision projector live inside it), embedder 0.6B (1.21 GB), reranker 0.6B (1.21 GB), drafter 0.8B (1.77 GB), drafter 2B (4.55 GB), Ornith 9B (19.31 GB).

## 2. Pillow install

`PIP_CACHE_DIR=E:\Bubba\training\cache\pip E:/venvs/bubba/Scripts/python.exe -m pip install --no-cache-dir Pillow --report logs\pass55-pillow-install.json` (output `logs\pass55-pillow-pip.txt`, record `logs\pass55-pillow.log`).

- Version: Pillow **13.0.0** (`PIL.__version__` = 13.0.0, dist 13.0.0); `from PIL import Image`, `Image.open` works.
- Wheel: `pillow-13.0.0-cp312-cp312-win_amd64.whl`, SHA-256 `ff3fe9eb621fbb9db4c4be33ab946f6bac5f98ab50ca8d3260503653656c961b`.
- Nothing else was installed. The `vision_4b` blocker ("Pillow is not installed in the training Python") is gone: the service's file check finds `PIL` in the training Python's site-packages, and the picker now shows `vision_4b` ready.

## 3. Vision data path

`scripts\trainer_data.py` gains `--kind vision`: reads a folder of images plus a captions file (`--images-dir`, `--captions`, optional `--prompt`, default "Describe this image."). Each caption line is "file name, then caption" (`name.png, caption` or `name.png caption`; lines starting with `#` are skipped). For every line it checks the file name ends in PNG/JPEG/WEBP/BMP, the file exists in the folder, and the image opens with Pillow (`verify()` then a fresh open for size). Output JSONL rows have `image` (absolute path), `prompt`, `answer` (the caption) and `size`; the trainer reads them through `load_image_rows`. Uncaptioned image files in the folder are reported in the note (not an error). A bad image line stops with a plain "does not open with Pillow" message. The existing `--kind images` (validate rows JSONL) stays.

Sample set: `training\data\vision-sample\` (no download; 2 tiny drawn PNGs): `red-square.png` (64x48), `blue-square.png` (48x64), `captions.txt` (2 lines + one comment), `README.md` (what to put there: real images PNG/JPEG/WEBP/BMP with long side 512 px or less, captions file format, the build command). Tested with the training Python: `--kind vision` produced 2 rows, both images opened with Pillow. The owner replaces the sample with real images later.

## 4. Picker and targets after this pass

Light picker re-check (`FinetuneService.options()`, temp data folder):

| Part | Weights present | Trainer ready | Can start | Status |
| --- | --- | --- | --- | --- |
| `main_4b` | yes (9.32 GB) | yes | yes | ready |
| `embedder_06b` | yes (1.21 GB) | yes | yes | ready |
| `reranker_06b` | yes (1.21 GB) | yes | yes | ready |
| `drafter_08b` | yes (1.77 GB) | yes | yes | ready |
| `drafter_2b` | yes (4.55 GB) | yes | yes | ready |
| `sidecar_9b` | yes (19.31 GB) | yes | yes | ready |
| `mtp_4b` | yes (MTP tensors in the 4B base) | yes | yes | ready |
| `vision_4b` | yes (projector in the 4B base) | yes | yes | ready |

All eight parts show weights present, no blockers, and can be started from the website. `sidecar_9b` stays `runs_on_pc: false` (QLoRA only at 512 to 1024 tokens; export through the `--lora` adapter or sharded merge). The picker card `dataset_hint` for vision now names the `--kind vision` command and the 2-image sample set; the `sidecar_9b` note names the `config\ornith.json` `lora` key. No target refuses for a missing base or missing trainer any more; the only refusals left are real ones at run time (dataset shape, VRAM, missing converter at export).

## 5. Checks (light only)

- `python -B -m py_compile` on the changed scripts: pass.
- `python -B scripts\fetch_trainer_bases.py --targets embedder_06b reranker_06b drafter_08b drafter_2b sidecar_9b --check-only`: `ok: true`, `failed: []` (log `logs\pass55-check-only.txt`).
- `python -B scripts\finetune_bench_test.py`: **PASS 105/105** (was 102/102; 3 new checks): all eight targets report weights present with bytes > 0; all eight can start with status ready and no blockers; `--kind vision` builds 2 rows from a temp folder (absolute image paths, captions as answers, sizes), reports 2 uncaptioned images (extra.png and bad.png), rejects a broken image with "does not open with Pillow", and builds 2 rows from `training\data\vision-sample`; the sample folder has captions, README and 2 PNGs.
- `python -B scripts\phase2_vault_check.py`: **PASS** (46 notes, 304 public files, 1702 log refs, 0 hits; log `logs\pass55-vault-check.txt`).
- `E:\venvs\bubba` import check: Pillow 13.0.0 only (`logs\pass55-pillow-import.txt`).

No GPU was used. No model was loaded. No training run or export or merge was started, no server was started.

## What still waits for the owner

- Every real training run, started from the website by the owner only (first GPU smoke per trainer; MTP and vision smoke tests before full runs).
- Every build: the llama.cpp converter scripts in `training\llama.cpp` (chat, embed/rerank, `--mtp`, `--mmproj`, `convert_lora_to_gguf.py`), running the config generator with a real `--ornith-lora` adapter, any real sharded merge.
- Real images for the vision trainer (replace the 2-image sample).
- The embedder switch: backup and hash of `memory\memory.db`, re-embed in one transaction, row-count and 1024-number check, recall retest.
- Draft-acceptance check for a new MTP head; image-question check for a new vision projector.

## Sources

- Before: `GamePlan\54-mtp-vision-lora-and-sharded-merge.md`, `GamePlan\53-trainer-bases-and-export-routes.md`.
- Logs: `logs\trainer-bases-download.log`, `logs\base-manifests\Qwen3.5-2B.json`, `logs\base-manifests\Ornith-1.5-9B.json`, `logs\pass55-check-only.txt`, `logs\pass55-pillow.log`, `logs\pass55-pillow-install.json`, `logs\pass55-pillow-import.txt`, `logs\pass55-bench-test.txt`, `logs\pass55-backup.txt`.
- Code/config: `scripts\trainer_data.py`, `config\finetune.json`, `scripts\finetune_bench_test.py`.
