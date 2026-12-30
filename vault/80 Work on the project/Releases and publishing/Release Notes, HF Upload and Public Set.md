# Release Notes, HF Upload and Public Set

Status: written 2026-12-29 for vault batch 2. Level: Maintainer. Path: P4.
Folder: `80 Work on the project\Releases and publishing\`.

The **release pack** is the set of four documents that describe the first public release:
`GamePlan\RELEASE-NOTES-2026-12-30.md`, `GamePlan\HF-UPLOAD-2026-12-30.md`,
`GamePlan\HF-MODEL-CARD.md` and `GamePlan\RELEASE-DAY-CHECKLIST.md`. **HF** means Hugging Face, the
model hosting site. The **public set** is the part of the repo and the model files that may go out
to other people. Everything else stays local.

## What the release pack holds

| Document | Purpose |
| --- | --- |
| `RELEASE-NOTES-2026-12-30.md` | The release story: what BubbaAI is, the models and file sizes, the six specialities, how to start, the eight benchmark suites, what is proven and what is not, features and licence line. |
| `HF-UPLOAD-2026-12-30.md` | The exact Hugging Face upload list, staging commands, the files that must not go, and the Git LFS push steps. |
| `HF-MODEL-CARD.md` | The public model card for the Hugging Face model repo: files, how to run with BubbaAI, base models and licences, what was tested and what was not. |
| `RELEASE-DAY-CHECKLIST.md` | The seven step release-day order with the exact command and the decisions only MrBubba can make. |

The HEAD hash lines in the notes and upload list are filled at release time. The public project
repo is `https://github.com/RNGBubba/Bubba-Ultra-Hybrid`, pushed on 2026-12-30 with `main` and full
history (`65c9de9`, then the model card URL fix `d286aeb`), public, with 54 real Git LFS DLLs.
The two licence confirmations and the revenue cap are still open for MrBubba.

## The two upload targets

1. **Hugging Face model repos:** the 8 shipped `.gguf` files split across the four public Bubba
   Family repos (`MrBubbaJ/Bubba-4B`, `MrBubbaJ/Bubba-9B`, `MrBubbaJ/Bubba-Drafters`,
   `MrBubbaJ/Bubba-Memory`), each with the model card as `README.md` and the licence files
   (`LICENSE`, `NOTICE`, `MODEL-LICENCES.md`, and `LICENSES\models\*` under `licences/`).
   They hold no project tree and no tool programs.
2. **GitHub project repo:** the tracked project tree, pushed with Git LFS so the 54 DLLs arrive as
   real files. A GitHub-style ZIP download gives pointer files instead of the DLLs. See
   [[Clean Clone, Git LFS and History Hygiene]].

## The 8 model files vs the 9th local file

`MODEL-LICENCES.md` lists the 8 shipped `.gguf` files with their sizes and licences. The local
disk also holds a 9th file, `models\qwen2.5-0.5b-instruct-q4_k_m.gguf` (491,400,032 bytes). It is
a local test file. It is not part of the download, not in the licence list and must never be
uploaded. The 8 shipped files total 12,707,151,680 bytes; see
[[Get the Models With One Script]].

## What is public and what stays local

