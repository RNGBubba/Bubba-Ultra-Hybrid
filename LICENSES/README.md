# Licence texts (tools, helper and models)

Copied or fetched 2026-12-21. Each licence file is byte-for-byte the same as its source.

## Tool licence texts

| File here | Source | Tool and version | What it is | SHA-256 |
| --- | --- | --- | --- | --- |
| `llama-swap-v284-LICENSE.md` | copied from `tools\llama-swap\v284\LICENSE.md` | llama-swap v284 (d243996) | MIT License, Copyright (c) 2024 Benson Wong | `59dd69286f9e933cb08e043b903f41cec7e4e66c1a9e502d3c9f7c2481b46cd2` |
| `llama.cpp-b13435-LICENSE` | fetched from https://raw.githubusercontent.com/ggml-org/llama.cpp/b13435/LICENSE (llama.cpp repository at tag b13435) | llama.cpp b13435 (Windows CUDA 13.5 build) | MIT License, Copyright (c) 2023-2026 The ggml authors (1078 bytes) | `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d` |
| `llama.cpp-b13435-LICENSE-LLVM-OpenMP` | copied from `tools\llama.cpp\b13435\LICENSE-LLVM-OpenMP` | llama.cpp b13435 (Windows CUDA 13.5 build) | Apache License v2.0 with LLVM Exceptions (LLVM Project; covers the LLVM/OpenMP parts such as `libomp.dll`) | `fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4` |
| `NVIDIA-CUDA-EULA-NOTE.md` | written here (note, not a licence copy) | NVIDIA CUDA runtime DLLs in `tools\llama.cpp\b13435\` | Points to the NVIDIA CUDA Toolkit EULA; no NVIDIA licence file ships with the DLLs | — |

The text of each licence is in its file; the full licence bodies are not repeated in `NOTICE`.

## Computer-use helper licence text

| File here | Source | Tool and version | What it is | SHA-256 |
| --- | --- | --- | --- | --- |
| `FreeDive-LICENSE.txt` | copied from `E:\freedive-main\LICENSE` (FreeDive v0.6.2, tag f9f348f, https://github.com/lucaslessapacheco/freedive/blob/v0.6.2/LICENSE) | FreeDive v0.6.2 (optional computer-use helper) | MIT License, Copyright (c) 2026 FreeDive contributors; second part: Freefall, MIT, Copyright (c) 2026 Freefall contributors (46 lines) | `4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb` |
| `Python-3.12.10-LICENSE.txt` | copied from `tools/freedive/vendor/python/LICENSE.txt` (inside `python-3.12.10-embed-amd64.zip`, https://www.python.org/ftp/python/3.12.10/) | CPython 3.12.10 embeddable runtime for FreeDive | PSF License Version 2 (702 lines) | `e502c6b880ff58d614901495a9009c136539cd0b1e2a2abb8fc00b934c203419` |

## Model licence texts

Each shipped model has its upstream licence text under `LICENSES/models/`, with its copyright notice and GGUF download repository named beside it in `LICENSES/models/README.md`. `NOTICE` and `MODEL-LICENCES.md` give the summary.

| File under `models/` | Upstream model | Licence | Source (fetched 2026-12-21) |
| --- | --- | --- | --- |
| `Qwen3.5-4B-APACHE-2.0.txt` | Qwen3.5-4B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-4B/raw/main/LICENSE |
| `Qwen3.5-0.8B-APACHE-2.0.txt` | Qwen3.5-0.8B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-0.8B/raw/main/LICENSE |
| `Qwen3.5-2B-APACHE-2.0.txt` | Qwen3.5-2B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3.5-2B/raw/main/LICENSE |
| `Ornith-1.5-9B-MIT.txt` | Ornith-1.5-9B | MIT | https://raw.githubusercontent.com/ornith-ai/Ornith-1/main/LICENSE |
| `Qwen3-Embedding-0.6B-APACHE-2.0.txt` | Qwen3-Embedding-0.6B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3-0.6B-Base/raw/main/LICENSE (base model repo; the model repo has no licence file) |
| `Qwen3-Reranker-0.6B-APACHE-2.0.txt` | Qwen3-Reranker-0.6B | Apache-2.0 | https://huggingface.co/Qwen/Qwen3-0.6B-Base/raw/main/LICENSE (base model repo; the model repo has no licence file) |

## Missing or replaced separate licence files

- **NVIDIA CUDA runtime DLLs:** `cublas64_13.dll`, `cublasLt64_13.dll` and `cudart64_13.dll` in `tools\llama.cpp\b13435\` ship without a licence file in the folder. They are shipped inside the NVIDIA CUDA 13.5 runtime used by this llama.cpp build; the NVIDIA CUDA Toolkit EULA governs use and redistribution. Read its redistribution terms before publishing. The terms were not copied or checked line by line here. See `NVIDIA-CUDA-EULA-NOTE.md` for the link.
- **Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B:** their Hugging Face repos have no `LICENSE` file (HTTP 404 on 2026-12-21); their cards list `apache-2.0` and name `Qwen/Qwen3-0.6B-Base` as base model. The stored text is the base model repo's Apache-2.0 `LICENSE`. TODO (owner): confirm whether Qwen requires a separate copyright or attribution wording for these two models.
- **Ornith-1.5-9B:** the Hugging Face card's licence link is 404; the MIT text is stored from the publisher's GitHub repo `ornith-ai/Ornith-1` (`Copyright (c) 2026 deepreinforce.ai`).
- **FreeDive speech models and Rust client:** not in this repo and not copied here. FreeDive downloads its speech models from Hugging Face on the user's PC; its Rust client keeps its own licence. The vendored Python runtime and pinned wheels added in pass 104b are listed in `NOTICE` and keep their own licence metadata in `tools/freedive/vendor/wheels/` and `tools/freedive/vendor/venv/Lib/site-packages/`.
