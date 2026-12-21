# Tool licence texts

Copied or fetched 2026-12-21 from the tool folders, the upstream llama.cpp repository and NVIDIA's terms page. Each copied licence file is byte-for-byte the same as its source.

| File here | Source | Tool and version | What it is | SHA-256 |
| --- | --- | --- | --- | --- |
| `llama-swap-v284-LICENSE.md` | copied from `tools\llama-swap\v284\LICENSE.md` | llama-swap v284 (d243996) | MIT License, Copyright (c) 2024 Benson Wong | `59dd69286f9e933cb08e043b903f41cec7e4e66c1a9e502d3c9f7c2481b46cd2` |
| `llama.cpp-b13435-LICENSE` | fetched from https://raw.githubusercontent.com/ggml-org/llama.cpp/b13435/LICENSE (llama.cpp repository at tag b13435) | llama.cpp b13435 (Windows CUDA 13.5 build) | MIT License, Copyright (c) 2023-2026 The ggml authors (1078 bytes) | `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d` |
| `llama.cpp-b13435-LICENSE-LLVM-OpenMP` | copied from `tools\llama.cpp\b13435\LICENSE-LLVM-OpenMP` | llama.cpp b13435 (Windows CUDA 13.5 build) | Apache License v2.0 with LLVM Exceptions (LLVM Project; covers the LLVM/OpenMP parts such as `libomp.dll`) | `fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4` |
| `NVIDIA-CUDA-EULA-NOTE.md` | written here (note, not a licence copy) | NVIDIA CUDA runtime DLLs in `tools\llama.cpp\b13435\` | Points to the NVIDIA CUDA Toolkit EULA; no NVIDIA licence file ships with the DLLs | — |

The text of each licence is in its file; the full licence bodies are not repeated in `NOTICE`.

## Missing separate licence files

- **NVIDIA CUDA runtime DLLs:** `cublas64_13.dll`, `cublasLt64_13.dll` and `cudart64_13.dll` in `tools\llama.cpp\b13435\` ship without a licence file in the folder. They are redistributable runtime files under the NVIDIA CUDA Toolkit EULA; see `NVIDIA-CUDA-EULA-NOTE.md` for the link. The EULA text is not copied and not guessed.