Public files include the root text files, `scripts\`, `config\`, `website\`, `vault\`, `GamePlan\`,
`LICENSES\`, `NOTICE`, `LICENSE` and `.gitignore`, plus the tracked tool files and the 6
public-style sample files under `benchmarks\data\`.

| Stay local (never upload) | Reason |
| --- | --- |
| `models\` `.gguf` files (except the 8 on the HF list) | Large files; the 9th is a local test file |
| `config\setup.json`, `config\serving-auth.json`, `config\llama-swap.runtime.yaml`, `config\user-models\`, `config\phase*-snapshots\` | Local answers, keys, runtime config, user models and snapshots |
| `private\` | MrBubba's private scope and rules |
| `logs\`, `backups\`, `tmp\`, `data\`, `website\data\` | Local logs, backups, scratch, chats, themes, usage and service data |
| `training\`, `BaseResearch\`, `benchmarks\vendor\`, `benchmarks\runs\` | Local training files, research, packages and runs |
| `memory\`, `graph\`, `jspace\` | Live databases and workspaces |
| `model\`, `temp\`, `python-packages\` | First-start runtime folders |
| `vault\.obsidian\`, `GamePlan\.obsidian\`, `.cloud-attachments\`, `.freebuff\` | Editor and tool state |
| Any `.env`, token, key or unlisted `.gguf` | Secrets and unlisted files |

The full table is in `GamePlan\HF-UPLOAD-2026-12-30.md` section 3. `START.md` section "What is not
included" has the same list in plain words. The website data check script is
`scripts\website_data_check.py`.

## Licences and notices

- The project's own scripts, website and docs use the MIT License (`LICENSE`).
- The tools keep their own licences: llama.cpp b13435 MIT, llama-swap v284 MIT, the NVIDIA CUDA
  runtime under its EULA, OpenSSL 3.0.16 under Apache-2.0, and the other embedded notices.
- The six shipped models keep their upstream licences; the licence text and copyright notice sit
  under `LICENSES\models\`, with the download repo named beside each. `NOTICE` and `NOTICE`-linked
  files carry the required attribution.
- The revenue cap is not set yet. MrBubba must decide any cap before publishing. See
  [[Licences in Plain Words]].

## Verify a public clone before release

1. Clone the repo into a fresh folder with Git LFS installed. See
   [[Clean Clone, Git LFS and History Hygiene]].
2. Run `python -B scripts\phase2_vault_check.py`. It must print `RESULT: PASS`.
3. Run `python -B scripts\banned_names_scan_test.py`. It must pass.
4. Run `python -B scripts\notices_test.py`. It must pass.
5. Count the LFS files: `git lfs ls-files | wc -l` must print `54`.
6. Check that no local-only folder exists in the clone (`logs\`, `backups\`, `private\`,
   `BaseResearch\`, `website\data\`, `models\`, `training\`) unless first start created it.
7. Check the 8 model files match the sizes and SHA-256 values in `START.md` section 4.

## Release subset flow

```
local repo (tracked public files + Git LFS DLLs)
        |
        +--> public project tree ---> GitHub repo (with 54 LFS DLLs)
        |
        +--> 8 GGUF + model card + licence files ---> Hugging Face model repo
        |
        +--> local-only folders (logs, data, backups, private, training, models)
                 |
                 v
             stay on this PC, never uploaded

release pack (notes, upload list, model card, checklist)
        |
        v
MrBubba reads, decides, signs: publish
```

## HF upload result (2026-12-30)

The upload pass ran as `MrBubbaJ`. The 8 GGUF files (12,707,151,680 bytes) are public,
verified by size and oid, split across four repos named by what each holds, with the
model card and licence set in each:

- https://huggingface.co/MrBubbaJ/Bubba-4B — 4B main, MTP head, image projector
- https://huggingface.co/MrBubbaJ/Bubba-9B — 9B coding sidecar
- https://huggingface.co/MrBubbaJ/Bubba-Drafters — Bubba 0.8B and Bubba 2B (drafter models)
- https://huggingface.co/MrBubbaJ/Bubba-Memory — Bubba Embed 0.6B and Bubba Rerank 0.6B (memory models)

The earlier wrongly named repo was renamed to `Bubba-Drafters` and the two memory files
were moved to `Bubba-Memory`; it is gone and no duplicate repo remains.
No model is MoE. The model card names the four repos (family overview); the licence and
notice files went up as at HEAD (with `MODEL-LICENCES.md` updated to name the four repos).
The stray 9th GGUF was not uploaded. The model card on all four repos was re-uploaded on
2026-12-30 with the project clone URL `https://github.com/RNGBubba/Bubba-Ultra-Hybrid` in place of
the `<repo-url>` placeholder; the two open licence confirmations and the unset revenue cap stay in
the card as owner items. Full file table, oids and open owner items: `GamePlan/hf-upload-result.md`.

## Links

- [[Release Process and Gate]]
- [[Clean Clone, Git LFS and History Hygiene]]
- [[Licences in Plain Words]]
- [[Get the Models With One Script]]
- [[Models and Endpoints]]
- [[Fresh Project - Stack]]
- [[Words - Training, Benchmarks, Safety and Release]]
- [[Index]]
