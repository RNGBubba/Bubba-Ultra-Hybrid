# BubbaAI models

BubbaAI is a local AI assistant that runs on one Windows PC. The project gives the
upstream models its own display names ("Bubba 4B", "Bubba 0.8B", "Bubba 2B",
"Bubba 9B", "Bubba Embed 0.6B", "Bubba Rerank 0.6B"). The GGUF files are used as
downloaded and are not modified. Changes made by this project: display names, prompts,
config files and local services. No changes were made to the weights, architecture,
tokenizer or any GGUF file.

## Files

| Bubba name | Upstream model | Quant | File name | Bytes | Licence |
| --- | --- | --- | --- | ---: | --- |
| Bubba 4B (main brain) | Qwen3.5-4B | Q4_K_M | `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | Apache-2.0 |
| Bubba 4B MTP head | Qwen3.5-4B | Q4_0 | `mtp-Qwen3.5-4B-Q4_0.gguf` | 436,417,984 | Apache-2.0 |
| Bubba 4B image projector | Qwen3.5-4B | Q8_0 | `mmproj-Qwen3.5-4B-Q8_0.gguf` | 366,894,560 | Apache-2.0 |
| Bubba 0.8B (drafter slot, default) | Qwen3.5-0.8B | Q4_K_M | `Qwen3.5-0.8B-Q4_K_M.gguf` | 532,517,120 | Apache-2.0 |
| Bubba 2B (drafter slot, other choice) | Qwen3.5-2B | Q4_K_M | `Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 | Apache-2.0 |
| Bubba 9B (coding sidecar) | Ornith-1.5-9B | Q4_K_M | `Ornith-1.5-9B-Q4_K_M.gguf` | 5,780,090,816 | MIT |
| Bubba Embed 0.6B (memory) | Qwen3-Embedding-0.6B | Q8_0 | `Qwen3-Embedding-0.6B-Q8_0.gguf` | 639,150,592 | Apache-2.0 |
| Bubba Rerank 0.6B (memory) | Qwen3-Reranker-0.6B | q8_0 | `qwen3-reranker-0.6b-q8_0.gguf` | 639,153,184 | Apache-2.0 |

Total: **12,707,151,680 bytes** (8 files, about 12.71 GB).

The 8 model files above are split across four public repositories of the Bubba Family:
`MrBubbaJ/Bubba-4B` (Bubba 4B main model, MTP head and image projector),
`MrBubbaJ/Bubba-9B` (Bubba 9B coding sidecar), `MrBubbaJ/Bubba-Drafters`
(the drafter models: Bubba 0.8B and Bubba 2B) and `MrBubbaJ/Bubba-Memory`
(the memory models: Bubba Embed 0.6B and Bubba Rerank 0.6B). Each repository
holds its listed model files and this same card and licence set. No other `.gguf` file is part of this set; any other local `.gguf`
file is not part of the download and not in the licence list.

## How to run with BubbaAI

1. Clone the BubbaAI repo with Git LFS (`git lfs install`, then `git clone <repo-url>`;
   `<repo-url>` is an **[OWNER ITEM]** placeholder until the owner publishes the project repo).
2. Put these 8 files in the `models` folder with their exact names, or run the project
   download script (`download-bubba.cmd` on Windows, `bash download-bubba.sh` on
   Linux/macOS).
3. Run `Start-Bubba.cmd` on Windows. Open `http://127.0.0.1:8089` and choose
   `bubba-4b` in Chat (or use Modes A to D). llama-swap listens on
   `http://127.0.0.1:8080`.

The model ids and modes are configured by the BubbaAI project; this repository hosts
the model files and the licence/notice files (this `README.md`, `LICENSE`, `NOTICE`,
`MODEL-LICENCES.md` and the texts under `licences/`).

## Base models and licences

