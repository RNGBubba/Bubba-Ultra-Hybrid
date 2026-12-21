# Tool licence texts

Copied 2026-12-21 from the tool folders in this project. Each copied file is byte-for-byte the same as the file that ships with the tool.

| File here | Copied from | Tool and version | What it is | SHA-256 (source = copy) |
| --- | --- | --- | --- | --- |
| `llama-swap-v284-LICENSE.md` | `tools\llama-swap\v284\LICENSE.md` | llama-swap v284 (d243996) | MIT License, Copyright (c) 2024 Benson Wong | `59dd69286f9e933cb08e043b903f41cec7e4e66c1a9e502d3c9f7c2481b46cd2` |
| `llama.cpp-b13435-LICENSE-LLVM-OpenMP` | `tools\llama.cpp\b13435\LICENSE-LLVM-OpenMP` | llama.cpp b13435 (Windows CUDA 13.5 build) | Apache License v2.0 with LLVM Exceptions (LLVM Project; covers the LLVM/OpenMP parts such as `libomp.dll`) | `fdad1758a9e1f9d5a81e18879b3406772115edc92c24bfa36b70c654f325e8e4` |

The text of each licence is in the copied file; the full upstream licence bodies are not repeated in `NOTICE`.

## Missing licence files (not guessed, not quoted)

- **llama.cpp main licence:** `tools\llama.cpp\b13435\` has no main llama.cpp licence file (the upstream project uses the MIT licence). Only `LICENSE-LLVM-OpenMP` ships in that folder. Before publishing, copy the upstream `LICENSE` file from the llama.cpp b13435 release or source.
- **NVIDIA CUDA runtime DLLs:** `cublas64_13.dll`, `cublasLt64_13.dll` and `cudart64_13.dll` in `tools\llama.cpp\b13435\` ship without a licence file in the folder. Their terms are not quoted or guessed.
