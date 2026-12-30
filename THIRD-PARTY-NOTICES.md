# Third-party notices

BubbaAI's own scripts, website and documentation are under the MIT License in `LICENSE` (Copyright (c) 2026 MrBubba). They are not third-party components and are listed here only for clarity.

The components below are third-party work. Each row names one shipped component, its licence and where the notice or licence text lives. The full MIT texts follow. Longer summaries are in `NOTICE`, `MODEL-LICENCES.md` and `LICENSES/README.md`.

## Tools in `tools/`

| Component | Version and source | Licence and notice | Where to read the licence text |
| --- | --- | --- | --- |
| llama.cpp programs and libraries (`tools/llama.cpp/b13435/`, 58 files: all `.exe` and `.dll` files except the NVIDIA and LLVM/OpenMP parts named below) | b13435 (1.2.0-dev, commit 0c93da0d7, Windows CUDA 13.5 build; `llama-b13435-bin-win-cuda-13.5-x64.zip`) | MIT, Copyright (c) 2023-2026 The ggml authors. `llama-connect.exe` also embeds its third-party notices; pass 115 restored the upstream notice text, and pass 136 replaced one upstream first-name word (the owner's first name) with MrBubba in the embedded notice, same byte length (`--license` prints it) | `LICENSES/llama.cpp-b13435-LICENSE`; copy `tools/llama.cpp/b13435/LICENSE`; embedded notices in `llama-connect.exe --license`; https://github.com/ggml-org/llama.cpp |
| LLVM/OpenMP runtime in the llama.cpp build (`libomp.dll` and LLVM parts) | llama.cpp b13435 build | Apache-2.0 with LLVM Exceptions. Notice file ships beside the binaries | `tools/llama.cpp/b13435/LICENSE-LLVM-OpenMP`; copy `LICENSES/llama.cpp-b13435-LICENSE-LLVM-OpenMP` |
| NVIDIA CUDA 13.5 runtime DLLs (`cudart64_13.dll`, `cublas64_13.dll`, `cublasLt64_13.dll`) | CUDA 13.5 runtime in the llama.cpp b13435 build (unmodified; file versions CUDA 13.5) | NVIDIA CUDA Toolkit EULA, Release 13.5 (Nov 02, 2026), not MIT. Redistribution is allowed and kept: Attachment A lists CUDA Runtime `cudart.dll` and CUDA BLAS `cublas.dll, cublasLt.dll` as distributable with applications, including version-named files. Conditions: material additional functionality in the app; DLLs accessed only by the app; no standalone distribution; terms consistent with the EULA; do not remove NVIDIA notices; no NVIDIA endorsement. The sample-source notice in §1.1.2(3) is not triggered because no NVIDIA sample source code ships. Notice line: "This software contains NVIDIA CUDA runtime libraries (cudart64_13.dll, cublas64_13.dll, cublasLt64_13.dll) provided by NVIDIA Corporation, distributed under the NVIDIA CUDA Toolkit EULA Release 13.5 as part of this application, not as a standalone product." | Full EULA `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf` (SHA-256 `00f89cfc7f5c9732fadaaca18a4e8be80c43c4d009ae83806a061103ee12b547`; pass 136 replaced one upstream author's first-name word with MrBubba in the PDF text, same size; all other words unchanged); terms note and quote `LICENSES/NVIDIA-CUDA-EULA-NOTE.md`; https://docs.nvidia.com/cuda/archive/13.5.0/eula/index.html |
| llama-swap (`tools/llama-swap/v284/llama-swap.exe`) | v284 (d243996) | MIT, Copyright (c) 2024 Benson Wong. Licence file ships beside the program (the exe has no embedded holder string) | `tools/llama-swap/v284/LICENSE.md`; copy `LICENSES/llama-swap-v284-LICENSE.md` |

## Website editor bundle

| Component | Version and source | Licence and notice | Where to read the licence text |
| --- | --- | --- | --- |
| `website/vendor/codemirror.bundle.js` (CodeMirror 6 packages, `@lezer/*`, `@marijn/find-cluster-break`, `codemirror`, `crelt`, `style-mod`, `w3c-keyname`, built with esbuild 0.28.2) | Versions listed in the notice file (`@codemirror/autocomplete` 6.20.4 through `w3c-keyname` 2.2.8) | All MIT; copyright lines are per package (Marijn Haverbeke 2018-2021 and others). Full per-package notices ship in the same file | `website/vendor/LICENSES.txt` |

## FreeDive and its vendored runtime (`tools/freedive/`)

| Component | Version and source | Licence and notice | Where to read the licence text |
| --- | --- | --- | --- |
| FreeDive source (`tools/freedive/freedive/`, `tools/freedive/src/`, `tools/freedive/protocol/`) | FreeDive v0.6.2 (tag f9f348f), https://github.com/lucaslessapacheco/freedive | MIT, Copyright (c) 2026 FreeDive contributors. Licence text ships in `LICENSES/` | `LICENSES/FreeDive-LICENSE.txt` (lines 1-21); summary in `NOTICE` |
| Freefall portions of FreeDive | Parts derived from https://github.com/walidboulanouar/freefall | MIT, Copyright (c) 2026 Freefall contributors. Second block of the same file | `LICENSES/FreeDive-LICENSE.txt` (lines 25-46) |
| Embeddable CPython runtime (`tools/freedive/vendor/python/`) | CPython 3.12.10 (`python-3.12.10-embed-amd64.zip`) | PSF License Version 2 plus bundled component licences in `LICENSE.txt` (libffi 3.4.4 and bzip2 1.0.8 full texts are in it; no Tcl/Tk is present in this embed). Separate notices added for OpenSSL, SQLite, Expat, mpdecimal, liblzma, zlib and the Microsoft VC runtime | `tools/freedive/vendor/python/LICENSE.txt`; copy `LICENSES/Python-3.12.10-LICENSE.txt`; summary `LICENSES/Python-3.12.10-Embedded-Third-Party-Notices.md` |
| OpenSSL 3.0.16 (`libcrypto-3.dll`, `libssl-3.dll`) | 3.0.16 (11 Feb 2025), from the CPython 3.12.10 embeddable runtime | Apache License 2.0, Copyright by The OpenSSL Project Authors. Notice and attribution added: give a copy of the licence (§4(a)); no changed DLLs (§4(b)); object code only; no NOTICE file in the OpenSSL tag (§4(d)) | `LICENSES/OpenSSL-3.0.16-LICENSE.txt` (SHA-256 `7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a`); attribution `LICENSES/OpenSSL-3.0.16-NOTICE.md`; https://www.openssl.org/source/license.html |
| SQLite 3.49.1 (`sqlite3.dll`, `_sqlite3.pyd`) | 3.49.1 in the CPython 3.12.10 embeddable runtime | Public domain (SQLite blessing; no licence text required) | `LICENSES/SQLite-3.49.1-NOTICE.md`; https://www.sqlite.org/copyright.html |
| Expat 2.7.1 (`pyexpat.pyd`) | 2.7.1 in the CPython 3.12.10 embeddable runtime | MIT, Copyright (c) 1998-2000 Thai Open Source Software Center Ltd and Clark Cooper; Copyright (c) 2001-2025 Expat maintainers | `LICENSES/Expat-2.7.1-COPYING.txt` |
| mpdecimal 2.5.1 (`_decimal.pyd`) | 2.5.1 in the CPython 3.12.10 embeddable runtime | BSD-2-Clause, Copyright (c) 2008-2020 Stefan Krah | `LICENSES/mpdecimal-2.5.1-LICENSE.txt` |
| XZ Utils liblzma 5.2.5 (`_lzma.pyd`) | 5.2.5 in the CPython 3.12.10 embeddable runtime | Public domain for liblzma | `LICENSES/liblzma-5.2.5-COPYING.txt`; https://tukaani.org/xz/ |
| zlib 1.3.1 | 1.3.1 in the CPython 3.12.10 embeddable runtime | zlib licence, Copyright (C) 1995-2022 Jean-loup Gailly and Mark Adler | `LICENSES/zlib-1.3.1-LICENSE.txt` |
| libffi 3.4.4 (`libffi-8.dll`) and bzip2 1.0.8 (`_bz2.pyd`) | CPython 3.12.10 embeddable runtime pins | MIT (libffi) and bzip2 licence; full texts already in CPython's `LICENSE.txt` | `tools/freedive/vendor/python/LICENSE.txt`; summary `LICENSES/Python-3.12.10-Embedded-Third-Party-Notices.md` |
| Microsoft Visual C++ runtime 14.42 (`vcruntime140.dll`, `vcruntime140_1.dll`) | CPython 3.12.10 embeddable runtime | Microsoft Visual Studio licence terms for redistributable runtime files; no separate Microsoft licence file in the embed zip | Note in `LICENSES/Python-3.12.10-Embedded-Third-Party-Notices.md`; https://visualstudio.microsoft.com/license-terms/ |
| Wheel `annotated-types` 0.8.0 | `tools/freedive/vendor/wheels/annotated_types-0.8.0-py3-none-any.whl` | MIT, Copyright (c) 2022 the contributors; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/annotated_types-0.8.0.dist-info/licenses/LICENSE` |
| Wheel `anyio` 4.16.0 | `tools/freedive/vendor/wheels/anyio-4.16.0-py3-none-any.whl` | MIT, Copyright (c) 2018 Alex Grönholm; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/anyio-4.16.0.dist-info/licenses/LICENSE` |
| Wheel `attrs` 26.1.0 | `tools/freedive/vendor/wheels/attrs-26.1.0-py3-none-any.whl` | MIT, Copyright (c) 2015 Hynek Schlawack and the attrs contributors; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/attrs-26.1.0.dist-info/licenses/LICENSE` |
| Wheel `certifi` 2026.11.20 | `tools/freedive/vendor/wheels/certifi-2026.11.20-py3-none-any.whl` | MPL-2.0; licence text ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/certifi-2026.11.20.dist-info/licenses/LICENSE` |
| Wheel `cffi` 2.1.1 | `tools/freedive/vendor/wheels/cffi-2.1.1-cp312-cp312-win_amd64.whl` | MIT-0; licence text ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/cffi-2.1.1.dist-info/licenses/LICENSE` |
| Wheel `click` 8.5.1 | `tools/freedive/vendor/wheels/click-8.5.1-py3-none-any.whl` | BSD-3-Clause, Copyright 2014 Pallets; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/click-8.5.1.dist-info/licenses/LICENSE.txt` |
| Wheel `cryptography` 51.0.1 | `tools/freedive/vendor/wheels/cryptography-51.0.1-cp311-abi3-win_amd64.whl` | Apache-2.0 OR BSD-3-Clause; licence texts ship in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/licenses/LICENSE` (and `LICENSE.APACHE`, `LICENSE.BSD`) |
| Wheel `h11` 0.16.0 | `tools/freedive/vendor/wheels/h11-0.16.0-py3-none-any.whl` | MIT, Copyright (c) 2016 Nathaniel J. Smith and other contributors; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/h11-0.16.0.dist-info/licenses/LICENSE.txt` |
| Wheel `httpcore` 1.0.9 | `tools/freedive/vendor/wheels/httpcore-1.0.9-py3-none-any.whl` | BSD-3-Clause, Copyright (c) 2020 Encode OSS Ltd; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/httpcore-1.0.9.dist-info/licenses/LICENSE.md` |
| Wheel `httpx` 0.29.0 | `tools/freedive/vendor/wheels/httpx-0.29.0-py3-none-any.whl` | BSD-3-Clause, Copyright (c) 2019 Encode OSS Ltd; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/httpx-0.29.0.dist-info/licenses/LICENSE.md` |
| Wheel `httpx-sse` 0.4.3 | `tools/freedive/vendor/wheels/httpx_sse-0.4.3-py3-none-any.whl` | MIT, Copyright (c) 2022 Florimond Manca; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/httpx_sse-0.4.3.dist-info/licenses/LICENSE` |
| Wheel `idna` 3.20 | `tools/freedive/vendor/wheels/idna-3.20-py3-none-any.whl` | BSD-3-Clause, Copyright (c) 2013-2026 Kim Davies and contributors; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/idna-3.20.dist-info/licenses/LICENSE.md` |
| Wheel `jsonschema` 4.26.0 | `tools/freedive/vendor/wheels/jsonschema-4.26.0-py3-none-any.whl` | MIT, Copyright (c) 2013 Julian Berman; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/jsonschema-4.26.0.dist-info/licenses/COPYING` |
| Wheel `jsonschema-specifications` 2025.9.1 | `tools/freedive/vendor/wheels/jsonschema_specifications-2025.9.1-py3-none-any.whl` | MIT, Copyright (c) 2022 Julian Berman; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/jsonschema_specifications-2025.9.1.dist-info/licenses/COPYING` |
| Wheel `mcp` 1.30.0 | `tools/freedive/vendor/wheels/mcp-1.30.0-py3-none-any.whl` | MIT, Copyright (c) 2024 Anthropic, PBC; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/mcp-1.30.0.dist-info/licenses/LICENSE` |
| Wheel `msgpack` 1.2.4 | `tools/freedive/vendor/wheels/msgpack-1.2.4-cp312-cp312-win_amd64.whl` | Apache-2.0; licence text ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/msgpack-1.2.4.dist-info/licenses/COPYING` |
| Wheel `mss` 10.2.0 | `tools/freedive/vendor/wheels/mss-10.2.0-py3-none-any.whl` | MIT, Copyright (c) 2013-2026 Mickaël 'Tiger-222' Schoentgen; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/mss-10.2.0.dist-info/licenses/LICENSE.txt` |
| Wheel `pillow` 13.0.0 | `tools/freedive/vendor/wheels/pillow-13.0.0-cp312-cp312-win_amd64.whl` | MIT-CMU, Copyright (c) 1997-2011 Secret Labs AB and contributors; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/pillow-13.0.0.dist-info/licenses/LICENSE` |
| Wheel `pycparser` 3.12 | `tools/freedive/vendor/wheels/pycparser-3.12-py3-none-any.whl` | BSD-3-Clause, Copyright (c) 2008-2027 Eli Bendersky; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/pycparser-3.12.dist-info/licenses/LICENSE` |
| Wheel `pydantic` 2.14.4 | `tools/freedive/vendor/wheels/pydantic-2.14.4-py3-none-any.whl` | MIT, Copyright (c) 2017 to present Pydantic Services Inc. and individual contributors; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/pydantic-2.14.4.dist-info/licenses/LICENSE` |
| Wheel `pydantic-core` 2.50.5 | `tools/freedive/vendor/wheels/pydantic_core-2.50.5-cp312-cp312-win_amd64.whl` | MIT, Copyright (c) 2022 Samuel Colvin; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/pydantic_core-2.50.5.dist-info/licenses/LICENSE` |
| Wheel `pydantic-settings` 2.16.4 | `tools/freedive/vendor/wheels/pydantic_settings-2.16.4-py3-none-any.whl` | MIT, Copyright (c) 2022 Samuel Colvin and other contributors; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/pydantic_settings-2.16.4.dist-info/licenses/LICENSE` |
| Wheel `pyjwt` 2.15.1 | `tools/freedive/vendor/wheels/pyjwt-2.15.1-py3-none-any.whl` | MIT, Copyright (c) 2015-2022 José Padilla; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/pyjwt-2.15.1.dist-info/licenses/LICENSE` |
| Wheel `python-dotenv` 1.2.4 | `tools/freedive/vendor/wheels/python_dotenv-1.2.4-py3-none-any.whl` | BSD-3-Clause, Copyright (c) 2014 Saurabh Kumar and contributors; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/python_dotenv-1.2.4.dist-info/licenses/LICENSE` |
| Wheel `python-multipart` 0.0.34 | `tools/freedive/vendor/wheels/python_multipart-0.0.34-py3-none-any.whl` | Apache-2.0; licence text ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/python_multipart-0.0.34.dist-info/licenses/LICENSE.txt` |
| Wheel `python-socks` 3.2.2 | `tools/freedive/vendor/wheels/python_socks-3.2.2-py3-none-any.whl` | Apache-2.0; licence text ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/python_socks-3.2.2.dist-info/licenses/LICENSE.txt` |
| Wheel `pywin32` 312 | `tools/freedive/vendor/wheels/pywin32-312-cp312-cp312-win_amd64.whl` | PSF and bundled component licences (Pythonwin, Scintilla, MAPI, adodbapi and others); all texts ship in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/pywin32-312.dist-info/licenses/` |
| Wheel `referencing` 0.37.0 | `tools/freedive/vendor/wheels/referencing-0.37.0-py3-none-any.whl` | MIT, Copyright (c) 2022 Julian Berman; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/referencing-0.37.0.dist-info/licenses/COPYING` |
| Wheel `rpds-py` 2026.9.1 | `tools/freedive/vendor/wheels/rpds_py-2026.9.1-cp312-cp312-win_amd64.whl` | MIT, Copyright (c) 2023 Julian Berman; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/rpds_py-2026.9.1.dist-info/licenses/LICENSE` |
| Wheel `sse-starlette` 3.8.0 | `tools/freedive/vendor/wheels/sse_starlette-3.8.0-py3-none-any.whl` | BSD-3-Clause, Copyright (c) 2020 sysid; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/sse_starlette-3.8.0.dist-info/licenses/LICENSE` |
| Wheel `starlette` 1.10.0 | `tools/freedive/vendor/wheels/starlette-1.10.0-py3-none-any.whl` | BSD-3-Clause, Copyright (c) 2018 Encode OSS Ltd; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/starlette-1.10.0.dist-info/licenses/LICENSE.md` |
| Wheel `typing-extensions` 4.16.0 | `tools/freedive/vendor/wheels/typing_extensions-4.16.0-py3-none-any.whl` | PSF-2.0; licence text ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/typing_extensions-4.16.0.dist-info/licenses/LICENSE` |
| Wheel `typing-inspection` 0.4.5 | `tools/freedive/vendor/wheels/typing_inspection-0.4.5-py3-none-any.whl` | MIT, Copyright (c) Pydantic Services Inc. 2025 to present; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/typing_inspection-0.4.5.dist-info/licenses/LICENSE` |
| Wheel `uvicorn` 0.57.0 | `tools/freedive/vendor/wheels/uvicorn-0.57.0-py3-none-any.whl` | BSD-3-Clause, Copyright (c) 2017-present Encode OSS Ltd; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/uvicorn-0.57.0.dist-info/licenses/LICENSE.md` |
| Wheel `websockets` 15.0.1 | `tools/freedive/vendor/wheels/websockets-15.0.1-cp312-cp312-win_amd64.whl` | BSD-3-Clause, Copyright (c) Aymeric Augustin and contributors; notice ships in dist-info | `tools/freedive/vendor/venv/Lib/site-packages/websockets-15.0.1.dist-info/LICENSE` |

## Models and base weights

The model files are not in this repo. Users download the GGUF files with `download-bubba.cmd` or `download-bubba.sh` from the Hugging Face repositories named in `LICENSES/models/README.md`. The base weights for training are also not in git. Licence texts are stored in `LICENSES/models/`; `NOTICE` and `MODEL-LICENCES.md` give the full summary and open owner questions.

| Component | Version and source | Licence and notice | Where to read the licence text |
| --- | --- | --- | --- |
| Qwen3.5-4B (Bubba 4B GGUF files `Qwen3.5-4B-Q4_K_M.gguf`, `mtp-Qwen3.5-4B-Q4_0.gguf`, `mmproj-Qwen3.5-4B-Q8_0.gguf`; base weights `training/base/Qwen3.5-4B`) | `MrBubbaJ/Bubba-4B` (upstream `ggml-org/Qwen3.5-4B-GGUF`); base `Qwen/Qwen3.5-4B` | Apache-2.0, Copyright 2026 Alibaba Cloud. Files used as downloaded, not modified | `LICENSES/models/Qwen3.5-4B-APACHE-2.0.txt` |
| Qwen3.5-0.8B (Bubba 0.8B; `Qwen3.5-0.8B-Q4_K_M.gguf`; base weights `training/base/Qwen3.5-0.8B`) | `MrBubbaJ/Bubba-Drafters` (upstream `unsloth/Qwen3.5-0.8B-GGUF`); base `Qwen/Qwen3.5-0.8B` | Apache-2.0, Copyright 2026 Alibaba Cloud | `LICENSES/models/Qwen3.5-0.8B-APACHE-2.0.txt` |
| Qwen3.5-2B (Bubba 2B; `Qwen3.5-2B-Q4_K_M.gguf`; base weights `training/base/Qwen3.5-2B`) | `MrBubbaJ/Bubba-Drafters` (upstream `unsloth/Qwen3.5-2B-GGUF`); base `Qwen/Qwen3.5-2B` | Apache-2.0, Copyright 2026 Alibaba Cloud | `LICENSES/models/Qwen3.5-2B-APACHE-2.0.txt` |
| Ornith-1.5-9B (Bubba 9B; `Ornith-1.5-9B-Q4_K_M.gguf`; base weights `training/base/Ornith-1.5-9B`) | `MrBubbaJ/Bubba-9B` (upstream `ornith-ai/Ornith-1.5-9B-GGUF`); base `ornith-ai/Ornith-1.5-9B` | MIT, Copyright (c) 2026 deepreinforce.ai | `LICENSES/models/Ornith-1.5-9B-MIT.txt` |
| Qwen3-Embedding-0.6B (Bubba Embed 0.6B; `Qwen3-Embedding-0.6B-Q8_0.gguf`; base weights `training/base/Qwen3-Embedding-0.6B`) | `MrBubbaJ/Bubba-Memory` (upstream `Qwen/Qwen3-Embedding-0.6B-GGUF`); base `Qwen/Qwen3-Embedding-0.6B` | Apache-2.0, Copyright 2024 Alibaba Cloud (base model licence) | `LICENSES/models/Qwen3-Embedding-0.6B-APACHE-2.0.txt` |
| Qwen3-Reranker-0.6B (Bubba Rerank 0.6B; `qwen3-reranker-0.6b-q8_0.gguf`; base weights `training/base/Qwen3-Reranker-0.6B`) | `MrBubbaJ/Bubba-Memory` (upstream `ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF`); base `Qwen/Qwen3-Reranker-0.6B` | Apache-2.0, Copyright 2024 Alibaba Cloud (base model licence) | `LICENSES/models/Qwen3-Reranker-0.6B-APACHE-2.0.txt` |

Gemma 3 4B is a comparison value only and is not shipped. The Ornith-1.5-9B upstream Qwen3.5/Gemma 4 notice question stays open in `MODEL-LICENCES.md`.

## Fonts, icons and Python packages that are not bundled

- No third-party fonts or icon sets ship. The website uses system fonts and project-made SVG (`website/favicon.svg` and inline icons).
- The packages in `requirements.txt` (torch, transformers, peft, bitsandbytes, accelerate, safetensors, pillow, pyarrow, nltk, langdetect, gguf) are installed by the user and are not in this repo; each keeps its own licence from its own package at install time.

## Full MIT licence texts

### llama.cpp

MIT License

Copyright (c) 2023-2026 The ggml authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

### llama-swap

MIT License

Copyright (c) 2024 Benson Wong

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the “Software”), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

### FreeDive

MIT License

Copyright (c) 2026 FreeDive contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

### Freefall (portions of FreeDive)

MIT License

Copyright (c) 2026 Freefall contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

### Ornith-1.5-9B model licence

MIT License

Copyright (c) 2026 deepreinforce.ai

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

### CodeMirror bundle

MIT License

Copyright (C) 2018-2021 by Marijn Haverbeke <marijn@haverbeke.berlin> and others (one notice per bundled package is in `website/vendor/LICENSES.txt`)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.

### MIT-licensed FreeDive wheels and mss

The following shipped wheel packages are under the MIT License. Their full
copyright lines are kept in each package's dist-info licence file (paths in
the table above) and are repeated here:

- annotated-types 0.8.0: Copyright (c) 2022 the contributors
- anyio 4.16.0: Copyright (c) 2018 Alex Grönholm
- attrs 26.1.0: Copyright (c) 2015 Hynek Schlawack and the attrs contributors
- h11 0.16.0: Copyright (c) 2016 Nathaniel J. Smith <njs@pobox.com> and other contributors
- httpx-sse 0.4.3: Copyright (c) 2022 Florimond Manca
- jsonschema 4.26.0: Copyright (c) 2013 Julian Berman
- jsonschema-specifications 2025.9.1: Copyright (c) 2022 Julian Berman
- mcp 1.30.0: Copyright (c) 2024 Anthropic, PBC
- mss 10.2.0: Copyright (c) 2013-2026, Mickaël 'Tiger-222' Schoentgen
- pydantic 2.14.4: Copyright (c) 2017 to present Pydantic Services Inc. and individual contributors
- pydantic-core 2.50.5: Copyright (c) 2022 Samuel Colvin
- pydantic-settings 2.16.4: Copyright (c) 2022 Samuel Colvin and other contributors
- pyjwt 2.15.1: Copyright (c) 2015-2022 José Padilla
- referencing 0.37.0: Copyright (c) 2022 Julian Berman
- rpds-py 2026.9.1: Copyright (c) 2023 Julian Berman
- typing-inspection 0.4.5: Copyright (c) Pydantic Services Inc. 2025 to present

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

### Other licences

Non-MIT licences keep their full texts in the places named in the tables above: Apache-2.0 (LLVM/OpenMP, OpenSSL 3.0.16, Qwen models, msgpack, python-multipart, python-socks, cryptography), BSD-3-Clause (click, httpcore, httpx, idna, pycparser, python-dotenv, sse-starlette, starlette, uvicorn, websockets, cryptography), BSD-2-Clause (mpdecimal), MPL-2.0 (certifi), MIT-0 (cffi), MIT-CMU (Pillow), PSF / PSF-2.0 (CPython, pywin32, typing-extensions), zlib licence (zlib), public domain (SQLite, liblzma), the bzip2 licence (already in CPython `LICENSE.txt`), Microsoft Visual Studio runtime terms, and the NVIDIA CUDA Toolkit EULA Release 13.5 (CUDA runtime DLLs, full PDF text in `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf`).