| Bubba name | Upstream model | Licence | Copyright / notice | Upstream card |
| --- | --- | --- | --- | --- |
| Bubba 4B | `Qwen/Qwen3.5-4B` | Apache-2.0 | Copyright 2026 Alibaba Cloud | https://huggingface.co/Qwen/Qwen3.5-4B |
| Bubba 0.8B | `Qwen/Qwen3.5-0.8B` | Apache-2.0 | Copyright 2026 Alibaba Cloud | https://huggingface.co/Qwen/Qwen3.5-0.8B |
| Bubba 2B | `Qwen/Qwen3.5-2B` | Apache-2.0 | Copyright 2026 Alibaba Cloud | https://huggingface.co/Qwen/Qwen3.5-2B |
| Bubba 9B | `ornith-ai/Ornith-1.5-9B` | MIT | Copyright (c) 2026 deepreinforce.ai | https://huggingface.co/ornith-ai/Ornith-1.5-9B |
| Bubba Embed 0.6B | `Qwen/Qwen3-Embedding-0.6B` | Apache-2.0 | Copyright 2024 Alibaba Cloud (base model `Qwen/Qwen3-0.6B-Base` licence) | https://huggingface.co/Qwen/Qwen3-Embedding-0.6B |
| Bubba Rerank 0.6B | `Qwen/Qwen3-Reranker-0.6B` | Apache-2.0 | Copyright 2024 Alibaba Cloud (base model `Qwen/Qwen3-0.6B-Base` licence) | https://huggingface.co/Qwen/Qwen3-Reranker-0.6B |

Licence texts are stored in the BubbaAI project under `LICENSES/models/` beside each
GGUF download source; on this Hugging Face repo the same six texts are under `licences/`,
with `LICENSE`, `NOTICE` and `MODEL-LICENCES.md` at the repo root. See `MODEL-LICENCES.md`
and `NOTICE` in that project.

**Owner items: confirmations still open (from `MODEL-LICENCES.md`):**

- The Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B Hugging Face repos have no `LICENSE`
  file; the stored text is the base model `Qwen/Qwen3-0.6B-Base` Apache-2.0 licence.
  The owner must confirm with the Qwen makers whether a separate copyright or
  attribution wording applies to these two models.
- The Ornith-1.5-9B card says Ornith-1.0 was developed on top of Qwen3.5 and Gemma 4
  (both Apache-2.0). The owner must confirm with the Ornith publisher which Qwen3.5 and
  Gemma 4 notices, if any, apply to Ornith-1.5-9B.

**Owner item - revenue cap:** none is set yet. The owner must decide the revenue-cap terms
before publishing. The project's own MIT licence sets no revenue cap.

## What was tested and what was not tested

**Not measured for quality.** No quality benchmark score exists for the Bubba models.
No completed public benchmark score has been measured on the test PC (four stopped or
partial public runs exist; none has a score), and no head-to-head
comparison against base Qwen3.5-4B exists. Numbers published on the base-model cards
are the base makers' values, not Bubba results. This card gives no quality scores on
purpose.

**Speed on one test PC only.** On the author's Windows 10 test PC (Intel i5-6600K,
32 GB RAM, NVIDIA RTX 3060 12 GB, llama.cpp b13435, Q4_K_M, q8_0 KV cache, 3-run mean,
machine log 2026-12-17), Bubba 4B output speed was 74.73 tokens/s at 4k, 57.90 at
32k, 32.18 at 128k, 19.95 at 256k plain and 24.22 at 256k with MTP. These numbers come
from one machine and are not a guarantee for other hardware.

**Platform.** Tested on Windows only. Linux and macOS start and stop were not tested;
the scripts exist, but Windows is the tested platform.

**Files.** The 8 GGUF files are the upstream published files, used as downloaded. This
project did not modify them and did not train these files. The six fine-tuning
specialities (coding, agentic workflow, sub-agents, memory, reasoning, tool usage) are
targets for later work; no fine-tuned model is included here.
