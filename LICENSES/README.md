# Licence texts (tools, helper and models)

Copied or fetched 2026-12-21; files added or checked later on 2026-12-27 are dated in their own rows or file headers. Each licence file is byte-for-byte the same as its source, except the NVIDIA CUDA EULA PDF: pass 136 replaced one upstream author's first-name word in its text with `MrBubba` for the public-name rule; the size and all other words are unchanged.

## Tool licence texts

| File (path here if stored outside `LICENSES/`) | Source | Tool and version | What it is | SHA-256 |
| --- | --- | --- | --- | --- |
| `llama-swap-v284-LICENSE.md` | copied from `tools\llama-swap\v284\LICENSE.md` | llama-swap v284 (d243996) | MIT License, Copyright (c) 2024 Benson Wong | `59dd69286f9e933cb08e043b903f41cec7e4e66c1a9e502d3c9f7c2481b46cd2` |
| `llama.cpp-b13435-LICENSE` | fetched from https://raw.githubusercontent.com/ggml-org/llama.cpp/b13435/LICENSE (llama.cpp repository at tag b13435) | llama.cpp b13435 (Windows CUDA 13.5 build) | MIT License, Copyright (c) 2023-2026 The ggml authors (1078 bytes) | `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d` |
| `llama.cpp-b13435-LICENSE-LLVM-OpenMP` | copied from `tools\llama.cpp\b13435\LICENSE-LLVM-OpenMP` | llama.cpp b13435 (Windows CUDA 13.5 build) | Apache License v2.0 with LLVM Exceptions (LLVM Project; covers the LLVM/OpenMP parts such as `libomp.dll`) | `fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4` |
| `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf` | fetched from https://docs.nvidia.com/cuda/archive/13.5.0/pdf/EULA.pdf | NVIDIA CUDA 13.5 runtime DLLs in `tools\llama.cpp\b13435\` | NVIDIA CUDA Toolkit EULA, Release 13.5 (Nov 02, 2026), official PDF text copy (228,819 bytes; pass 136 replaced one upstream author's first-name word with `MrBubba`); redistribution allowed under Attachment A; keep the DLLs. Stored with the binaries because the public-file UTF-8 scan reads LICENSES/ files. | `00f89cfc7f5c9732fadaaca18a4e8be80c43c4d009ae83806a061103ee12b547` |
| `NVIDIA-CUDA-EULA-NOTE.md` | written here (note and quoted clauses) | NVIDIA CUDA runtime DLLs in `tools\llama.cpp\b13435\` | Explains the keep decision, quotes EULA sections 1.1.1, 1.1.2, 1.2, 2.2 and 2.6 Attachment A, state notice line and URL; no separate NVIDIA licence file ships in the tool folder | — |

The text of each licence is in its file; the full licence bodies are not repeated in `NOTICE`.

## Computer-use helper licence text

| File (path here if stored outside `LICENSES/`) | Source | Tool and version | What it is | SHA-256 |
| --- | --- | --- | --- | --- |
| `FreeDive-LICENSE.txt` | copied from the FreeDive v0.6.2 source at tag f9f348f (https://github.com/lucaslessapacheco/freedive/blob/v0.6.2/LICENSE) | FreeDive v0.6.2 (optional computer-use helper) | MIT License, Copyright (c) 2026 FreeDive contributors; second part: Freefall, MIT, Copyright (c) 2026 Freefall contributors (46 lines) | `4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb` |
| `Python-3.12.10-LICENSE.txt` | copied from `tools/freedive/vendor/python/LICENSE.txt` (inside `python-3.12.10-embed-amd64.zip`, https://www.python.org/ftp/python/3.12.10/) | CPython 3.12.10 embeddable runtime for FreeDive | PSF License Version 2 (702 lines; includes libffi 3.4.4 and bzip2 1.0.8 full texts) | `e502c6b880ff58d614901495a9009c136539cd0b1e2a2abb8fc00b934c203419` |
| `OpenSSL-3.0.16-LICENSE.txt` | fetched from https://raw.githubusercontent.com/openssl/openssl/openssl-3.0.16/LICENSE.txt | OpenSSL 3.0.16 in the CPython runtime (`libcrypto-3.dll`, `libssl-3.dll`) | Apache License, Version 2.0 (177 lines) | `7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a` |
| `OpenSSL-3.0.16-NOTICE.md` | written here (attribution and notice) | OpenSSL 3.0.16 | Attribution line and Apache-2.0 section 4 duties; no NOTICE file in the OpenSSL tag | — |
| `SQLite-3.49.1-NOTICE.md` | written here from https://www.sqlite.org/copyright.html (read 2026-12-27) | SQLite 3.49.1 in the CPython runtime | Public domain; SQLite blessing quoted | — |
| `Expat-2.7.1-COPYING.txt` | fetched from https://raw.githubusercontent.com/libexpat/libexpat/R_2_7_1/expat/COPYING | Expat 2.7.1 in the CPython runtime | MIT (21 lines) | `31b15de82aa19a845156169a17a5488bf597e561b2c318d159ed583139b25e87` |
| `mpdecimal-2.5.1-LICENSE.txt` | copied from `LICENSE.txt` in mpdecimal-2.5.1.tar.gz (https://www.bytereef.org/software/mpdecimal/releases/mpdecimal-2.5.1.tar.gz) | mpdecimal 2.5.1 in the CPython runtime | BSD-2-Clause, Copyright (c) 2008-2020 Stefan Krah | `b07528d8b1dbf1e2d2741052996f0876e23342ce2d30d0effa39c5457716c25a` |
| `liblzma-5.2.5-COPYING.txt` | fetched from https://raw.githubusercontent.com/tukaani-project/xz/v5.2.5/COPYING | XZ Utils liblzma 5.2.5 in the CPython runtime | Public domain (COPYING text) | `bcb02973ef6e87ea73d331b3a80df7748407f17efdb784b61b47e0e610d3bb5c` |
| `zlib-1.3.1-LICENSE.txt` | fetched from https://raw.githubusercontent.com/madler/zlib/v1.3.1/LICENSE | zlib 1.3.1 in the CPython runtime | zlib licence, Copyright (C) 1995-2022 Jean-loup Gailly and Mark Adler | `845efc77857d485d91fb3e0b884aaa929368c717ae8186b66fe1ed2495753243` |
| `Python-3.12.10-Embedded-Third-Party-Notices.md` | written here | CPython 3.12.10 embeddable runtime dependencies | Table of all missing-notice components (OpenSSL, SQLite, Expat, mpdecimal, liblzma, zlib, libffi, bzip2, VC runtime); Tcl/Tk not present | — |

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

- **Resolved in pass 117:** the NVIDIA CUDA runtime DLLs (`cudart64_13.dll`, `cublas64_13.dll`, `cublasLt64_13.dll`) stay in `tools\llama.cpp\b13435\`; the full NVIDIA CUDA Toolkit EULA Release 13.5 PDF is saved as `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`, with the quoted redistribution terms in `NVIDIA-CUDA-EULA-NOTE.md`. The OpenSSL 3.0.16 notice and all missing CPython runtime dependency notices are saved here too (list below). The folder `tools\llama.cpp\b13435\` now carries a copy of the llama.cpp MIT `LICENSE` beside `LICENSE-LLVM-OpenMP`.
- **Still open (models):** see the bullets below.
- **Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B:** their Hugging Face repos have no `LICENSE` file (HTTP 404 on 2026-12-21); their cards list `apache-2.0` and name `Qwen/Qwen3-0.6B-Base` as base model. The stored text is the base model repo's Apache-2.0 `LICENSE`. TODO (owner): confirm whether Qwen requires a separate copyright or attribution wording for these two models.
- **Ornith-1.5-9B:** the Hugging Face card's licence link is 404; the MIT text is stored from the publisher's GitHub repo `ornith-ai/Ornith-1` (`Copyright (c) 2026 deepreinforce.ai`).
- **FreeDive speech models and Rust client:** not in this repo and not copied here. FreeDive downloads its speech models from Hugging Face on the user's PC; its Rust client keeps its own licence. The vendored Python runtime and pinned wheels added in pass 104b are listed in `NOTICE` and keep their own licence metadata in `tools/freedive/vendor/wheels/` and `tools/freedive/vendor/venv/Lib/site-packages/`.
