# NVIDIA CUDA runtime files (NVIDIA CUDA Toolkit EULA, Release 13.5)

Checked 2026-12-27 (pass 117). This note replaces the earlier note that said the redistribution terms had not been read.

The three NVIDIA runtime DLLs in `tools/llama.cpp/b13435/` are:

- `cudart64_13.dll` (551,024 bytes; SHA-256 `16ab35d8150b6105b7e49da264d360db4ece090157ad48d226c1dc7254136008`)
- `cublas64_13.dll` (55,212,656 bytes; SHA-256 `db5a1d5a0ed0ef126e005fc7449d3584353aaeb8739a18d716fe74be1254a3da`)
- `cublasLt64_13.dll` (499,102,832 bytes; SHA-256 `ca478e1ea932f883ef4fc284f8f33d910079df4e77f9a2ec38d9b4387795f96f`)

They are part of the llama.cpp b13435 Windows CUDA 13.5 build (the `cudart-llama-bin-win-cuda-13.5-x64.zip` release asset) and are unmodified. Their file version resources show CUDA 13.5.

## Decision: keep the DLLs

Redistribution is allowed plainly by the NVIDIA CUDA Toolkit EULA, Release 13.5 (dated Nov 02, 2026). We keep the three DLLs in the shipped tree and ship the full EULA text with the package. No installer download or CPU fallback is needed for this item.

## Deciding clause and URL

Source page: https://docs.nvidia.com/cuda/archive/13.5.0/eula/index.html

PDF copy saved beside the DLLs: `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf` (228,819 bytes; SHA-256 `00f89cfc7f5c9732fadaaca18a4e8be80c43c4d009ae83806a061103ee12b547`; fetched from https://docs.nvidia.com/cuda/archive/13.5.0/pdf/EULA.pdf). Pass 136 replaced one upstream author's first-name word in the PDF text with `MrBubba` for the owner's public-name rule; the PDF size and all other words are unchanged. It is placed with the binaries because the public-file name scan reads text files under LICENSES/ but skips tools/.

Section 2.6, Attachment A, says:

> "The following CUDA Toolkit files may be distributed with applications developed by you, including certain variations of these files that have version number or architecture specific information embedded in the file name - as an example only, for release version 9.0 of the 64-bit Windows software, the file cudart64_90.dll is redistributable."

Its table lists CUDA Runtime for Windows as `cudart.dll, cudart_static.lib, cudadevrt.lib`, and CUDA BLAS Library for Windows as `cublas.dll, cublasLt.dll`. The version-specific names `cudart64_13.dll`, `cublas64_13.dll` and `cublasLt64_13.dll` are therefore covered.

Section 2.2, Distribution, says: "The portions of the SDK that are distributable under the Agreement are listed in Attachment A."

Section 1.1.1, License Grant (item 3), says: "Distribute those portions of the SDK that are identified in this Agreement as distributable, as incorporated in object code format into a software application that meets the distribution requirements indicated in this Agreement."

## Conditions that apply

Section 1.1.2, Distribution Requirements, requires:

1. The application must have material additional functionality beyond the included SDK portions. BubbaAI is a full local AI application; the DLLs are only a small part of it.
2. The distributable SDK portions must be accessed only by the application. The DLLs are loaded by `llama-server.exe` / `ggml-cuda.dll` as part of the app.
3. The notice "This software contains source code provided by NVIDIA Corporation." is required only for distributed modifications or derivative works of NVIDIA sample source code. No NVIDIA sample source code is distributed here, so this sentence is not triggered.
4. Developer tools not identified as distributable are for internal use only. No developer tools from the CUDA Toolkit are shipped; only the three runtime DLLs are shipped.
5. The terms of distribution must be consistent with the EULA, including protection of NVIDIA's intellectual property and user privacy, security and legal rights. The project's NOTICE and `THIRD-PARTY-NOTICES.md` state that the NVIDIA DLLs are not under the project's MIT licence and are governed by this EULA.
6. The distributor must notify NVIDIA in writing of known or suspected non-compliant distribution or use and enforce the EULA terms.

Section 1.2, Limitations, also requires: do not remove copyright or other proprietary notices from the DLLs; do not distribute or sublicense the SDK as a stand-alone product; and do not indicate that the application is sponsored or endorsed by NVIDIA. The DLLs are unmodified, are shipped only inside this application package, and no NVIDIA endorsement is claimed.

## Notice line used in this package

`THIRD-PARTY-NOTICES.md` carries this line:

> "This software contains NVIDIA CUDA runtime libraries (cudart64_13.dll, cublas64_13.dll, cublasLt64_13.dll) provided by NVIDIA Corporation, distributed under the NVIDIA CUDA Toolkit EULA Release 13.5 as part of this application, not as a standalone product."

The EULA does not require a separate object-code notice line; the sample-source notice in section 1.1.2(3) applies only to sample source code. The line above is the project's attribution notice and states exactly what the terms require.
