# Model licences

Checked 2026-12-29. This file covers the six shipped models, their GGUF download repositories and the like-sized model used for comparison. The 8 GGUF files download from the four public Bubba Family repos: `MrBubbaJ/Bubba-4B`, `MrBubbaJ/Bubba-9B`, `MrBubbaJ/Bubba-Drafters` and `MrBubbaJ/Bubba-Memory`; the table names each repo beside its upstream GGUF source.

## Licence texts now stored

- Every shipped model has its upstream licence text and copyright notice stored under `LICENSES/models/`; `LICENSES/models/README.md` names the GGUF download repo beside each and gives the exact source URL and fetch date (2026-12-21).
- The model download gives the 8 `.gguf` files listed below; no licence file came with them:
  - `Qwen3.5-4B-Q4_K_M.gguf`, 3,032,091,584 bytes, Apache-2.0 (Bubba 4B main model)
  - `mtp-Qwen3.5-4B-Q4_0.gguf`, 436,417,984 bytes, Apache-2.0 (Bubba 4B MTP head)
  - `mmproj-Qwen3.5-4B-Q8_0.gguf`, 366,894,560 bytes, Apache-2.0 (Bubba 4B vision projector)
  - `Qwen3.5-0.8B-Q4_K_M.gguf`, 532,517,120 bytes, Apache-2.0 (Bubba 0.8B drafter)
  - `Qwen3.5-2B-Q4_K_M.gguf`, 1,280,835,840 bytes, Apache-2.0 (Bubba 2B drafter)
  - `Ornith-1.5-9B-Q4_K_M.gguf`, 5,780,090,816 bytes, MIT (Bubba 9B)
  - `Qwen3-Embedding-0.6B-Q8_0.gguf`, 639,150,592 bytes, Apache-2.0 (Bubba Embed 0.6B)
  - `qwen3-reranker-0.6b-q8_0.gguf`, 639,153,184 bytes, Apache-2.0 (Bubba Rerank 0.6B)
- Any other `.gguf` file that a user or the developer adds to a local `models\` folder is not part of the download and is not in this licence list.
- The GGUF files are quantized files published by the named Hugging Face repositories. This project uses them as downloaded and did not modify them.
- The upstream model card licence labels were read 2026-12-17.

## Renamed, files unchanged, changes made

- Bubba 4B is a display name for Qwen3.5-4B. Files: `Qwen3.5-4B-Q4_K_M.gguf`, `mtp-Qwen3.5-4B-Q4_0.gguf` and `mmproj-Qwen3.5-4B-Q8_0.gguf` (all from upstream `ggml-org/Qwen3.5-4B-GGUF`, used as downloaded).
- The other Bubba names are display names for the upstream models listed in `NOTICE` and below.
- Changes made: display names, prompts, config files and the local services of this project.
- No changes were made to the weights, architecture, tokenizer or GGUF files.

## Licence by model (card labels read 2026-12-17; licence texts fetched 2026-12-21)

| Bubba name | Upstream model | Licence listed on the card | Copyright / notice | Licence text on disk | GGUF download repo | Card link |
| --- | --- | --- | --- | --- | --- | --- |
| Bubba 4B | Qwen3.5-4B | Apache-2.0 | Copyright 2026 Alibaba Cloud | Yes: `LICENSES/models/Qwen3.5-4B-APACHE-2.0.txt` | `MrBubbaJ/Bubba-4B` (upstream `ggml-org/Qwen3.5-4B-GGUF`) | https://huggingface.co/Qwen/Qwen3.5-4B |
| Bubba 0.8B | Qwen3.5-0.8B | Apache-2.0 | Copyright 2026 Alibaba Cloud | Yes: `LICENSES/models/Qwen3.5-0.8B-APACHE-2.0.txt` | `MrBubbaJ/Bubba-Drafters` (upstream `unsloth/Qwen3.5-0.8B-GGUF`) | https://huggingface.co/Qwen/Qwen3.5-0.8B |
| Bubba 2B | Qwen3.5-2B | Apache-2.0 | Copyright 2026 Alibaba Cloud | Yes: `LICENSES/models/Qwen3.5-2B-APACHE-2.0.txt` | `MrBubbaJ/Bubba-Drafters` (upstream `unsloth/Qwen3.5-2B-GGUF`) | https://huggingface.co/Qwen/Qwen3.5-2B |
| Bubba 9B | Ornith-1.5-9B | MIT | Copyright (c) 2026 deepreinforce.ai | Yes: `LICENSES/models/Ornith-1.5-9B-MIT.txt` | `MrBubbaJ/Bubba-9B` (upstream `ornith-ai/Ornith-1.5-9B-GGUF`) | https://huggingface.co/ornith-ai/Ornith-1.5-9B |
| Bubba Embed 0.6B | Qwen3-Embedding-0.6B | Apache-2.0 | Copyright 2024 Alibaba Cloud (base model licence) | Yes: `LICENSES/models/Qwen3-Embedding-0.6B-APACHE-2.0.txt` | `MrBubbaJ/Bubba-Memory` (upstream `Qwen/Qwen3-Embedding-0.6B-GGUF`) | https://huggingface.co/Qwen/Qwen3-Embedding-0.6B |
| Bubba Rerank 0.6B | Qwen3-Reranker-0.6B | Apache-2.0 | Copyright 2024 Alibaba Cloud (base model licence) | Yes: `LICENSES/models/Qwen3-Reranker-0.6B-APACHE-2.0.txt` | `MrBubbaJ/Bubba-Memory` (upstream `ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF`) | https://huggingface.co/Qwen/Qwen3-Reranker-0.6B |
| Gemma 3 4B (comparison only, not shipped) | google/gemma-3-4b-it | Gemma Terms of Use (not Apache 2.0) | — | No (not shipped) | — | https://ai.google.dev/gemma/terms |

## Notes on the stored texts

- **Qwen3.5-4B, 0.8B, 2B:** Apache-2.0 text fetched from each `Qwen/Qwen3.5-*` repo `LICENSE` (HTTP 200 on 2026-12-21; the three files are byte-identical, SHA-256 `bbedc3fda3305820b977265f01b8619d87570a6739de3a5582c3464840f1e57a`); the appendix reads "Copyright 2026 Alibaba Cloud".
- **Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B:** their cards say `apache-2.0` with `base_model: Qwen/Qwen3-0.6B-Base`. Their own Hugging Face repos have no `LICENSE` file (HTTP 404 on 2026-12-21). The stored text is the base model repo `Qwen/Qwen3-0.6B-Base` `LICENSE` (HTTP 200; SHA-256 `832dd9e00a68dd83b3c3fb9f5588dad7dcf337a0db50f7d9483f310cd292e92e`; "Copyright 2024 Alibaba Cloud"). **TODO (owner):** confirm with Qwen whether a separate copyright or attribution wording applies to these two models.
- **Ornith-1.5-9B:** the card says `license: mit`; the card's `license_link` (`https://huggingface.co/ornith-ai/Ornith-1.5-9B/blob/main/LICENSE`) returns HTTP 404 on 2026-12-21 and the repo has no `LICENSE` file. The real upstream licence text is in the publisher's GitHub repo `https://github.com/ornith-ai/Ornith-1` (`LICENSE`, MIT License, `Copyright (c) 2026 deepreinforce.ai`; fetched 2026-12-21; the repo README says both generations are MIT licensed).
- **Qwen3.5 and Gemma 4 obligations:** the Ornith card says Ornith-1.0 was developed on top of Qwen3.5 and Gemma 4. Both are Apache-2.0: Qwen3.5 licence stored above; Gemma 4 card `https://huggingface.co/google/gemma-4-31B-it` and licence page `https://ai.google.dev/gemma/docs/gemma_4_license` state Apache License 2.0 (read 2026-12-21). Apache-2.0 section 4 duties that apply if those upstream works are redistributed: give recipients a copy of the licence; keep copyright, patent, trademark and attribution notices; state significant changes; include any upstream NOTICE file text. **TODO (owner):** confirm with the Ornith publisher which Qwen3.5 / Gemma 4 notices, if any, apply to Ornith-1.5-9B.
- **Gemma 3 4B** is used for comparison only and is not shipped; no licence text is stored for it.

## Revenue cap

No revenue cap has been set for this project: no amount or wording exists in the project today.
The owner must decide the revenue-cap terms before publishing.
The MIT licence for our own scripts, website and docs (`LICENSE`) sets no revenue cap of its own.
The upstream model licence texts are stored under `LICENSES/models/` for the owner to read with the revenue-cap decision.

## What to do before publishing

1. Owner: decide the revenue-cap terms (none is set today).
2. Owner: confirm the two model-licence TODO items above (embedding/reranker attribution wording; Ornith upstream Qwen3.5/Gemma 4 notices).
3. Owner: read the NVIDIA CUDA EULA redistribution terms before publishing.

## Not model licences: FreeDive speech models

FreeDive is a separate optional computer-use helper (MIT; see `NOTICE` and `LICENSES/FreeDive-LICENSE.txt`). Its speech-to-text models are not shipped in FreeDive's repository and are not shipped here: FreeDive downloads them from Hugging Face on the user's PC. Their licences are not in FreeDive's repository and were not checked for this project. If this project ever ships those model files, check their licences and add them here first.

Pass 104b ships FreeDive's Python runtime and pinned Python libraries (not models) under `tools/freedive/vendor/`; their licences are listed in `NOTICE` (Python PSF licence in `LICENSES/Python-3.12.10-LICENSE.txt`, wheel metadata in the wheels). No model files are added.
